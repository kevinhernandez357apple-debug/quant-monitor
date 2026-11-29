"""C07 portfolio joins, flow-matched physical VT, historical selection and discovery control."""
import csv
from datetime import date, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import os
import tempfile
from functools import lru_cache
from scipy.optimize import brentq

import numpy as np
from lean.ciclo07 import etf
from lean.multi03.core import save,sha

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-07'
LANES=['SWING-01','INTRADAY-01','SCALP-01','GOLD-M15-RETEST-01','PAC','PAC-B','SWING-TIER','SWING-TIER-ALL','GOLD-DIREZIONI']
PERIOD=('2020-01-01','2025-12-31')
TOL=1e-6


def load(p):
    data=p.read_bytes()
    return json.loads(gzip.decompress(data) if p.suffix=='.gz' else data)


def returns(nav):
    return np.diff(np.log(np.r_[1.,nav]))


def calendar_trace(paths,dates,field,initial,lo,hi):
    # Only zero-flow reference accounts. Forward-fill the last mark over native holidays.
    values=paths[field];local_dates=[str(d)[:10] for d in dates]
    if not values or len(values)!=len(local_dates) or local_dates!=sorted(set(local_dates)):
        raise ValueError('Invalid curve dates')
    mapped=dict(zip(local_dates,values));prior=initial;result=[]
    for i in range((hi-lo).days+1):
        d=str(lo+timedelta(days=i));prior=mapped.get(d,prior);result.append(prior)
    return np.array(result)/initial


def case_id(r):
    return '|'.join(map(str,[r['lane'],r.get('venue'),r['asset'],r['rule'],r['timeframe'],r['product']]))


def reference(r):
    return r['initial']==10000 and r['monthly']==0 and r['cost']=='base' and r.get('cap') in (None,.0025)


def orderings(rows):
    def top(values, score):
        return [v['global_id'] for v in sorted(values,key=score,reverse=True)]
    active=[r for r in rows if not r.get('is_passive') and r.get('year_gaps')]
    def stability(r):
        gaps=r['year_gaps'].values()
        return (sum(x>TOL for x in gaps),min(gaps),r['excess_pp'])
    return dict(net=top(rows,lambda r:r['cagr']),
                risk=top([r for r in rows if r['dd']<=.35],lambda r:r['cagr']),
                stability=top(active,stability),
                stable_profitable=top([r for r in active if r['cagr']>0 and r['excess_pp']>0
                                       and (r.get('stress_excess_pp') or 0)>0
                                       and (r.get('strict_excess_pp') is None or r['strict_excess_pp']>0)],stability))


@lru_cache(maxsize=1800)
def flow_years(start,end,flow_dates):
    first=date.fromisoformat(start);last=date.fromisoformat(end)
    return ((last-first).days+1)/365.25, np.array([(last-date.fromisoformat(d)).days+1 for d in flow_dates])/365.25


def flow_irr(r):
    years,remaining=flow_years(r['start'],r['end'],tuple(r['flow_dates']))
    if not r['final']>0:return None
    if not r['monthly']:return (r['final']/r['initial'])**(1/years)-1
    def balance(log_rate):
        return r['initial']*np.exp(log_rate*years)+r['monthly']*np.exp(log_rate*remaining).sum()-r['final']
    return float(np.expm1(brentq(balance,-100,30)))


def compare_scenarios(rows):
    def key(r):
        return tuple(r.get(k) for k in ('lane','venue','product','asset','rule','timeframe',
                                        'start','end','initial','monthly'))
    cases={(*key(r),r['cap'],r['cost']):r for r in rows}
    for r in rows:
        if not reference(r):continue
        options={'stress':(r['cap'],'stress')}
        if r['cap'] is not None:options['strict']=(.001,'stress')
        for name,(cap,tariff) in options.items():
            match=cases.get((*key(r),cap,tariff))
            r[name+'_excess_pp']=match['excess_pp'] if match else None
            r[name+'_cagr']=match['cagr'] if match else None
            r[name+'_id']=match['global_id'] if match else None


