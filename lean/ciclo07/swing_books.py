"""Unlevered spot and exchange-traded product accounting with USD P&L decomposition."""
from collections import defaultdict
import csv, ctypes, json, subprocess
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
import numpy as np
from .swing_data import OUT, CACHE, BLOBS, digest, raw_etf,dividends

DAY=86400;EPOCH=date(1970,1,1)


@lru_cache
def native():
    src=Path(__file__).with_name('swing_wallet.cpp');so=CACHE/('wallet-'+digest(src)[:16]+'.so')
    if not so.exists():
        import os
        tmp=so.with_suffix('.'+str(os.getpid())+'.so')
        subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC',str(src),'-o',str(tmp)],check=True);tmp.replace(so)
    fn=ctypes.CDLL(str(so)).simulate
    ar=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    ai=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    fn.argtypes=[ar,ar,ai,ar,ar]+[ctypes.c_int]*4+[ctypes.c_double]*5+[ctypes.c_int]+[ar]*4+[ctypes.c_int]
    fn.restype=ctypes.c_int;return fn


def crypto(a,minute,bars,starts,weights,lo,hi,initial,flow,cap,cost,capture):
    nf=len(flow);start=(lo-EPOCH).days;first=np.searchsorted(bars[:,0],start*DAY)
    end=np.searchsorted(bars[:,0],((hi-EPOCH).days+1)*DAY)
    if first<128:raise ValueError('warm-up')
    daily=np.zeros((nf,14));totals=np.zeros(10);closed=np.zeros(end-first+1)
    fee,impact=(.004,.001) if cost=='base' else (.008,.0025)
    count=100000 if capture else 0
    while True:
        logs=np.empty((max(1,count),7))
        rc=native()(minute,bars,starts,weights,flow,first,end,start,nf,initial,.01 if a=='ETH' else .001,
            cap,fee,impact,int(cost=='stress'),daily,totals,closed,logs,count)
        if rc!=5:break
        count=int(totals[1])+1
    if rc:raise ValueError(('M1 account error',a,rc,lo,hi))
    num,trades,duration,clip,reject,worst,canceled,signals,pending,notional=totals
    row=dict(orders=int(trades),closed=int(num),mean_hold_days=duration/DAY/num if num else None,
        clip_minutes=int(clip),skipped_child_minutes=int(reject),max_cap=worst,canceled=int(canceled),target_changes=int(signals),
        pending=bool(pending),turnover=notional,fees=daily[-1,7],spread=daily[-1,8],slippage=daily[-1,9],
        financing=0.,reserve=daily[-1,11],within_dd_upper=daily[-1,12],peak_margin=0.)
    return row,daily,closed[:int(num)],logs[:int(trades)] if capture else None


@lru_cache
def equity_data(a):
    bars,raw=raw_etf(a);events=dividends(a)[0]
    return bars,events


@lru_cache
def euro():
    with (BLOBS/'ecb-USD.raw').open() as f:
        rows=[(date.fromisoformat(r['TIME_PERIOD']),float(r['OBS_VALUE'])) for r in csv.DictReader(f) if r['OBS_VALUE']]
    rates=dict(rows);return rates


