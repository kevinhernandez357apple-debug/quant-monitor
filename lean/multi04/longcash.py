"""MULTI-04 frozen native targets; bookkeeping stays with the audited MULTI-03 wallet."""
from bisect import bisect_left
from datetime import date
from functools import lru_cache
from pathlib import Path
import json

import numpy as np

from lean.multi03.core import DAY, OUT as PREVIOUS, Market, file_for, save, sha
from lean.multi03.matrix import SCENARIOS

OUT = PREVIOUS.parent / 'MULTI-04'
PLAN = json.loads((OUT/'protocollo.json').read_text())
START, END = map(date.fromisoformat, PLAN['common'])
CRYPTO = ('ETH','BTC')
PARENTS = [('ETH','EMA16'),('ETH','EMA16-confirm2'),('BTC','EMA16'),('BTC','MOM12')]
REGIME = ('bear','sideways','bull')


def changes(x):
    """Return ratios and trailing 30 observed close-to-close log-return volatility."""
    strength = np.full(len(x), np.nan)
    strength[126:] = x[126:] / x[:-126]
    log_ret = np.diff(np.log(x))
    vol = np.full(len(x), np.nan)
    sample = np.lib.stride_tricks.sliding_window_view(log_ret, 30)
    vol[30:] = sample.std(axis=1,ddof=1)
    return strength,vol


def targets(parent, prices, name, crypto):
    strength, vol = changes(prices)
    if name=='strength':
        scale=np.select([strength>1.10,strength<.90,np.isfinite(strength)],[1.,.25,.50],0.)
        return parent*scale,127
    if name=='cap75':
        return parent*.75,0
    if name in ('vol12','vol40'):
        vol *= np.sqrt(365.25 if crypto else 252)
        budget = .12 if name=='vol12' else .40
        scale = np.divide(budget,vol,out=np.ones(len(vol)),where=vol!=0)
        scale = np.nan_to_num(np.minimum(1.,scale),nan=0.)
        return parent*(np.floor(10*scale)/10),31
    weights=np.zeros(len(parent))
    allowed=False
    for i,on in enumerate(parent):
        if on==0:
            allowed=False
            continue
        if i==0 or parent[i-1]==0:
            allowed=True if name=='trail' else strength[i]>=.90
        if name=='trail' and i>=19 and prices[i]<=.88*max(prices[i-19:i+1]):
            allowed=False
        weights[i]=float(allowed)
    if name not in ('trail','gate'):raise ValueError(name)
    return weights,20 if name=='trail' else 127


def configure(m):
    if m.asset=='ETH':
        parent=m.raw['EMA16']
        w=np.zeros(len(parent))
        for i in range(1,len(w)):
            w[i]=parent[i] if parent[i]==parent[i-1] else w[i-1]
        m.add('EMA16-confirm2',w,65)
    for j in PLAN['jobs']:
        if j['asset']!=m.asset:continue
        prepare(m,j['parent'],j['change'])
    return m


def prepare(m,parent,change):
    w,n=targets(m.raw[parent],m.series.prices,change,m.asset in CRYPTO)
    m.add(parent+':'+change,w,max(n,m.dates.index(m.starts[parent])))


@lru_cache(maxsize=12)
def primary(asset):
    p=file_for(asset)
    if sha(p)!=PLAN['inputs'][asset]:
        raise ValueError('Historical snapshot changed for '+asset)
    return configure(Market(asset,p))


def raw_regimes(m):
    strength,_=changes(m.series.prices)
    return np.select([strength<.90,strength>1.10,np.isfinite(strength)],[0,2,1],-1)


def labels(m,left,right):
    raw=raw_regimes(m)
    # A preceding native close provides the information available over today's interval.
    days=np.arange((left-m.first).days,(right-m.first).days+1)
    prior=np.searchsorted(m.ordinals,days,side='left')-1
    return np.where(prior>=0,raw[np.maximum(prior,0)],-1)


def daily_logs(index):
    return np.diff(np.log(np.r_[1.,index]))


def conditional(x,mask):
    selected=x[mask]
    if len(selected)==0:return dict(days=0)
    total=float(selected.sum())
    return dict(days=len(selected),log_total=total,cumulative=float(np.expm1(total)),
                annualized=float(np.expm1(total*365.25/len(selected))),
                positive_log=float(selected[selected>0].sum()),negative_log=float(selected[selected<0].sum()))


