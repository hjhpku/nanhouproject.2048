"""Run strategy_stats.py and switch_summary.py before building the brief."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
import json,os
from decimal import Decimal,ROUND_HALF_UP
base=Path(__file__).resolve().parent
tmp=base/'tmp/pdfs'
d=json.loads((tmp/'strategy.json').read_bytes())
z,o=d['seats']
duel=json.loads((base/'paired/summary.json').read_bytes())
new=base/'switch-paired/summary.json'
dest=base/'output/pdf/Duel2048-Strategy.pdf'
dest.parent.mkdir(parents=True,exist_ok=True)
for key,face in [('R','msyh.ttc'),('B','msyhbd.ttc'),('N','arial.ttf'),('NB','arialbd.ttf')]:
    path=Path(os.getenv("DUEL_FONT_"+key, str(Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/face)))
    if not path.is_file():
        raise SystemExit(f"Set DUEL_FONT_{key} to the path of a TrueType replacement for {face}")
    fm.registerFont(TTFont(key,str(path),subfontIndex=0))
w,h=A4
l=40
r=w-l
a=r-l
c=Canvas(str(dest),pagesize=A4,pageCompression=1)
c.setTitle('双人 2048 策略复盘 | 旧版开局，Zero 接手')
c.setAuthor('Duel 2048')
c.setSubject('两种接手时机的换边实测与 128 局新旧 AI 棋风对比')
I='#152D40'; S='#445E70'; M='#506C7C'; T='#00786F'; O='#BA5027'; G='#DCE5E8'; W='#FFFFFF'
U='#264F7D'; PQ='#EDF4F6'; PA='#E5F4F0'; PC='#FBF0E9'
def txt(x,top,st,size=11,color=I,font='R',anchor='l',maxw=None):
    st=str(st)
    size0=size
    if maxw: size=min(size,maxw/fm.stringWidth(st,font,1))
    if size<size0*.90: print('small',size0,size,ascii(st))
    wd=fm.stringWidth(st,font,size)
    if anchor=='r': x-=wd
    if anchor=='c': x-=wd/2
    assert -1<=x and x+wd<w+1 and 0<=top<=h,(x,top,wd,ascii(st))
    c.setFillColor(HexColor(color)); c.setFont(font,size)
    c.drawString(x,h-top,st)
    return x+wd
def box(x,y,width,height,color,radius=0):
    c.setFillColor(HexColor(color));c.roundRect(x,h-y-height,width,height,radius,fill=1,stroke=0)
def stroke(x,y,X,Y,co=G,lw=.65,dash=()):
    c.setStrokeColor(HexColor(co)); c.setLineWidth(lw);c.setDash(list(dash))
    c.line(x,h-y,X,h-Y);c.setDash([])
def dot(x,y,rr,col,edge=None):
    c.setFillColor(HexColor(col))
    c.setStrokeColor(HexColor(edge or col));c.setLineWidth(1)
    c.circle(x,h-y,rr,stroke=int(bool(edge)),fill=1)
def two(x,y,line1,line2,size=11.1,co=S,width=a):
    txt(x,y,line1,size,co,maxw=width)
    txt(x,y+19,line2,size,co,maxw=width)
def key(x,y,lab,col):
    stroke(x,y-3,x+14,y-3,col,2)
    dot(x+7,y-3,2.35,col)
    txt(x+20,y,lab,9.6,col,'B')
def top(n,section,title):
    c.bookmarkPage('leaf'+str(n))
    c.addOutlineEntry(title,'leaf'+str(n),level=0)
    for i,ch in enumerate('2048'):
        box(l+i*14.5,24,13,14,[I,I,T,T][i],1.7)
        txt(l+6.5+i*14.5,34.55,ch,10,W,'NB','c')
    txt(l+66,35,'双人 2048   /   对战研究',10,I,'B')
    txt(r,35,section,10,S,'B','r')
    stroke(l,49,r,49,I,.9)
    txt(l,89,title,24,I,'B',maxw=a)
    stroke(l,787,r,787,G,1)
    txt(l,807,'2026.12.27',9.2,M,'NB')
    txt(l+67,807,'Zero 第 500 代  /  2020 年竞赛最终版',9.1,M)
    txt(r,807,f'0{n}     /     04',9.8,I,'NB','r')
def head(y,st):
    box(l,y-12,3,13,T)
    txt(l+10,y,st,13.9,I,'B')
def end(): c.showPage()
def fmt(x,digits=1):
    return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-digits),rounding=ROUND_HALF_UP))
def pc(v,n,digits=1): return fmt(v*100/n,digits)+'%'
def table(y,heads,rows,widths,caps,rowh=28,ht=25,fs=10.9,fonts=None):
    assert abs(sum(widths)-a)<.05
    box(l,y,a,ht,PQ)
    for i,vals in enumerate([heads]+rows):
        x=l
        top=y if i==0 else y+ht+(i-1)*rowh
        dy=(ht if i==0 else rowh)
        for j,(val,ww) in enumerate(zip(vals,widths)):
            co=caps[j]
            fn=('B' if i==0 else 'R') if fonts is None or i==0 else fonts[j]
            pad=9 if j==0 else 6
            txt(x+pad if j==0 else x+ww*.5,top+dy*.5+3.75,val,10.1 if i==0 else fs,co,fn,'l' if j==0 else 'c',ww-2*pad)
            x+=ww
        if i:stroke(l,top+dy,r,top+dy,G,.6)
    return y+ht+rowh*len(rows)


def original():
    top(2,'原始对照   /   128 局','Zero 何时开始反超？')
    two(l,119,'在原始对照赛中，Zero 和 2020 版都从开局下到终局。Zero 赢了 87 局，输了 41 局。','第 100 回合时，旧版在 105 局中领先，Zero 后来赢下其中 76 局。')
    box(l,160,a,73,PA)
    txt(l+14,203,'67.97%',29,T,'NB')
    txt(l+15,221,'Zero 总胜率',9.2,T,'B')
    stroke(178,174,178,219,'#BBDAD2',1)
    txt(195,187,'先手   40 胜 24 负',11.5,I,'B')
    txt(195,210,'后手   47 胜 17 负',11.5,I,'B')
    txt(r-13,187,'配对抽样的 95% 区间',10.2,S,'R','r')
    txt(r-13,211,'59.38% 至 76.56%',12.2,I,'B','r')
    head(268,'每回合结束时，有多少局领先？')
    key(r-153,267,'Zero',T);key(r-85,267,'2020 版',O)
    x0=l+25;x1=r-23;yt=292;yb=464
    xx=lambda t:x0+(x1-x0)*t/500
    yy=lambda v:yb-(yb-yt)*v/128
    for v in [0,32,64,96,128]:
        stroke(x0,yy(v),x1,yy(v),G if v!=64 else '#A4B9C1',.65)
        txt(x0-8,yy(v)+3,v,9,M,'N','r')
    for t in [0,100,200,300,400,500]:
        txt(xx(t),yb+15,t,9.2,M,'N','c')
    stroke(xx(244),yt,xx(244),yb,'#8299AA',.7,(3,2.3))
    txt(xx(244)+8,yt+14,'第 244 回合起，Zero 领先局数一直过半',9.15,U,'B',maxw=x1-xx(244)-6)
    for i,col in enumerate([T,O]):
        arr=d['lead'][i]
        p=c.beginPath();p.moveTo(xx(1),h-yy(arr[0]))
        for t,v in enumerate(arr[1:],2): p.lineTo(xx(t),h-yy(v))
        c.setStrokeColor(HexColor(col));c.setLineWidth(1.45);c.setLineJoin(1);c.drawPath(p)
        for t in [100,500]:
            v=arr[t-1]
            dot(xx(t),yy(v),3.2,col,W)
            if t==500: txt(xx(t)+6,yy(v)+4,v,11.7,col,'NB')
            else: txt(xx(100),yy(v)+(16 if i==0 else -8),v,11,col,'NB','c')
    txt(l,500,'横轴为回合数。按正式规则，从最高等级起逐级比较棋子数量，平局不计入任何一方。',9.5,M)
    head(538,'中盘领先能守住吗？')
    txt(r,538,'全程使用 Zero，按当时局势分组',9.6,M,'R','r')
    rows=[]
    for t in [150,244,250,300]:
        it=duel['timeline'].get(str(t))
        if it:
            n,_,k=it['lead_tie_trail']
            j=n-it['lead_lost'];v=it['trail_won']
        else:
            n,j,k,v=65,51,63,36
        assert n+k==128 and j+v==87 and n==d['lead'][0][t-1]
        rows.append([f'第 {t} 回合',f'{j} / {n}    ({pc(j,n)})',f'{v} / {k}    ({pc(v,k)})'])
    table(553,['当时局面','Zero 领先后获胜','Zero 落后后翻盘'],rows,[119,196,a-315],[I,T,U],25,25,10.6,['R','NB','NB'])
    two(l,705,'Zero 的平均总面值从第 195 回合起持续更高，领先局数从第 244 回合起持续过半。直到第 288 回合，','Zero 的平均最大棋子等级才持续超过旧版。三个时间点描述的是这批对局的走势。',10.4)
    cdata=json.loads(new.read_bytes())
    v,lb,ub=[x*100 for x in cdata['paired_differences']['250-vs-baseline']]
    text1=f"同样对阵旧版，250 回合后交接的胜率比全程 Zero {'高' if v>0 else '低'} {fmt(abs(v),2)} 个百分点，差值的 95% 区间为 {fmt(lb,2)} 至 {fmt(ub,2)} 个百分点。"
    text1=text1.replace('多赢','胜率高').replace('少赢','胜率低')
    txt(l,750,text1,9.45,U,'B',maxw=a)
    if lb<=0<=ub:txt(l,766,'区间包含 0，这批对局还不足以确认晚交接优于全程 Zero。',9.45,U)
    else:txt(l,766,'比较时保留相同序列与先后手的配对关系，按 64 条序列重抽 50,000 次。',9.45,U)
    end()


def space():
    top(3,'落子选择   /   原始 128 局','最后一个空格，填还是留？')
    two(l,119,'两边都有空格时，棋手可以把新棋子放在己方指定位置，也可以放进对方半场，给对手一枚 2。','旧版在己方只剩一两格时固定选后者。Zero 在这类局面中有 65.3% 的落子留在己方。')
    head(177,'主动把棋子放进对方半场的比例')
    key(r-153,176,'Zero',T);key(r-85,176,'2020 版',O)
    txt(l,201,'落子前己方空格',9.5,M,'B')
    txt(r,201,'主动外放次数 / 可选次数',9.5,M,'B','r')
    x0=l+100;x1=r-145
    for v in [0,25,50,75,100]:
        x=x0+(x1-x0)*v/100
        stroke(x,212,x,382,G,.6)
        txt(x,201,str(v)+'%',8.7,M,'N','c')
    for j,t in enumerate(['6 格及以上','3 至 5 格','2 格','1 格']):
        y=231+43*j
        txt(l,y+4,t,11.1,I,'B')
        for i,(dat,col) in enumerate(zip([z,o],[T,O])):
            n,k=dat['buckets'][j]
            yy=y+(-7 if i==0 else 7)
            ln=(x1-x0)*n/k
            box(x0,yy-4,ln,8,col)
            txt(x0+ln+5,yy+3.4,pc(n,k),9.7,col,'NB')
            txt(r,yy+3.4,f'{n:,} / {k:,}',9.5,S,'N','r')
        if j!=3: stroke(l,y+21.5,r,y+21.5,G,.5)
    head(418,'填满之后，还能腾出位置吗？')
    txt(l,442,'下面用一行棋子演示合并如何腾出空格。假设左半场由我方控制，对方没有改变这一行。',10.5,S)
    for j,(arr,label) in enumerate([([8,4,2,0],'只剩一个空格'),([8,4,2,2],'在空格放入 2'),([8,4,4,0],'左移合并，腾出一格')]):
        left=l+8+j*188
        for i,v in enumerate(arr):
            x=left+32*i
            box(x,459,29,29,{8:U,4:T,2:'#C4E6DA',0:'#EDF1F3'}[v],3)
            if v:txt(x+14.5,479,v,14.6,W if v>2 else I,'NB','c')
        txt(left+62.5,505,label,9.8,M,'R','c')
        if j<2:
            stroke(left+139,473,left+171,473,M,1.1)
            for v in [-1,1]:stroke(left+166,473+v*4,left+171,473,M,1.1)
    box(l,523,a,70,PA)
    txt(l+14,565,'96.9%',26,T,'NB')
    two(l+118,550,'Zero 有其他选择却主动填满己方半场 1,871 次，其中 1,813 次在回合末','重获空格。首次腾出空格的动作有 1,779 次来自 Zero，34 次来自旧版。',10.5,I,a-130)
    head(628,'整盘首次填满时，谁还能动？')
    txt(l,652,'在双方落子后、移动前取同一盘面，分别让两方试走四个方向。127 局出现过满盘，每局只取一次。',10.4,S,maxw=a)
    table(666,['至少有一个合法方向','Zero 先手的 63 局','Zero 后手的 64 局','合计 127 局'],
          [['Zero','41 局','58 局','99 局  (78.0%)'],['2020 版','40 局','35 局','75 局  (59.1%)']],
          [135,121,121,a-377],[I,S,S,I],24,23,10.4)
    txt(l,764,'差距主要出现在 Zero 后手时。上图按每次落子统计，下表按对局统计，两者的分母不同。',9.2,M)
    end()


def tactics():
    top(4,'移动选择   /   原始 128 局','开局吃子，还是先合并？')
    two(l,119,'对每次移动前的棋盘，逐一尝试所有合法方向。有时，吃子面值最高的走法不能同时让己方合并最多次。','遇到这种两难局面，Zero 开局更常选合并。第 151 回合起，双方优先吃子的比例接近。',11.0)
    head(177,'吃子与合并不能兼得时的选择')
    for x,co,t in [(l,T,'己方合并次数最多'),(l+162,O,'吃掉对手面值最多'),(l+325,'#C7D5DD','两者均未取最大值')]:
        box(x,194,9,9,co,1)
        txt(x+15,202,t,9.7,S)
    for j,phase in enumerate(['第 1 至 100 回合','第 101 至 150 回合','第 151 至 500 回合']):
        y=230+56*j
        txt(l,y+12,phase,9.8,I,'B')
        for i,dat in enumerate([z,o]):
            n,cap,merge,_,_=dat['trade'][j]
            yy=y+22*i
            txt(l+108,yy+4,['Zero','2020 版'][i],9.4,I,'B')
            x=l+158
            for val,col in [(merge,T),(cap,O),(n-cap-merge,'#C7D5DD')]:
                size=(a-215)*val/n
                box(x,yy-8,size,16,col)
                if col!='#C7D5DD':txt(x+size/2,yy+3.5,pc(val,n),9.7,W,'NB','c')
                x+=size
            txt(r,yy+4,f'{n:,} 次',9.4,S,'R','r')
        if j<2:stroke(l,y+39,r,y+39,G,.55)
    txt(l,393,'柱末为可比较的移动次数。同一局可出现多次，双方遇到的盘面也不同。这些数字描述实际选择。',9.2,M)
    head(429,'Zero 吃子较少，仍然积累了更多面值')
    labels=['合并己方棋子（次）','被迫向对方半场落子（次）','仅己方无法移动（回合）','归己方的新棋子总面值','吃掉对方的棋子总面值']
    rows=[[t,fmt(z['avg'][j],2),fmt(o['avg'][j],2)] for j,t in enumerate(labels)]
    table(445,['每局平均','Zero','2020 版'],rows,[227,144,a-371],[I,T,O],23,23,10.6,['R','NB','NB'])
    txt(l,605,'从 Zero 视角看，落子让双方的面值差增加 286.9 点，吃子交换使其减少 72.3 点，终局平均领先',10.7,S,maxw=a)
    txt(l,623,'214.6 点。合并己方棋子能腾出空格，但不会直接改变总面值。',10.7,S)
    head(659,'两套程序怎样选择下一步？')
    txt(l,686,'2020 版',10.8,O,'B')
    two(l+66,686,'先用人工规则筛选落点，再用手写估值和剪枝搜索比较走法。先手目标深度为 6 个','操作阶段，后手为 5 或 8 个。中盘估值会额外奖励越过中线的己方棋子。',10.15,S,a-66)
    txt(l,731,'Zero',10.8,T,'B')
    two(l+66,731,'枚举合法落点，最多搜索 3 个操作阶段。自博弈训练的网络预测胜负、面值与空间变化，','程序再结合当前面值和空格评分。每回合包含双方各落子一次、各移动一次。',10.15,S,a-66)
    end()


def cover():
    data=json.loads(new.read_bytes())
    D=data['by_condition']; diff=data['paired_differences']
    num=len(data['seeds']);games=num*2
    order=['150-zero','250-zero','150-old','250-old']
    faultcount=sum(len(v['faults']) for v in D.values())
    ties=sum(v['wdl'][1] for v in D.values())
    assert games==128
    top(1,'中盘接手实验   /   '+str(games*4)+' 局','旧版开局，Zero 接手，胜率如何？')
    def fline(op):
        s0='全程 Zero' if op=='zero' else '全程旧版'
        a0,b0=[D[str(cut)+'-'+op]['rate_ci'][0] for cut in [150,250]]
        if op=='zero':
            return f'对全程 Zero，旧版下完 150 回合再交接，组合方胜率为 {fmt(a0*100,2)}%。两种交接时机都没有取得过半胜率。'
        return f'对全程旧版，250 回合后交接的胜率为 {fmt(b0*100,2)}%，高于早交接，但还不能确认优于全程 Zero 的 67.97%。'
    two(l,117,fline('zero'),fline('old'),10.9,S)
    head(175,'组合方的战绩')
    txt(r,175,f'每组 {num} 条序列，交换先后手，共 {games} 局',9.6,M,'R','r')
    y0=193
    box(l,y0,a,26,PQ)
    qs=[(l+9,'全程对手'),(l+78,'旧版先下'),(l+151,'胜 / 负'),(l+211,'胜率'),(l+283,'配对 95% 区间')]
    for x,t in qs:txt(x,y0+17,t,9.75,M,'B')
    xg=l+396
    wg=a-405
    for v in [0,.5,1]:
        x=xg+wg*v
        txt(x,210,f'{int(v*100)}%',8.5,M,'NB','c')
        stroke(x,218,x,368,'#92A6B3' if v==.5 else G,.75,(2,2) if v==.5 else ())
    for j,key0 in enumerate(order):
        g=D[key0]
        t=237+37*j
        win,tie,loss=g['wdl']
        avg,lo,hi=[i*100 for i in g['rate_ci']]
        txt(l+9,t+4,'Zero' if j<2 else '2020 版',10.6,T if j<2 else O,'B')
        txt(l+78,t+4,key0[:3]+' 回合',10.4,I)
        txt(l+167,t+4,f'{win} / {loss}',10.65,I,'NB','c')
        txt(l+211,t+4,fmt(avg,2)+'%',12,U,'NB')
        txt(l+283,t+4,f'{fmt(lo)}% 至 {fmt(hi)}%',9.8,S)
        x0=xg+wg*lo/100; x1=xg+wg*hi/100
        stroke(x0,t,x1,t,U,1.7)
        for x in [x0,x1]: stroke(x,t-3.2,x,t+3.2,U,1.2)
        dot(xg+wg*avg/100,t,4,U,W)
        stroke(l,t+18.5,r,t+18.5,'#A2B8C4' if j==1 else G,.7)
    box(l,382,a,85,PQ)
    txt(l+12,402,'把交接推迟 100 回合，胜率相差多少？',11.5,I,'B')
    for j,k0 in enumerate(['zero','old']):
        diffval,lo,hi=[x*100 for x in diff[k0]]
        t=426+21*j
        txt(l+12,t,'对全程 Zero' if not j else '对全程旧版',10.6,I,'B')
        txt(l+105,t,('上升 ' if diffval>=0 else '下降 ')+fmt(abs(diffval))+' 个百分点',10.9,U,'B')
        txt(l+250,t,f'95% 区间   {fmt(lo)} 至 {fmt(hi)} 个百分点',10.0,S)
    head(499,'接手时的领先能守住吗？')
    txt(r,499,'按交接前的棋盘分组，统计组合方最终胜局',9.5,M,'R','r')
    rows=[]
    for j,k0 in enumerate(order):
        g=D[k0]
        sub=g['at_switch']
        def ratios(t):
            wins=sub[t][0]; n=sum(sub[t])
            return f'{wins} / {n}  ({pc(wins,n)})' if n else '无'
        rows.append([('Zero' if j<2 else '2020 版')+'  /  '+k0[:3]+' 回合',f"{g['a'][0]} / {g['b'][0]}",ratios('1'),ratios('-1')])
    table(514,['对手 / 旧版先下','先手胜 / 后手胜','领先后获胜','落后后翻盘'],rows,[134,108,136,a-378],[I,S,U,U],24,24,10.25,['R','NB','NB','NB'])
    level=sum(sum(g['at_switch']['0']) for g in D.values())
    txt(l,653,f'各组先手和后手各 {num} 局。对全程 Zero，早交接时有 98 局领先，但其中 45 局最终落败。',9.5,M,maxw=a)
    txt(l,683,'实验方法',11.1,I,'B')
    txt(l,703,'每局 500 回合。组合方在第 151 或 251 回合开始使用 Zero，沿用原棋盘、行棋顺序和剩余时间。',10,S,maxw=a)
    txt(l,720,'双方各有 5 秒。组合方的两次初始化和全部决策共用这 5 秒。同一序列下各场独立对战，走法可能不同。',10,S,maxw=a)
    txt(l,737,f'按序列配对重抽 50,000 次计算区间。胜率差取晚交接减早交接，区间包含 0 时难以确定哪个时机更好。',10,S,maxw=a)
    assert not ties
    detail=[]
    for kk in order:
        st=D[kk]
        if st['faults']:
            assert all(v['fault']['reason'].startswith('timeout') for v in st['faults'])
            side='旧版' if kk.endswith('old') else 'Zero'
            fin=st['completed']
            detail.append(f"{kk[:3]} 回合后交接对{side} {pc(fin[0],sum(fin),2)}")
    if detail:
        assert faultcount==1 and D['150-old']['completed']==[77,0,50] and D['150-old']['faults'][0]['fault']['player']=='old'
        txt(l,761,'双裁判核对。全程旧版有 1 局超时判负。剔除该局，150 回合后交接对旧版为 77 胜 50 负（60.63%）。',9.15,M,maxw=a)
    else:txt(l,761,'双裁判逐步核对，所有棋局均无超时、违规或平局。',9.2,M)
    end()
cover();original();space();tactics();c.save()
