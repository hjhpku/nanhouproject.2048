"""Recompute the strategy report from frozen games, testing all legal alternative directions."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from system_stats import (turn, board, k, free, away, s, a, empty, forced, skip, summary,
                          lead, behind, np, folder, m, h, placement, capture,
                          full_board_options, json, duel)
home=turn((board[:,0:-1:4,k]==0).sum(2),(board[:,1::4,~k]==0).sum(2))
opp=turn((board[:,0:-1:4,~k]==0).sum(2),(board[:,1::4,k]==0).sum(2))


moved=turn(a[:,:,2]!=-1,a[:,:,3]!=-1)
saved=(home[0]==1)&free[0]&~away[0]
print('took last and moved',saved.sum(),(saved&moved[0]).sum(),(saved&(empty[0]>0)).sum())
for side in [1,-1]:
    z=saved&(s[:,None]==side)
    print(side,z.sum(), (z&moved[0]).sum(),(z&(empty[0]>0)).sum())

afterA=turn((board[:,3::4,k]==0).sum(2),(board[:,3::4,~k]==0).sum(2))[0]
end=saved&(empty[0]>0)
own=end&((afterA>0)==(s[:,None]==1))
assert [saved.sum(),end.sum(),own.sum()]==[1871,1813,1779]
print("first clear",own.sum(),(end&~own).sum())
assert [lead[:,243:].sum(0).min(),int(np.where(lead.sum(0)<=64)[0][-1]+2),int(np.where(m.mean(0)<=0)[0][-1]+2),int(np.where(h.mean(0)<=0)[0][-1]+2)]==[65,244,195,288]
rounds,q=full_board_options()
assert [int(((q[:,j]>0)&(s==p)).sum()) for p in (1,-1) for j in (0,1)]==[41,40,58,35]
data={'lead':[lead.sum(0).tolist(),behind.sum(0).tolist()],'seats':[]}
for i in (0,1):
    buckets=[]
    for lo,hi in [(6,16),(3,5),(2,2),(1,1)]:
        mask=free[i]&(home[i]>=lo)&(home[i]<=hi)
        buckets.append([int((away[i]&mask).sum()),int(mask.sum())])
    assert sum(p[0] for p in buckets)==int(away[i].sum())
    assert sum(p[1] for p in buckets)==int(free[i].sum())
    out=[]
    for j in range(128):
        p=int(s[j])*(1-2*i)
        ph=2+int(p==-1)
        for r in np.flatnonzero(moved[i][j]):
            B=tuple(map(int,board[j,r*4+ph]))
            act=a[j,r,ph]
            C=[duel.slide(B,p,d) for d in range(4)]
            assert C[act]==tuple(board[j,r*4+ph+1])
            enemy=sum(2**abs(x) for x in B if x*p<0)
            mine=sum(1 for x in B if x*p>0)
            out.extend([(j,r, p, act, d, enemy-sum(2**abs(x) for x in c if x*p<0),mine-sum(1 for x in c if x*p>0)) for d,c in enumerate(C) if c!=B])
    print('player',i)
    ar=np.array(out)
    t=np.flatnonzero(np.r_[True, np.any(ar[1:,:2]!=ar[:-1,:2],1)])
    assert len(t)==moved[i].sum()
    z=ar[ar[:,3]==ar[:,4]]
    assert np.all(ar[t,:4]==z[:,:4])
    cap,merg=ar[:,5],ar[:,6]
    bestcap,bestmerg=np.maximum.reduceat(cap,t),np.maximum.reduceat(merg,t)
    mincap,minmerg=np.minimum.reduceat(cap,t),np.minimum.reduceat(merg,t)
    capopt=bestcap>mincap
    mergeopt=bestmerg>minmerg
    n=np.diff(np.r_[t,len(ar)])
    trade=np.maximum.reduceat((cap==np.repeat(bestcap,n))&(merg==np.repeat(bestmerg,n)),t)==0

    choices=[]
    for lo,hi in [(0,100),(100,150),(150,500)]:
        mask=(z[:,1]>=lo)&(z[:,1]<hi)
        subset=trade&mask
        choices.append([int(x.sum()) for x in (subset,subset&(z[:,5]==bestcap),subset&(z[:,6]==bestmerg),capopt&mask,capopt&mask&(z[:,5]==bestcap))])
    ref=summary[['zero','old'][i]]
    assert z[:,5].sum()/128==ref['avg_capture_mass']
    stats=[z[:,6].sum()/128,forced[i].sum()/128,skip[i].sum()/128,ref['avg_spawn'],ref['avg_capture_mass']]
    data['seats'].append(dict(buckets=buckets,trade=choices,avg=stats))
z,o=data['seats']
assert z['trade'][0][:3]==[817,157,557] and o['trade'][0][:3]==[963,492,381]
assert z['avg'][3]-o['avg'][3]==placement[:,-1].mean()
assert 2*(z['avg'][4]-o['avg'][4])==capture[:,-1].mean()
data['balance']=[v[:,-1].mean() for v in [placement,capture,m]]
print(data['seats'],data['balance'])
cache=folder.parent/'tmp/pdfs/strategy.json'
cache.parent.mkdir(parents=True,exist_ok=True)
cache.write_text(json.dumps(data),encoding='utf8')