def regime_stats(m,left,right,curves):
    # Include pre-window labels so that recoveries crossing a restart are classified consistently.
    anchor=max(m.first,left-31*DAY)
    regime=labels(m,anchor,right)
    recovery_days=np.zeros(len(regime),bool)
    remaining=0
    for i in range(1,len(regime)):
        if regime[i]<1:
            remaining=0
        elif regime[i-1]==0:
            remaining=30
        if remaining:
            recovery_days[i]=True
            remaining-=1
    k=(left-anchor).days
    masks={name:regime[k:]==i for i,name in enumerate(REGIME)}
    masks['unknown']=regime[k:]==-1
    masks['first30_recovery']=recovery_days[k:]
    return {book:{name:conditional(daily_logs(index),mask) for name,mask in masks.items()} for book,index in curves.items()}


def parent_diagnostics():
    rows=[]
    for a,rule in PARENTS:
        m=primary(a)
        dates=m.dates; ix=bisect_left(dates,START); end=bisect_left(dates,END)
        stages={}
        for tariff in ('base','stress'):
            nav,idx,totals=m.account(rule,START,END,tariff,trace=True)
            benchmark=m.account('PAC',START,END,tariff,trace=True)[1]
            prices=m.series.prices[ix:end+1]
            holds=m.weights[rule][m.ordinals[ix:end+1]]
            pos=np.r_[0.,holds[:-1]]
            growth=np.r_[0.,np.diff(np.log(prices))]
            gross=pos*growth
            # Closed round trips at executable native closes. Net round trip deducts both fees.
            beta=PLAN_COST(tariff,a)
            opened=None; old=0.; episodes=[]
            missed=[]
            for i,w in enumerate(holds):
                if old==0 and w==1:opened=i
                if old==1 and w==0 and opened is not None:
                    ratio=prices[i]/prices[opened]
                    peak=opened+int(np.argmax(prices[opened:i+1]))
                    episodes.append(dict(entry=str(dates[ix+opened]),exit=str(dates[ix+i]),bars=i-opened,
                               net=float(ratio*(1-beta)/(1+beta)-1),peak_to_exit_log=float(np.log(prices[peak]/prices[i])),
                               peak_to_exit_bars=i-peak))
                    opened=None
                old=w
            for e in episodes:
                di=bisect_left(dates,date.fromisoformat(e['exit']))
                j=min(end,di+30)
                if j-di==30:missed.append(float(m.series.prices[j]/m.series.prices[di]-1))
            losers=[e for e in episodes if e['net']<0]
            rapid=[e for e in losers if e['bars']<=20]
            early=[e for i,e in enumerate(episodes) if i and e['net']<0 and
                   (date.fromisoformat(e['entry'])-date.fromisoformat(episodes[i-1]['exit'])).days<=20]
            stages[tariff]=dict(executed_roundtrips=len(episodes),open_at_end=bool(holds[-1]),losers=len(losers),
                 losing_holds_20_bars_or_less=len(rapid),early_reentry_losers=len(early),
                 realized_log_loss_short_holds=sum(float(np.log1p(e['net'])) for e in rapid),
                 peak_to_exit_log_sum_losing_roundtrips=sum(e['peak_to_exit_log'] for e in losers),
                 cash_missed_up_log=float(np.sum(np.maximum(growth,0)*(1-pos))),
                 cash_avoided_down_log=float(-np.sum(np.minimum(growth,0)*(1-pos))),
                 invested_positive_log=float(gross[gross>0].sum()),invested_negative_log=float(gross[gross<0].sum()),
                 net_cost_drag_log=float(gross.sum()-np.log(idx[-1])),total_net_log=float(np.log(idx[-1])),
                 paid_fees_usd=float(totals[1]),exit_reserve_usd=float(totals[5]),
                 post_exit_30_native_mean=float(np.mean(missed)) if missed else None,
                 cumulative=float(idx[-1]-1),sample_closed_roundtrips=episodes,
                 regime=regime_stats(m,START,END,{'parent':idx,'own':benchmark}))
        rows.append(dict(asset=a,parent=rule,start=str(START),end=str(END),cases=stages))
    save(OUT/'perdite-genitori.json',dict(protocol=sha(OUT/'protocollo.json'),classification='Historical descriptive decomposition on zero external flows, full reference price path. Diagnostics of overlapping trade events must not be added. Cash avoided and missed log sums compare with a frictionless always-held asset; cost residual includes liquidatable exit reserve.',rows=rows))


def PLAN_COST(tariff,asset):
    from lean.multi03.core import SPECS
    fee,fixed=SPECS['tariffs'][tariff][asset]
    if fixed:raise ValueError('Round trip expression requires proportional-only fees')
    return fee/10000

if __name__=='__main__':parent_diagnostics()
