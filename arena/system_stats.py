"""Round-level statistics reconstructed from every phase of the 128 frozen replays."""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import json,sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import duel, verify_sources
from recordings import read_game, verify_runner

import numpy as np
folder=Path(__file__).resolve().parent/'paired'
read=lambda f: (folder/f).read_text(encoding='utf8')
summary=json.loads(read('summary.json'))
spec=json.loads(read("spec.json"))
verify_runner(folder,"match.py")
verify_sources(spec["sources"])
games=[]
# Reconstruct all positions from the referee and the archived actions.
# This makes the graphs independent of the layout or encoding of the viewer.
board = np.empty((128,2001,32),dtype=np.int8)
for seed in range(spec["start"],spec["start"]+spec["pairs"]):
    for side in ("A","B"):
        idx=len(games)
        row=read_game(folder,f"{seed}-{side}.json")
        assert row["seed"]==seed and row["zero_A"]==(side=="A")
        assert row["fault"] is None and len(row["actions"])==2000
        state=duel.new_game(seed)
        board[idx,0]=state.board
        for ply,act in enumerate(row["actions"],1):
            state=duel.step(state,act)
            board[idx,ply]=state.board
        assert list(state.board)==row["board"]
        games.append(dict(row,side=side))
seeds=np.array([g['seed'] for g in games])
assert len(games)==128 and np.all(seeds[::2]==seeds[1::2]) and len(set(seeds))==64
s=np.array([1 if g['side']=='A' else -1 for g in games])
assert np.all(s==np.tile([1,-1],64))
a=np.array([g['actions'] for g in games],int).reshape(128,500,4)
W=np.array([g['result'] for g in games])[:,None]
assert board.min()>=-10 and board.max()<=10
b=board[:,4::4]*s[:,None,None]
lv=np.arange(-10,11,dtype=np.int64)
def mass(x):
    return (np.sign(lv)*2**np.abs(lv))[x+10].sum(-1)
m=mass(b)
h=np.maximum(0,np.max(b,2))-np.maximum(0,np.max(-b,2))
lex=np.sign((np.sign(lv)*33**np.abs(lv))[b+10].sum(-1))
assert np.all(lex[:,-1]==W.ravel())
def turn(x,y):
    return np.where(s[:,None]==1,x,y),np.where(s[:,None]==1,y,x)
k=np.arange(32)%8<4
empty=turn((b[:,:,k]==0).sum(2),(b[:,:,~k]==0).sum(2))
free=[];away=[];forced=[]
for i in (0,1):
    pre=board[:,i:-1:4]
    home=(pre[:,:,k if i==0 else ~k]==0).any(2)
    rival=(pre[:,:,~k if i==0 else k]==0).any(2)
    aid=a[:,:,i]
    send=(aid>=0)&((aid%8>=4) if i==0 else (aid%8<4))
    free.append(home & rival);away.append(home & rival & send);forced.append(~home & rival)
    assert np.all((aid>=0)==(home|rival)) and np.all(send==(away[-1]|forced[-1]))
free=turn(*free);away=turn(*away);forced=turn(*forced)
skip=turn((a[:,:,2]==-1)&(a[:,:,3]!=-1),(a[:,:,3]==-1)&(a[:,:,2]!=-1))
inflow=mass(board[:,2::4])-mass(board[:,0:-1:4])
take=mass(board[:,4::4])-mass(board[:,2::4])
assert np.all(np.isin(inflow,[-4,-2,0,2,4]))
placement=np.cumsum(inflow*s[:,None],axis=1)
capture=np.cumsum(take*s[:,None],axis=1)
assert np.array_equal(m,placement+capture)
lead=lex==1
behind=lex==-1
assert (lead[:,99].sum(),behind[:,99].sum(),(behind[:,99]&(W[:,0]==1)).sum())==(23,105,76)
assert np.all(lead[:,243:].sum(0)>behind[:,243:].sum(0)) and lead[:,242].sum()==64
for t,v in summary['timeline'].items():
    j=int(t)-1
    assert v['lead_tie_trail']==[np.sum(lex[:,j]==q) for q in (1,0,-1)]
    assert m[:,j].mean()==v['mean_material_delta']
for i,n in enumerate(('zero','old')):
    assert away[i].sum()==summary[n]['away'] and free[i].sum()==summary[n]['placement_choices']
    assert forced[i].sum()==summary[n]['forced_away'] and skip[i].sum()/128==summary[n]['mean_only_skip']
# Re-sample 64 seeds, preserving the match pairs. No treating adjacent rounds as independent.
rng=np.random.default_rng(20482026)
counts=rng.multinomial(64,[1/64]*64,5000).astype(float)
def bands(x,n=None):
    pair=lambda a: a.reshape(64,2,-1).sum(1)
    if n is None:
        mean=x.mean(0)
        sample=(counts@pair(x))/128
    else:
        mean=x.sum(0)/n.sum(0)
        den=counts@pair(n)
        sample=counts@pair(x)/np.where(den>0,den,np.nan)
    return (mean,*np.nanquantile(sample,[.025,.975],axis=0))
def windows(x):
    return x.reshape(128,50,10).sum(2)
conditional=lambda arr,i: bands(windows(arr[i])*100,windows(free[i]))
win_if=lambda cond: bands(100*(cond & (W==1)),cond)

def full_board_options():
    """Number of legal slides, starting from the identical first full board for each side."""
    judge=duel
    pre=board[:,2::4]  # After the placements but before either move.
    full=(pre!=0).all(-1)
    options=np.full((128,2),-1,int)
    first_round=np.zeros(128,int)
    for i,j in zip(*np.where((full.cumsum(1)==1)&full)):
        B=tuple(int(v) for v in pre[i,j])
        first_round[i]=j+1
        for actor,side in enumerate([int(s[i]),-int(s[i])]):
            legal=[d for d in range(4) if judge.slide(B,side,d)!=B]
            options[i,actor]=len(legal)
            if side==1:  # First player's actual move must match the counterfactual test.
                assert int(a[i,j,2]) in (legal or [-1])
    assert (first_round>0).sum()==127
    assert (options>0).sum(0).tolist()==[99,75]
    return first_round,options

if __name__=='__main__':
    print('round mass/level/space Z,O/lead/placement/capture/win_if_lead/win_if_behind')
    for r in [10,25,50,100,150,200,225,243,244,250,300,350,400,450,500]:
        j=r-1
        print(r,*(round(x[:,j].mean(),3) for x in (m,h,*empty,lead,placement,capture)),*(round(np.mean(W[q[:,j]]==1),3) for q in (lead,behind)))
    for arr in [m,h,*empty,placement,capture]:
        mu,lo,hi=bands(arr);print('ranges',round(lo.min(),2),round(hi.max(),2),'final',*(round(x[-1],3) for x in [mu,lo,hi]))
    for data in [away,forced,skip]:
        for i in (0,1):
            mu,lo,hi=conditional(data,i) if data is away else bands(windows(data[i])*10)
            print('peaks',mu.max(),hi.max(),'last',mu[-1],lo[-1],hi[-1])
    print('first sustained material lead',np.where(m.mean(0)<=0)[0][-1]+2)
    print('first sustained level lead',np.where(h.mean(0)<=0)[0][-1]+2)
    print('survivors',min(windows(free[0]).sum(0)),min(windows(free[1]).sum(0)))
