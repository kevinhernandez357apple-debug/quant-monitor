"""Run the preregistered swing grid and record complete orders and time-weighted equity."""
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from functools import lru_cache

import numpy as np

from lean.multi03.core import Market, file_for, save
from .engine import COST, PRIVATE, RULES, WARM, book, create_signals, native, time_index
from .inputs import DAY, EPOCH, OUT, digest, load_market, utc_day

SPECS=json.loads((OUT/'protocollo.json').read_text())
COMMON=(date(2017,1,1),date(2026,9,30))
COVER=(date(2020,1,1),COMMON[1])
RECENT=(date(2024,1,1),date(2025,12,31))

@lru_cache(maxsize=2048)
def vt(left,right,tariff,dep):
    return vt_market().account('PAC',left,right,tariff,dep)

@lru_cache
def vt_market():
    f=file_for('GLOBAL')
    if digest(f)!=SPECS['vt_sha256']:raise ValueError('VT snapshot changed')
    return Market('GLOBAL',f)


def compare(b,p,left,right):
    full=[str(y) for y in range(left.year,right.year+1) if left<=date(y,1,1) and date(y,12,31)<=right]
    delta={y:100*(b['annual'][y]-p['annual'][y]) for y in full}
    return dict(cagr=p['cagr'],dd=p['dd'],final=p['final'],excess_pp=100*(b['cagr']-p['cagr']),
                annual_win=sum(v>1e-8 for v in delta.values()),annual_loss=sum(v< -1e-8 for v in delta.values()),
                annual_tie=sum(abs(v)<=1e-8 for v in delta.values()),worst_annual_excess_pp=min(delta.values(),default=None),
                every_year=bool(delta) and all(v>1e-8 for v in delta.values()))


def ranges(asset,first,last):
    windows={'common':COMMON,'perpetual-common':COVER,'2024-25':RECENT,'native':(first,last)}
    edges=([date(2012,11,28),date(2016,7,9),date(2020,5,11),date(2024,4,20)] if asset=='BTC'
           else [date(2015,7,30),date(2022,9,15)])
    for i,start in enumerate(edges):
        end=edges[i+1]-timedelta(days=1) if i+1<len(edges) else last
        l,h=max(first,start),min(last,end)
        if l<h:
            label=('halving-' if asset=='BTC' else 'eth-phase-')+str(start)
            if l!=start or i+1==len(edges):label+='-partial'
            windows[label]=(l,h)
    return windows


def native_start(b,rule,lag):
    n=0 if rule=='PAC' else WARM[rule]-1+lag
    # Calendar-level comparisons use complete UTC days from the first tradable day.
    ts=int(b[n,0])
    if rule=='PAC' and n==0:ts=int(b[1,0]) # first capacity observation must exist
    day=utc_day(ts)
    return day if ts % DAY==0 else day+timedelta(days=1)


def main():
    native()
    anchor=datetime.now(timezone.utc).isoformat()
    commit=json.loads((OUT/'pre-esecuzione.json').read_text())
    files=commit['sha256']
    from pathlib import Path
    root=Path(__file__).resolve().parents[2]
    for f,sha in files.items():
        if digest(root/f)!=sha:raise ValueError('Snapshot changed: '+f)
    days=COMMON[1]-COMMON[0]
    eqs=dict(dates=[str(COMMON[0]+timedelta(days=i)) for i in range(days.days+1)],nav_unit={})
    all_rows=[];ledger_meta=[];signals_meta={};duplicates={}
    for asset in ('BTC','ETH'):
        for tf in ('D1','H4'):
            bars,hashes=load_market(asset,tf)
            if hashes!=SPECS['markets'][asset+'/'+tf]['sha256']:raise ValueError('Historical prices changed')
            signals=create_signals(bars);last=utc_day(bars[-1,0])
            flags={key:hashlib.sha256(w.astype('<f8').tobytes()).hexdigest() for key,w in signals.items()}
            signals_meta[asset+'/'+tf]=flags
            duplicates[asset+'/'+tf]=[(a,b) for i,a in enumerate(signals) for b in list(signals)[i+1:] if flags[a]==flags[b]]
            ld={};memo={}
            def account(rule,l,h,t,d,delay,detail=False):
                key=(rule,l,h,t,d,delay if rule!='PAC' else 0)
                if key not in memo or detail:
                    v,idx,ledger=book(asset,bars,signals,rule,l,h,COST[t],d,delay)
                    memo[key]=v
                    if detail:
                        name='/'.join(map(str,(rule,l,h,t,d,delay)))
                        ld[name]=ledger.tolist()
                        if (l,h)==COMMON and t=='base' and d==0 and delay==2:
                            eqs['nav_unit'][asset+'/'+tf+'/'+rule]=idx.tolist()
                return memo[key]
            for rule in ('PAC',*RULES):
                parent=SPECS['rules'][rule]['parent'] if rule!='PAC' else 'PAC'
                for delay in ([2] if rule=='PAC' else [2,3]):
                    # Maximum period shared with the direct parent following full warm-up.
                    start=max(native_start(bars,r,delay) for r in (rule,parent))
                    for tag,(left,right) in ranges(asset,start,last).items():
                        for tariff in COST:
                            for dep in (0,500):
                                b=account(rule,left,right,tariff,dep,delay,detail=True)
                                p=account('PAC',left,right,tariff,dep,delay)
                                ref=account(parent,left,right,tariff,dep,delay)
                                v=vt(left,right,tariff,dep)
                                all_rows.append(dict(asset=asset,timeframe=tf,rule=rule,period=tag,start=str(left),end=str(right),
                                     cost=tariff,deposit=dep,delay=delay,metrics=b,own=compare(b,p,left,right),parent_id=parent,
                                     parent=compare(b,ref,left,right),vt=compare(b,dict(v,annual=v['years']),left,right)))
            folder=PRIVATE/'ledgers';folder.mkdir(parents=True,exist_ok=True)
            path=folder/(asset+'-'+tf+'.json.gz')
            save(path,dict(columns=['timestamp','signed_quantity','cash_after','quantity_after','cost','target'],books=ld))
            ledger_meta.append(dict(asset=asset,timeframe=tf,books=len(ld),fills=sum(map(len,ld.values())),
                                    uncompressed_books_sha256=hashlib.sha256(json.dumps(ld,separators=(',',':')).encode()).hexdigest(),
                                    ledger_sha256=digest(path),file=path.name))
            print(asset,tf,len(ld),'books',flush=True)
    save(OUT/'conti.json.gz',all_rows)
    save(OUT/'daily-common.json.gz',eqs)
    save(OUT/'esecuzione.json',dict(started=anchor,completed=datetime.now(timezone.utc).isoformat(),
         prereg_sha256=digest(OUT/'protocollo.json'),implementation=digest(OUT/'pre-esecuzione.json'),
         book_count=len(all_rows),ledger=ledger_meta,signals=signals_meta,identical=duplicates))
if __name__=='__main__':main()
