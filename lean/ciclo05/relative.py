"""Monthly cross-sectional spot sleeves, with an absolute-momentum and passive control."""
from bisect import bisect_left
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np
from lean.multi03.core import DATA, Market, SPECS, file_for, sha

PEERS = {'BTC':'ETH','ETH':'BTC','SP500':'NASDAQ100','NASDAQ100':'SP500'}
PERIODS = [(date(2017,1,1),date(2026,9,30)),(date(2020,1,1),date(2026,9,30))]


def source(asset, venue):
    if venue == 'PRIMARY':
        return file_for(asset)
    return DATA/'venues'/venue/(asset+'.csv')


def input_set():
    inputs={'PRIMARY/'+a:sha(file_for(a)) for a in (*PEERS,'GLOBAL')}
    for venue in ('KRAKEN','BITSTAMP'):
        for asset in ('BTC','ETH'):
            inputs[venue+'/'+asset]=sha(source(asset,venue))
    return inputs


@lru_cache(maxsize=24)
def market(asset, venue='PRIMARY'):
    return Market(asset,source(asset,venue))


def construct(asset, venue, freq='monthly'):
    trade=market(asset,venue)
    other=market(PEERS[asset],venue)
    close=dict(zip(trade.dates,trade.series.prices))
    peer=dict(zip(other.dates,other.series.prices))
    synchronous=sorted(close.keys() & peer.keys())
    relative=np.zeros(len(trade.dates))
    absolute=np.zeros(len(relative))
    first=None
    previous_key=None
    r=s=0.
    for i,d in enumerate(trade.dates):
        key=(d.year,d.month) if freq=='monthly' else (d.year,(d.month-1)//3)
        if key != previous_key:
            # Most recent mutually observed date strictly before today's native bar.
            j=bisect_left(synchronous,d)-1
            if j>=252:
                k,z=synchronous[j-252],synchronous[j]
                own=close[z]/close[k]
                rival=peer[z]/peer[k]
                r=float(own>rival)
                s=float(own>1)
                first=first or d
            previous_key=key
        relative[i]=r
        absolute[i]=s
    if first is None:
        raise ValueError('No full common lookback')
    for name,w in [('REL',relative),('ABS',absolute)]:
        # Executable target has already been delayed through the prior close.
        trade.weights[name]=w[trade.lookup]
        trade.starts[name]=first
    return trade,first


def binary_ledger(m, rule, lo, hi, cost, contribution):
    """Independent all-in/flat self-financing account; reconcile the dated units of NAV."""
    bp,fixed=SPECS['tariffs'][cost][m.asset]
    fee=bp/10000
    cash=10000.
    units=0.
    created_units=10000.
    prev_nav=10000.
    requested=None
    waiting=True
    began=None
    durations=[]
    fills=[];daily=[]
    targets=m.weights[rule]
    d=lo
    while d<=hi:
        i=min((d-m.first).days,len(m.prices)-1)
        observed=d<=m.last and m.native[i]
        px=m.prices[i]
        flow=contribution if d!=lo and d.day==1 else 0.
        if flow:
            cash+=flow
            created_units*=1+flow/prev_nav
            waiting=True
        w=targets[i]
        if observed and (waiting or w!=requested):
            if w==1 and cash>fixed:
                value=(cash-fixed)/(1+fee)
                if value>max(fixed,1e-7):
                    if not units:began=d
                    units+=value/px
                    fills.append([str(d),float(value/px),float(px),float(fixed+value*fee)])
                    cash=0.
            elif not w and units*px>max(fixed,1e-7):
                value=units*px
                charge=fixed+value*fee
                cash+=value-charge
                fills.append([str(d),float(-units),float(px),float(charge)])
                units=0.;durations.append((d-began).days);began=None
            requested=w
            waiting=False
        prev_nav=cash+max(0.,units*px*(1-fee)-fixed)
        daily.append(prev_nav/created_units)
        d+=timedelta(days=1)
    return fills,durations,daily


def evaluate(freq):
    vt=market('GLOBAL')
    rows=[];logs={};curves={}
    for asset in PEERS:
        venues=('PRIMARY','KRAKEN','BITSTAMP') if asset in ('ETH','BTC') else ('PRIMARY',)
        for venue in venues:
            m,ready=construct(asset,venue,freq)
            max_end=min(m.last,market(PEERS[asset],venue).last,vt.last)
            maximum=(max(ready,vt.first),max_end)
            paired=(date(2018,9,1),min(date(2026,9,30),max_end))
            ranges=sorted(set([maximum,paired]+[p for p in PERIODS if p[0]>=ready and p[1]<=max_end]))
            for lo,hi in ranges:
                if lo<ready or hi<=lo:continue
                for cost in ('base','stress'):
                    for money in (0,500):
                        books={}
                        for rule in ('REL','ABS','PAC'):
                            main=m.account(rule,lo,hi,cost,money)
                            fills,durations,path=binary_ledger(m,rule,lo,hi,cost,money)
                            _,unit,_=m.account(rule,lo,hi,cost,money,trace=True)
                            gap=float(np.max(np.abs(np.array(path)-unit)))
                            if len(fills)!=main['orders'] or gap>max(1e-9,abs(unit[-1])*1e-9):
                                raise AssertionError((asset,venue,rule,cost,money,gap,len(fills),main['orders']))
                            key='|'.join(map(str,(asset,venue,rule,lo,hi,cost,money)))
                            books[rule]=dict(**main,complete=len(durations),mean_days=float(np.mean(durations)) if durations else None,check_unit_error=gap)
                            logs[key]=fills
                            if (lo,hi) in PERIODS and venue=='PRIMARY' and not money and cost=='base':
                                curves[key]=path
                        rows.append(dict(asset=asset,venue=venue,period=[str(lo),str(hi)],cost=cost,deposit=money,
                                    books=books,vt=vt.account('PAC',lo,hi,cost,money)))
    return rows,logs,curves
