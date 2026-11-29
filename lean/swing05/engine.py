"""Signal creation, spot accounting, and time-weighted statistics at native bars."""
from ctypes import CDLL, c_double, c_int
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.optimize import brentq
from lean.multiasset.engine import raw_targets
from lean.multi03.core import recovery
from .inputs import DAY, EPOCH, STORE, digest, utc_day

RULES = ("EMA16","EMA16ENTRY2","EMA16C2","EMA16C2STRENGTH","BREAK40x20","BREAK40x10","PULL1","PULL075")
WARM = dict(zip(RULES,[64,65,65,127,41,41,64,64]))
MINIMUM = {"ETH":.01,"BTC":.001}
COST = {"base":.005,"stress":.0105}
PRIVATE = STORE/"swing05"


def create_signals(bars):
    close = bars[:,4]
    trend = raw_targets(close,"ema_cross",dict(fast=16,slow=64))
    entries=trend.copy()
    confirmed=np.zeros_like(close)
    for i in range(1,len(trend)):
        entries[i]=trend[i] if trend[i]==0 or trend[i-1]==1 else entries[i-1]
        confirmed[i]=trend[i] if trend[i]==trend[i-1] else confirmed[i-1]
    ratio=np.full_like(close,np.nan)
    ratio[126:]=close[126:]/close[:-126]
    result=dict(PAC=np.ones_like(close),EMA16=trend,EMA16ENTRY2=entries,EMA16C2=confirmed,
                EMA16C2STRENGTH=confirmed*np.select([ratio>1.10,ratio<.90,np.isfinite(ratio)],[1.,.25,.50]))
    previous_high=np.lib.stride_tricks.sliding_window_view(bars[:,2],40).max(axis=1)
    for n in (20,10):
        lower=np.lib.stride_tricks.sliding_window_view(bars[:,3],n).min(axis=1)
        weight=np.zeros(len(bars))
        for i in range(40,len(bars)):
            weight[i]=1 if close[i]>previous_high[i-40] else 0 if close[i]<lower[i-n] else weight[i-1]
        result['BREAK40x'+str(n)]=weight
    moves=np.diff(np.log(close),prepend=np.nan)
    deviations=np.lib.stride_tricks.sliding_window_view(moves,20).std(axis=1,ddof=1)
    for rule,k in [('PULL1',1.),('PULL075',.75)]:
        weight=np.zeros(len(bars))
        for i in range(63,len(bars)):
            weight[i]=float(bool(trend[i]) and (weight[i-1] or moves[i] < -k*deviations[i-20]))
        result[rule]=weight
    return result


@lru_cache
def native():
    src=Path(__file__).with_name('wallet.cpp')
    folder=PRIVATE/'bin';folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(digest(src)+'.so')
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            out=Path(tmp)/'lib.so'
            subprocess.run(['c++','-std=c++17','-O2','-fPIC','-shared',str(src),'-o',str(out)],check=True)
            out.replace(dest)
    lib=CDLL(str(dest))
    array=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    fn=lib.simulate
    fn.argtypes=[array,array,array,c_int,c_int,c_double,c_double,c_double,array];fn.restype=c_int
    return fn


def time_index(d):
    return (d-EPOCH).days*DAY

def index_dates(stamps):
    return stamps.astype('int64').astype('datetime64[s]')


def flows_for(stamps,deposit):
    months=index_dates(stamps).astype('datetime64[M]')
    return deposit*np.r_[0.,np.diff(months).astype(int)>0]


def maxdraw(event,local):
    # Either ordering of high and low inside each bar is compatible with OHLC.
    # local = intrabar drawdown from high to low or vice versa under that ordering.
    prior=np.r_[1.,np.maximum.accumulate(np.max(event,axis=1))[:-1]]
    return max(float(np.max(1-event.min(axis=1)/np.maximum(1,prior))),float(local.max()))


