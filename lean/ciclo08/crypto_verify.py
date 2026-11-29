"""Independent journal accounting, quote/lot validation and raw spot book reconstruction."""
from bisect import bisect_right
from collections import deque
from datetime import date
from decimal import Decimal
from math import floor
from pathlib import Path
import csv
import gzip
import json
import time
import zipfile
import numpy as np
from .crypto_data import PUBLIC,PRIVATE,DAY,digest,store
from .crypto_engine import MIN,US,load_grid,fx_grid
from .crypto_run import cases,params,src_records,parse


def raw_quote(rec):
    """Reconstruct price levels from source without sharing native decoder code."""
    p=PRIVATE/rec['name'];day=rec['date']
    tape=np.memmap(PRIVATE/rec['path'],dtype='float64',mode='r').reshape(-1,24)
    # Take three full intervals after the archive's first minute boundary.
    start=int(tape[1,0]);stop=start+3*MIN
    quotes={}
    if rec['venue']=='Bybit':
        bids={};asks={}
        with zipfile.ZipFile(p) as z,z.open(z.namelist()[0]) as stream:
            last_id=None;ok=False
            for line in stream:
                m=json.loads(line);ts=m['ts']*1000
                if ts>=stop:break
                data=m['data'];u=data['u']
                if m['type']=='snapshot':bids.clear();asks.clear();ok=True
                elif u!=last_id+1:ok=False
                last_id=u
                if not ok:continue
                for side,levels in [(bids,data['b']),(asks,data['a'])]:
                    for key,size in levels:
                        price=Decimal(key)
                        if Decimal(size):side[price]=Decimal(size)
                        else:side.pop(price,None)
                if ts>=start and bids and asks:
                    b=max(bids);a=min(asks)
                    if b<a:quotes[ts]=(float(b),float(a),float(bids[b]),float(asks[a]))
    else:
        with gzip.open(p,'rt') as h:
            for m in csv.DictReader(h):
                ts=int(m['local_timestamp'])
                if ts>=stop:break
                if ts>=start:
                    q=tuple(float(m[k]) for k in ('bid_price','ask_price','bid_amount','ask_amount'))
                    if q[0]>0 and q[1]>q[0] and min(q[2:])>0:quotes[ts]=q
    results=0
    for s in range(start,stop,MIN):
        eligible=[(t,q) for t,q in quotes.items() if s<=t<s+MIN]
        fr=tape[tape[:,0]==s]
        if not eligible:
            if len(fr):raise ValueError('Invented minute')
            continue
        v=fr[0]
        for lag,col in ((1,12),(3,18)):
            samples=[(t,q) for t,q in eligible if s+lag*US<=t<=s+(lag+10)*US]
            if not samples:
                if v[col]:raise ValueError('Invented fill price')
                continue
            t,q=min(samples)
            if int(v[col])!=t or not np.allclose(v[col+1:col+5],q,rtol=0,atol=1e-9):
                raise ValueError(('Source mismatch',day,lag,t))
            results+=1
    return results


