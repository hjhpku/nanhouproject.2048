"""Train a Duel 2048 model locally on one CUDA device, starting from random weights."""
import argparse
import os, sys, time, signal, json, hashlib, tempfile, copy, platform, math, traceback
from pathlib import Path
from collections import deque

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, help='new directory for snapshots and training metrics')
parser.add_argument('--config', type=Path, default=ROOT / 'configs/zero.json')
parser.add_argument('--seconds', type=int, default=3300, help='total local wall-clock budget')
parser.add_argument('--smoke', action='store_true', help='temporary CPU-only simulator and learning smoke test')
args = parser.parse_args()
if args.seconds <= 0:
    parser.error('--seconds must be positive')
if not args.smoke and args.output is None:
    parser.error('--output is required for a training run')
if args.smoke and args.output is not None:
    parser.error('--smoke always uses a temporary directory')

SMOKE = args.smoke
DURATION = 110 if SMOKE else args.seconds
BEGIN = time.monotonic()
SAVE = BEGIN + DURATION
if SMOKE:
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
for v in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[v] = '1'

import numpy as np
import torch
import network as net
import features as ft
import simulator as sim
import duel
from player import Player

CONFIG = args.config
cfg = json.loads(CONFIG.read_text('utf8'))
DEVICE = 'cpu' if SMOKE else 'cuda'
STOP = []

def now():
    return time.monotonic()

def elapsed():
    return now() - BEGIN

def room():
    return SAVE - now()

class WindDown(Exception):
    pass
def gate(reserve=20):
    if STOP or room()<=reserve:
        raise WindDown()
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def record(p,**kw):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(kw,indent=2,allow_nan=False)+'\n','utf8')
    os.replace(tmp,p)
