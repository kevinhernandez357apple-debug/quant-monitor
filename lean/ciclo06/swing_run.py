"""Matched spot and ETF swing accounts, capacity sensitivity and external exchange checks."""
import gzip
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
from lean.audit05.swing import source, portfolio
from lean.multi03.core import Market, annual_irr, file_for, recovery, save
from lean.multi04.independent_qqq import instruments, book as equity_book
from lean.swing05.engine import book, COST, time_index
from lean.swing05.inputs import DAY, EPOCH, STORE, digest, load_market, utc_day
from .swing_plan import inputs, OUT
from .swing_signals import build,PARENTS

END=date(2026,9,30)
VT=Market('GLOBAL',file_for('GLOBAL'))
PRIMARY={'ETH':'Kraken','BTC':'Kraken','QQQ':'US'}


@lru_cache
def equities():
    bars, events, metadata = instruments()
    spy = json.loads((STORE/'multi03/source-blobs/etf-SPY-yahoo.raw').read_bytes())['chart']['result'][0]
    if spy['meta']['symbol']!='SPY':
        raise ValueError('SPY')
    peer = {time_index(utc_day(t)):close for t,close in zip(spy['timestamp'],spy['indicators']['quote'][0]['close']) if close}
    times = sorted(bars)
    array = np.array([[time_index(d),*bars[d]] for d in times])
    return bars, events, times, array, peer


@lru_cache
def crypto(venue,asset):
    if venue=='Kraken':
        return load_market(asset,'D1')[0]
    return np.array(source(venue,asset)['D1'])


def calendar_returns(values):
    return values/np.r_[1.,values[:-1]]


def calendar_regimes(bars,lo):
    axis=np.arange(time_index(lo),time_index(END)+1,DAY)
    k=np.searchsorted(bars[:,0],axis,side='left')-1
    if k.min()<126:
        raise ValueError('Not enough prior data for regime')
    changes=bars[k,4]/bars[k-126,4]-1
    return np.select([changes>.1,changes<-.1],['bull','bear'],'sideways')


def attribution(curve,regimes):
    factors=calendar_returns(curve)
    result={}
    for label in ('bull','bear','sideways'):
        logs=np.log(factors[regimes==label])
        result[label]=dict(days=len(logs),log_sum=float(logs.sum()),
            compounded=float(np.expm1(logs.sum())),annualized_conditional=float(np.expm1(365.25*logs.mean())))
    if abs(sum(r['log_sum'] for r in result.values())-np.log(curve[-1]))>1e-9:
        raise ArithmeticError('Regime effects failed to reconcile')
    return result


def equity_history(bars,events,ledger,lo,monthly,tariff):
    """Revalue each end-of-day wallet independently from actual reported ETF fill quantities."""
    bp,flat=(.0003,1.) if tariff=='base' else (.0006,2.)
    log={date.fromisoformat(row[0]):row for row in ledger}
    cash,qty,receivable=10_000.,0.,0.
    due=defaultdict(float)
    dates=sorted(bars)
    k=np.searchsorted(np.asarray(dates),lo)
    prior_px=bars[dates[k-1]][3]
    days=(END-lo).days+1
    previous=10_000.;unit=1.;exposure=0.;entry=None;spans=[]
    trace=[]
    for j in range(days):
        d=lo+timedelta(days=j)
        flow=monthly if j and d.day==1 else 0.
        cash+=flow
        if d in events:
            pay,per_share=events[d];credit=qty*per_share
            receivable+=credit;due[pay]+=credit
        transfer=due.pop(d,0.)
        cash+=transfer;receivable-=transfer
        if d in log:
            _,_,_,sign,size,px,fee,cash_ref,qty_ref,due_ref=log[d]
            old=qty
            qty+=sign*size;cash-=sign*size*px+fee
            if max(abs(qty-qty_ref),abs(cash-cash_ref),abs(receivable-due_ref))>1e-6:
                raise ValueError(('QQQ fill cash reconciliation',d))
            if qty and old==0:entry=d
            if qty==0 and old>0:
                spans.append((d-entry).days);entry=None
        if d in bars:prior_px=bars[d][3]
        nav=cash+receivable+max(0.,qty*prior_px*(1-bp)-flat)
        # An orderless all-cash portfolio has zero closing fee.
        exposure+=qty*prior_px/(cash+receivable+qty*prior_px)
        unit*=nav/(previous+flow);previous=nav
        trace.append(unit)
    return np.array(trace),len(spans),sum(spans)/len(spans) if spans else None,exposure/days


