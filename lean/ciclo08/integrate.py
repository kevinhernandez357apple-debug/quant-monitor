"""Unify separate USD wallets, closed trade expectancy and family-wise exploratory tests."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
import csv
import gzip
import json
import os
import tempfile

import numpy as np
from lean.multi03.core import sha,save
from lean.ciclo07 import etf

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-08'
LANES=('OTC','EVENTI','CRYPTO','SWING','ORO-SWING')
EPOCH=date(1970,1,1).toordinal()
TRIALS=9999
HISTORY=174


def load(p):
    if p.suffix=='.gz':
        with gzip.open(p,'rt') as f:return json.load(f)
    return json.loads(p.read_bytes())


def write_csv(path,rows):
    rows=list(rows)
    if not rows:raise ValueError('Empty table')
    names=list(dict.fromkeys(key for r in rows for key in r))
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,newline='') as f:
        writer=csv.DictWriter(f,fieldnames=names,lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    os.replace(f.name,path)


@lru_cache(maxsize=256)
def groups(ds):
    ordinals=np.array([date.fromisoformat(d).toordinal()-EPOCH for d in ds],dtype=int)
    if np.any(np.diff(ordinals)<=0):raise ValueError('Unordered curve')
    return np.unique(ordinals//14,return_inverse=True)


def chunk(dates,nav,own,initial):
    block,indices=groups(tuple(dates))
    pnl=np.diff(nav,prepend=initial)/initial
    passive=np.diff(own,prepend=initial)/initial
    return (block,np.bincount(indices),np.bincount(indices,weights=pnl),np.bincount(indices,weights=pnl-passive))


def holm(pvalues):
    ordered=sorted(pvalues,key=pvalues.get);m=len(ordered);prior=0.;output={}
    for j,k in enumerate(ordered):
        prior=max(prior,min(1.,(m-j)*pvalues[k]));output[k]=prior
    return output


def inference(evidence,rows):
    """Fortnight-cluster sign bootstrap. Same signs across wallets evaluated on the same dates."""
    if not evidence:raise ValueError('No evidence')
    rng=np.random.default_rng(80511)
    valid={k:v for k,v in evidence.items() if len(v[0])>=24}
    first=min(min(x[0]) for x in valid.values());last=max(max(x[0]) for x in valid.values())
    signs=rng.choice([-1.,1.],(TRIALS,last-first+1))
    result={};lookup={r['key']:r for r in rows}
    for k,(blocks,n,cash,edge) in valid.items():
        vals={}
        for category,v in [('cash',cash),('passivo',edge)]:
            observed=sum(v)
            if observed<=1e-12:p=1.
            else:
                residual=v-n*(observed/sum(n))
                sims=signs[:,blocks-first]@residual
                p=(1+int((sims>=observed-1e-12).sum()))/(1+TRIALS)
            vals[category]=p
        result[k]=dict(**vals,congiunta=max(vals.values()),blocchi=len(blocks))
    # Include short or unavailable paths and no-trade books conservatively as p=1.
    active=[r for r in rows if not r['is_control']]
    adjusted=holm({r['key']:result.get(r['key'],{}).get('congiunta',1.) for r in active})
    for k,t in result.items():
        t['holm']=adjusted[k]
        t['bonferroni_con_ricerca_precedente']=min(1.,(len(active)+HISTORY)*t['congiunta'])
        lookup[k]['p_congiunta']=t['congiunta'];lookup[k]['p_holm']=t['holm']
    return dict(tested=len(result),active_accounts=len(active),additional_earlier_contrasts_at_least=HISTORY,draws=TRIALS,
                excluded_short=len(evidence)-len(valid),absent_curves_or_blocks=len(active)-len(evidence),
                min_adjusted=min(adjusted.values()),estimates=result)


def export_parts(lane):
    folder=OUT/lane
    for f in sorted(folder.glob('*accounts.json.gz')):
        prefix=f.name[:-len('accounts.json.gz')]
        cur=folder/(prefix+'curves.json.gz')
        if not cur.exists():raise FileNotFoundError(cur)
        yield prefix or 'principale',f,cur


@lru_cache(maxsize=256)
def global_passive(start,end,initial,cost):
    # Use only the dividend-checked horizon of the frozen cash equity engine.
    if start<'2017-01-01' or end>'2026-09-30':return None
    scenario='base' if cost=='base' else 'stress'
    wallet=etf.account('VT','PAC',start,end,initial,0,(),scenario)
    return wallet['final']


def run():
    rows=[];evidence={};inputs={};maxgap=0.;nr_curves=0
    study=load(OUT/'protocollo.json')
    assert study['base']=='cac73dff185910b7a40d9ff5540b935deb585192'
    crypto_cost_file=OUT/'CRYPTO/costi-regimi.json.gz'
    crypto_cost=load(crypto_cost_file)
    inputs[str(crypto_cost_file.relative_to(OUT))]=sha(crypto_cost_file)
    vt_protocol=ROOT/'risultati/CICLO-07/PAC/protocollo.json'
    for filename,value in load(vt_protocol)['files'].items():
        if filename in ('etf-VT-yahoo.raw','vt-hist','vt-vanguard'):
            raw=etf.BLOBS/filename if (etf.BLOBS/filename).is_file() else etf.PRIVATE/filename
            if sha(raw)!=value:raise ValueError(('VT source drift',filename))
    inputs['../CICLO-07/PAC/protocollo.json']=sha(vt_protocol)
    for lane in LANES:
        for version,af,cf in export_parts(lane):
            inputs[str(af.relative_to(OUT))]=sha(af);inputs[str(cf.relative_to(OUT))]=sha(cf)
            curves=load(cf);nr_curves+=len(curves)
            for x in load(af):
                r=x.copy();key='::'.join([lane,version,r['id']]);r.update(key=key,lane=lane,version=version)
                r['is_control']=bool(r.get('is_control') or r.get('control') or r.get('is_passive') or r['rule'] in ('CASH','PAC','PLACEBO-7D'))
                net=r['final']-r['initial'];r['netto_usd']=net;r['excess_own_usd']=r['final']-r['own_final']
                r['cash_final']=r['initial'];r['total_return_pct']=100*net/r['initial']
                if r['positive_days']+r['negative_days']+r['zero_days']!=r['days']:raise ValueError(('sedute',key))
                real=r.get('realized');open_pnl=r.get('unrealized')
                if real is not None and open_pnl is not None:
                    gap=abs(net-real-open_pnl);maxgap=max(maxgap,gap)
                    if gap>.011:raise ValueError(('cash identity',key,gap))
                r['closed_day']=r['closed']/r['days'];r['closed_week']=r['closed']/r['weeks']
                r['standard_week_trades']=r['closed_day']*(7 if r['asset'] in ('BTC','ETH') else 5) if r['days']>=7 else None
                r['primary_contract']=lane!='SWING' or r['asset'] not in ('BTC','ETH') or version=='minimi-'
                if lane=='CRYPTO' and r['id'] in crypto_cost:
                    for regime,costs in crypto_cost[r['id']].items():
                        if regime in r['regimes']:r['regimes'][regime].update(costs)
                r['vt_final']=global_passive(r['start'],r['end'],r['initial'],r['cost'])
                r['excess_vt_usd']=r['final']-r['vt_final'] if r['vt_final'] is not None else None
                r['positive_pct']=100*r['positive_days']/r['days']
                r['net_per_trade']=r['mean_trade']
                if not r['closed'] and r['mean_trade'] not in (None,0):raise ValueError(('no closed trade',key))
                r['positive_expectancy_observed']=bool(r['closed'] and r['mean_trade'] is not None and r['mean_trade']>0)
                r['beats_both']=net>1e-7 and r['excess_own_usd']>1e-7
                if r['id'] in curves:
                    c=curves[r['id']];ds=c['dates'];n=np.asarray(c['nav']);p=np.asarray(c['own_nav'])
                    if len(ds)!=len(n) or len(ds)!=len(p) or abs(n[-1]-r['final'])>.015 or abs(p[-1]-r['own_final'])>.015:
                        raise ValueError(('Curve',key))
                    if not r['is_control']:evidence[key]=chunk(ds,n,p,r['initial'])
                rows.append(r)
    if len(set(r['key'] for r in rows))!=len(rows):raise ValueError('Duplicate scenario')
    # Swing lane also provides independently aggregated native mark-to-market blocks for books without a public chart.
    extra=OUT/'SWING/blocchi14.json.gz'
    if extra.is_file():
        attach_swing_blocks(extra,rows,evidence);inputs[str(extra.relative_to(OUT))]=sha(extra)
    tests=inference(evidence,rows)
    save(OUT/'inferenza.json.gz',tests)
    save(OUT/'conti.json.gz',rows)
    cols='key lane version asset product venue rule tf start end initial cost cap cash_final own_final vt_final excess_vt_usd final netto_usd excess_own_usd total_return_pct cagr own_cagr dd closed orders days weeks closed_day closed_week standard_week_trades positive_days negative_days zero_days positive_pct mean_day mean_win_day mean_loss_day net_per_trade worst_day exposure fees spread slippage financing fx_cost conversion_costs charges realized unrealized duration_days mean_hold_days mean_duration_minutes primary_contract primary_cap positive_expectancy_observed beats_both is_control p_congiunta p_holm'.split()
    write_csv(OUT/'tabella-conti.csv',({k:r.get(k) for k in cols} for r in rows))
    states=[]
    for r in rows:
        for name,v in r['regimes'].items():
            if not isinstance(v,dict):continue
            states.append(dict(key=r['key'],lane=r['lane'],asset=r['asset'],rule=r['rule'],initial=r['initial'],regime=name,**v))
    write_csv(OUT/'regimi.csv',states)
    index=dict(study=study['id'],files=inputs,accounts=len(rows),curves=nr_curves,
      active_accounts=tests['active_accounts'],testable=tests['tested'],min_adjusted=tests['min_adjusted'],max_cash_gap_usd=maxgap,
      counts={l:sum(r['lane']==l for r in rows) for l in LANES})
    save(OUT/'indice.json',index)
    return rows,index


def attach_swing_blocks(file,rows,evidence):
    # A supplied table must match an independently differenced curve wherever available.
    supplement=load(file)
    columns=supplement['columns']
    selected=[columns.index(name) for name in ('block_14d_since_unix_epoch','calendar_days','sum_pnl_over_initial','own_sum_pnl_over_initial')]
    blocks=supplement['rows']
    by_id={r['id']:r for r in rows if r['lane']=='SWING'}
    for k,b in blocks.items():
        r=by_id[k]
        if r['is_control']:continue
        ids,n,active,own=np.asarray(b).T[selected]
        data=(ids.astype(int),n,active,active-own)
        if abs(sum(active)*r['initial']-r['netto_usd'])>.02:raise ValueError(('block terminal',k))
        if abs(sum(own)*r['initial']+r['initial']-r['own_final'])>.02:raise ValueError(('block PAC',k))
        if r['key'] in evidence:
            if not all(np.allclose(a,v,rtol=1e-7,atol=1e-9) for a,v in zip(evidence[r['key']],data)):
                raise ValueError(('cross calculation of fortnight blocks',k))
        else:evidence[r['key']]=data


if __name__=='__main__':run()
