"""Frozen NumPy player. From project root import src.player.choose or Player."""
import os
from pathlib import Path
from functools import lru_cache
import time
import numpy as np
if __package__:
    from . import features as F
else:
    import features as F

DEFAULT=Path(__file__).resolve().parents[1]/'artifacts/models/zero-v100/final.npz'
SIDE=tuple(1 if i%8<4 else -1 for i in range(32))
ORDER=(range(32),range(31,-1,-1))*2

def ray(i,d):
    while True:
        j=i+d
        if j<0 or j>=32 or (abs(d)==1 and i//8!=j//8):
            return
        yield j
        i=j

RAYS=tuple(tuple(tuple(ray(i,d)) for i in range(32)) for d in (-8,8,-1,1))

def children(board,ply,r):
    """Return actions and their successor boards, including forced passes."""
    side=1-2*(ply&1)
    acts=[]
    boards=[]
    if ply%4<2:
        home=[]
        for i,k in enumerate(board):
            if not k:
                (home if SIDE[i]==side else acts).append(i)
        if home:
            j=r%len(home)
            acts.append(home[j if side==1 else -1-j])
            acts.sort()
        for i in acts:
            boards.append(board[:i]+(SIDE[i],)+board[i+1:])
    else:
        sources=[i for i,x in enumerate(board) if x*side>0]
        for a,lines in enumerate(RAYS):
            b=list(board)
            changed=False
            merged=0
            for i in (sources if a%2==0 else reversed(sources)):
                x=b[i]
                end=i
                for j in lines[i]:
                    other=b[j]
                    if not other:
                        if SIDE[j]!=side:
                            break
                        end=j
                    else:
                        if (other==x or other==-x) and not merged & (1<<j):
                            x+=side
                            end=j
                            merged|=1<<j
                        break
                if end!=i:
                    changed=True
                    b[end]=x
                    b[i]=0
            if changed:
                acts.append(a)
                boards.append(tuple(b))
    return (acts,boards) if acts else ([-1],[board])

class Player:
    def __init__(self,path=DEFAULT,depth=None):
        with np.load(path,allow_pickle=False) as file:
            self.weights=dict(file)
        assert int(self.weights['format'])==1
        self.profile=str(self.weights['profile'])
        self.depth=depth if depth is not None else int(self.weights.get('depth',3))
        self.table=F.tables()

    def choose(self,state,remaining_seconds=5.0):
        t=state.ply
        if not 0<=t<2000:
            raise ValueError('No action after settlement')
        start=time.perf_counter()
        seq=state.sequence
        actions,boards=children(tuple(state.board),t,seq[t//4])
        if len(actions)==1 or remaining_seconds<.025:
            return actions[0]
        allowance=max(0.,remaining_seconds-.08)/((2001-t)//2)
        if allowance<.00015:
            return actions[0]
        # Expand complete reply layers. If a layer is too wide, evaluate its
        # parents, never a partial adversarial choice set.
        depth=min(2000-t,self.depth)
        if allowance<.00065:
            depth=1
        elif allowance<.0016:
            depth=min(depth,2)
        max_nodes=min(400,max(28,int(allowance*50000)))
        layers=[]
        for k in range(1,depth):
            if len(boards)>96 or time.perf_counter()-start>allowance*.55:
                break
            p=t+k
            r=seq[p//4]
            nexts=[]
            offsets=[]
            for b in boards:
                offsets.append(len(nexts))
                nexts.extend(children(b,p,r)[1])
                if len(nexts)>max_nodes:
                    break
            if len(nexts)>max_nodes:
                break
            layers.append((p,offsets))
            boards=nexts
        code=F.encode(boards)
        v=F.value(code,t+1+len(layers),self.weights,self.profile,self.table)
        for p,offsets in reversed(layers):
            v=(np.minimum if p%2 else np.maximum).reduceat(v,offsets)
        return actions[int(v.argmin() if t%2 else v.argmax())]

@lru_cache(maxsize=1)
def _default():
    return Player()

def choose(state,remaining_seconds=5.0):
    return _default().choose(state,remaining_seconds)
