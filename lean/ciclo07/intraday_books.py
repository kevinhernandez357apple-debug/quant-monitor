"""USD ledgers, daily statistics and common output schema for intraday studies."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
import math
import numpy as np
from lean.ciclo07.metrics import summarize
from lean.scalp05.paths import costs, PLAN
from lean.scalp05.account import reset
from lean.multi03.core import save, recovery

RANGE={'HistData':('2020-01-01','2025-12-31'),'Kraken':('2020-01-01','2025-12-31'),
       'Exness':('2023-01-01','2024-12-31')}
SEED=(1000,5000,10000,25000)
ONE=timedelta(days=1);EPOCH=date(1970,1,1)


@lru_cache(maxsize=8)
def calendar_for(venue):
    left,right=map(date.fromisoformat,RANGE[venue]);n=(right-left).days+1
    return [left+i*ONE for i in range(n)]


def inflows(days,monthly):
    return np.array([monthly if i and d.day==1 else 0 for i,d in enumerate(days)],dtype='f8')


def regimes(days, history):
    dates=sorted(history)
    ords=[d.toordinal() for d in dates]; states=[]
    for d in days:
        j=int(np.searchsorted(ords,d.toordinal()))-1
        if j<126:states.append('warmup');continue
        gross=history[dates[j]]/history[dates[j-126]]
        states.append('bull' if gross>1.1 else 'bear' if gross<.9 else 'sideways')
    return np.array(states)


def common_meta(days,nav,flows,initial,own,cost,rule,tf,asset,product,venue,cap,monthly,eligible,regime,trades,extra,unit_curve=None,own_unit=None):
    nav=np.asarray(nav); flows=np.asarray(flows); own=np.asarray(own)
    def numbers(v,unit):
        lag=np.r_[initial,v[:-1]]+flows
        growth=np.divide(v,lag,out=np.ones(len(v)),where=lag!=0)
        if unit is not None:
            unit=np.asarray(unit)
            growth=unit/np.r_[1.,unit[:-1]]
        idx=np.cumprod(growth); dd,duration,unresolved,longest=recovery(idx)
        annual={str(y):float(growth[[d.year==y for d in days]].prod()-1) for y in sorted(set(d.year for d in days))}
        return idx[-1]**(365.25/len(v))-1,dd,annual,dd and duration,unresolved,growth
    cagr,dd,annual,duration,unresolved,growth=numbers(nav,unit_curve)
    benchmark,own_dd,own_years,_,__,bench_growth=numbers(own,own_unit)
    # Daily P&L at start-of-day funding convention shared with historical comparator.
    net=np.diff(nav,prepend=initial)-flows
    breakdown={}
    for state in ('bull','bear','sideways','warmup'):
        select=(regime==state)&eligible
        breakdown[state]={'eligible_days':int(select.sum()),'pnl_usd':float(net[select].sum()),
                          'return_on_selected_days':float(growth[select].prod()-1),
                          'passive_on_selected_days':float(bench_growth[select].prod()-1)}
    select=np.zeros(len(days),bool);remain=0;old=None
    for i,r in enumerate(regime):
        if not eligible[i]:continue
        if r=='bull' and old not in ('bull',None):remain=20
        if r!='bull':remain=0
        if remain:select[i]=True;remain-=1
        old=r
    breakdown['first_20_bull_sessions']={'eligible_days':int(select.sum()),'pnl_usd':float(net[select].sum()),
            'return_on_selected_days':float(growth[select].prod()-1),'passive_on_selected_days':float(bench_growth[select].prod()-1)}
    diffs=[100*(annual[k]-own_years[k]) for k in annual]
    stats=summarize(days,nav,flows,initial,eligible,trades)
    name='|'.join(map(str,[venue,asset,rule,initial,monthly,cost,cap]))
    return dict(id=name,asset=asset,rule=rule,timeframe=tf,product=product,venue=venue,
                start=str(days[0]),end=str(days[-1]),initial=initial,monthly=monthly,cost=cost,cap=cap,
                final=float(nav[-1]),deposited=float(initial+sum(flows)),cagr=float(cagr),dd=float(dd),
                own_final=float(own[-1]),own_cagr=float(benchmark),own_dd=float(own_dd),
                annual=annual,own_annual=own_years,years_beating_own=sum(d>1.e-8 for d in diffs),
                years_below_own=sum(d< -1.e-8 for d in diffs),worst_annual_own_pp=min(diffs),
                recovery_days=duration,unrecovered=unresolved,flow_dates=[str(d) for d,f in zip(days,flows) if f],
                daily=stats,regimes=breakdown,is_passive=rule=='PAC',**extra)


def quotes_active(days,opps,asset,cost,initial,flows):
    slip,fixed,prop=costs(asset,cost)[:3]
    step=PLAN['policies']['costs'][asset]['step']
    nav=initial;curve=[]
    fees=spread=impact=gross=exposure=peak_margin=0.
    blocked=0; pnls=[]; fills=[];intra=0.;peak_index=1.;units=initial
    for d,deposit in zip(days,flows):
        if deposit:units+=deposit/(nav/units);nav+=deposit
        evt=opps.get(str(d))
        if evt:
            ep,xp,side=evt['entry_price'],evt['exit_price'],evt['direction']
            want=math.floor(.5*nav/(ep*(1+prop)+fixed)/step)*step
            if want:
                charge=want*(2*fixed+prop*(ep+xp))
                profit=want*side*(xp-ep)-charge
                elapsed=(evt['exit']-evt['entry'])/86400000
                if evt['entry']//86400000!=evt['exit']//86400000 or evt['exit']%86400000>=21*3600000:
                    raise ValueError('Active OTC gap crosses settlement; fund and revalue before admission')
                low=(nav+want*evt['worst']-charge)/units;high=(nav+want*evt['best']-charge)/units
                peak_index=max(peak_index,high);intra=max(intra,1.-low/peak_index)
                if low*units<=want*(ep+side*evt['worst'])*.025:raise ValueError('Active maintenance needs tick processing')
                peak_margin=max(peak_margin,want*ep*.05/nav)
                exposure+=want*ep/nav*elapsed;nav+=profit
                fees+=charge;spread+=want*(evt['entry_spread']+evt['exit_spread']);impact+=2*slip*want
                gross+=profit+charge+want*(evt['entry_spread']+evt['exit_spread']+2*slip)
                peak_index=max(peak_index,nav/units)
                pnls.append(profit);fills.append([str(d),side,want,round(profit,10),evt['reason']])
            else:blocked+=1
        curve.append(nav)
    if abs(sum(pnls)+initial+sum(flows)-nav)>1e-5:raise ValueError('Active NAV reconciliation')
    info=dict(fees=fees,spread=spread,slippage=impact,financing=0.,costs=fees+spread+impact,
              orders=2*len(pnls),closed=len(pnls),exposure=exposure/len(days),peak_margin=peak_margin,
              realized_net=sum(pnls),unrealized_net=0.,gross_mid=gross,ending_reserve=0.,
              intraday_dd_upper=intra,excluded_minimum=blocked)
    return curve,pnls,info,fills


def cfd_benchmark(days,hourly,asset,cost,initial,flows):
    slip,fixed,prop,_,rate,_=costs(asset,cost)
    step=PLAN['policies']['costs'][asset]['step'];cash=float(initial);qty=0;ready=True;last_mid=None
    fees=spread=impact=carry=peak_margin=exposure=0.;orders=stops=0;bid=ask=None
    basis=0.;realized=0.
    curve=[];eligible=[];ts=hourly['time'];first=hourly['first_tick_utc'];bo=hourly['bid_open'];ao=hourly['ask_open']
    bc=hourly['bid_close'];ac=hourly['ask_close'];intrahigh=1.;intradd=0.;units=initial;nav=initial
    for day,flow in zip(days,flows):
        if flow:units+=flow/(nav/units);cash+=flow;ready=True
        rt=reset(day);mult=(3 if day.weekday()==2 else int(day.weekday()<5))
        lo=(day-EPOCH).days*86400;i,j=ts.searchsorted([lo,lo+86400]);eligible.append(bool(i<j and day.weekday()<5))
        for k in range(i,j):
            if mult and first[k]>=rt:
                charge=qty*(last_mid or 0.)*rate*mult/365
                carry+=charge;cash-=charge;mult=0
            if ready:
                px=ao[k]+slip
                buy=int(max(0,math.floor(cash/(px*(1+prop)+fixed)/step)*step))
                if buy:
                    fee=buy*(px*prop+fixed);cash-=buy*px+fee;qty+=buy;fees+=fee
                    basis+=buy*px+fee;spread+=buy*(ao[k]-bo[k])*.5;impact+=buy*slip;orders+=1
                ready=False
            net_open=bo[k]-slip-fixed-(bo[k]-slip)*prop
            if qty and cash+qty*net_open<=.025*qty*bo[k]:
                fee=qty*((bo[k]-slip)*prop+fixed);fees+=fee
                realized+=qty*(bo[k]-slip)-fee-basis;basis=0.
                cash+=qty*(bo[k]-slip)-fee;spread+=qty*(ao[k]-bo[k])*.5;impact+=qty*slip;qty=0;orders+=1;stops+=1
            bid,ask=bc[k],ac[k];last_mid=(bid+ask)*.5
            liquid=lambda p:cash+qty*((p-slip)*(1-prop)-fixed)
            high=liquid(hourly['bid_high'][k])/units;low=liquid(hourly['bid_low'][k])/units
            intrahigh=max(high,intrahigh);intradd=max(intradd,1-low/intrahigh)
            if qty:peak_margin=max(peak_margin,.05*qty*bid/max(liquid(bid),.0001))
        if mult and last_mid is not None:
            charge=qty*last_mid*rate*mult/365;carry+=charge;cash-=charge
        nav=cash+qty*((bid-slip)*(1-prop)-fixed) if bid is not None else cash
        if nav<=0:raise ValueError('PAC insolvency')
        curve.append(nav);exposure+=qty*(last_mid or 0.)/nav
    reserve=qty*(slip+fixed+(bid-slip)*prop+(ask-bid)/2) if bid is not None else 0.
    info=dict(fees=fees,spread=spread,slippage=impact,financing=carry,costs=fees+spread+impact+carry+reserve,
              orders=orders,closed=stops,exposure=exposure/len(days),peak_margin=peak_margin,
              realized_net=realized-carry,unrealized_net=(nav-cash)-basis,ending_reserve=reserve,
              intraday_dd_upper=intradd,excluded_minimum=None,ending_quantity=qty)
    if abs(info['realized_net']+info['unrealized_net']-nav+initial+sum(flows))>1.e-5:
        raise ValueError('Passive CFD P&L reconciliation')
    return curve,np.array(eligible,bool),info
