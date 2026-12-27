"""Deterministic line encoding shared by training and the NumPy player."""
import numpy as np
from functools import lru_cache

POW = np.array([21**3, 21**2, 21, 1], np.int32)
LINES = np.array([[i+d*j for j in range(4)] for start, step, d in
                  [(0,8,1), (0,1,8), (2,8,1)] for i in range(start,start+4*step,step)])
IND = np.stack([LINES,31-LINES])
SIGNS = np.array([1,-1], np.int32)[:,None,None]
MASS = np.array([np.sign(x)*((1 << abs(x))//2) for x in range(-10,11)],np.int32)
TERRITORY = np.tile(np.array([1]*4+[-1]*4,np.int32),4)
# Total mass <= 1000 in units of 2, so exponents <=10. The highest nonzero
# count difference dominates all lower levels when the base exceeds 32.
LEX = np.array([int(np.sign(x))*33**abs(x) for x in range(-10,11)],np.int64)

@lru_cache(maxsize=1)
def tables():
    x = np.arange(21**4)[:,None]//POW % 21 - 10
    t = np.abs(x)
    z = t == 0
    lo, hi = t[:,:-1], t[:,1:]
    contact = (lo > 0) & (hi > 0)
    eq = contact & (lo == hi)
    reach = ((t[:,0] == t[:,2]) & ~z[:,0] & z[:,1]).astype(int) + (
             (t[:,1] == t[:,3]) & ~z[:,1] & z[:,2]) + (
             (t[:,0] == t[:,3]) & ~z[:,0] & z[:,1] & z[:,2])
    features = np.concatenate([
        x*.25, t*.25, z, x<0, x==1, x==2, x==3, t>=5,
        eq, contact & (lo==hi+1), contact & (lo==hi-1),
        np.minimum(np.abs(lo-hi),5)*.25,
        reach[:,None], eq.sum(1,keepdims=True)*.5,
        (np.maximum(0,lo-hi).sum(1,keepdims=True)*.125),
        (np.maximum(0,hi-lo).sum(1,keepdims=True)*.125)
    ],1)
    aggregate = np.stack([np.sum(np.minimum(x,9)==k,1)*.5 for k in range(1,10)]+[
        (x<0).sum(1)*.5,(z.sum(1)-1)*.25,
        MASS[x+10].clip(0).sum(1)*.0078125,
        -MASS[x+10].clip(max=0).sum(1)*.015625,
        (eq.sum(1)+reach)*.25, (t*(x<0)).sum(1)*.25,
        (eq * (x[:,:-1]*x[:,1:]<0)).sum(1)*.5
    ],1)
    assert features.shape[1] == 48 and aggregate.shape[1] == 16
    return np.concatenate((features,aggregate),1).astype(np.float32)

def encode(boards):
    b = np.asarray(boards,np.int32).reshape(-1,32)
    codes = ((b[:,IND]*SIGNS+10) @ POW).reshape(len(b),24)
    output = np.empty((len(b),28),np.int32)
    output[:,:24] = codes
    output[:,24] = MASS[b+10].sum(1)
    output[:,25] = (b==0).astype(np.int32) @ TERRITORY
    output[:,26] = np.sign(LEX[b+10].sum(1))
    output[:,27] = 1
    return output

def context(ply):
    left = 2000-ply
    return np.array([int(ply%4==i) for i in range(4)]+
                    [left/2000, min(1,left/256),min(1,left/48),min(1,left/8)],np.float32)

def inputs(codes,ply,tab):
    n = len(codes)
    lanes = tab[codes[:,:24]].reshape(n,2,12,64)
    x = np.empty((n,2,608),np.float32)
    x[:,:,:576] = lanes[:,:,:,:48].reshape(n,2,-1)
    x[:,:,576:592] = lanes[:,:,:4,48:].sum(2)
    x[:,:,592:600] = context(ply)
    m = codes[:,24:27].astype(np.float32)
    m *= np.array([1/128,1/6,1],np.float32)
    y = x[:,0,600:]
    y[:,:3] = m
    y[:,3:6] = np.clip(m*np.array([5,2,1]),-1,1)
    y[:,6] = 1
    y[:,7] = np.sign(m[:,0])
    x[:,1,600:] = -y
    return x

# Terminal win, net change in material at end/96/24 plies, spare space at
# 12/64 plies, immediate settlement at 96/256 plies, current mass & vacancies.
PROFILES = {
    'blend':[.50,.36,.32,.16,.15,.10,.05,.07,.034,.012],
    'finish':[1.,.25,.17,.07,.08,.05,.02,.05,.018,.007],
    'space':[.28,.31,.30,.14,.27,.20,.03,.04,.032,.026],
    'gain':[.34,.42,.42,.16,.08,.04,.05,.06,.049,.006]
}

def coefficients(ply,profile):
    w = np.array(PROFILES[profile],np.float32)
    left=2000-ply
    if left < 120:
        f=left/120
        w[1:] *= f
        w[0] += 1-f
    return w

def value(codes,ply,weights,profile,tab):
    if ply>=2000:
        return codes[:,26].astype(np.float32)*20
    x=inputs(codes,ply,tab).reshape(-1,608)
    for i in range(5):
        if i==2:
            x=x.reshape(len(codes),-1)
        x=x @ weights[f'w{i}']+weights[f'b{i}']
        if i<4:
            np.maximum(x,0,out=x)
    c=coefficients(ply,profile)
    return x @ c[:8]+codes[:,24:26].astype(np.float32) @ c[8:]