def book(asset,bars,signals,rule,left,right,fee,deposit,lag):
    start=int(np.searchsorted(bars[:,0],time_index(left)))
    end=int(np.searchsorted(bars[:,0],time_index(right+timedelta(days=1))))
    if end<=start:raise ValueError('Empty evaluation')
    stamps=bars[start:end,0];b=bars[start:end]
    weights=signals[rule] if rule=='PAC' else np.r_[np.zeros(lag),signals[rule][:-lag]]
    flows=flows_for(stamps,deposit)
    result=np.empty((end-start,12))
    err=native()(bars,weights,flows,start,end,fee,MINIMUM[asset],.01,result)
    if err:raise ValueError(('Insolvent spot ledger',asset,rule,err))
    index,preopen,postopen,lo,hi,cash,q,fill,paid,capped,exp,units=result.T
    ndays=(right-left).days+1
    # Maintain calendar grid across gaps; no trades or fresh price attributed to missing days.
    days=stamps.astype(np.int64)//DAY
    day_axis=np.arange((left-EPOCH).days,(right-EPOCH).days+1)
    last=np.searchsorted(days,day_axis,side='right')-1
    daily=np.where(last>=0,index[np.maximum(last,0)],1.)
    years=(day_axis.astype('datetime64[D]').astype('datetime64[Y]').astype(int)+1970)
    cuts=np.r_[np.flatnonzero(np.diff(years)),len(years)-1]
    annual=dict(zip(map(str,years[cuts]),map(float,daily[cuts]/np.r_[1.,daily[cuts][:-1]]-1)))
    dd,recd,unrecovered,longest=recovery(daily)
    # Open turnover may change equity before hitting the intrabar extrema.
    premax=np.maximum(preopen,postopen)
    initial_drop=1-postopen/preopen
    common_local=np.maximum.reduce((initial_drop,1-lo/premax,1-index/np.maximum(premax,hi)))
    ev=np.column_stack((preopen,postopen,lo,hi,index))
    draw_low=maxdraw(ev,common_local)
    draw_high=maxdraw(ev,np.maximum(common_local,1-lo/hi))
    was=np.r_[False,q[:-1]>0];held=q>0
    begins=np.flatnonzero(held & ~was);exits=np.flatnonzero(~held & was)
    spans=(stamps[exits]-stamps[begins[:len(exits)]])/DAY
    final=float(units[-1]*index[-1]);base_times=np.r_[time_index(left),stamps[flows>0]]
    contributions=np.r_[10000.,flows[flows>0]]
    ages=(time_index(right+timedelta(days=1))-base_times)/(365.25*DAY)
    def balance(log_rate):
        return np.dot(contributions,np.exp(np.clip(log_rate*ages,-700,700)))-final
    xirr=float(np.expm1(brentq(balance,-100.,100.)))
    mask=fill!=0
    metric=dict(final=final,contributed=float(contributions.sum()),twr=float(daily[-1]-1),
        cagr=float(daily[-1]**(365.25/ndays)-1),xirr=xirr,dd=dd,dd_intra_lower=draw_low,dd_intra_upper=draw_high,
        recovery_days=recd,unrecovered=unrecovered,longest_underwater_days=longest,
        exposure=float(np.average(exp,weights=np.diff(np.r_[stamps,time_index(right+timedelta(days=1))]))),
        orders=int(mask.sum()),round_trips=len(spans),trips_per_year=len(spans)*365.25/ndays,
        mean_days=float(spans.mean()) if len(spans) else None,open_position=bool(held[-1]),
        fees=float(paid.sum()),turnover=float(np.abs(fill*b[:,1]).sum()),reserve=float(fee*q[-1]*b[-1,4]),
        capped=int(capped.sum()),max_current_volume=float(np.max(np.abs(fill)/b[:,5])),annual=annual)
    ledger=np.column_stack((stamps[mask],fill[mask],cash[mask],q[mask],paid[mask],weights[start:end][mask]))
    return metric,daily,ledger
