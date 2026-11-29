"""Independent native-calendar signal and USD account review; no C06 signal/ledger imports."""
import csv
import gzip
import hashlib
import json
from collections import defaultdict, deque
from datetime import date, timedelta
from itertools import groupby
from math import expm1, log
from pathlib import Path

import numpy as np
from lean.multi03.core import file_for
from lean.ciclo05 import inference

ROOT = Path(__file__).resolve().parents[2]
RESULT = ROOT/'risultati'
OLD = RESULT/'CICLO-05'
HERE = RESULT/'CICLO-06/qqq'
FIRST, LAST = date(2017,1,1), date(2026,9,30)
ONE = timedelta(days=1)
CALENDARS = {'M':range(1,13), 'Q':(1,4,7,10), 'Q-FEB':(2,5,8,11), 'Q-MAR':(3,6,9,12)}


def read(path):
    if path.suffix=='.gz':
        with gzip.open(path) as f: return json.load(f)
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw(asset):
    with file_for(asset).open() as f:
        return {date.fromisoformat(r['date']):float(r['close']) for r in csv.DictReader(f)}


def targets(own,peer):
    # Update the return only AFTER releasing the target, with dates frozen before fill.
    history=deque(maxlen=253)
    last=None
    goals={key:{'REL':0,'ABS':0} for key in CALENDARS}
    runs={k:{} for k in CALENDARS}
    for d in sorted(own.keys() & peer.keys()):
        if d.strftime('%Y-%m')!=last and len(history)==253:
            old,latest=history[0],history[-1]
            for key,eligible in CALENDARS.items():
                if d.month in eligible:
                    goals[key]={'REL':int(own[latest]*peer[old]>peer[latest]*own[old]),
                                'ABS':int(own[latest]>own[old])}
        for key in goals:
            runs[key][d]=goals[key]
        history.append(d)
        last=d.strftime('%Y-%m')
    return runs


def ledger(start, end, prices, goals, rule, bp, flat, monthly):
    n=(end-start).days+1
    stamp=[start+ONE*i for i in range(n)]
    money=10000.; tail=0.; fund=10000.; nav=10000.
    p=prices[max(d for d in prices if d<start)]
    mark=[]; held=[]; quotient=[]; orders=[]
    for i,d in enumerate(stamp):
        previous=p
        if i and d.day==1 and monthly:
            fund+=monthly/(nav/fund)
            money+=monthly
        held.append(bool(tail))
        if d in prices:
            p=prices[d]
            want=goals[d][rule] if rule!='PAC' else 1
            if want and money>flat:
                acquisition=(money-flat)/(p*(1+bp))
                charges=flat+bp*acquisition*p
                orders.append([str(d),acquisition*p,charges])
                tail+=acquisition
                money=0.
            elif not want and tail*p>flat:
                charges=flat+bp*tail*p
                orders.append([str(d),-tail*p,charges])
                money+=tail*p-charges
                tail=0.
        nav=money+max(0.,tail*p*(1-bp)-flat)
        mark.append(nav/fund);quotient.append(log(p/previous))
    return dict(dates=stamp,path=mark,held=held,market=quotient,orders=orders,final=nav)


def stats(curve):
    x=np.asarray(curve,dtype='f8')
    peaks=np.maximum.accumulate(np.r_[1.,x])[1:]
    return float(x[-1]**(365.25/len(x))-1),float((1-x/peaks).max())


def maximum(xs):
    return max(map(abs,xs),default=0.)


def same_scalar(x,y,epsilon=1e-9):
    if abs(x-y)>epsilon:
        raise ValueError(('mismatch',x,y))
    return abs(x-y)


