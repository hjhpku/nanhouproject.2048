"""CPU-only differential check, no models, samples or learning output are kept."""
import sys, random, time, os
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import duel, player
from src import features as F
import numpy as np

def main():
    rng=random.Random(12378)
    children=0
    passes=0
    for i in range(5):
        state=duel.new_game(103254+i)
        for t in range(2000):
            a,k=player.children(state.board,t,state.sequence[t//4])
            assert tuple(a)==duel.legal(state)
            assert [duel.step(state,x).board for x in a]==k
            state=duel.step(state,rng.choice(a))
            children+=len(k)
            passes+=a==[-1]
            assert int(F.encode([state.board])[0,26])==duel.outcome(state.board)
    print('Reference parity:',children,'children and',passes,'passes')
    # Test the time-aware full player on newly initialized weights in RAM.
    width=[(608,192),(192,96),(192,128),(128,64),(64,8)]
    p=player.Player.__new__(player.Player)
    p.table=F.tables()
    p.weights={}
    g=np.random.default_rng(55075)
    for i,(a,b) in enumerate(width):
        p.weights[f'w{i}']=g.standard_normal((a,b),dtype=np.float32)*.04
        p.weights[f'b{i}']=np.zeros(b,np.float32)
    p.profile='blend'
    for depth in (1,3,4):
        p.depth=depth
        s=duel.new_game(56510)
        spent=[0.,0.]
        for t in range(2000):
            now=time.perf_counter()
            act=p.choose(s,5-spent[t%2])
            spent[t%2]+=time.perf_counter()-now
            s=duel.step(s,act)
        print('depth',depth,'sides',spent)
        assert max(spent)<5
if __name__=='__main__':
    main()