def select(excess,days,metadata,series):
    years=np.array([int(x[:4]) for x in days])
    compare=[k for k in excess if not metadata[k].get('is_passive') and not metadata[k].get('replica')]
    outcomes=[]
    for year in range(2022,2026):
        past=years<year;next_year=years==year
        scored=sorted(((float(excess[k][past].mean()),k) for k in compare if np.isfinite(excess[k][past]).all()),key=lambda x:(-x[0],x[1]))
        if not scored:continue
        _,winner=scored[0]
        idx=next_year.nonzero()[0]
        a,b=series[winner]
        r=a[idx[-1]]/a[idx[0]-1]-1;own=b[idx[-1]]/b[idx[0]-1]-1
        outcomes.append(dict(train_ends=f'{year-1}-12-31',year=year,selected=winner,alternatives=len(scored),
                             net=r,own=own,edge_pp=100*(r-own)))
    return outcomes


def inference(excess):
    unique={};lookup={}
    for k,v in excess.items():
        if not np.isfinite(v).all() or not np.any(np.abs(v)>1e-12):continue
        rounded=np.round(v,11);rounded[rounded==0]=0
        h=hashlib.sha256(rounded.astype('<f8').tobytes()).digest()
        if h not in unique:unique[h]=len(unique)
        lookup[k]=unique[h]
    if not unique:return {}
    matrix=np.zeros((len(next(iter(excess.values()))),len(unique)))
    for k,j in lookup.items():matrix[:,j]=excess[k]
    n=len(matrix);means=matrix.mean(axis=0);center=matrix-means
    length=20;N=999;blocks,residue=divmod(n,length)
    cs=np.vstack((np.zeros(len(unique)),np.cumsum(np.vstack((center,center[:length])),axis=0)))
    rng=np.random.default_rng(71029)
    maxima=np.empty(N)
    for i in range(N):
        ix=rng.integers(0,n,size=blocks+1);v=(cs[ix[:-1]+length]-cs[ix[:-1]]).sum(axis=0)
        if residue:v+=cs[ix[-1]+residue]-cs[ix[-1]]
        maxima[i]=(v/n).max()
    return dict(method='One-sided circular centered maximum, 20 calendar days, synchronized, seed 71029; matched own-product log excess. Descriptive post-selection history.',draws=N,distinct_contrasts=len(unique),named_contrasts=len(lookup),p_family={k:(1+int(np.sum(maxima>=means[j])))/(N+1) for k,j in lookup.items()})