def common_rankings():
    # Only the historical archive curve provider is shared. The screening and ordering are independent.
    sample=inference.PortfolioSet(FIRST)
    for load in (inference.previous,inference.swing,inference.scalp,inference.relatives):
        load(sample)
    initial=read(OLD/'classifica-archivio.json.gz')['periods'][0]
    archived={v['id']:v for v in initial['ranking_all']}
    if set(archived)!=set(sample.curves):raise ValueError('Archive membership changed')
    for key,curve in read(OLD/'trimestrale/curve.json.gz').items():
        asset,venue,rule,left,right,cost,dep=key.split('|')
        if [left,right,venue,cost,dep]!=[str(FIRST),str(LAST),'PRIMARY','base','0'] or rule=='PAC':
            continue
        sample.register('Quarterly/'+asset+'/'+rule,curve)
    all_rows=[]
    for name,c in sample.curves.items():
        cagr,dd=stats(c)
        if name in archived:
            same_scalar(cagr,archived[name]['cagr']);same_scalar(dd,archived[name]['dd_daily'])
        all_rows.append({'id':name,'cagr':cagr,'daily_dd':dd})
    fingerprints = {name: hashlib.sha256(np.round(np.log1p(c),12).astype('<f8').tobytes()).hexdigest()
                    for name,c in sample.curves.items()}
    ranked=sorted(all_rows,key=lambda r:(-r['cagr'],r['id']))
    qualified=[r for r in ranked if r['daily_dd']<=.35]
    return dict(start=str(FIRST),end=str(LAST),currency='USD',initial=10000,monthly_flow=0,tariff='base',
                included=len(ranked),within_drawdown=len(qualified),
                distinct_daily_paths=len(set(fingerprints.values())),
                distinct_within_drawdown=len({fingerprints[r['id']] for r in qualified}),
                archive_name_count=initial['inputs'],
                new_quarterly_rows=len(ranked)-initial['inputs'],top_absolute=ranked[:3],top_within_35=qualified[:3],
                limits='Counts portfolio IDs, including known daily-curve aliases and own-product passives. Previous funds, spot, cash FX, baskets, OTC CFD paths and spot exchange swing execution use product-specific cost conventions. Close-to-close DD, not peak intraday risk. 2020-only derivatives, alternative venue/quote sensitivities, C06 calendar phases and later research batches excluded; no prospective ranking or statement of tradability.')