def etf_book(goal,lo,tariff,monthly,delay):
    bars,events,dates,_,_=equities()
    # The existing ETF book selects a signal strictly earlier than the fill.
    safe=np.r_[0.,goal[:-1]] if delay else goal
    m,log=equity_book(bars,events,dates,safe,lo,END,tariff,monthly,'open',True)
    path,trips,mean_days,exposure=equity_history(bars,events,log,lo,monthly,tariff)
    if abs(path[-1]-1-m['twr'])>2e-9:
        raise ArithmeticError('QQQ independent daily history')
    dd,recovered,open_dd,underwater=recovery(path)
    if abs(dd-m['dd'])>1e-10:raise ArithmeticError('QQQ maximum drawdown')
    n=len(path);years=np.arange(lo,END+timedelta(days=1),dtype='datetime64[D]').astype('datetime64[Y]').astype(int)+1970
    cuts=np.r_[np.flatnonzero(np.diff(years)),n-1]
    annual=dict(zip(map(str,years[cuts]),map(float,path[cuts]/np.r_[1.,path[cuts[:-1]]]-1)))
    return dict(final=m['final'],contributed=m['contributed'],cagr=m['cagr'],twr=m['twr'],xirr=annual_irr(lo,END,monthly,m['final']),
        dd=dd,dd_intra_lower=m['intraday_dd_lower'],dd_intra_upper=m['intraday_dd_upper'],
        recovery_days=recovered,unrecovered=open_dd,longest_underwater_days=underwater,exposure=exposure,
        orders=m['orders'],round_trips=trips,trips_per_year=trips*365.25/n,mean_days=mean_days,annual=annual,
        fees=m['fees'],dividends_paid=m['distributions_received'],dividends_receivable=m['outstanding_income'],
        reserve=(m['shares_final']*equities()[0][max(d for d in equities()[0] if d<=END)][3]*(.0003 if tariff=='base' else .0006)+(1 if tariff=='base' else 2)) if m['shares_final'] else 0.),path,log


def interval_excess(active,passive,year,vt):
    annual=active['annual'];own=passive['annual']
    calendar=[k for k in annual if int(k)<END.year]
    delta=[annual[k]-own[k] for k in calendar]
    return dict(pac=passive['cagr'],vt=vt['cagr'],pac_excess_pp=100*(active['cagr']-passive['cagr']),
        vt_excess_pp=100*(active['cagr']-vt['cagr']),full_years_above=sum(x>1e-10 for x in delta),
        full_years_below=sum(x< -1e-10 for x in delta),full_years=len(delta),worst_full_year=min(annual[k] for k in calendar),
        worst_full_year_excess_pp=100*min(delta))


def rolling(a,b,start):
    from bisect import bisect_left
    dates=[date(start,1,1)+timedelta(days=k) for k in range(len(a))]
    logs=np.log(a/b);log_prefix=np.r_[0.,logs]
    out={}
    for ny in (3,5):
        gaps=[]
        for i,d in enumerate(dates):
            if d.day!=1:continue
            try:end=d.replace(year=d.year+ny)
            except ValueError:continue
            j=bisect_left(dates,end)
            if end>END+timedelta(days=1):continue
            gaps.append(float(np.expm1((log_prefix[j]-log_prefix[i])*365.25/(j-i))))
        out[str(ny)]=dict(windows=len(gaps),positive=sum(v>0 for v in gaps),median=float(np.median(gaps)),minimum=min(gaps),maximum=max(gaps))
    return out


