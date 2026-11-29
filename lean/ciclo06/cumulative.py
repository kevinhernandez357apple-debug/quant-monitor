"""Matched-date unit-NAV register with distinct execution scenarios and joint selection check."""
from collections import Counter
from datetime import date
import hashlib
from pathlib import Path
import numpy as np

from lean.ciclo05 import etf_pullback, inference
from lean.ciclo05.legacy_rank import metrics
from lean.ciclo05.relative import market
from lean.ciclo06.qqq import decisions,native,ledger
from lean.ciclo06.swing_signals import PARENTS
from lean.multi03.core import save

OUT=Path(__file__).resolve().parents[2]/'risultati/CICLO-06'
read=inference.compressed


def register(year):
    c=inference.PortfolioSet(date(year,1,1))
    for func in (inference.swing,inference.scalp,inference.relatives,inference.previous):
        func(c)
    if year==2020:inference.derivatives(c)
    ranking=set(c.curves)
    for key, path in read('CICLO-05/trimestrale/curve.json.gz').items():
        asset,venue,rule,left,_,cost,deposit=key.split('|')
        if [venue,left,cost,deposit]!=['PRIMARY',str(c.start),'base','0'] or rule=='PAC':continue
        name='Quarterly/'+asset+'/'+rule
        c.register(name,path)
        c.add(name,'Relative/'+asset+'/PAC','Relative/'+asset+'/'+rule)
        ranking.add(name)
    for asset in etf_pullback.ASSETS:
        m=market(asset)
        m.add('C06-archive-transfer',etf_pullback.weights(m.series.prices,m.raw['EMA16']),64)
        name='Transfer/'+asset+'/pullback'
        parent='Transfer/'+asset+'/EMA16'
        for label,r in [(name,'C06-archive-transfer'),(parent,'EMA16')]:
            c.register(label,m.account(r,c.start,inference.END,'base',0,trace=True)[1])
            c.add(label,'Relative/'+asset+'/PAC',parent if label!=parent else None)
            ranking.add(label)
    q,spy=native('NASDAQ100'),native('SP500')
    schedules=decisions(q,spy)
    sleeves=[]
    for phase in ['Q','Q-FEB','Q-MAR']:
        def path(flat):
            return np.array([v[3] for v in ledger(q,schedules[phase],c.start,inference.END,.0003,flat,0)[1]])
        sleeves.append(path(3.))
        label='Phase/'+phase
        c.register(label,path(1.));c.add(label,'Relative/NASDAQ100/PAC')
    label='Tranches/QQQ/quarterly'
    c.register(label,np.mean(sleeves,axis=0))
    c.add(label,'Relative/NASDAQ100/PAC','Quarterly/NASDAQ100/REL')
    ranking.add(label)
    for key,p in read('CICLO-06/swing/curve.json.gz').items():
        venue,asset,rule,start,cap=key.split('|')
        if start!=str(year):continue
        suffix=f'Swing06/{venue}/{asset}/{cap}/'
        c.register(suffix+rule,p)
        if rule!='PAC':
            parents=PARENTS[rule]
            c.add(suffix+rule,suffix+'PAC')
            for parent in parents:
                if parent!='PAC':c.pairs[suffix+rule,suffix+parent]='direct parent'
        if (venue=='US' and cap=='-') or (venue=='Kraken' and cap=='0.01'):
            ranking.add(suffix+rule)
    for path in ['curve.json.gz','curve-combinazioni.json.gz']:
        data=read('CICLO-06/eth/'+path)['windows'][str(c.start)]
        assert data['dates']==c.dates
        for key,series in data['nav_unit'].items():
            rule,cap=key.split('|')
            suffix=f'ETH06/Kraken/M1/{cap}/'
            name=suffix+rule
            if name in c.curves and not np.allclose(c.curves[name],series,rtol=0,atol=1e-12):
                raise ValueError('Mismatched ETH parent')
            c.register(name,series)
            if rule!='PAC':
                c.add(name,suffix+'PAC')
                parent={'EMA16C2STRENGTH':'EMA16C2','EMA16C2':'EMA16','BLEND':'EMA16','AGREE':'BLEND'}.get(rule)
                if parent:c.pairs[name,suffix+parent]='direct parent'
                if rule=='BLEND':c.pairs[name,suffix+'BREAK40x20']='direct parent'
    # Rebuild the matched trading-calendar controls from their frozen account rows.
    from lean.ciclo06 import swing_calendar as sc
    cases=read('CICLO-06/swing/controllo-calendario-conti.json.gz')['cases']
    data_by_asset={}
    for case in cases:
        if (case['year'],case['fee'],case['monthly'])!=(year,'base',0):continue
        a,cap=case['asset'],case['cap']
        if a not in data_by_asset:
            if a=='QQQ':
                _,events,_,bars,peer=sc.equities()
            else:
                bars=sc.crypto('Kraken',a)
                other=sc.crypto('Kraken','BTC' if a=='ETH' else 'ETH')
                peer=dict(zip(other[:,0],other[:,4]));events={}
            data_by_asset[a]=(bars,events,sc.build(bars,peer))
        bars,events,signals=data_by_asset[a]
        prefix=f'SharedCalendar/{a}/{cap}/'
        for rule in case['accounts']:
            b,path=sc.account(bars,events,signals,rule,a,year,cap,'base',0)
            if abs(b['final']-case['accounts'][rule]['final'])>1e-7:
                raise ValueError('Shared-calendar bookkeeping drift')
            c.register(prefix+rule,path)
            if rule!='PAC':
                c.add(prefix+rule,prefix+'PAC')
                if rule in ('BLEND50','EMA50','BREAK50'):
                    c.pairs[prefix+rule,prefix+'PAC50']='reduced passive control'
                if rule=='BLEND50':
                    c.pairs[prefix+rule,prefix+'BLEND']='direct parent'
    return c,ranking


