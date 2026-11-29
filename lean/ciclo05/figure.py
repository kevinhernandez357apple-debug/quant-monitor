"""Historical USD unit accounts and their drawdowns, on the common calendar."""
import gzip
import json
from datetime import date
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator

ROOT=Path(__file__).resolve().parents[2]/'risultati'


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


def main():
    spot=load('SWING-05/daily-common.json.gz')
    monthly=load('CICLO-05/relativa/curve.json.gz')
    dates=[date.fromisoformat(d) for d in spot['dates']]
    def qqq(rule):
        return monthly['NASDAQ100|PRIMARY|'+rule+'|2017-01-01|2026-09-30|base|0']
    lines=[
        [('EMA doppia, peso variabile',spot['nav_unit']['ETH/D1/EMA16C2STRENGTH']),
         ('Breakout 40/20',spot['nav_unit']['ETH/D1/BREAK40x20']),('PAC ETH',spot['nav_unit']['ETH/D1/PAC'])],
        [('Forza relativa a SPY',qqq('REL')),('PAC QQQ',qqq('PAC'))]]
    colors=['#16605e','#a94b23','#586a80']
    fig,axes=plt.subplots(2,2,figsize=(12,6.8),sharex=True,gridspec_kw={'height_ratios':[2,1]},layout='constrained')
    for col,series in enumerate(lines):
        upper,lower=axes[:,col]
        upper.set_title(['ETH spot Kraken','QQQ'][col],fontweight='bold',loc='left',fontsize=16)
        upper.set_yscale('log')
        upper.yaxis.set_major_formatter(FuncFormatter(lambda v,p: ('%.0f mln'%(v/1e6) if v>=1e6 else '%.0f mila'%(v/1e3))))
        if col==1:upper.set_yticks([10000,20000,40000,80000])
        upper.minorticks_off()
        for idx,(name,values) in enumerate(series):
            line=np.asarray(values)
            peak=np.maximum.accumulate(np.r_[1.,line])[1:]
            color=colors[-1] if name.startswith('PAC') else colors[idx]
            upper.plot(dates,10000*line,label=name,color=color,lw=1.35)
            lower.plot(dates,100*(line/peak-1),color=color,lw=1.)
        upper.legend(loc='upper left',frameon=False,fontsize=9)
        upper.set_ylabel('Patrimonio in USD · scala log')
        lower.set_ylabel('Dal massimo (%)')
        lower.axhline(-35,color='#555',lw=.8,ls='--')
        for ax in (upper,lower):
            ax.grid(True,which='major',lw=.5,alpha=.35)
            ax.spines[['top','right']].set_visible(False)
    fig.suptitle('10.000 USD iniziali, costi base, senza nuovi versamenti',fontsize=16,fontweight='bold')
    fig.savefig(ROOT/'CICLO-05/percorsi.png',dpi=145,metadata={'Software':'Quant Monitor'})
    plt.close(fig)


if __name__=='__main__':main()