def run():
    plan=OUT/'protocollo.json'
    p=json.loads(plan.read_bytes())
    if inputs()!=p['files'] or digest(Path(__file__).with_name('swing_signals.py'))!=p['rules_sha']:
        raise ValueError('Changed frozen inputs')
    rows=[];curves={};audits=[];fills={};coverage=[];windows=[]
    for asset in ('ETH','BTC','QQQ'):
        for venue in (('Kraken','Bitstamp') if asset!='QQQ' else ('US',)):
            if asset=='QQQ':
                _,_,_,bars,peer=equities()
            else:
                bars=crypto(venue,asset)
                rival=crypto(venue,{'BTC':'ETH','ETH':'BTC'}[asset])
                peer=dict(zip(rival[:,0].astype('int64'),rival[:,4]))
            sig=build(bars,peer)
            for cut in (len(bars)//2,3*len(bars)//4):
                prefix=build(bars[:cut],peer)
                if any(not np.array_equal(weight[:cut],prefix[r]) for r,weight in sig.items()):
                    raise ValueError(('Signal history changed',asset,venue,cut))
            coverage.append(dict(venue=venue,asset=asset,from_day=str(utc_day(bars[0,0])),last_day=str(utc_day(bars[-1,0])),
                native_bars=len(bars),peer_matches=sum(int(t) in peer for t in bars[:,0]),prefix_tests=2))
            for year in ([2018,2020] if venue=='Bitstamp' else [2017,2018,2020]):
                lo=date(year,1,1);regime=calendar_regimes(bars,lo)
                if sum((stamp<time_index(lo) and stamp in peer) for stamp in bars[:,0])<60:raise ValueError('synchronous warmup')
                for cap in ([.01,.0001] if asset!='QQQ' else [None]):
                    execution_bars=bars.copy()
                    if cap is not None:execution_bars[:,5]*=cap/.01
                    for tariff in ('base','stress'):
                        for monthly in (0,500):
                            vt=VT.account('PAC',lo,END,tariff,monthly)
                            delays=(False,True) if venue==PRIMARY[asset] and year in (2017,2020) and tariff=='base' and not monthly and cap in (None,.01) else (False,)
                            for delayed in delays:
                                package={}
                                for rule,goal in sig.items():
                                    if asset=='QQQ':
                                        m,path,log=etf_book(goal,lo,tariff,monthly,delayed and rule!='PAC')
                                    else:
                                        m,path,log=book(asset,execution_bars,sig,rule,lo,END,COST[tariff],monthly,2+int(delayed))
                                        m['max_current_volume']*=cap/.01
                                    package[rule]=(m,path,log)
                                passive,own_path,_=package['PAC']
                                for rule,(m,path,log) in package.items():
                                    parent={k:package[k][0]['cagr'] for k in PARENTS.get(rule,())}
                                    rows.append(dict(asset=asset,venue=venue,rule=rule,year=year,tariff=tariff,monthly=monthly,cap=cap,delayed=delayed,
                                        account=m,against=interval_excess(m,passive,year,vt),parent=parent,regime=attribution(path,regime)))
                                    if tariff!='base' or monthly or delayed:continue
                                    tag='|'.join(map(str,[venue,asset,rule,year,cap if cap is not None else '-']))
                                    curves[tag]=path.tolist()
                                    if venue==PRIMARY[asset] and year==2017 and cap in (.01,None):
                                        fills[tag]=log if asset=='QQQ' else log.tolist()
                                        windows.append(dict(id=tag,linked=rolling(path,own_path,year)))
                                    if asset!='QQQ' and year==2020 and cap==.0001:
                                        alternate,secondary=portfolio([(int(row[0]),*row[1:]) for row in execution_bars],sig[rule],str(lo),str(END),asset,COST[tariff],monthly,passive=rule=='PAC')
                                        if len(log)!=len(secondary) or abs(alternate['nav']-m['final'])>1e-7*max(m['final'],1) or abs(m['dd']-alternate['daily_drawdown'])>1e-9:
                                            raise ValueError(('Crypto independent account mismatch',tag))
                                        audits.append(dict(id=tag,orders=len(log),max_order_quantity_error=max([abs(first[1]-second[1]) for first,second in zip(log,secondary)] or [0.]),nav_gap=abs(m['final']-alternate['nav'])))
    for name,obj in [('conti',rows),('curve',curves),('registri',fills),('finestre',windows)]:
        save(OUT/(name+'.json.gz'),obj)
    save(OUT/'verifica.json',dict(prereg_sha=digest(plan),code=digest(Path(__file__)),coverage=coverage,independent_crypto=audits,
        etf_daily_account='Cash, dividend receivables, holdings, NAV and DD revalued independently for every QQQ account using recorded fill sizes; this checks accounting only. Both share Yahoo market prints and the same order decisions. ETF quote size and fills at the opening print unverified.',accounts=len(rows),paths=len(curves)))
    print('accounts',len(rows),'daily_paths',len(curves),'independent_crypto',len(audits),flush=True)


if __name__=='__main__':
    run()