def audit(a,log,grid,fx,ins):
    bybit=a['venue']=='Bybit';stress=a['cost']=='stress'
    slip=.0004 if stress else .0001;cap=.02 if stress else .1;fxfee=(.005 if stress else .002) if bybit else 0.
    capital=a['initial'];cash=capital/(fx[0][1440]*(1+fxfee));qty=fees=total=0.;book=deque()
    chronology=0
    for t,side,n,price,charge,forex,endcash,endqty,reportrate in log:
        if t<=chronology:raise ValueError('Overlapping simultaneous orders')
        chronology=t
        while book and book[0][0]<t-30*DAY*US:total-=book.popleft()[1]
        rate=ins['rates'][bisect_right(ins['thresholds'],max(total,0.))-1]
        if abs(charge-n*price*rate)>1e-7:raise ValueError('Fee disagreement')
        if abs(n/ins['lot']-round(n/ins['lot']))>1e-5 or n<ins['min_qty'] or n*price<ins['min_notional']:raise ValueError('Invalid venue size')
        k=int((t-grid[0,0])//MIN);j=18 if stress else 12
        if t!=grid[k,j]:raise ValueError('Unused timestamp')
        b,ask,bsize,asize=grid[k,j+1:j+5];expected=ask*(1+slip) if side>0 else b*(1-slip)
        if abs(price-expected)>1e-7 or n>cap*(asize if side==1 else bsize)+1e-9:raise ValueError('Price or executable size')
        available=(cash/(price if bybit else price*(1+rate))) if side==1 else qty
        displayed=asize if side==1 else bsize
        sized=floor(min(available,cap*displayed)/ins['lot']+1e-11)*ins['lot']
        # At a rounding boundary tolerate a single floating-point representational ulp.
        if abs(sized-n)>max(1e-12,ins['lot']*1e-4):raise ValueError(('Prior cash/cap size',a['id'],sized,n))
        if abs(forex-fx[0][k])>1e-10:raise ValueError('Premature FX close')
        if side==1:
            qty+=n*(1-rate) if bybit else n
            cash-=n*price+(0 if bybit else charge)
        else:
            qty-=n;cash+=n*price-charge
        fees+=charge*forex
        if abs(cash-endcash)>1e-6 or abs(qty-endqty)>1e-10 or min(cash,qty)<-1e-7:raise ValueError('Cash mismatch')
        book.append((t,n*price));total+=n*price
    quote=grid[grid[:,1]>0][-1,8]
    # For our longest book, 21 days, every fill falls inside the 30-day window.
    reserve_fee=ins['rates'][bisect_right(ins['thresholds'],max(total,0.))-1]
    q=floor(qty/ins['lot']+1e-11)*ins['lot']
    if q*quote<ins['min_notional'] or q<ins['min_qty']:q=0.
    final=(cash+q*quote*(1-slip)*(1-reserve_fee))*fx[1][-1]*(1-fxfee)
    diff=abs(final-a['final'])
    if diff>1e-5 or abs(fees-a['fees'])>1e-6 or a['closed']>a['orders']:raise ValueError((a['id'],diff,fees-a['fees']))
    return diff


def main():
    cases_checked=orders=0;worst=0.
    results={x['id']:x for x in parse(PUBLIC/'accounts.json.gz')}
    for c in cases():
        venue,asset,left,right,sample=c
        name='-'.join(map(str,c));folder=PRIVATE/'runs'
        if not (folder/(name+'.json')).exists():continue
        grid=load_grid(src_records(*c[:4]),left,right);fx=fx_grid(grid,venue);ins=params(asset,venue)
        for suffix in ('-ledgers','-disloc-ledgers'):
            logs=parse(folder/(name+suffix+'.json.gz'))
            for key,v in logs.items():
                worst=max(worst,audit(results[key],v,grid,fx,ins));orders+=len(v);cases_checked+=1
    if cases_checked!=len(results):raise ValueError('Missing portfolio')
    src=json.loads((PUBLIC/'qualita.json').read_bytes())
    sub=[r for r in src if r.get('minute_rows',0)>3 and r['date'] in ('2025-08-01','2026-02-01')]
    checks=[{'venue':r['venue'],'asset':r['asset'],'day':r['date'],'BBO_time_price_size':raw_quote(r)} for r in sub]
    store(PUBLIC/'verifica.json',dict(independent_accounts=cases_checked,independent_orders=orders,max_terminal_usd_delta=worst,
        native_sample_checks=checks,shared_inputs='Primary proposed-entry signals, normalized minute BBO snapshots for full-account audit, spot specifications and exchange pricing assumptions. Independent raw JSON/CSV reconstruction additionally verifies both sides, timestamps and sizes on two dates for both instruments/sources.',
        shared_limit='Neither source nor independent ledger proves fills by a broker. Native Bybit archive is exchange publication time, Tardis Kraken uses collector receipt time. The displayed proportion may cancel before hypothetical matching.'))


if __name__=='__main__':
    while not (PUBLIC/'esecuzione-disloc.json').exists():time.sleep(1)
    main()
