"""Local Duel 2048. Run with --demo for a complete noninteractive reference game."""
import argparse
from pathlib import Path
import os
import random
import sys
import time

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import duel
from src.player import Player, DEFAULT

def demo(model,seed,side):
    """Only time the loaded model's choose calls. Charge actual elapsed time."""
    state=duel.new_game(seed)
    rng=random.Random(seed+1234567)
    used=0.0
    for ply in range(2000):
        if ply%2==side:
            start=time.perf_counter()
            action=model.choose(state,5.-used)
            used+=time.perf_counter()-start
            if used>5.:
                raise TimeoutError('AI exceeded 5 seconds')
        else:
            action=rng.choice(duel.legal(state))
        state=duel.step(state,action)
    print('AI', 'AB'[side], 'seed',seed, 'plies',state.ply, 'seconds',round(used,5))
    print('AI result',duel.outcome(state.board)*(1-2*side))
    print('Final board (signed exponents)')
    for i in range(4):
        print(' '.join(f'{x:3}' for x in state.board[8*i:8*i+8]))

def gui(model,seed,ai):
    import tkinter as tk
    root=tk.Tk()
    root.title('Duel 2048  /  双人合并棋')
    root.resizable(False,False)
    bg='#101929'
    text='#eff6fc'
    gray='#a9b7c9'
    col=('#48d6b1','#ffaf73')
    areas=('#1b393d','#3b2e31')
    root.configure(bg=bg)
    canvas=tk.Canvas(root,width=804,height=580,bg=bg,highlightthickness=0)
    canvas.pack()
    stage=('A 落子','B 落子','A 移动','B 移动')
    keys=('Up','Down','Left','Right')
    cell=92
    left,top=28,135
    def label(x,y,txt,size=12,color=text,anchor='w',weight='normal'):
        canvas.create_text(x,y,text=txt,fill=color,anchor=anchor,
                           font=('Microsoft YaHei UI',size,weight))
    def draw():
        canvas.delete('all')
        t=state.ply
        label(28,31,'DUEL   /   2048',18,text,'w','bold')
        label(776,32,f'第 {min(500,1+t//4)} / 500 回合     ·     种子 {current}',11,gray,'e')
        canvas.create_line(28,62,776,62,fill='#384659')
        for i,c in enumerate(col):
            x=left+i*(4*cell+12)
            label(x,95,'AB'[i]+'    '+('电脑' if ai==i else '你'),15,c,'w','bold')
            tiles=sorted([1<<abs(v) for v in state.board if v*(1-2*i)>0],reverse=True)
            label(x+4*cell-4,96,'  '.join(map(str,tiles[:4])) or '—',13,c,'e')
        choices=duel.legal(state)
        for i,tile in enumerate(state.board):
            r,k=divmod(i,8)
            half=k//4
            x=left+k*cell+half*12
            y=top+r*cell
            active=(t%2!=ai and t%4<2 and i in choices)
            c=col[half]
            canvas.create_rectangle(x,y,x+cell-5,y+cell-5,outline=c if active else '',
                                    width=2,fill=areas[half])
            if tile:
                k=abs(tile)
                color=col[int(tile<0)]
                canvas.create_rectangle(x+5,y+5,x+cell-10,y+cell-10,fill=color,outline='')
                label(x+43,y+43,str(1<<k),21 if k<10 else 18,bg,'center','bold')
                if k>=6:
                    canvas.create_line(x+18,y+72,x+69,y+72,fill=bg,width=2)
            elif active:
                label(x+43,y+42,'+',20,c,'center')
        if failure:
            hint=failure
        elif t==2000:
            hint={1:'A 获胜',0:'平局',-1:'B 获胜'}[duel.outcome(state.board)]
        elif t%2==ai:
            hint=stage[t%4]+'    电脑思考中'
        elif t%4<2:
            hint=stage[t%4]+'    点击有 + 的空格，棋子归落点领地所有者'
        else:
            hint=stage[t%4]+'    按方向键    '+'   '.join('↑↓←→'[a] for a in choices if a>=0)
        label(28,527,hint,12,text,'w','bold')
        shown='  '.join(map(str,state.sequence[t//4:t//4+3]))
        label(28,558,'公开序列   '+shown,10,gray)
        label(776,558,f'电脑剩余 {max(0.,5.-spent):.2f} 秒     R 重新开局     X 换边',10,gray,'e')
    def play(action):
        nonlocal state
        state=duel.step(state,action)
        advance()
    def move_ai():
        nonlocal spent,handle,failure
        handle=None
        tic=time.perf_counter()
        action=model.choose(state,5.-spent)
        spent+=time.perf_counter()-tic
        if spent>5. or action not in duel.legal(state):
            failure='电脑超时或违规，你获胜'
            draw()
            return
        play(action)
    def advance():
        nonlocal state,handle
        # Four consecutive skips imply a full and immobile board. Preserve
        # every formal phase through the reference referee.
        while state.ply<2000 and duel.legal(state)==(-1,):
            state=duel.step(state,-1)
        draw()
        if state.ply<2000 and state.ply%2==ai:
            handle=root.after(160,move_ai)
    def new(swap=False):
        nonlocal current,ai,state,spent,failure,handle
        if handle is not None:
            root.after_cancel(handle)
            handle=None
        if swap:
            ai=1-ai
        else:
            current+=1
        state=duel.new_game(current)
        spent=0.
        failure=None
        advance()
    def key(event):
        if event.keysym.lower()=='r':
            new()
        elif event.keysym.lower()=='x':
            new(True)
        elif not failure and state.ply%2!=ai and state.ply%4>=2 and event.keysym in keys:
            a=keys.index(event.keysym)
            if a in duel.legal(state):
                play(a)
    def click(event):
        if failure or state.ply%2==ai or state.ply%4>=2:
            return
        for i in duel.legal(state):
            r,c=divmod(i,8)
            dx=event.x-left-c*cell-12*(c//4)
            dy=event.y-top-r*cell
            if 0<=dx<cell-5 and 0<=dy<cell-5:
                play(i)
                break
    root.bind('<KeyPress>',key)
    canvas.bind('<Button-1>',click)
    current=seed-1
    state=handle=failure=None
    spent=0.
    new()
    root.mainloop()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--seed',type=int,default=742015)
    ap.add_argument('--model',type=Path,default=DEFAULT)
    ap.add_argument('--ai',choices=['A','B'],default='B')
    ap.add_argument('--demo',action='store_true')
    args=ap.parse_args()
    (demo if args.demo else gui)(Player(args.model),args.seed,'AB'.index(args.ai))

if __name__=='__main__':
    main()
