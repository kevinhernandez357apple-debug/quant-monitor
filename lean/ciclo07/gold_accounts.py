"""Size each CFD wallet independently; quote paths contain no position quantities."""
from bisect import bisect_left,bisect_right
from collections import defaultdict
from datetime import date,datetime,timedelta,time,timezone
from functools import lru_cache
from math import floor
from zoneinfo import ZoneInfo
import json
import sys
import numpy as np
from .gold_data import PUBLIC,CACHE,save,sha
from .gold_signals import Q,DAY,ARMS,files
from .metrics import summarize

EPOCH=date(1970,1,1);ONE=timedelta(days=1)
FEES={'base':(.05,.05,.05),'stress':(.20,.10,.08)}
PERIODS={'common':('2020-01-01','2025-12-31'),'dual':('2023-01-01','2024-12-31'),
         'native':('2009-06-01','2026-11-12')}
NY=ZoneInfo('America/New_York')


def dayno(d):return (d-EPOCH).days


@lru_cache(maxsize=2)
def observed(venue):
    proof=json.loads((PUBLIC/f'coverage-{venue}.json').read_text())
    path=CACHE/f'{venue}-M15.npy'
    if sha(path)!=proof['normalized_bars_sha256']:raise ValueError('Bar data drift')
    a=np.load(path,mmap_mode='r')
    days=a[:,0].astype(np.int64)//DAY;cuts=np.r_[0,np.flatnonzero(np.diff(days))+1,len(days)]
    history=[];out={};last_mid=None
    for start,end in zip(cuts[:-1],cuts[1:]):
        sub=a[start:end];number=int(days[start]);d=EPOCH+timedelta(days=number)
        rollover=int(datetime.combine(d,time(17),NY).timestamp()*1000)
        pos=sub[:,0].searchsorted(rollover)
        before,after=sub[:pos],sub[pos:]
        # No present-day price enters today's regime.
        reg='unknown'
        if len(history)>=21:
            ret=np.diff(np.log(history[-21:]));sd=np.std(ret,ddof=1)*np.sqrt(20)
            if sd>0:reg='bull' if ret.sum()>sd else 'bear' if ret.sum() < -sd else 'sideways'
        eligible= bool(d.weekday()<5 and np.any((sub[:,0]%DAY>=7*3600000)&(sub[:,0]%DAY<16*3600000)))
        mid=(float(before[-1,6]) if len(before) else last_mid)
        def low(x):return float(x[:,11].min()) if len(x) else None
        out[number]=dict(first=int(sub[0,1]),first_bid=float(sub[0,7]),first_ask=float(sub[0,8]),
            last_bid=float(sub[-1,9]),last_ask=float(sub[-1,10]),last_time=int(sub[-1,2]),fund_mark=mid,
            pre_min=low(before),post_min=low(after),max_bid=float(np.max(sub[:,4])),eligible=eligible,regime=reg)
        if eligible:history.append(float(sub[-1,6]))
        last_mid=float(sub[-1,6])
    return out


@lru_cache(maxsize=8)
def calendar_for(venue,left,right):
    l,r=map(date.fromisoformat,(left,right));obs=observed(venue)
    cal=[];last=None;previous_regime=None;age=999;transition='none';substantive=None;rebound_age=999
    for day in range(dayno(l),dayno(r)+1):
        d=EPOCH+timedelta(days=day)
        roll=int(datetime.combine(d,time(17),NY).timestamp()*1000)
        marks=obs.get(day);eligible=bool(marks and marks['eligible'])
        if eligible:
            reg=marks['regime']
            if reg!=previous_regime:
                transition=f'{previous_regime or "start"}>{reg}';previous_regime=reg;age=0
            else:age+=1
            if reg=='bull' and substantive=='bear':rebound_age=0
            else:rebound_age+=1
            if reg in ('bull','bear'):substantive=reg
        rd=3 if d.weekday()==2 else int(d.weekday()<5)
        mark=marks['fund_mark'] if marks and marks['fund_mark'] else last
        cal.append((day,str(d),d.day==1 and d>l,eligible,marks,roll,rd,mark,previous_regime or 'unknown',transition,age,rebound_age))
        if marks:last=(marks['last_bid']+marks['last_ask'])*.5
    return cal