def equity(a,bars,weights,lo,hi,initial,flow,cost,capture):
    events=equity_data(a)[1];gold=a=='GOLD_ETC'
    fees={'QQQ':(.0003,1.),'VT':(.0003,1.),'SPY':(.0002,1.),'GOLD_ETC':(.0008,4.)}
    pct,flat=fees[a];mul=1 if cost=='base' else 2;pct*=mul;flat*=mul
    conversion=(.001 if cost=='base' else .0025) if gold else 0.
    fee=pct+conversion; n=len(flow)
    days={int(t)//DAY:i for i,t in enumerate(bars[:,0])};t0=(lo-EPOCH).days
    before=np.searchsorted(bars[:,0],t0*DAY)-1
    last_local=bars[before,4]
    fx=euro() if gold else {};prev_fx=next((fx[d] for d in (lo-timedelta(days=i) for i in range(1,12)) if d in fx),1.)
    initial_cash=cash=units=float(initial);qty=0;basis=0.;realized=0.;fees_paid=fx_paid=custody=turnover=0.
    due=defaultdict(float);claims=liability=0.;before_nav=initial_cash;prev=None;pending_flow=False
    peak=1.;intradd=0.;trips=[];closed=[];cycle=None;count=0;acc=0.;logs=[];day=np.zeros((n,14))
    for j in range(n):
        d=lo+timedelta(days=j);i=days.get(t0+j);flow_now=flow[j]
        if flow_now:units+=flow_now/(before_nav/units);cash+=flow_now;pending_flow=True
        if d in events:
            pay,per=events[d];claim=qty*per;claims+=claim;due[pay]+=claim;realized+=claim;acc+=claim
        paid=due.pop(d,0.);cash+=paid;claims-=paid
        rt=fx.get(d,prev_fx)
        def reserve(px):
            return min(qty*px,qty*px*fee+flat) if qty else 0.
        def marked(px):return cash+claims-liability+qty*px-reserve(px)
        if i is not None:
            op,high,low,last_local=bars[i,1:5];price=op*prev_fx;w=weights[i]
            settlement=min(cash,liability);cash-=settlement;liability-=settlement
            force=liability>1e-9
            if prev is None or w!=prev or pending_flow or force or paid:
                # Reinvest available dividend cash. Monthly subscriptions release next open.
                delta=w*(cash-liability+qty*price-flat)-qty*price
                sign=1 if delta>0 else -1
                desired=abs(delta)/(price*(1+sign*w*fee))
                if force:sign=-1;desired=max(desired,np.ceil((liability+flat)/(price*(1-fee))))
                amt=int(np.floor(min(desired,max(0.,cash-flat)/(price*(1+fee)) if sign>0 else qty)+1e-10))
                if w==0 and sign<0:amt=qty
                if amt and amt*price>flat:
                    val=amt*price;charge=val*fee+flat
                    if not qty:cycle=j;acc=0.
                    if sign>0:basis=(qty*basis+val+charge)/(qty+amt)
                    else:
                        chunk=amt*(price-basis)-charge;realized+=chunk;acc+=chunk
                    qty+=sign*amt;cash-=sign*val+charge;fees_paid+=val*pct+flat;fx_paid+=val*conversion
                    count+=1;turnover+=val
                    if capture:logs.append([t0*DAY+j*DAY,sign*amt,price,charge,cash,qty,realized])
                    if not qty:
                        trips.append(j-cycle);closed.append(acc);cycle=None;basis=0.
                if qty<0 or cash<-.00001:raise ArithmeticError('Negative ETF inventory/cash')
                pending_flow=False;prev=w
            for candidate in (price,high*prev_fx,low*prev_fx):
                v=marked(candidate)/units;peak=max(peak,v);intradd=max(intradd,1-v/peak)
        last=last_local*rt
        if gold:
            charge=qty*last*.0036/365.25;liability+=charge;custody+=charge;realized-=charge;acc-=charge
        nav=marked(last);v=nav/units;peak=max(peak,v);intradd=max(intradd,1-v/peak)
        unr=qty*(last-basis)-reserve(last)
        day[j]=[nav,v,cash,qty,realized,unr,qty*last/(cash+claims-liability+qty*last),fees_paid,fx_paid,0.,count,reserve(last),intradd,turnover]
        prev_fx=rt;before_nav=nav
    summary=dict(orders=count,closed=len(closed),mean_hold_days=float(np.mean(trips)) if trips else None,fees=fees_paid,spread=None,
        slippage=None,fx_cost=fx_paid,financing=custody,reserve=day[-1,11],within_dd_upper=intradd,peak_margin=0.,
        turnover=turnover,receivables=claims,unpaid_custody=liability)
    return summary,day,np.asarray(closed),np.asarray(logs) if capture else None
