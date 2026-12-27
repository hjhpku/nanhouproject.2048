"""Batched CPU expansion and selection. No samples are written by this module."""
import ctypes as ct
import hashlib
import os
from pathlib import Path
import subprocess
import time
import numpy as np
import duel
import features

def addr(a):
    assert a.flags.c_contiguous
    return a.ctypes.data

def compile_engine(folder):
    cpp=Path(__file__).with_name('engine.cpp')
    target=folder/'rules.so'
    compiler = os.environ.get('CXX', 'g++')
    flags = ['-std=c++17', '-fPIC', '-shared', '-march=native', '-fopenmp', '-O3']
    subprocess.run([compiler, *flags, str(cpp), '-o', str(target)], check=True, timeout=30)
    lib=ct.CDLL(str(target))
    lib.expand.argtypes=[ct.c_int]*3+[ct.c_void_p]*7
    lib.select_moves.argtypes=[ct.c_int]*3+[ct.c_void_p]*8+[ct.c_float]*2+[ct.c_void_p]*2
    lib.select_moves.restype=None
    lib.team.argtypes=[ct.c_int]
    version = subprocess.check_output([compiler, '-dumpfullversion'],text=True).strip()
    return lib,dict(flags=flags,binary_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    compiler=version)

class Batch:
    def __init__(self,lib,n,threads,plies=2000):
        self.lib=lib
        self.n=n
        self.threads=threads
        self.boards=np.zeros((n,32),np.int8)
        self.skip=np.zeros(n,np.uint8)
        self.kids=np.empty((n,17,32),np.int8)
        self.acts=np.empty((n,17),np.int32)
        self.ptr=np.empty(n+1,np.int32)
        self.feat=np.empty((n*17,28),np.int32)
        self.history=np.empty((plies,n,28),np.int32)
        self.stats=np.zeros((plies,6),np.int32)
        self.noise=np.empty((n,18),np.float32)
        self.common=[addr(a) for a in (self.boards,self.skip,self.kids,self.acts,self.ptr,self.feat)]

    def expand(self,t,sequence):
        assert sequence.dtype==np.int32 and sequence.shape==(self.n,)
        m=self.lib.expand(self.n,self.threads,t,addr(sequence),*self.common)
        return self.feat[:m]

    def choose(self,t,scores,rng,eps,temp):
        if rng is not None:
            rng.random(out=self.noise,dtype=np.float32)
        else:
            self.noise.fill(.5)
        assert scores.dtype==np.float32 and scores.shape==(self.ptr[-1],)
        self.lib.select_moves(self.n,self.threads,t,*self.common,addr(scores),addr(self.noise),
                              eps,temp,addr(self.history[t]),addr(self.stats[t]))

def conformance(lib):
    rng=np.random.default_rng(470313)
    states=[duel.new_game(470300+k) for k in range(4)]
    b=Batch(lib,len(states),2)
    children=cycles=0
    for t in range(2000):
        seq=np.asarray([s.sequence[t//4] for s in states],np.int32)
        f=b.expand(t,seq)
        scores=rng.random(len(f),dtype=np.float32)
        targets=[]
        for i,s in enumerate(states):
            l,h=b.ptr[i:i+2]
            legal=duel.legal(s)
            if h==l:
                assert legal==(-1,) and b.skip[i]==4
                targets.append(duel.step(s,-1))
                continue
            assert tuple(b.acts[i,:h-l])==legal
            kids=[duel.step(s,a) for a in legal]
            children+=len(kids)
            assert np.array_equal(b.kids[i,:h-l],[k.board for k in kids])
            j=np.argmax(scores[l:h]*(1-2*(t%2)))
            targets.append(kids[j])
        b.choose(t,scores,None,0,0)
        assert np.array_equal([s.board for s in targets],b.boards)
        expected=features.encode(b.boards)
        assert np.array_equal(expected[:,:27],b.history[t,:,:27])
        assert [duel.outcome(s.board) for s in targets]==expected[:,26].tolist()
        states=targets
        cycles+=len(states)
    # Include survival with skipped placements and targeted cross-boundary captures.
    boards=np.array([[0,0,1,-1,2,2,0,0]*4, [0,1,1,-2,2,1,-1,0]*4,
                     [1,-1,1,-1,1,-1,1,-1]*4,[1,2,3,4,-4,-3,-2,-1]*4],np.int8)
    b.boards[:]=boards
    b.skip.fill(0)
    for p in range(4):
        f=b.expand(p,seq)
        for i,row in enumerate(boards):
            s=duel.State(tuple(map(int,row)),(int(seq[i]),)*500,p)
            n=b.ptr[i+1]-b.ptr[i]
            assert tuple(b.acts[i,:n])==duel.legal(s)
            assert np.array_equal([duel.step(s,a).board for a in duel.legal(s)],b.kids[i,:n])
    for sign in (1,-1):
        b.boards.fill(0)
        b.boards[:,0]=9*sign
        b.boards[:,1]=9*sign
        p=2 if sign==1 else 3
        f=b.expand(p,seq)
        high=b.kids[0,:b.ptr[1]]
        assert np.max(np.abs(high))==10
        assert np.array_equal(features.encode(high),f[:b.ptr[1]])
        assert f[:,:24].min()>=0 and f[:,:24].max()<21**4
        for j,a in enumerate(b.acts[0,:b.ptr[1]]):
            expect=duel.slide(tuple(map(int,b.boards[0])),sign,int(a))
            assert tuple(high[j])==expect and duel.outcome(expect)==f[j,26]
    return dict(plies=cycles,children=children,edge_cases=18)

def calibrate(lib,n):
    # Same transient legal trajectory per thread count. No learned parameters.
    cpu_count = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else (os.cpu_count() or 1)
    budget=min(6,cpu_count)
    cgroup=Path('/sys/fs/cgroup/cpu.max')
    if cgroup.exists():
        quota,period=cgroup.read_text().split()
        if quota!='max':
            budget=min(budget,max(1,int(quota)//int(period)))
    start=time.monotonic()
    records=[]
    for nt in sorted(set(min(x,budget) for x in [1,2,4,6])):
        if records and time.monotonic()-start>8:
            break
        rng=np.random.default_rng(475321)
        b=Batch(lib,n,nt,72)
        seq=rng.integers(720720,size=(18,n),dtype=np.int32)
        real=lib.team(nt)
        for t in range(72):
            if t==8:
                t0=time.perf_counter()
                u=time.process_time()
            f=b.expand(t,seq[t//4])
            b.choose(t,rng.random(len(f),dtype=np.float32),None,0,0)
        sec=time.perf_counter()-t0
        records.append(dict(threads=nt,team=real,wall=sec,cpu_ratio=(time.process_time()-u)/sec,
                            pps=int(64*n/sec),result=hashlib.sha256(b.history.tobytes()).hexdigest()))
    assert len(set(r['result'] for r in records))==1
    best=max(r['pps'] for r in records)
    nt=next(r['threads'] for r in records if r['pps']>=best*.95)
    return nt,records