@lru_cache(maxsize=4)
def path_groups(venue,tariff):
    p=CACHE/f'{venue}-paths.npz'
    if sha(p)!=json.loads((PUBLIC/f'coverage-{venue}.json').read_text())['paths_sha256']:
        raise ValueError('Signal path drift')
    with np.load(p) as z:
        groups={}
        for rule in ARMS:
            dates=defaultdict(list)
            for v in z[tariff+'_'+rule]:
                dates[int(v[4]//DAY)].append(v)
            groups[rule]=dates
    return groups


@lru_cache(maxsize=2)
def tape(venue):
    records,paths=files(venue)
    return np.array([v['end'] for v in records]),paths


def stop_quote(venue,left,right,threshold):
    ends,paths=tape(venue)
    for j in range(int(ends.searchsorted(left)),len(paths)):
        q=np.memmap(paths[j],Q,'r')
        if q['time'][0]>=right:break
        i,k=q['time'].searchsorted([left,right])
        chunk=q[i:k]
        hits=np.flatnonzero(chunk['bid']/1e5<=threshold)
        if len(hits):return int(chunk[hits[0]]['time']),float(chunk[hits[0]]['bid']/1e5)
    raise ValueError('Bar/tick inconsistent on maintenance breach')


def report(cal,nav,flows,initial,closed,pnl,accounts):
    dates=[d[1] for d in cal];eligible=[d[3] for d in cal];nav=np.asarray(nav);flows=np.asarray(flows)
    daily=summarize(dates,nav,flows,initial,eligible,closed_pnl=closed)
    prev=np.r_[initial,nav[:-1]]
    changes=(nav-prev-flows)/(prev+flows)
    units=np.cumprod(1.+changes);peak=np.maximum.accumulate(np.r_[1.,units])[1:]
    groups={}
    for group in ('bull','bear','sideways','unknown','transition5','bear_to_bull5','recovery5',
                  'bear>sideways','bear>bull','sideways>bull','sideways>bear','bull>sideways','bull>bear'):
        mask=np.array([d[8]==group if group in ('bull','bear','sideways','unknown') else
              d[3] and ((group=='recovery5' and d[11]<5) or (d[10]<5 and ((group=='transition5' and not d[9].startswith('start')) or
               (group=='bear_to_bull5' and d[9]=='bear>bull') or group==d[9]))) for d in cal])
        groups[group]=dict(days=int(mask.sum()),net_usd=float((nav-prev-flows)[mask].sum()),compounded=float(np.prod(1+changes[mask])-1),
                           entries=int(sum(pnl['entry'][d[0]] for m,d in zip(mask,cal) if m)),closed_pnl_usd=float(sum(pnl['closed'][d[0]] for m,d in zip(mask,cal) if m)))
    annual={}
    for year in sorted({day[1][:4] for day in cal}):
        mask=[d[1].startswith(year) for d in cal];annual[year]=float(np.prod(1+changes[mask])-1)
    # First capital at the opening of day zero; terminal NAV at the close of the last day.
    when=np.r_[0,np.flatnonzero(flows)]/365.25
    added=np.r_[initial,flows[flows!=0]]
    T=len(cal)/365.25
    if len(added)>1:
        from scipy.optimize import brentq
        def terminal(y):return np.sum(added*np.exp(np.clip(y*(T-when),-680,680)))-nav[-1]
        irr=float(np.expm1(brentq(terminal,-100.,100.)))
    else:irr=float((nav[-1]/initial)**(1/T)-1.)
    trough=int(np.argmax(1-units/peak));prior=np.flatnonzero(units[:trough+1]>=peak[trough])
    high_index=int(prior[-1]) if len(prior) else -1;nxt=np.flatnonzero(units[trough:]>=peak[trough])
    recovery=int(trough+nxt[0]-high_index) if len(nxt) else None
    account=dict(xirr=irr,dd_peak_to_recovery_days=recovery,dd_unrecovered=recovery is None,
                 final=float(nav[-1]),deposited=initial+float(flows.sum()),cagr=float(units[-1]**(365.25/len(cal))-1),
                 dd=float(np.max(1.-units/peak)),twr=float(units[-1]-1),daily=daily,annual=annual,regimes=groups,
                 flow_dates=[v for v,x in zip(dates,flows) if x],daily_eligible=int(sum(eligible)),**accounts)
    return account,nav,units


def passive(venue,cal,initial,monthly,tariff):
    slip,comm,funding=FEES[tariff]
    cash=float(initial);qty=0;pending=True;nav=[];flows=[];fills=[];fee=sp=sl=carry=0.
    exposure=peak_margin=0.;stops=0;exit_price=0.;cycle_start=None;cycles=[];closed=[];realized=0.
    pnl={'entry':defaultdict(int),'closed':defaultdict(float)}
    for n,d,flow,ok,m,cut,num,fmark,*_ in cal:
        addition=monthly if flow else 0;cash+=addition;flows.append(addition)
        pending=pending or addition>0
        if cycle_start is not None:cycle_start+=addition
        if m and m['first']>=cut and qty and num and fmark:
            charge=qty*fmark*num*funding/365;cash-=charge;carry+=charge
        def maybe_stop(low,left,right):
            nonlocal qty,cash,stops,fee,sl,sp,cycle_start,realized
            if not qty or low is None:return
            threshold=(qty*(slip+comm)-cash)/(qty*(1.-.025))
            if low>threshold:return
            clock,bid=stop_quote(venue,left,right,threshold)
            # The paired ask at the actual stop quote is recovered with the trade log.
            ends,paths=tape(venue);q=np.memmap(paths[ends.searchsorted(clock)],Q,'r')
            pair=q[q['time'].searchsorted(clock)]
            side_sp=(pair['ask']-pair['bid'])/(2e5)
            fee+=qty*comm;sl+=qty*slip;sp+=qty*side_sp
            cash+=qty*(bid-slip-comm)
            fills.append((clock,-qty,bid-slip))
            trade=cash-cycle_start;closed.append(trade);realized+=trade;pnl['closed'][n]+=trade
            stops+=1;qty=0;cycle_start=None
        if m:
            if pending:
                px=m['first_ask']+slip
                size=max(0,floor(cash/(px+comm)))
                if size:
                    if qty==0:cycle_start=cash
                    cash-=size*(px+comm);qty+=size
                    fee+=size*comm;sl+=size*slip;sp+=size*(m['first_ask']-m['first_bid'])*.5
                    fills.append((m['first'],size,px));pnl['entry'][n]+=1
                pending=False
            maybe_stop(m['pre_min'],n*DAY,cut)
        if qty and num and fmark and (not m or m['first']<cut):
            amount=qty*fmark*num*funding/365;cash-=amount;carry+=amount
        if m:
            maybe_stop(m['post_min'],cut,(n+1)*DAY)
            exit_price=m['last_bid']-slip-comm
        value=cash+qty*exit_price;nav.append(value)
        marked=qty*max(0.,exit_price+slip+comm)
        if value>0:
            exposure+=marked/value;peak_margin=max(peak_margin,.05*marked/value)
    net=nav[-1]-sum(flows)-initial
    report_fields=dict(orders=len(fills),closed=len(closed),fees=fee,spread=sp,slippage=sl,financing=carry,realized_net=realized,
                       unrealized_net=net-realized,exposure=exposure/len(cal),peak_margin=peak_margin,margin_liquidations=stops,
                       open_oz=qty,terminal_reserve_usd=qty*(slip+comm),costs_total=fee+sp+sl+carry,
                       risk_measure='5% margin observed at UTC daily marks; 2.5% maintenance stop checked inside each day against original bid quotes')
    a,values,units=report(cal,nav,flows,initial,closed,pnl,report_fields)
    return a,values,units


def active(venue,cal,initial,monthly,tariff,rule):
    slip,comm,rate=FEES[tariff];opps=path_groups(venue,tariff)[rule]
    cash=float(initial);position=None;qty=0;grn=0;fee=slip_paid=sp=carry=0.;maxmargin=0.;nav=[];flows=[];closed=[];held_ms=0.
    best_unit=1.;worst_dd=0.;risk_rejections=overlaps=opportunities=financed=0;exposure_day=0.;notional_seconds=0.;mark=0
    trade_funding=0.;logs=[];risk_gap=0.;xunit=initial;prev_nav=float(initial)
    pnl={'entry':defaultdict(int),'closed':defaultdict(float)}
    def settle_if_due(now,day):
        nonlocal cash,position,qty,grn,fee,sp,slip_paid,held_ms,notional_seconds,worst_dd,best_unit,trade_funding,risk_gap
        if position is None or position[5]>now:return
        r=position;side=r[2];delta=side*qty*(r[7]-r[6])
        after=cash+delta-qty*comm;gross_for_trade=delta-2*qty*comm-trade_funding
        closed.append(gross_for_trade);pnl['closed'][day]+=gross_for_trade
        fee+=qty*comm;slip_paid+=qty*slip;sp+=qty*r[11]
        # Prefill equity includes the booked entry fee. These observable quote side extrema
        # bound equity between fills; mark for a hypothetical liquidation additionally deducts its fee.
        high=(cash+qty*r[12]-qty*comm)/xunit; low=(cash+qty*r[13]-qty*comm)/xunit
        best_unit=max(best_unit,high);worst_dd=max(worst_dd,1-low/best_unit)
        worst_quote=r[6]+side*r[13]; slack=cash+qty*r[13]-qty*comm-.025*abs(worst_quote*qty)
        if slack<=0:raise ArithmeticError('Potential intratrade maintenance breach requires exact liquidation sequence')
        risk_gap=max(risk_gap,max(0.,-gross_for_trade-qty*r[3]))
        duration=r[5]-r[4];held_ms+=duration;notional_seconds+=qty*r[6]*duration/1000
        logs.append([int(r[1]),int(r[4]),int(r[5]),int(side),qty,r[6],r[7],int(r[8]),gross_for_trade,after])
        cash=after;qty=0;position=None;trade_funding=0.
    for n,d,flow,ok,m,cut,num,fmark,*_ in cal:
        addition=monthly if flow else 0.;xunit+=addition/(prev_nav/xunit);cash+=addition;flows.append(addition)
        changes=[(int(r[4]),'entry',r) for r in opps.get(n,())];changes.append((cut,'fund',None))
        day_exposed=False
        for when,kind,r in sorted(changes,key=lambda z:(z[0],z[1]!='fund')):
            settle_if_due(when,n)
            if kind=='fund':
                if qty and num and fmark:
                    bill=qty*fmark*num*rate/365;cash-=bill;carry+=bill;trade_funding+=bill;financed+=1
                continue
            opportunities+=1
            if position is not None:overlaps+=1;continue
            risk=r[3]+slip+2*comm;price=r[6]
            size=max(0,floor(min(.01*cash/risk,2*cash/price,cash/(.05*price+comm))))
            if not size:risk_rejections+=1;continue
            qty=size;maxmargin=max(maxmargin,.05*price*qty/cash)
            cash-=qty*comm;fee+=qty*comm;slip_paid+=qty*slip;sp+=qty*r[10]
            position=r;trade_funding=0.;day_exposed=True;grn+=1;pnl['entry'][n]+=1
        settle_if_due((n+1)*DAY-1,n)
        if m:
            first,last_ask=m['last_bid'],m['last_ask']
            if position is not None:mark=(first-slip) if position[2]>0 else (last_ask+slip)
        if position is not None:
            value=cash+qty*position[2]*(mark-position[6])-qty*comm
        else:value=cash
        nav.append(value);prev_nav=value
        if day_exposed or position is not None:exposure_day+=1
        best_unit=max(best_unit,value/xunit);worst_dd=max(worst_dd,1.-value/xunit/best_unit)
    realized=sum(closed);net=nav[-1]-initial-sum(flows)
    report_fields=dict(orders=grn+len(closed),closed=len(closed),fees=fee,spread=sp,slippage=slip_paid,financing=carry,
                  realized_net=realized,unrealized_net=net-realized,exposure=held_ms/(len(cal)*DAY),exposure_days=exposure_day,
                  peak_margin=maxmargin,open_oz=qty,terminal_reserve_usd=qty*(slip+comm),costs_total=fee+sp+slip_paid+carry,
                  skipped_overlap=overlaps,skipped_under_minimum=risk_rejections,completed_quote_paths_considered=opportunities,rollovers=financed,
                  margin_liquidations=0,dd_intratrade_upper=worst_dd,mean_holding_minutes=held_ms/60000/len(closed) if closed else None,
                  gap_loss_beyond_stop_distance_usd=risk_gap,exposure_definition='Fraction of calendar time with an admitted position (completed trades); peak required initial margin / equity at entry.')
    a,values,units=report(cal,nav,flows,initial,closed,pnl,report_fields)
    return a,values,units,logs
