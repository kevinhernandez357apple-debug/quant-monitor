"""Limiti simultanei del vantaggio log mensile contro due PAC, dai soli NAV pubblici."""
import argparse
import calendar
from datetime import date
import hashlib
import json
from pathlib import Path

import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def returns(acc, dates, deposit):
    nav=acc['monthly_nav']
    if sorted(nav)!=dates:
        raise ValueError('Date mensili incomplete o diverse fra i conti')
    end=np.array([nav[d] for d in dates],dtype=float)
    prev=np.r_[acc['initial'],end[:-1]+deposit]
    if not np.all(np.isfinite(end)) or min(end)<=0 or acc['deposited']!=acc['initial']+(len(dates)-1)*deposit:
        raise ValueError('NAV o apporto non riconciliati')
    series=np.log(end/prev)
    err=abs(np.expm1(series.sum())-acc['twr'])
    for start in range(0,len(dates),12):
        yr=dates[start][:4]
        err=max(err,abs(np.expm1(series[start:start+12].sum())-acc['years'][yr]))
    return series,float(err)


def matrix(folder,p):
    months=[date(y,m,calendar.monthrange(y,m)[1]).isoformat() for y in range(2023,2026) for m in range(1,13)]
    fingerprints,items,observed,checks=[],[],[],[]
    eligible=[]
    for path in sorted((folder/'batches').glob('*.json')):
        data=path.read_bytes();batch=json.loads(data)
        fingerprints.append({'file':path.name,'sha256':digest(data)})
        for row in batch['configs']:
            window=row['scenarios'][p['case']]['holdout']
            if row['windows']['holdout']!=p['window']:
                raise ValueError('Periodo diverso dalla preregistrazione')
            if window['beats_both']:
                eligible.append(row['id'])
            products={}
            for name in ('strategy',*p['comparators']):
                products[name],e=returns(window[name],months,500)
                checks.append(e)
            for name in p['comparators']:
                items.append((row['id'],name));observed.append(products['strategy']-products[name])
    if len(set(items))!=len(items) or len(items)!=p['comparisons'] or max(checks)>1e-8:
        raise ValueError('Dimensioni o riconciliazione dei TWR')
    return np.column_stack(observed),items,fingerprints,max(checks),sorted(eligible)


def bootstrap(y,block,draws,seed):
    n,k=y.shape
    if n%block:raise ValueError('La lunghezza dei blocchi deve dividere 36')
    rng=np.random.Generator(np.random.PCG64(seed))
    starts=rng.integers(0,n,size=(draws,n//block))
    within=np.arange(block)
    samples=((starts[:,:,None]+within)%n).reshape(draws,n)
    # Implementazione principale per somma dei blocchi circolari.
    means=y.mean(axis=0)
    centered=y-means
    block_sums=centered[(np.arange(n)[:,None]+within)%n].sum(axis=1)
    maximum=block_sums[starts].sum(axis=1).max(axis=1)/n
    # Replica espressa come pesi di ciascun mese: massimi ricostruiti per tutte le repliche.
    weights=np.zeros((draws,n),dtype='i8')
    np.add.at(weights,(np.arange(draws)[:,None],samples),1)
    independent=(weights@y/n-means).max(axis=1)
    err=float(np.max(abs(maximum-independent)))
    if err>1e-12:raise ValueError('Le due implementazioni del bootstrap divergono')
    q=float(np.quantile(maximum,.95,method='higher'))
    return means,means-q,q,err,digest(samples.astype('>u2').tobytes())


def compute(folder):
    prereg=folder/'statistica/prereg.json'
    p=json.loads(prereg.read_bytes())
    y,items,fps,twr,focus=matrix(folder,p)
    results={}
    for length in p['lengths']:
        mean,lb,q,err,indices=bootstrap(y,length,p['B'],p['seed'])
        rows={}
        for i,(rule,benchmark) in enumerate(items):
            rows.setdefault(rule,{})[benchmark]=dict(mean_log_month=float(mean[i]),lower_log_month=float(lb[i]),
                mean_relative_annual=float(np.expm1(mean[i]*12)),lower_relative_annual=float(np.expm1(lb[i]*12)))
        wins={k:sum(record[k]['lower_log_month']>0 for record in rows.values()) for k in p['comparators']}
        wins['both']=sum(all(record[k]['lower_log_month']>0 for k in p['comparators']) for record in rows.values())
        results[str(length)]={'simultaneous_margin_log_month':q,'positive_lower_limits':wins,
            'max_abs_replicate_difference':err,'resampled_month_indices_sha256':indices,'rules':rows}
    return dict(prereg_sha256=digest(prereg.read_bytes()),code_sha256=digest(Path(__file__).read_bytes()),
                numpy=np.__version__,data_fingerprints=fps,rule_count=len(items)//2,
                paired_comparisons=len(items),months=len(y),max_abs_return_reconciliation=twr,
                focus_winners_on_terminal_nav=focus,blocks=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    data=compute(args.root)
    output=(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
    if args.output:
        args.output.write_bytes(output)
    else:
        print(output.decode(),end='')