def run(lanes=LANES):
    rows=[];all_traces={};inputs={};map_id={}
    for lane in lanes:
        f=OUT/lane/'accounts.json.gz';cur=OUT/lane/'curves.json.gz'
        inputs[lane]={'accounts':sha(f),'curves':sha(cur)}
        traces=load(cur)
        for row in load(f):
            r=dict(row);key=lane+'::'+r['id']
            if key in map_id:raise ValueError(('Repeated portfolio',key))
            r['global_id']=key;r['lane']=lane
            if lane in ('GOLD-M15-RETEST-01','GOLD-DIREZIONI'):r['replica']=r['venue']!='HistData-EU'
            elif r.get('venue') in ('Exness','HistDataMatched'):r['replica']=True
            r['xirr_uniform_basis']=flow_irr(r)
            r['reserve_usd']=next((r[k] for k in ('reserve','ending_reserve','terminal_reserve_usd') if r.get(k) is not None),None)
            if lane.startswith('SWING'):
                fields=('fees','spread','fx_cost','financing')
            else:
                fields=('fees','spread','slippage','combined_spread_impact','spread_slippage','financing')
            r['charges_usd']=sum(r.get(k) or 0. for k in fields)
            r['charges_per_fill_usd']=r['charges_usd']/r['orders'] if r['orders'] else None
            initial=r['initial'];cash=r['monthly'];flow=tuple(r['flow_dates'])
            if (len(flow)!=len(set(flow)) or not np.isclose(initial+len(flow)*cash,r['deposited'])):
                raise ValueError(('Flow count mismatch',key))
            vt=etf.account('VT','PAC',r['start'],r['end'],initial,cash,flow,r['cost'])
            r.update(vt_final=vt['final'],vt_cagr=vt['cagr'],profit_usd=r['final']-r['deposited'],
                     excess_usd=r['final']-r['own_final'],excess_pp=100*(r['cagr']-r['own_cagr']),
                     vt_excess_usd=r['final']-vt['final'],vt_excess_pp=100*(r['cagr']-vt['cagr']))
            n=r['daily']
            if n['positive']+n['negative']+n['zero']!=n['days'] or not np.isclose(n['net_usd'],r['profit_usd'],atol=.02):
                raise ValueError(('Daily reconciliation',key,n['net_usd'],r['profit_usd']))
            if r['id'] in traces:
                t=traces[r['id']]
                if not np.isclose(t['nav'][-1],r['final'],atol=.03) or not np.isclose(t['own_nav'][-1],r['own_final'],atol=.03):
                    raise ValueError(('Curve endpoint',key))
                all_traces[key]=t
            map_id[key]=r;rows.append(r)
    lo,hi=map(date.fromisoformat,PERIOD)
    days=[str(lo+timedelta(days=i)) for i in range((hi-lo).days+1)]
    years=np.array([int(d[:4]) for d in days]);excess={};series={}
    for k,t in all_traces.items():
        r=map_id[k]
        if (r['start'],r['end'])!=PERIOD or r['monthly']!=0:continue
        a,b=[calendar_trace(t,t['dates'],field,r['initial'],lo,hi) for field in ('nav','own_nav')]
        if min(a.min(),b.min())<=0:
            r['ruin_or_zero']=True;continue
        logdiff=returns(a)-returns(b)
        if reference(r):
            gaps={}
            for year in range(2020,2026):
                ix=np.flatnonzero(years==year);base=ix[0]-1
                gaps[str(year)]=100*((a[ix[-1]]/(a[base] if base>=0 else 1))-(b[ix[-1]]/(b[base] if base>=0 else 1)))
            r['year_gaps']=gaps
        if r['initial']==10000 and r['cost']=='base':excess[k]=logdiff;series[k]=(a,b)
    common=[r for r in rows if reference(r) and (r['start'],r['end'])==PERIOD and not r.get('replica')]
    compare_scenarios(rows)
    full=orderings(common)
    # Executability screen: crypto spot rules qualify only when re-sized at causal taker tiers.
    # Keep the original fixed-fee experiment visible in the full ranking.
    modeled=[r for r in common if not (r['asset'] in ('ETH','BTC') and not r['lane'].startswith('SWING-TIER'))]
    economical=orderings(modeled)
    idx={'period':list(PERIOD),'capital':10000,'monthly':0,'rankings':full,'execution_screen':economical,'sources':inputs,
         'campaigns':{lane:{'accounts':sum(r['lane']==lane for r in rows),'curve_count':sum(k.startswith(lane+'::') for k in all_traces)} for lane in lanes},
         'absent_reference_curves':[r['global_id'] for r in common if r['global_id'] not in all_traces]}
    if idx['absent_reference_curves']:raise ValueError(('Missing common reference curve',idx['absent_reference_curves'][:4]))
    chosen={r['global_id']:excess[r['global_id']] for r in common if r['global_id'] in excess}
    stat=inference(excess);walk=select(chosen,days,map_id,series)
    save(OUT/'inferenza.json.gz',stat);save(OUT/'walk-forward.json',walk);save(OUT/'indice.json',idx)
    cols=['lane','id','asset','product','venue','rule','timeframe','initial','monthly','start','end','cost','cap','deposited','final','profit_usd','twr','cagr','own_final','own_cagr','excess_usd','excess_pp','vt_final','vt_cagr','vt_excess_usd','vt_excess_pp','dd','fees','spread','slippage','spread_slippage','financing','orders','closed','exposure','peak_margin','realized_net','unrealized_net','combined_spread_impact','fx_cost','charges_usd','charges_per_fill_usd','reserve_usd','xirr_uniform_basis','turnover','mean_hold_days','stress_excess_pp','strict_excess_pp']
    daily_keys=sorted({k for r in rows for k in r['daily']})
    with tempfile.NamedTemporaryFile(mode='w',dir=OUT,newline='',delete=False) as file:
        w=csv.DictWriter(file,cols+daily_keys,lineterminator=chr(10));w.writeheader()
        for r in rows:
            data={key:r.get(key) for key in cols}
            if data['twr'] is None:
                n=(date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days+1
                data['twr']=(1+r['cagr'])**(n/365.25)-1
            w.writerow({**data,**{k:r['daily'].get(k) for k in daily_keys}})
    os.replace(file.name,OUT/'conti-e-profitti.csv')
    save(OUT/'conti.json.gz',rows)
    return rows,all_traces,idx


if __name__=='__main__':run()
