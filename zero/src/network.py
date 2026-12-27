"""Symmetric territory encoder, joint outcome and multi-horizon regression heads."""
from pathlib import Path
import os
import numpy as np
import torch
from torch import nn
import features

def model(cfg):
    a,b,c,d=cfg['hidden']
    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.layers=nn.ModuleList([nn.Linear(608,a),nn.Linear(a,b),nn.Linear(2*b,c),
                                       nn.Linear(c,d),nn.Linear(d,cfg['heads'])])
        def forward(self,x):
            n=x.shape[0]
            x=x.reshape(-1,608)
            for i,layer in enumerate(self.layers):
                if i==2:
                    x=x.reshape(n,-1)
                x=layer(x)
                if i<4:
                    x=torch.relu(x)
            return x
    return Net()

class Encoder:
    def __init__(self,device):
        self.device=device
        self.dtype=torch.float16 if device=='cuda' else torch.float32
        self.tab=torch.tensor(features.tables(),device=device,dtype=self.dtype)
        self.phase=torch.tensor(np.stack([features.context(t) for t in range(2001)]),
                                device=device,dtype=self.dtype)
        self.scale=torch.tensor([1/128,1/6,1],device=device,dtype=self.dtype)
        self.extra=torch.tensor([5,2,1],device=device,dtype=self.dtype)
        self.polarity=torch.tensor([1,-1],device=device,dtype=self.dtype).view(1,2,1)
        self.weights={p:torch.tensor(np.stack([features.coefficients(t,p) for t in range(2001)]),
                               device=device) for p in features.PROFILES}
    def encode(self,code,ply):
        n=code.shape[0]
        lanes=self.tab.index_select(0,code[:,:24].reshape(-1)).view(n,2,12,64)
        m=code[:,24:27].to(self.dtype)*self.scale
        scalar=torch.cat((m,(m*self.extra).clamp(-1,1),torch.ones_like(m[:,:1]),m[:,:1].sign()),1)
        phase=self.phase[ply].expand(n,8)
        return torch.cat((lanes[:,:,:,:48].reshape(n,2,576),
                          lanes[:,:,:4,48:].sum(2),phase[:,None,:].expand(n,2,8),
                          scalar[:,None,:]*self.polarity),2)
    def score(self,net,code,ply,profile):
        if ply==2000:
            return code[:,26].float()*20
        y=net(self.encode(code,ply)).float()
        w=self.weights[profile][ply]
        return (y*w[:8]).sum(1)+(code[:,24:26]*w[8:]).sum(1)

def pack(net,profile,generation):
    p={'profile':np.array(profile),'generation':np.array(generation),'format':np.array(1)}
    for i,l in enumerate(net.layers):
        p[f'w{i}']=l.weight.detach().cpu().float().numpy().T.copy()
        p[f'b{i}']=l.bias.detach().cpu().float().numpy().copy()
    return p

def save_model(path,net,profile,generation):
    tmp=path.with_suffix('.part')
    p=pack(net,profile,generation)
    if not all(np.isfinite(x).all() for k,x in p.items() if k!='profile'):
        raise FloatingPointError('nonfinite snapshot')
    with tmp.open('wb') as f:
        np.savez(f,**p)
        f.flush()
        os.fsync(f.fileno())
    with np.load(tmp,allow_pickle=False) as q:
        assert all(np.array_equal(q[k],x) for k,x in p.items())
    os.replace(tmp,path)

def load_model(path,cfg,device):
    net=model(cfg)
    with np.load(path,allow_pickle=False) as q, torch.no_grad():
        assert int(q['format'])==1
        for i,l in enumerate(net.layers):
            l.weight.copy_(torch.from_numpy(q[f'w{i}'].T))
            l.bias.copy_(torch.from_numpy(q[f'b{i}']))
        profile=str(q['profile'])
        gen=int(q['generation'])
    return net.to(device).eval(),profile,gen

def targets(hist,device):
    # Every label is from the same actual game, with horizons clipped at settlement.
    # Four skips absorb a full board. The rest is padded with its actual result.
    end,n,_=hist.shape
    assert end==2000
    m=hist[:,:,24].float()
    free=hist[:,:,25].float()
    z=hist[:,:,26].float()
    ix=torch.arange(end,device=device)
    def later(x,k):
        return x.index_select(0,(ix+k).clamp_max(end-1))
    remaining=(end-1-ix).float().unsqueeze(1)
    y=torch.stack([z[-1:].expand_as(z),((m[-1:]-m)/(32+remaining*.24)).clamp(-2,2),
                   ((later(m,96)-m)/24).clamp(-2,2),((later(m,24)-m)/12).clamp(-2,2),
                   later(free,12)/6,later(free,64)/6,later(z,96),later(z,256)],2)
    live=hist[:,:,27].reshape(-1).nonzero().flatten()
    return (hist.view(-1,28).index_select(0,live),live//n+1,y.view(-1,8).index_select(0,live))

def verify_export(path,cfg,enc,codes):
    net,profile,gen=load_model(path,cfg,enc.device)
    net.to(enc.dtype)
    with np.load(path,allow_pickle=False) as q,torch.no_grad():
        p=dict(q)
        x=torch.tensor(codes,device=enc.device)
        score=enc.score(net,x,215,profile).cpu().numpy()
        expected=features.value(codes,215,p,profile,features.tables())
        delta=float(np.max(np.abs(score-expected)))
        if not np.isfinite(delta) or delta>(.07 if enc.device=='cuda' else 1e-4):
            raise ValueError(f'export mismatch {delta}')
        return dict(generation=gen,profile=profile,max_delta=delta,rows=len(codes),
                    argmax_match=bool(np.argmax(score)==np.argmax(expected)))