def emit(event_type,**kw):
    row=dict(event=event_type,seconds=round(elapsed(),3),**kw)
    print(json.dumps(row,allow_nan=False),flush=True)
    if not SMOKE:
        with (OUT/'progress.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps(row,allow_nan=False)+'\n')
def log_digest(out):
    files={p.name:dict(sha256=sha(p),size=p.stat().st_size) for p in sorted(out.iterdir())
           if p.is_file() and p.name!='manifest.json' and p.suffix not in ('.tmp','.part')}
    record(out/'manifest.json',files=files,unix=time.time())
def source():
    paths = [*sorted((ROOT/'src').glob('*.py')), ROOT/'src/engine.cpp']
    result = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    result['config'] = sha(CONFIG)
    return result

@torch.no_grad()
def rollout(engine,enc,nt,n,actor,profile,seed,eps=0.,temp=0.,rival=None,limit=2000):
    """Roll out a whole population. In a match, both halves see identical sequences."""
    b=sim.Batch(engine,n,nt,limit)
    if rival is None:
        rng=np.random.default_rng(seed)
        seq=rng.integers(0,720720,(500,n),dtype=np.int32)
    else:
        half=n//2
        sequences=np.array([duel.new_game(seed+i).sequence for i in range(half)],np.int32).T
        seq=np.ascontiguousarray(np.concatenate([sequences,sequences],1))
        rng=None
    start=time.perf_counter()
    candidates=0
    for t in range(limit):
        if t%16==0:
            gate()
        f=b.expand(t,seq[t//4])
        m=len(f)
        if m==0:
            b.history[t:]=b.history[t-1]
            b.history[t:,:,27]=0
            break
        candidates+=m
        if (seed==cfg['train_seed']+1 or SMOKE):
            lo,hi=int(f[:,:24].min()),int(f[:,:24].max())
            if lo<0 or hi>=21**4:
                raise ValueError((t,lo,hi,'invalid lane'))
        x=torch.from_numpy(f).to(DEVICE)
        if rival is None:
            y=enc.score(actor,x,t+1,profile)
        else:
            mid=int(b.ptr[half])
            first,second=(actor,profile),rival
            if t%2:
                first,second=second,first
            parts=[]
            if mid:
                parts.append(enc.score(first[0],x[:mid],t+1,first[1]))
            if mid<m:
                parts.append(enc.score(second[0],x[mid:],t+1,second[1]))
            y=torch.cat(parts)
        score=y.cpu().numpy()
        if not np.isfinite(score).all():
            raise FloatingPointError(f'bad inference at {t}, seed={seed}')
        b.choose(t,score,rng,eps,temp)
    dt=time.perf_counter()-start
    stats=b.stats.sum(0)
    z=b.history[-1,:,26]
    metrics=dict(games=n,level10=int((np.abs(b.boards)==10).sum()),active=int(stats[0]),choices=int(stats[1]),skips=int(stats[2]),
                 home=int(stats[3]),away=int(stats[4]),uniform=int(stats[5]),candidates=candidates,
                 decisions_by_phase=b.stats.reshape(-1,4,6).sum(0)[:,1].tolist(),
                 a_wdl=[int((z==k).sum()) for k in (1,0,-1)],
                 rollout=round(dt,4),active_per_s=int(stats[0]/dt))
    return b.history,metrics

def make_optimizer(model):
    return torch.optim.AdamW(model.parameters(),lr=cfg['lr'],weight_decay=1.e-4,foreach=True)

def optimize(model,ema,opt,encoder,replay,progress,small=False):
    steps=min(cfg['updates_max'],max(32,len(replay[-1][0])//cfg['minibatch']))
    bs=cfg['minibatch']
    if small:
        steps=3
        bs=128
    lr=cfg['lr_end']+(cfg['lr']-cfg['lr_end'])*(.5+.5*math.cos(math.pi*progress))
    for group in opt.param_groups:
        group['lr']=lr
    losses=[]
    norms=[]
    weights=torch.tensor([1.,.85,1.,.9,1.,1.,.30,.35],device=DEVICE)
    alpha=1-cfg['ema_per_update']
    scale=128. if DEVICE=='cuda' else 1.
    for i in range(steps):
        if i%16==0:
            gate()
        # 1/2 current generation plus 1/2 cycling through the replay ring.
        x,t,y=replay[-1 if i%2==0 else (i//2)%len(replay)]
        ix=torch.randint(len(x),(bs,),device=DEVICE)
        ins=encoder.encode(x.index_select(0,ix),t.index_select(0,ix))
        label=y.index_select(0,ix)
        opt.zero_grad(set_to_none=True)
        with torch.autocast(device_type=DEVICE,dtype=torch.float16,enabled=DEVICE=='cuda'):
            pred=model(ins)
        mse=(pred.float()-label).square().mean(0)
        loss=(mse*weights).mean()
        (loss*scale).backward()
        torch._foreach_mul_([p.grad for p in model.parameters()],1./scale)
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['grad_clip'])
        if not torch.isfinite(norm).item():
            raise FloatingPointError('nonfinite gradient')
        opt.step()
        with torch.no_grad():
            torch._foreach_lerp_(list(ema.parameters()),list(model.parameters()),alpha)
        norms.append(norm.detach())
        losses.append(mse.detach())
    return dict(steps=steps,lr=lr,head_mse=torch.stack(losses).mean(0).tolist(),
                grad_max=float(torch.stack(norms).max()))

def actor_from(model,enc):
    return copy.deepcopy(model).eval().to(enc.dtype).requires_grad_(False)

def samples():
    s=duel.new_game(477102)
    rng=np.random.default_rng(477103)
    rows=[]
    for t in range(215):
        legal=duel.legal(s)
        s=duel.step(s,int(rng.choice(legal)))
        if t%2:
            rows.append(s.board)
    return ft.encode(rows)

def smoke(lib,nt,enc):
    assert not torch.cuda.is_initialized()
    model=net.model(cfg)
    ema=copy.deepcopy(model)
    opt=make_optimizer(model)
    h,r=rollout(lib,enc,nt,8,actor_from(model,enc),'blend',470001,.2,.05)
    assert r['games']==8
    replay=[net.targets(torch.from_numpy(h),DEVICE)]
    m=optimize(model,ema,opt,enc,replay,0.,small=True)
    assert np.isfinite(m['head_mse']).all()
    file=OUT/'temp.npz'
    net.save_model(file,ema,'blend',1)
    check=net.verify_export(file,cfg,enc,samples())
    p=Player(file)
    assert p.choose(duel.new_game(470112),5.) in duel.legal(duel.new_game(470112))
    reloaded, profile, generation = net.load_model(file, cfg, DEVICE)
    assert (profile, generation) == ('blend', 1)
    assert all(torch.equal(x,y) for x,y in zip(ema.parameters(), reloaded.parameters()))
    h2,_=rollout(lib,enc,nt,8,ema,'space',474321,rival=(ema,'finish'),limit=32)
    assert h2.shape==(32,8,28)
    try:
        gate(120)
    except WindDown:
        pass
    else:
        raise AssertionError('deadline guard inactive')
    assert not torch.cuda.is_initialized()
    print('SMOKE OK: full games, labels, backprop, reload, paired development, time guard, CPU only',check)


def dev(lib,nt,enc,left,right,seed,tag):
    gate(31)
    def unpack(x):
        p,profile=x
        m,_,_=net.load_model(OUT/p,cfg,DEVICE)
        return m.to(enc.dtype),profile
    a,pr=unpack(left)
    rival=unpack(right)
    n=cfg['dev_pairs']
    h,stats=rollout(lib,enc,nt,n*2,a,pr,seed,rival=rival)
    z=h[-1,:,26]
    results=np.concatenate([z[:n],-z[n:]])
    score=.5+.5*float(results.mean())
    emit('match',tag=tag,left=left,right=right,seed=seed,pairs=n,score=score,
         wdl=[int((results==k).sum()) for k in (1,0,-1)],wall=stats['rollout'])
    return score

def tournament(lib,nt,enc,meta):
    # Equal-opponent round robin. An interrupted round never overrules a
    # completed one. The external paired holdout is not used here.
    import itertools
    champ=meta['champion']
    late=meta['latest']
    mid=meta['middle']
    candidates=list(dict.fromkeys([(late,'blend'),(champ,'blend'),(mid,'blend'),
                                   (late,'space'),(late,'finish'),(late,'gain'),
                                   (champ,'space'),(champ,'gain')]))
    incumbent=(champ,'blend')
    for r in range(3):
        wins={c:0. for c in candidates}
        games=list(itertools.combinations(candidates,2))
        cost=meta.get('dev_wall',4.)
        if r>0 and room()<len(games)*cost*1.1+38:
            break
        if len(games)*cost>room()-38 and r==0:
            candidates=candidates[:max(2,int(math.sqrt(max(1.,2*(room()-38)/cost))))]
            games=list(itertools.combinations(candidates,2))
        try:
            for i,(a,b) in enumerate(games):
                gate(37+cost)
                start=now()
                q=dev(lib,nt,enc,a,b,cfg['dev_seed']+1000000+r*10000,'round-'+str(r))
                wins[a]+=q
                wins[b]+=1-q
                cost=.7*cost+.3*(now()-start)
        except WindDown:
            emit('incomplete_round',round=r,policy='keep previous full decision')
            break
        if r==0:
            points={a:0. for a in candidates}
        for c in candidates:
            points[c]+=wins[c]
        incumbent=max(candidates,key=points.get)
        emit('ranking',round=r,candidates=candidates,totals=[points[c] for c in candidates],pick=incumbent)
        meta['dev_wall']=cost
    return incumbent

def train(lib,nt,enc):
    model=net.model(cfg).to(DEVICE)
    ema=copy.deepcopy(model).eval().requires_grad_(False)
    opt=make_optimizer(model)
    probe=samples()
    gen=0
    meta=dict(champion=None,middle=None,latest=None,next_challenge=cfg['challenge_every_seconds'],
              games=0,active=0,steps=0)
    net.save_model(OUT/'initial.npz',ema,'blend',0)
    emit('preflight',check=net.verify_export(OUT/'initial.npz',cfg,enc,probe))
    replay=deque(maxlen=cfg['replay_generations'])
    next_save=0
    cost=15.
    train_stop=cfg['selection_seconds']+cfg['release_margin']
    started=now()
    try:
        while room()>train_stop+max(5,cost) or (not gen and room()>70):
            gate(45)
            t0=now()
            cpu=time.process_time()
            g=gen+1
            ratio=min(1.,max(0.,elapsed()/max(1,DURATION-train_stop)))
            # Explore more at the start. Every fourth batch uses one of the
            # other payoff mixes; those are still current self-play networks.
            eps=.012+.12*(1-ratio)**2
            temp=.009+.055*(1-ratio)**1.5
            if g%5==0:
                eps*=.25
                temp*=.45
            profile='blend' if g%4 else cfg['profiles'][1+((g//4-1)%3)]
            seed=cfg['train_seed']+g
            hist,metrics=rollout(lib,enc,nt,cfg['episodes'],actor_from(ema,enc),profile,seed,eps,temp)
            gate(34)
            replay.append(net.targets(torch.from_numpy(hist).to(DEVICE),DEVICE))
            del hist
            learning=optimize(model,ema,opt,enc,replay,ratio)
            gen=g
            meta['games']+=metrics['games']
            meta['active']+=metrics['active']
            meta['steps']+=learning['steps']
            dt=now()-t0
            cost=.4*cost+.6*dt
            emit('generation',gen=g,seed=seed,profile=profile,eps=eps,temp=temp,wall=round(dt,4),
                 cpu_ratio=round((time.process_time()-cpu)/dt,2),gpu_peak=torch.cuda.max_memory_allocated(),
                 **metrics,**learning)
            first=gen==cfg['early_generation']
            middle=not meta['middle'] and elapsed()>=cfg['mid_seconds']
            challenge=elapsed()>=meta['next_challenge']
            last=room()<=train_stop+max(5,cost)
            if first or elapsed()>=next_save or middle or challenge or last:
                name=f'gen-{gen:05d}.npz'
                net.save_model(OUT/name,ema,'blend',gen)
                if first:
                    (OUT/'early.npz').write_bytes((OUT/name).read_bytes())
                    meta['champion']=name
                meta['latest']=name
                if middle:
                    meta['middle']=name
                    (OUT/'middle.npz').write_bytes((OUT/name).read_bytes())
                if challenge and not first and not last and room()>train_stop+30:
                    t=now()
                    score=dev(lib,nt,enc,(name,'blend'),(meta['champion'],'blend'),
                              cfg['dev_seed']+gen*256,'challenge')
                    meta['dev_wall']=now()-t
                    if score>=.5:
                        meta['champion']=name
                    meta['next_challenge']=elapsed()+cfg['challenge_every_seconds']
                emit('snapshot',name=name,sha256=sha(OUT/name),**meta)
                next_save=elapsed()+cfg['save_interval']
    except WindDown:
        emit('deadline_guard',remaining=room(),signals=STOP)
    if not meta['latest']:
        raise RuntimeError('No complete trained generation')
    if gen and (OUT/f'gen-{gen:05d}.npz').is_file():
        meta['latest']=f'gen-{gen:05d}.npz'
    if not meta['middle']:
        meta['middle']=meta['latest']
    pick=(meta['champion'],'blend')
    if not STOP and room()>55:
        pick=tournament(lib,nt,enc,meta)
    chosen,_,epoch=net.load_model(OUT/pick[0],cfg,'cpu')
    net.save_model(OUT/'final.npz',chosen,pick[1],epoch)
    check=net.verify_export(OUT/'final.npz',cfg,enc,probe)
    with torch.no_grad():
        p=Player(OUT/'final.npz')
        state=duel.new_game(477101)
        assert p.choose(state,5.) in duel.legal(state)
    emit('freeze',source=pick,gen=epoch,check=check,sha256=sha(OUT/'final.npz'),remaining=room())
    record(OUT/'freeze.json',selected=pick,generation=epoch,verified=check,summary=meta,
           training_seconds=now()-started,elapsed_seconds=elapsed(),depth=3,final_seeds='reserved for CPU only',signals=STOP)
    log_digest(OUT)

def main():
    global OUT
    signal.signal(signal.SIGTERM,lambda n,f:STOP.append(n))
    signal.signal(signal.SIGINT,lambda n,f:STOP.append(n))
    torch.set_num_threads(1)
    torch.manual_seed(cfg['train_seed'])
    gate(36)
    if not SMOKE:
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            parser.error('training requires one visible CUDA device; select it using CUDA_VISIBLE_DEVICES')
        output = args.output.resolve()
        if output.exists():
            parser.error('the training output directory already exists')
    with tempfile.TemporaryDirectory() as d:
        OUT = Path(d) if SMOKE else output
        if not SMOKE:
            OUT.mkdir(parents=True, exist_ok=False)
            torch.cuda.manual_seed_all(cfg['train_seed'])
            emit('device',name=torch.cuda.get_device_name(0),seed=cfg['train_seed'],budget_seconds=DURATION)
        lib,build=sim.compile_engine(Path(d))
        if SMOKE:
            print('C++ reference parity',sim.conformance(lib),flush=True)
        nt,layout=sim.calibrate(lib,cfg['episodes'])
        print('C++ teams',layout,'selected',nt,flush=True)
        gate(35)
        enc=net.Encoder(DEVICE)
        if SMOKE:
            smoke(lib,nt,enc)
        else:
            record(OUT/'run.json',config=cfg,source=source(),build=build,layout=layout,team=nt,
                   python=platform.python_version(),
                   runtime=dict(torch=str(torch.__version__),cuda=torch.version.cuda,numpy=np.__version__,
                                torch_cpu=torch.get_num_threads()),
                   device=torch.cuda.get_device_name(0),budget_seconds=DURATION,
                   precision='fp16 matmul and feature table, fp32 parameters, EMA, reductions and AdamW',
                   profile_mix=ft.PROFILES,preflight_seconds=elapsed())
            train(lib,nt,enc)


if __name__=='__main__':
    try:
        main()
    except BaseException:
        if not SMOKE and 'OUT' in globals() and OUT.is_dir():
            (OUT/'failure.txt').write_text(traceback.format_exc(),'utf8')
        raise
