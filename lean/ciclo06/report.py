"""Standalone research dashboard and figure derived from matched accounts (no vendor raw bars)."""
import gzip
from html import escape
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[2]/'risultati/CICLO-06'


def read(name):
    p=ROOT/name
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())


def main():
    rank=read('classifiche.json.gz')['periods'][0]
    lookup={r['id']:r for r in rank['rows']}
    caps=['0.001','0.0025','0.01']
    fig,(ax,bx)=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    labels={'PAC':'PAC ETH','BLEND':'EMA + breakout','EMA16C2STRENGTH':'Doppia conferma variabile','BREAK40x20':'Breakout 40/20'}
    for rule,color in zip(labels,['#4b535d','#087267','#9f401b','#3657a0']):
        vals=[100*lookup[f'ETH06/Kraken/M1/{cap}/{rule}']['cagr'] for cap in caps]
        ax.plot(range(3),vals,marker='o',label=labels[rule],color=color,lw=2)
    ax.set(xticks=range(3),xticklabels=['0,10%','0,25%','1,00%'],xlabel='Quota massima del volume per minuto (scala categoriale)',ylabel='CAGR netto (%)',title='ETH spot su Kraken')
    ax.legend(frameon=False,fontsize=9,loc='upper left')
    hist=read('qqq/attribution.json')['annual']
    yrs=list(hist)
    x=np.arange(len(yrs))
    for rule,offset,color in [('M',-.19,'#087267'),('Q',.19,'#b9bcc3')]:
        bx.bar(x+offset,[100*np.expm1(hist[y][rule]) for y in yrs],.37,color=color,label='Mensile' if rule=='M' else 'Trimestrale')
    bx.axhline(0,c='#666',lw=.6)
    bx.set(xticks=x,xticklabels=[y[2:]+('*' if y=='2026' else '') for y in yrs],ylabel='Rendimento netto (%)',xlabel='Anni civili · *2026 fino al 30 settembre',title='QQQ relativo a SPY')
    bx.legend(frameon=False)
    for a in (ax,bx):
        a.spines[['top','right']].set_visible(False)
        a.grid(True,axis='y',alpha=.15)
    fig.savefig(ROOT/'liquidita-calendario.png',dpi=150,metadata={'Software':'Quant Monitor'})
    plt.close(fig)
    sections=[]
    for name,ordering in rank['rankings'].items():
        groups=[('net','Rendimento'),('edge','Vantaggio sul PAC'),('risk35','Con drawdown entro il 35%')] if name=='primary_model' else [('net','Rendimento')]
        for key,title in groups:
            label='Modelli principali' if name=='primary_model' else 'ETH · cap minuto '+{'0.001':'0,10%','0.0025':'0,25%','0.01':'1,00%'}[name.rsplit('-',1)[1]]
            rows=[]
            for id_ in ordering[key][:10]:
                r=lookup[id_]
                def f(k):return ('%.2f'%(r[k]*100)).replace('.',',')+'%'
                rows.append('<tr><td>'+escape(id_)+'</td><td>'+f('cagr')+'</td><td>'+f('own_cagr')+'</td><td>'+f('dd_daily')+'</td><td>'+str(r['won'])+' / '+str(r['full_years'])+'</td></tr>')
            if not rows:continue
            sections.append(f'<section><h2>{label} · {title}</h2><div><table><thead><tr><th>Strategia</th><th>CAGR netto</th><th>PAC</th><th>Drawdown</th><th>Anni sopra il PAC</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></section>')
    nav=' · '.join(f'<a href="{path}">{text}</a>' for text,path in [('Rapporto','README.md'),('ETH','eth/README.md'),('Swing','swing/README.md'),('Scalping','scalping/README.md'),('QQQ','qqq/README.md'),('Classifiche complete','classifiche.json.gz')])
    html='''<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Quant Monitor · Ciclo 06</title><style>body{font:16px/1.5 system-ui;color:#1d2934;background:#fafaf8;max-width:1120px;margin:auto;padding:24px}a{color:#126257}h1{font-size:2.1rem}h2{font-size:1.25rem}section{padding:10px 0}section>div{overflow-x:auto}th,td{padding:7px 12px;text-align:right;border-bottom:1px solid #cdd7d3}th:first-child,td:first-child{text-align:left}img,table{width:100%}th{background:#e6efeb}nav{margin-bottom:20px}</style><main><h1>Quant Monitor · Ciclo 06</h1><p>Gennaio 2017 – settembre 2026. Capitale iniziale 10.000 USD, zero apporti, costi base. I ranking principali conservano le ipotesi storiche di esecuzione. Per ETH ogni soglia di capacità ha un proprio confronto al minuto. Il drawdown è misurato a chiusura giornaliera.</p><nav>'''+nav+'</nav><img src="liquidita-calendario.png" alt="Rendimento ETH a tre soglie di partecipazione e risultati QQQ mensili e trimestrali anno per anno">'+''.join(sections)+'</main></html>'
    (ROOT/'dashboard.html').write_text(html)


if __name__=='__main__':main()
