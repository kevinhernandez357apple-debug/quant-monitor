"""USD marked-to-liquidation ledgers, with explicit cash flows and financing."""
from collections import defaultdict
from datetime import datetime,time,timezone
from functools import lru_cache
from zoneinfo import ZoneInfo
import math
import numpy as np
from lean.multi03.core import calendar,annual_irr,recovery,Market,file_for
from lean.multi04.margin_replay import inputs
from .paths import costs,PLAN,DAY,EPOCH,timedelta
from .data import BASE

@lru_cache(maxsize=20)
def dates(left,right):
    return [left+timedelta(days=i) for i in range((right-left).days+1)]

def metrics(left,right,deposit,curve,final,**other):
    monthly,cuts,years=calendar(left,right)
    idx=np.array(curve)
    annual=np.diff(np.log(np.r_[1.,idx[cuts]]))
    dd,days,open_,longest=recovery(idx)
    return dict(final=final,deposited=10000+int(monthly.sum())*deposit,twr=float(idx[-1]-1),
                cagr=float(idx[-1]**(365.25/len(idx))-1),xirr=annual_irr(left,right,deposit,final),
                dd=dd,dd_recovery_days=days,dd_unrecovered=open_,longest_underwater_days=longest,
                years={str(y):math.expm1(v) for y,v in zip(years,annual)},**other)

@lru_cache(maxsize=2)
def market(asset):return inputs(asset)

@lru_cache(maxsize=20000)
def reset(day):
    return int(datetime.combine(day,time(17),ZoneInfo('America/New_York')).timestamp())

def active(asset,opportunities,left,right,case,deposit,partial=False):
    slip,fixed,prop,_,longrate,shortrate=costs(asset,case)
    step=PLAN['policies']['costs'][asset]['step']
    sample_dates=dates(left,right); days=defaultdict(list)
    for event in opportunities:
        if str(left)<=event['day']<=str(right):days[event['day']].append(event)
    nav=10000.;units=10000.;max_price=1.;ddlo=ddhi=0.
    ledger=[];curve=[];fees=spread=slippage=funding=exp=0.
    excluded=skipped=stale=0;last_exit=-1
    for i,d in enumerate(sample_dates):
        if i and d.day==1 and deposit:
            units+=deposit/(nav/units);nav+=deposit
        for evt in days.get(str(d),[]):
            if evt['exit'] >= ((right-EPOCH).days+1)*DAY:raise ValueError('unresolved interval end')
            if evt['entry']<last_exit:skipped+=1;continue
            entry=evt['entry_price'];exit_=evt['exit_price'];side=evt['direction']
            desired=math.floor(.5*nav/(entry*(1+prop)+fixed)/step)*step
            qty=int(desired if not partial else math.floor(.5*desired/step)*step)
            if qty<=0:excluded+=1;continue
            if evt['exit']//DAY!=evt['entry']//DAY:
                raise ValueError('multi-day position: daily marks and deposits must be rebuilt')
            fee=qty*(2*fixed+prop*(entry+exit_))
            age=(evt['exit']-evt['entry'])/60000
            rollover=0.
            if d.weekday()<5 and evt['entry']<reset(d)*1000<=evt['exit']:
                bars=market(asset);h=bars['last_tick_utc'].searchsorted(reset(d))-1
                mark=.5*(bars['bid_close'][h]+bars['ask_close'][h]);rollover=qty*mark*(longrate if side>0 else shortrate)*(3 if d.weekday()==2 else 1)/365
            net=qty*side*(exit_-entry)-fee-rollover
            startnav=nav
            def val(m):
                p=entry+m*side
                return (nav+qty*m-qty*(2*fixed+prop*(entry+p))-rollover)/units
            low,high=val(evt['worst']),val(evt['best'])
            ddlo=max(ddlo,1-low/max_price);ddhi=max(ddhi,1-low/max(max_price,high));max_price=max(max_price,high)
            if low*units<=.025*qty*(entry+evt['worst']*side):raise ValueError('intraposition margin boundary requires replay')
            nav+=net;max_price=max(max_price,nav/units)
            fees+=fee;spread+=qty*(evt['entry_spread']+evt['exit_spread']);slippage+=qty*2*slip;funding+=rollover
            exp+=qty*entry/startnav*age
            stale+=evt['max_gap_ms']>30000
            ledger.append(dict(signal=evt['signal'],entry=evt['entry'],exit=evt['exit'],direction=side,qty=qty,requested_qty=desired,entry_price=entry,exit_price=exit_,fee=fee,funding=rollover,net=net,cash_after=nav,reason=evt['reason']))
            last_exit=evt['exit']
        curve.append(nav/units)
    duration=[(e['exit']-e['entry'])/60000 for e in ledger]
    size=len(sample_dates)
    book=metrics(left,right,deposit,curve,nav,fees=fees,spread=spread,slippage=slippage,carry=funding,costs=fees+spread+slippage+funding,
                 exposure=exp/(size*1440),orders=2*len(ledger),round_trips=len(ledger),trades_per_year=len(ledger)*365.25/size,
                 mean_minutes=float(np.mean(duration)) if ledger else None,minutes_over_60=sum(m>60 for m in duration),
                 intraday_dd_lower=max(0,ddlo),intraday_dd_upper=max(0,ddhi),excluded_minimum=excluded,overlaps_rejected=skipped,wide_gap_trades=stale,margin_calls=0)
    if ledger and abs(sum(v['net'] for v in ledger)+book['deposited']-nav)>1e-5:raise ValueError('ledger reconciliation')
    return book,curve,ledger