def main():
    prices,peer,global_=map(raw,['NASDAQ100','SP500','GLOBAL'])
    plan=read(HERE/'protocollo.json')
    source=read(HERE/'attribution.json')
    if set(prices).intersection(peer.keys())!=set(prices):
        raise ValueError('Primary QQQ calendar differs from synchronized QQQ/SPY dates')
    signed=targets(prices,peer)
    base_tar=read(RESULT/'MULTI-03/protocollo.json')['tariffs']
    check_curves=[];all_books=[];common={}
    for key,folder in [('M','relativa'),('Q','trimestrale')]:
        archive=read(OLD/folder/'curve.json.gz')
        for tag,path in archive.items():
            a,venue,rule,lo,hi,tariff,deposit=tag.split('|')
            if (a,venue,tariff,deposit)!=('NASDAQ100','PRIMARY','base','0'):continue
            start,end=map(date.fromisoformat,[lo,hi])
            b=ledger(start,end,prices,signed[key],rule,.0003,1.,0)
            if len(path)!=len(b['path']):raise ValueError('Frozen curve length')
            worst=maximum(a-c for a,c in zip(path,b['path'],strict=True))
            if worst>1e-10:raise ValueError((tag,worst))
            check_curves.append(dict(schedule=key,rule=rule,start=lo,end=hi,days=len(path),max_error_unit_nav=worst))
    for group in source['books']:
        start,end=map(date.fromisoformat,group['period']);cost=group['cost'];deposit=group['contribution']
        for key,written in group['books'].items():
            a='GLOBAL' if key=='VT' else 'NASDAQ100'
            fee,flat=base_tar[cost][a]
            market=global_ if key=='VT' else prices
            rule='REL' if key in CALENDARS else 'PAC'
            b=ledger(start,end,market,signed.get(key),rule,fee/10000,flat,deposit)
            ca,dd=stats(b['path'])
            err=same_scalar(b['final'],written['final'],1.e-6)
            same_scalar(ca,written['cagr']);same_scalar(dd,written['dd'])
            if len(b['orders'])!=written['trades']:raise ValueError('Order count')
            if start==FIRST and cost=='base' and not deposit:
                common[key]=b
                if key in source['orders']:
                    for here,expected in zip(b['orders'],source['orders'][key],strict=True):
                        if here[0]!=expected[0]:raise ValueError('Wrong fill date')
                        same_scalar(here[1],expected[1],1.e-6);same_scalar(here[2],expected[2],1.e-7)
            all_books.append({'period':group['period'],'key':key,'cost':cost,'contribution':deposit,'final_usd_delta':err})
    m,q,p=[common[k] for k in ('M','Q','PAC')]
    mlog,qlog,plog=[np.diff(np.log(np.r_[1.,b['path']])) for b in (m,q,p)]
    dlog=mlog-qlog
    exposure=np.array(m['held'],int)-np.array(q['held'],int)
    gross=exposure*m['market'];residual=dlog-gross
    by_year={}
    for year in range(FIRST.year,LAST.year+1):
        mask=np.array([x.year==year for x in m['dates']])
        values={k:float(np.sum(v[mask])) for k,v in [('net_log_ratio',dlog),('gross_log_ratio',gross),
                                                      ('trading_cost_log_ratio',residual),('M',mlog),('Q',qlog),('PAC',plog)]}
        for k,y in values.items():same_scalar(y,source['annual'][str(year)][k])
        by_year[str(year)]=values
    excluded={}
    for k,ref in source['monthly_relative_wealth_excluding_calendar_periods'].items():
        years=k.split(',')
        value=expm1(sum(yr['net_log_ratio'] for y,yr in by_year.items() if y not in years))
        same_scalar(value,ref);excluded[k]=value
    strata={}
    for hm,hq in [(False,False),(True,True),(True,False),(False,True)]:
        mask=(np.asarray(m['held'])==hm)&(np.asarray(q['held'])==hq)
        strata[f'M{int(hm)}_Q{int(hq)}']={'calendar_days':int(mask.sum()),
                            'QQQ_sessions':int(sum(x and day in prices for x,day in zip(mask,m['dates']))),
                            'gross_log_edge':float(gross[mask].sum()),'net_log_edge':float(dlog[mask].sum()),
                            'fees_and_reserves_log_edge':float(residual[mask].sum())}
    spells=[]
    for sign,items in groupby(range(len(exposure)),key=lambda i:int(exposure[i])):
        group=list(items)
        if not sign:continue
        a,z=group[0],group[-1];start,end=m['dates'][a],m['dates'][z]
        traded=[m['dates'][i] for i in group if m['dates'][i] in prices]
        edge=float(gross[group].sum()); gross_qqq=float(np.sum(np.asarray(m['market'])[group]))
        before=max(d for d in prices if d<start)
        spells.append(dict(start=str(start),end=str(end),delta=sign,gross_log_edge=edge,qqq_log_return=gross_qqq,
                           preceding_session=str(before),first_eligible_return_session=str(traded[0]) if traded else None,
                           last_eligible_return_session=str(traded[-1]) if traded else None,calendar_days=len(group),
                           native_sessions=len(traded),end_portfolio_changes_on_close=end in prices))
    for r,t in zip(spells,source['disagreements'],strict=True):
        if (r['start'],r['end'],r['delta'])!=(t['start'],t['end'],t['delta']):
            raise ValueError('Spell dates or sign')
        for k in ['gross_log_edge','qqq_log_return']:same_scalar(r[k],t[k])
    costs=[]
    for d in source['fees_bridge']:
        monthly=d['contribution'];tariff=d['cost']
        rate,flat=base_tar[tariff]['NASDAQ100'];rate/=10000
        components={}
        for label,prop,fixed in [('zero',0,0),('fixed',0,flat),('proportional',rate,0),('both',rate,flat)]:
            def cagr(k):
                b=ledger(FIRST,LAST,prices,signed[k],'REL',prop,fixed,monthly)
                return stats(b['path'])[0]
            components[label]=100*(cagr('M')-cagr('Q'))
        gap=components['both'];fixed=.5*(components['fixed']-components['zero']+gap-components['proportional'])
        prop=gap-components['zero']-fixed
        checked=dict(gross_gap_pp=components['zero'],net_gap_pp=gap,fixed_pp=fixed,proportional_pp=prop)
        for k,v in checked.items():same_scalar(v,d[k])
        costs.append(dict(cost=tariff,contribution=monthly,**checked))
    rankings=common_rankings()
    beyond=sorted([(k,stats(b['path'])[0],stats(b['path'])[1]) for k,b in common.items() if k in ('Q-MAR','Q-FEB')],key=lambda x:-x[1])
    result=dict(protocol_sha=digest(HERE/'protocollo.json'),attribution_sha=digest(HERE/'attribution.json'),
                independent_code_sha=digest(Path(__file__)),historical_cutoff=plan['parent'],
                primary_sources={a:digest(file_for(a)) for a in ('NASDAQ100','SP500','GLOBAL')},
                frozen_curve_checks=check_curves,dates_checked_with_overlap=sum(x['days'] for x in check_curves),
                summary_wallets=len(all_books),max_final_usd_difference=max(r['final_usd_delta'] for r in all_books),
                orders_checked='All inventory transitions and date/notional/fee on common M / Q / PAC, one by one.',
                annual=by_year,mutually_exclusive_exposures=strata,disagreement_spells=spells,excluded_years_wealth=excluded,
                attribution_fees_pp=costs,
                qualification='Signal uses strict prior closes 252 aligned intervals apart; first eligible trading session on phase calendar. The four exposure strata apply to holdings at preceding close. Spell start equals the first calendar day after positions diverge, possibly a weekend. The prior session closes and first actual return-bearing session are distinct. Final spell day earns the preceding position return even when portfolios realign at its close. Zero-return weekends included only in calendar-day counts. Trading-cost/reserve contributions include costs on boundary dates when positions still matched going into the day. Phase-shift variants use earlier historical decisions to initialize their targets.',
                retrospective_rank=rankings,calendar_phase_diagnostics_excluded_from_rank=beyond)
    (HERE/'controllo-indipendente.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':
    main()
