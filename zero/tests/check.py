"""Rule checks with constructed positions. No games are saved."""
import sys
from pathlib import Path
import itertools

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from duel import State, legal, new_game, outcome, slide, step

if not __debug__:
    raise RuntimeError('Run without optimization')


def invalid(fun,*args):
    try:
        fun(*args)
    except ValueError:
        return
    raise AssertionError(args)


def row(*items):
    return items+(0,)*(32-len(items))


def mass(b):
    return sum(1<<abs(v) for v in b if v)


def run():
    s=new_game(1234)
    assert len(s.sequence)==500 and s==new_game(1234) and s.board==(0,)*32
    assert all(0<=i<720720 for i in s.sequence)
    s=State(row(),(0,)*500)
    assert legal(s)==(0,)+tuple(i for i in range(32) if i%8>=4)
    invalid(step,s,1)
    invalid(step,s,-1)
    invalid(step,s,False)
    t=step(s,31)
    assert t.board[31]==-1 and t.ply==1 and s.board[31]==0
    assert [x for x in legal(t) if x%8>=4]==[30]
    invalid(step,t,31)
    assert step(t,3).board[3]==1
    u=State(row(),(17,)*500)
    assert 1 in legal(u) and 0 not in legal(u)
    assert 30 in legal(step(u,1))
    assert slide(row(1,1,1,1),1,3)==row(0,0,2,2)
    assert slide(row(2,1,1),1,3)==row(0,0,2,2)
    assert slide(row(1),1,3)==row(0,0,0,1)
    assert slide(row(0,0,1,0,-1),1,3)==row(0,0,0,0,2)
    assert slide(row(0,0,0,2,-1),1,3)==row(0,0,0,2,-1)
    assert slide(row(0,0,0,1,1,-1),1,3)==row(0,0,0,1,0,2)
    assert slide(row(0,0,0,0,2),1,2)==row(2)
    assert slide(row(0,0,0,1,-1),-1,2)==row(0,0,0,-2)
    v=list(row())
    v[27],v[3]=3,-3
    assert slide(tuple(v),1,0)==row(0,0,0,4)
    assert slide(row(0,0,0,0,2),1,1)==row(0,0,0,0,2)
    assert legal(State(row(1),s.sequence,2))==(1,3)
    assert legal(State(row(1),s.sequence,3))==(-1,)
    invalid(step,State(row(1),s.sequence,2),2)
    full=tuple(1 if (i//8+i%8)%2 else -2 for i in range(32))
    st=State(full,s.sequence,1996)
    for _ in range(4):
        assert legal(st)==(-1,)
        st=step(st,-1)
    assert st.ply==2000 and legal(st)==()
    invalid(step,st,-1)
    assert outcome(row(2,*([-1]*16)))==1
    assert outcome(row(7,-7,5,-5,-5))==-1
    assert outcome(row(-3,2,3,-2))==0
    assert outcome(row())==0
    n=0
    for cells in itertools.product((-2,-1,0,1,2),repeat=6):
        b=row(0,*cells,0)
        a=slide(b,1,3)
        assert mass(b)==mass(a)
        assert tuple(-x for x in a[::-1])==slide(tuple(-x for x in b[::-1]),-1,2)
        n+=1
    st=new_game(741)
    for i in range(2000):
        act=legal(st)
        choice=act[(7*i+3)%len(act)]
        nxt=step(st,choice)
        assert nxt.ply==i+1
        assert mass(nxt.board)-mass(st.board)==(2 if i%4<2 and choice!=-1 else 0)
        st=nxt
    assert not legal(st)
    print('RULES OK: fixed cases,',n,'row configurations and 2000 phases',flush=True)


if __name__=='__main__':
    run()