def ranked(c,eligible):
    cuts=[i for i in range(len(c.dates)-1) if c.dates[i][:4]!=c.dates[i+1][:4]]+[len(c.dates)-1]
    stats={k:metrics(v,cuts) for k,v in c.curves.items()}
    own={a:b for (a,b),relation in c.pairs.items() if relation=='own-product PAC'}
    vt=stats['Previous/GLOBAL/PAC']['cagr']
    records=[]
    for k,st in stats.items():
        ref=own.get(k,k)
        if ref==k and not k.endswith('/PAC'):raise ValueError(('unknown passive',k))
        y=stats[ref]
        differences=[a-b for a,b in zip(st['annual_calendar'][:-1],y['annual_calendar'][:-1]) if a is not None and b is not None]
        records.append(dict(id=k,**st,own=ref,own_cagr=y['cagr'],vt_cagr=vt,
                            edge_pp=100*(st['cagr']-y['cagr']),
                            won=sum(d>1e-10 for d in differences),lost=sum(d< -1e-10 for d in differences),
                            tied=sum(abs(d)<=1e-10 for d in differences),full_years=len(differences),
                            equal_path=hashlib.sha256(np.round(np.log1p(c.curves[k]),12).astype('<f8').tobytes()).hexdigest(),
                            primary=k in eligible))
    def top(rows,how):
        vals=sorted(rows,key=lambda r:(-r[how],r['id']))
        seen=set();out=[]
        for r in vals:
            if r['equal_path'] in seen: continue
            seen.add(r['equal_path']);out.append(r['id'])
        return out
    def orders(selections):
        return {name:{how:top([r for r in rows if how!='risk35' or r['dd_daily']<=.35],
                              'edge_pp' if how=='edge' else 'cagr') for how in ('net','edge','risk35')}
                for name,rows in selections.items()}
    families={'primary_model':[r for r in records if r['primary']]}
    for cap in ['0.001','0.0025','0.01']:
        families['Kraken-M1-'+cap]=[r for r in records if r['id'].startswith('ETH06/Kraken/M1/'+cap+'/')]
    return dict(start=c.dates[0],end=c.dates[-1],rankings=orders(families),rows=records)


def main():
    periods=[];ranks=[]
    for year in (2017,2020):
        c,eligible=register(year)
        ranks.append(ranked(c,eligible))
        periods.append(inference.evaluate(c))
    save(OUT/'classifiche.json.gz',dict(scope='All labels and curves retained. Primary rankings use pre-existing primary model design (Kraken daily prior volume 1% or primary price for each family). Phase shifts and secondary venue/cap sensitivities are not strategy discoveries. ETH M1 rankings are isolated by execution capability. Different product models and quote calendars cannot be assumed equivalent. Risk ceiling uses daily DD. Includes self benchmarks. Identical paths count once per ordering.',periods=ranks))
    save(OUT/'inferenza.json.gz',dict(seed=inference.SEED,replicates=inference.REPEATS,
        calendar_block=inference.LENGTH,method='Joint synchronized centered block bootstrap per start, including observed alternatives, both directions of cost-free ranking are never searched. Family p-value on one-sided excess log return vs own passive or parent. Two overlapping start periods Bonferroni adjusted. All historical, no untouched observations.',
        limitations='This includes only matched long zero-flow daily account curves and named parent contrasts. Broker executions, taxes, funding, trades on other grids, external prior searches, parameter and data-source decisions cannot all be captured here. Phase dispersion and correlated cost/capacity/venue paths do not constitute independent replications. No proof of future returns.',
        periods=periods))


if __name__=='__main__': main()
