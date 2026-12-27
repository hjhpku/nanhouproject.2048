"""Reproduce the analysis plate with python -B plot_system.py, from the frozen paired games."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from system_stats import (np,folder,lead,behind,s,W,m,h,empty,forced,skip,placement,capture,
                          bands,windows,full_board_options,win_if)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter


for name in ['msyh.ttc','msyhbd.ttc']:
    f=Path('C:/Windows/Fonts')/name
    if f.exists(): fm.fontManager.addfont(str(f))
plt.rcParams.update({'font.family':['Microsoft YaHei','Noto Sans CJK SC','DejaVu Sans'] if not f.exists() else ['Microsoft YaHei'],
   'font.size':13,'axes.unicode_minus':False,'axes.axisbelow':True,'svg.fonttype':'path',
   'svg.hashsalt':'duel2048-128','pdf.fonttype':42,'path.simplify':False,'lines.solid_capstyle':'round'})
ink='#142C40'
sub='#42596B'
soft='#5B6E7B'
grid='#DFE7EB'
rule='#BCCDD4'
zero='#007C72'
old='#CC552E'
blue='#235994'
purple='#785491'

paper='#FFFFFF'
fg=plt.figure(figsize=(22,16.5),facecolor=paper)
# Dimensions are physical inches, origin at top left.
fw,fh=fg.get_size_inches()
def text(x,y,txt,fs=14,color=ink,b=False,ha='left',**kw):
    return fg.text(x/fw,1-y/fh,txt,fontsize=fs,color=color,va='center',ha=ha,
                   weight='bold' if b else 'normal',**kw)
def line(x0,y0,x1,y1,c=rule,lw=1):
    fg.add_artist(Line2D([x0/fw,x1/fw],[1-y0/fh,1-y1/fh],transform=fg.transFigure,lw=lw,c=c))
def legend(x,y,txt,c):
    line(x,y,x+.36,y,c,4)
    text(x+.48,y,txt,15,c,True)
def panel(index,name,desc):
    col=index%3
    row=index//3
    x=.50+7.14*col
    y=[2.02,6.49,10.96][row]
    text(x,y,chr(65+index),17,blue,True)
    text(x+.34,y,name,17,ink,True)
    text(x,y+.392,desc,13.15,sub)
    l=x+.51
    if index==6: l=x+.94
    if index==8: l=x+.66
    r=x+6.53
    t=y+.813
    bot=y+3.65
    ax=fg.add_axes([l/fw,1-bot/fh,(r-l)/fw,(bot-t)/fh])
    ax.spines[['left','top','right']].set_visible(False)
    ax.spines['bottom'].set_color(rule)
    ax.spines['bottom'].set_linewidth(1.05)
    ax.tick_params(axis='x',length=0,labelsize=12,pad=7,colors=sub)
    ax.tick_params(axis='y',length=0,labelsize=12,pad=7,colors=sub)
    ax.grid(axis='y',lw=.85,color=grid)
    if index<6:
        ax.set_xlim(0,500)
        ax.set_xticks([0,100,200,300,400,500],['0','100','200','300','400','500'])
    return ax
def tx(ax,x,y,label,co=ink,sz=12.6,b=False,ha='left',va='center',bg=False,**kwargs):
    return ax.text(x,y,label,ha=ha,va=va,color=co,fontsize=sz,zorder=12,weight='bold' if b else 'normal',
               bbox=dict(facecolor='white',edgecolor='none',alpha=.94,pad=1.4) if bg else None,**kwargs)
def dot(ax,x,y,c):
    ax.scatter([x],[y],s=49,edgecolor=paper,linewidths=1.1,c=c,clip_on=False,zorder=8)
def series(ax,x,data,c,alpha=.135,lw=2):
    avg,lo,hi=bands(data)
    ax.fill_between(x,lo,hi,fc=c,ec='none',alpha=alpha,zorder=2)
    ax.plot(x,avg,lw=lw,color=c,zorder=4)
    return avg
def baseline(ax):
    ax.axhline(0,color='#8296A4',lw=1.05,zorder=2.5)
def when(ax,r):
    ax.axvline(r,color='#8095A4',lw=1.15,dashes=(3,3),zorder=3)
def annotation(ax,x,y,txt,c=ink,ha='center'):
    tx(ax,x,y,txt,c,12.3,True,ha,bg=True)
def pct(ax,ticks,limit):
    ax.set_ylim(*limit)
    ax.set_yticks(ticks,[f'{n}%' for n in ticks])
def num(x,fmt='.1f'):
    return format(x,'+'+fmt).replace('-','−')
# Header and legend.
text(.49,.48,'双人 2048 对战复盘',27.5,ink,True)
line(4.89,.245,4.89,.71,rule,1.8)
text(5.20,.48,'Zero 如何在中盘反超？',25.5,ink,True)
legend(15.61,.50,'Zero 第 500 代',zero)
legend(18.78,.50,'2020 年最终版',old)
text(.52,1.128,'64 条随机序列，每条换边对战两局，共 128 局 × 500 回合',15,sub)
text(10.10,1.128,'Zero  87 胜 41 负',15.2,ink,True)
text(13.09,1.128,'胜率 67.97%',15.2,zero,True)
text(15.61,1.128,'先手 40 胜 24 负',14,sub)
text(18.78,1.128,'后手 47 胜 17 负',14,sub)
line(.5,1.56,21.5,1.56,ink,1.35)
line(.5,6.066,21.5,6.066,rule,.96)
line(.5,10.540,21.5,10.540,rule,.96)
line(.5,15.095,21.5,15.095,ink,1.15)
t=np.arange(1,501)
# A. Compare with the actual game rule. Ties are not leads.
assert (h[:,-1]==0).sum()==69 and np.round(m[:,99].mean(),1)==-33.0
assert (W==1).sum()==87 and (W[s==1]==1).sum()==40
assert np.round(empty[1][:,250:].mean()-empty[0][:,250:].mean(),2)==.22
assert skip[1][:,250:].sum()>skip[0][:,250:].sum()
first=int(np.where(lead.sum(0)<=64)[0][-1]+2)
assert first==244
ax=panel(0,'按正式规则领先的局数','第 100 回合落后的 105 局中，Zero 最终赢了 76 局')
ax.set_ylim(0,128)
ax.set_yticks([0,32,64,96,128])
ax.axhline(64,color='#9AABB5',lw=1)
when(ax,first)
for data,c,offset in [(lead,zero,11),(behind,old,-13)]:
    y=data.sum(0)
    ax.plot(t,y,c=c,lw=1.86,zorder=4)
    for r in [100,500]:
        dot(ax,r,y[r-1],c)
        tx(ax,r if r==100 else 495,y[r-1]+offset*(1 if r==500 else -1),str(y[r-1]),c,13.4,True,'center' if r==100 else 'right',bg=True)
annotation(ax,first+13,113,'第 244 回合起，Zero 持续过半',ink,'left')
# B/C. Per-game signed differences and pointwise paired intervals.
for idx,data,name,desc,ticks,limits,title_y,end_y,fmt in [
    (1,m,'双方棋子总面值差','第 100 回合 Zero 平均落后 33.0 点，终局领先 214.6 点',
     [-50,0,100,200,300],(-72,330),282,166,'.1f'),
    (2,h,'双方最大棋子的等级差','等级每升一级，面值翻倍。终局有 69 局双方最大子相同',
     [-.6,-.4,-.2,0,.2,.4],(-.62,.56),-.493,.058,'.2f')]:
    ax=panel(idx,name,desc)
    ax.set_ylim(*limits)
    ax.set_yticks(ticks)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x,p: '0' if abs(x)<1e-9 else ('−' if x<0 else '')+ ('%g'%abs(x))))
    baseline(ax)
    avg=series(ax,t,data,blue,.15,1.9)
    first=int(np.nonzero(avg<=0)[0][-1]+2)
    assert first==[0,195,288][idx]
    when(ax,first)
    dot(ax,500,avg[-1],blue)
    annotation(ax,first,title_y,f'第 {first} 回合起，均值持续为正')
    tx(ax,495,end_y,num(avg[-1],fmt),blue,14,True,'right',bg=True)
# D. Empty squares are counted by half, irrespective of the colour of other tiles.
ax=panel(3,'每方半场的平均空格数','后半盘旧版平均多 0.22 个空格，却更常无法移动')
ax.set_ylim(0,16)
ax.set_yticks([0,4,8,12,16])
ax.axvspan(250,500,facecolor='#F3F6F8',zorder=0)
for i,c in enumerate((zero,old)):
    avg=series(ax,t,empty[i],c,.135,1.85)
    dot(ax,100,avg[99],c)
    tx(ax,106,avg[99]+[1.54,-1.45][i],f'{avg[99]:.2f}',c,12.8,True,'center',bg=True)
tx(ax,375,12.45,'第 251 至 500 回合',sub,12.1,False,'center')
for i,c in enumerate((zero,old)):
    tx(ax,375,10.36-1.99*i,['Zero  ','旧版  '][i]+f'{empty[i][:,250:].mean():.2f} 个',c,13.5,True,'center')
# E/F. Pool each ten-round window. Rate denominators include all 1280 player rounds.
for idx,data,title in [(4,forced,'被迫向对方半场落子的回合占比'),(5,skip,'仅己方无法移动的回合占比')]:
    summary=[v.sum(1).mean() for v in data]
    caption=('己方半场已满，只能给对方放一枚面值为 2 的棋子' if idx==4 else '在各自行动时判定，双方都不能动时不计入分子')
    ax=panel(idx,title,caption)
    pct(ax,[0,10,20,30,40],(0,45))
    for i,c in [(1,old),(0,zero)]:
        avg=series(ax,np.arange(5.5,501,10),windows(data[i])*10,c,.155,2.2)
    tx(ax,13,41,f'旧版  {summary[1]:.1f} 次 / 局',old,12.6,True)
    tx(ax,13,35.4,f'Zero  {summary[0]:.1f} 次 / 局',zero,12.6,True)

# G. Per-game balance: new pieces plus net material transfer by capture.
ax=panel(6,'终局面值差的来源','新落子带来的面值优势抵消了吃子交换的净损失')
ax.grid(False)
ax.grid(axis='x',color=grid,lw=.8)
ax.spines.bottom.set_visible(False)
ax.set_xlim(-125,485)
ax.set_ylim(-.50,2.85)
ax.set_xticks([-100,0,100,200,300,400],['−100','0','100','200','300','400'])
ax.set_yticks([2,1,0],['Zero 先手','Zero 后手','全   部'])
ax.tick_params(axis='y',labelsize=11.7,pad=5)
ax.axvline(0,c='#7A90A1',lw=1.2,zorder=3)
for x,txt,co in [(-119,'吃子净差',purple),(75,'落子净差',blue),(266,'合计',ink)]:
    if co==ink:
        ax.scatter([x],[2.65],marker='D',color=co,s=39,zorder=9)
    else: ax.plot([x-8,x+8],[2.65]*2,color=co,lw=6)
    tx(ax,x+20,2.65,txt,co,12.1,True)
for j,mask in enumerate([s==1,s==-1,s!=0]):
    y=2-j
    pos=placement[mask,-1].mean()
    neg=capture[mask,-1].mean()
    net=m[mask,-1].mean()
    assert pos+neg==net
    ax.barh(y,neg,.28,color=purple,zorder=2)
    ax.barh(y,pos,.28,color=blue,zorder=2)
    tx(ax,neg/2,y+.285,num(neg),purple,11.9,True,'center')
    tx(ax,pos+9,y,num(pos),blue,12.2,True)
    ax.scatter([net],[y],marker='D',s=62,c=ink,edgecolor=paper,lw=1.2,zorder=8)
    tx(ax,net,y+.285,num(net),ink,12.7,True,'center')
# H. One board per game, both sides tested before either executes a slide.
round_id,options=full_board_options()
usable=round_id>0
ax=panel(7,'首次满盘时仍能移动的对局占比','双方落子后，从同一棋盘分别试走。差距集中在 Zero 后手时')
pct(ax,[0,25,50,75,100],(0,107))
ax.set_xlim(-.52,2.52)
positions=np.arange(3)
groups=[usable&(s==1),usable&(s==-1),usable]
ax.set_xticks(positions,[label+f'（{mask.sum()} 局）' for label,mask in zip(['Zero 先手','Zero 后手','全部'],groups)])
ax.tick_params(axis='x',labelsize=11.65)
for j,c in enumerate((zero,old)):
    yy=[100*(options[mask,j]>0).mean() for mask in groups]
    xx=positions+(j-.5)*.377
    ax.bar(xx,yy,.32,color=c,zorder=3)
    for x,yv in zip(xx,yy):
        tx(ax,x,yv+5.1,f'{yv:.1f}%',c,11.6,True,'center')
# I. Observational outcome association. Cluster on the original seed even when one side is missing.
ax=panel(8,'可走方向数与 Zero 最终胜率','首次满盘时 Zero 可走方向更多的 73 局中，赢了 60 局')
pct(ax,[0,25,50,75,100],(0,107))
ax.set_xlim(-.5,2.5)
ax.set_xticks([0,1,2],['Zero 方向更多','双方一样多','旧版方向更多'])
ax.tick_params(axis='x',labelsize=12.0)
ax.axhline(50,c='#8EA2B2',dashes=(4,3),lw=1.12,zorder=2)
for i,d in enumerate([1,0,-1]):
    mask=(usable&(np.sign(options[:,0]-options[:,1])==d))[:,None]
    mu,lo,hi=[x.item() for x in win_if(mask)]
    count=mask.sum()
    wins=(mask&(W==1)).sum()
    if i==0: assert (count,wins)==(73,60)
    ax.errorbar(i,mu,yerr=np.array([[mu-lo],[hi-mu]]),fmt='o',mec=paper,mew=1.2,ms=11,
                color=blue,ecolor=blue,elinewidth=2.5,capsize=0,zorder=6)
    ax.hlines([lo,hi],i-.054,i+.054,color=blue,lw=1.6,zorder=5)
    tx(ax,i,hi+7.7,f'{mu:.1f}%',blue,14,True,'center',bg=True)
    tx(ax,i,10.7,f'{wins} 胜 / {count} 局',sub,12.3,False,'center')
# Methods travel with the image.
text(.52,15.466,'读图',13.1,ink,True)
text(1.39,15.466,'A–F 横轴为回合数。A 按等级从高到低逐级比较棋子数量，平局不计入任何一方。B、C、G 均为 Zero 减旧版的局均差。E、F 每 10 回合合并，分母均为 1,280 个回合。',12.8,sub)
text(.52,15.916,'统计',13.1,ink,True)
text(1.39,15.916,'阴影与误差线表示按随机序列成对重抽 5,000 次得到的逐点 95% 区间。H、I 只取 127 局各自首次满盘的局面，另 1 局未满盘。分组结果反映相关性，不能证明因果。',12.8,sub)
if '--preview' in sys.argv:
    fg.savefig(folder/'system-analysis-preview.png',dpi=73,facecolor=paper)
else:
    fg.savefig(folder/'system-analysis.png',dpi=200,facecolor=paper)
    fg.savefig(folder/'system-analysis.svg',facecolor=paper,metadata={'Date':None})
    fg.savefig(folder/'system-analysis.pdf',facecolor=paper,metadata={'Title':'双人 2048 对战复盘','CreationDate':None})
