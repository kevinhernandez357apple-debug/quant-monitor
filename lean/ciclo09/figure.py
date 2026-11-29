"""Render the four independent 21-day Bybit ETH/USDT PULL60 accounts from public ledgers."""
from datetime import date,timedelta
import gzip
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter,MaxNLocator
import numpy as np

ROOT=Path(__file__).resolve().parents[2]/'risultati/CICLO-09'
MONTHS=('gen','feb','mar','apr','mag','giu','lug','ago','set','ott','nov','dic')
BASE='#00635E';STRESS='#9B421E';INK='#172B32';MUTED='#435960';GRID='#D6DFE0';CASH='#58696C'


def load(folder,name):
    with gzip.open(ROOT/folder/(name+'.json.gz'),'rt') as f:return json.load(f)


def format_usd(v):
    return '{:,.0f}'.format(v).replace(',','.')


def periods():
    result={}
    for folder in ('PULL60','CONTINUO'):
        daybooks=load(folder,'giorni')
        for r in load(folder,'conti'):
            if r['initial']!=10000 or r.get('rule','PULL60')!='PULL60':continue
            d=daybooks[r['id']]
            days=[date.fromisoformat(x['date']) for x in d]
            if len(days)!=21 or days!=[days[0]+timedelta(days=i) for i in range(21)]:raise ValueError('Expected 21 consecutive closes')
            nav=np.r_[10000.,[x['nav'] for x in d]]
            closed=np.r_[0.,np.cumsum([x['closed_usd'] for x in d])]
            if not np.isclose(nav[-1],r['final']) or sum(x['closed'] for x in d)!=r.get('round_trips',r.get('closed')):raise ValueError('Ledger mismatch')
            if 'completed_strict_usd' in r and not np.isclose(closed[-1],r['completed_strict_usd']):raise ValueError('Completed P&L')
            result.setdefault((days[0],days[-1]),{})[r['cost']]=(nav,closed,r.get('passive_final',r.get('own_final')))
    windows=sorted(result)
    if len(windows)!=4 or any(set(result[w])!={'base','stress'} for w in windows):raise ValueError('Missing book')
    return windows,result


def label_window(start,end):
    if start.month==end.month:return f'{start.day}–{end.day} {MONTHS[start.month-1]} {end.year}'
    return f'{start.day} {MONTHS[start.month-1]} – {end.day} {MONTHS[end.month-1]} {end.year}'


def render():
    windows,book=periods()
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.right':False,
        'axes.spines.top':False,'axes.spines.left':False,'axes.spines.bottom':False,'svg.fonttype':'none','savefig.facecolor':'white'})
    fig=plt.figure(figsize=(13.8,7.9))
    ax,real=fig.subplots(2,1,sharex=True,gridspec_kw={'height_ratios':[1,1]})
    fig.subplots_adjust(left=.09,right=.975,top=.765,bottom=.233,hspace=.40)
    fig.text(.055,.937,'ETH PULL60 in quattro finestre da 21 giorni',fontsize=24,fontweight='bold',color=INK)
    fig.text(.056,.888,'Bybit spot ETH/USDT  ·  Ogni conto riparte da 10.000 USD. Le finestre sono separate e i capitali non si sommano.',
             fontsize=11.6,color=MUTED)
    fig.legend(handles=[Line2D([0],[0],color=BASE,lw=2.6,label='Costi base'),
                        Line2D([0],[0],color=STRESS,lw=2.4,linestyle=(0,(5,2)),label='Costi avversi'),
                        Line2D([0],[0],color=CASH,lw=1.15,linestyle=':',label='Liquidità in USD')],
               loc='upper left',bbox_to_anchor=(.049,.86),ncol=3,frameon=False,handlelength=3,columnspacing=2.5)
    origins=np.arange(4)*29
    for i,((start,end),x0) in enumerate(zip(windows,origins)):
        key=start,end
        ax.text(x0+10.5,1.18,label_window(start,end),ha='center',transform=ax.get_xaxis_transform(),fontsize=10.7,color=INK,fontweight='bold')
        for axis,baseline,ix in ((ax,10000,0),(real,0,1)):
            axis.plot([x0,x0+21],[baseline]*2,linestyle=':',color=CASH,linewidth=1.25,zorder=2)
            for cost,color,style in [('base',BASE,'-'),('stress',STRESS,(0,(5,2)))]:
                values=book[key][cost][ix]
                axis.plot(x0+np.arange(22),values,color=color,ls=style,linewidth=1.95,zorder=3)
                axis.plot(x0+21,values[-1],'.',ms=5.3,color=color,zorder=4)
            if i<3:axis.axvline(x0+25,color=GRID,linewidth=.7)
    for axis,text in [(ax,'Patrimonio a fine giornata · USD'),(real,'P&L cumulato dei soli cicli chiusi · USD')]:
        axis.text(-.047,1.027,text,transform=axis.transAxes,ha='left',va='bottom',fontsize=10.2,fontweight='semibold',color=INK)
        axis.yaxis.set_major_formatter(FuncFormatter(lambda v,_:format_usd(v)));axis.yaxis.set_major_locator(MaxNLocator(nbins=5,steps=[1,2,2.5,5,10]))
        axis.tick_params(axis='both',length=0,labelsize=9,colors=MUTED,pad=5)
        axis.grid(axis='y',color=GRID,linestyle='-',linewidth=.65,zorder=0);axis.set_axisbelow(True)
        axis.set_xlim(-1.5,origins[-1]+23)
    tick=[(x0+d,str(d)) for x0 in origins for d in (0,7,14,21)]
    real.set_xticks([k for k,_ in tick],[v for _,v in tick])
    ax.tick_params(axis='x',labelbottom=False)
    real.set_xlabel('Giorno di ciascun conto',fontsize=9.5,color=MUTED,labelpad=7)
    fig.text(.056,.146,'ETH passivo a fine finestra (USD)',fontsize=10.4,fontweight='bold',color=INK)
    for i,key in enumerate(windows):
        xpos=fig.transFigure.inverted().transform(ax.transData.transform((origins[i]+10.5,0)))[0]
        fig.text(xpos,.105,format_usd(book[key]['base'][2])+'  /  '+format_usd(book[key]['stress'][2]),
                 fontsize=11.1,ha='center',color=INK,fontweight='semibold')
    fig.text(.056,.055,'Passivo in ordine base / avverso. Il patrimonio comprende liquidità, ETH residuo e costi di conversione USD–USDT. '
             'Il P&L chiuso considera le sole quantità dei cicli completati.',fontsize=9.2,color=MUTED)
    fig.savefig(ROOT/'figura-pull60.png',dpi=160,metadata={'Description':'Bybit ETH/USDT PULL60, 21-day accounts at $10,000. All series from public audited ledgers.'})
    plt.close(fig)

if __name__=='__main__':render()