@lru_cache(maxsize=2)
def daily(asset):
    b=market(asset);ts=b['time'];days=ts//86400
    cuts=np.r_[0,np.flatnonzero(np.diff(days))+1,len(ts)]
    ret={}
    for i,j in zip(cuts[:-1],cuts[1:]):
        day=EPOCH+timedelta(days=int(days[i]));ret[day]=(i,j)
    return ret

@lru_cache(maxsize=128)
def passive(asset,left,right,case,deposit,posted=False):
    slip,fixed,prop,_,rate,_=costs(asset,case);step=PLAN['policies']['costs'][asset]['step']
    bars=market(asset);prices=daily(asset)
    nav=cash=units=10000.;qty=0;pending=True;fees=spread=imp=funding=0.;orders=closures=0
    curve=[];exp=0.;peak=1.;risk_lower=risk_upper=0.;bid=ask=None;carry_mark=None
    rates=bvi(asset) if posted else None
    def charge(quantity,mark,nights,day):
        return -quantity*rates[str(day)] if rates is not None else quantity*rate*mark*nights/365
    def liquid(px):return (px-slip)*(1-prop)-fixed
    def cut(q,px,opposite,when):
        nonlocal cash,fees,spread,imp,orders
        fee=abs(q)*(abs(px)*prop+fixed)
        cash-=q*px+fee;fees+=fee;spread+=abs(q)*opposite;imp+=abs(q)*slip;orders+=1
    ts=bars['time'];first=bars['first_tick_utc'];last=bars['last_tick_utc']
    bo,ao,bc,ac,lo,hi=[bars[k] for k in ('bid_open','ask_open','bid_close','ask_close','bid_low','bid_high')]
    for ix,d in enumerate(dates(left,right)):
        if ix and d.day==1 and deposit:
            units+=deposit/(nav/units);cash+=deposit;pending=True
        dayidx=prices.get(d);rt=reset(d)
        nd=3 if d.weekday()==2 else int(d.weekday()<5)
        if dayidx:
            i,j=dayidx
            # First tick of actual month. Include overnight/weekend pricing gaps.
            if pending and first[i]>=rt and nd and carry_mark is not None:
                amount=charge(qty,carry_mark,nd,d);cash-=amount;funding+=amount;nd=0
            if pending:
                buy=ao[i]+slip;size=int(max(0,math.floor(cash/(buy*(1+prop)+fixed)/step)*step))
                if size:cut(size,buy,(ao[i]-bo[i])*.5,first[i]);qty+=size
                pending=False
            for k in range(i,j):
                if nd and first[k]>=rt:
                    if carry_mark is not None:
                        amount=charge(qty,carry_mark,nd,d);cash-=amount;funding+=amount
                    nd=0
                if qty and cash+qty*liquid(bo[k])<=.025*qty*bo[k]:
                    cut(-qty,bo[k]-slip,(ao[k]-bo[k])*.5,first[k]);qty=0;closures+=1
                low=(cash+qty*liquid(lo[k]))/units;high=(cash+qty*liquid(hi[k]))/units
                risk_lower=max(risk_lower,1-low/peak);risk_upper=max(risk_upper,1-low/max(peak,high));peak=max(peak,high)
                bid,ask=bc[k],ac[k];carry_mark=(bid+ask)*.5
        if nd and carry_mark is not None:
            amount=charge(qty,carry_mark,nd,d);cash-=amount;funding+=amount
        nav=cash+(qty*liquid(bid) if bid is not None else 0.)
        if nav<=0:raise ValueError('nonpositive passive NAV')
        curve.append(nav/units);exp+=qty*carry_mark/nav if carry_mark else 0.
    reserve=(qty*(slip+fixed+(bid-slip)*prop+(ask-bid)*.5)) if qty else 0
    # Final value liquidates hypothetically; only the exit reserve is added here.
    book=metrics(left,right,deposit,curve,float(nav),fees=float(fees),spread=float(spread),slippage=float(imp),carry=float(funding),
        costs=float(fees+spread+imp+funding+reserve),closing_reserve=float(reserve),exposure=float(exp/len(curve)),orders=orders,
        round_trips=closures,margin_calls=closures,open_units=qty,intraday_dd_lower=float(risk_lower),intraday_dd_upper=float(risk_upper))
    return book,curve

@lru_cache(maxsize=64)
def vt(l,r,case,deposit):
    return global_fund().account('PAC',l,r,case,deposit)
@lru_cache(maxsize=1)
def global_fund():return Market('GLOBAL',file_for('GLOBAL'))

@lru_cache(maxsize=2)
def bvi(asset):
    import csv,json
    if asset=='XAUUSD':
        path=BASE/'gold/GOLD-01/verifiche/fonti-20261128/oanda-bvi-xauusd.csv'
        with path.open() as f:
            return {r['date']:float(r['long_daily_usd_10oz'])/float(r['units_oz']) for r in csv.DictReader(f)}
    path=BASE/'multi04/margin/eurusd-financing.json'
    return {r['day']:r['long']/100000 for r in json.loads(path.read_bytes())}
