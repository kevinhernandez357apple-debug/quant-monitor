"""Frozen QQQ relative-momentum calendar audit. All metrics use the same trading dates."""
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta
import gzip
import json
import math
from pathlib import Path

import numpy as np
from lean.ciclo05.relative import market
from lean.multi03.core import SPECS, sha

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'risultati/CICLO-06/qqq'
OLD = ROOT/'risultati/CICLO-05'
START, END = date(2017,1,1), date(2026,9,30)
MONTHS = {'M': set(range(1,13)), 'Q': {1,4,7,10}, 'Q-FEB': {2,5,8,11}, 'Q-MAR': {3,6,9,12}}


def native(asset):
    book = market(asset)
    return dict(zip(book.dates,book.series.prices))


def decisions(qqq, spy):
    sessions = sorted(qqq.keys() & spy.keys())
    schedules = {key:{} for key in MONTHS}
    weights = dict.fromkeys(MONTHS, 0)
    last_month = None
    for i, day in enumerate(sessions):
        month = day.year,day.month
        if month != last_month and i >= 253:
            first,last = sessions[i-253],sessions[i-1]
            target = int(qqq[last]/qqq[first] > spy[last]/spy[first])
            for key, months in MONTHS.items():
                if day.month in months:
                    weights[key] = target
        last_month = month
        for key, w in weights.items():
            schedules[key][day] = w
    return schedules


def ledger(prices, targets, start, end, bp, fixed, contribution):
    cash, shares, fund_units = 10000.,0.,10000.
    last_nav, last_unit = 10000.,1.
    sessions = sorted(prices)
    mark = prices[sessions[bisect_left(sessions,start)-1]]
    annual, fills, daily = {}, [], []
    prev_target = None
    n = (end-start).days+1
    for i in range(n):
        d = start+timedelta(days=i)
        prior_mark = mark
        invested = shares>0
        if i and d.day==1:
            cash += contribution
            fund_units += contribution/last_unit
        market_return = 0.
        if d in prices:
            mark = prices[d]
            market_return = math.log(mark/prior_mark)
            w = targets[d] if targets is not None else 1
            if w and cash>fixed:
                notional = (cash-fixed)/(1+bp)
                shares += notional/mark
                cash = 0.
                fills.append((str(d),notional,notional*bp+fixed))
            elif not w and shares*mark>fixed:
                notional = shares*mark
                cash += notional*(1-bp)-fixed
                fills.append((str(d),-notional,notional*bp+fixed))
                shares = 0.
            prev_target = w
        last_nav = cash+max(0.,shares*mark*(1-bp)-fixed)
        unit = last_nav/fund_units
        change = math.log(unit/last_unit)
        annual[d.year] = annual.get(d.year,0.)+change
        daily.append((change, invested, market_return, unit, prev_target))
        last_unit = unit
    hist = np.array([1.]+[r[3] for r in daily])
    summary = dict(final=last_nav, cagr=last_unit**(365.25/n)-1,
                   dd=float(np.max(1-hist/np.maximum.accumulate(hist))),
                   fees=sum(f[-1] for f in fills),reserve=shares*mark*bp+(fixed if shares else 0.),
                   trades=len(fills),annual={str(y):math.expm1(r) for y,r in annual.items()})
    return summary, daily, fills


def frozen(freq):
    name='relativa' if freq=='M' else 'trimestrale'
    receipt=json.loads((OLD/name/'esito.json').read_bytes())
    for f,h in receipt['outputs'].items():
        assert sha(OLD/name/f)==h
    return {(r['cost'],r['deposit']):r['books']['REL'] for r in json.load(gzip.open(OLD/name/'conti.json.gz'))
            if r['asset']=='NASDAQ100' and r['venue']=='PRIMARY' and r['period']==[str(START),str(END)]}


def main():
    protocol=json.loads((OUT/'protocollo.json').read_bytes())
    for f,h in protocol['data'].items():
        assert sha(OLD/f)==h
    q,s,v=native('NASDAQ100'),native('SP500'),native('GLOBAL')
    targets=decisions(q,s)
    checked={freq:frozen(freq) for freq in ('M','Q')}
    books, detail, spells, components = [], {}, [], []
    periods=[(START,END),(date(2026,10,1),min(max(q),max(s),max(v)))]
    for start,end in periods:
        if end<start: continue
        for cost,t in SPECS['tariffs'].items():
            if cost not in ('base','stress'):continue
            bp,flat=t['NASDAQ100']; bp/=10000
            for flow in (0,500):
                row={}
                for key in list(MONTHS)+['PAC','VT']:
                    px=v if key=='VT' else q
                    b,path,fills=ledger(px,targets.get(key),start,end,bp,flat,flow)
                    if start==START and key in checked:
                        old=checked[key][cost,flow]
                        for field in ('final','cagr','dd','fees'):
                            assert math.isclose(b[field],old[field],rel_tol=1e-9,abs_tol=1e-9),(key,field,b[field],old[field])
                        assert b['trades']==old['orders']
                    row[key]=b
                    if (start,cost,flow)==(START,'base',0) and key in ('M','Q','PAC'):
                        detail[key]=(path,fills)
                books.append(dict(period=[str(start),str(end)],cost=cost,contribution=flow,books=row))
                if start!=START:continue
                gap={}
                for label,prop,fix in [('none',0,0),('fixed',0,flat),('proportional',bp,0),('both',bp,flat)]:
                    all_cagr=[ledger(q,targets[key],start,end,prop,fix,flow)[0]['cagr'] for key in ('M','Q')]
                    gap[label]=100*(all_cagr[0]-all_cagr[1])
                a=(gap['fixed']-gap['none']+gap['both']-gap['proportional'])/2
                b=(gap['proportional']-gap['none']+gap['both']-gap['fixed'])/2
                assert math.isclose(gap['none']+a+b,gap['both'])
                components.append(dict(cost=cost,contribution=flow,gross_gap_pp=gap['none'],fixed_pp=a,
                                       proportional_pp=b,net_gap_pp=gap['both']))
    ym=defaultdict(lambda:defaultdict(float))
    last=None
    for i,(m,qday,bench) in enumerate(zip(detail['M'][0],detail['Q'][0],detail['PAC'][0],strict=True)):
        d=START+timedelta(days=i)
        net=m[0]-qday[0]
        delta=int(m[1])-int(qday[1])
        gross=delta*m[2]
        yr=ym[str(d.year)]
        yr['net_log_ratio']+=net
        yr['gross_log_ratio']+=gross
        yr['trading_cost_log_ratio']+=net-gross
        for key,r in [('M',m),('Q',qday),('PAC',bench)]: yr[key]+=r[0]
        if delta:
            if not last or delta!=last['delta']:
                last={'start':str(d),'end':str(d),'delta':delta,'gross_log_edge':0.,'qqq_log_return':0.}
                spells.append(last)
            last['end']=str(d)
            last['gross_log_edge']+=gross;last['qqq_log_return']+=m[2]
        else:last=None
    # Independent telescoping sum across all calendar days, including entry/exit costs.
    netsum=sum(y['net_log_ratio'] for y in ym.values())
    assert abs(netsum-math.log(detail['M'][0][-1][3]/detail['Q'][0][-1][3]))<1e-10
    assert abs(sum(s['gross_log_edge'] for s in spells)-sum(y['gross_log_ratio'] for y in ym.values()))<1e-10
    exclusions={','.join(years) or 'none':math.expm1(sum(y['net_log_ratio'] for k,y in ym.items() if k not in years))
                for years in [[],['2022'],['2023'],['2022','2023']]}
    result=dict(protocol=sha(OUT/'protocollo.json'),price_sha={a:sha(market(a).path) for a in ['NASDAQ100','SP500','GLOBAL']},
                books=books,annual=ym,disagreements=spells,fees_bridge=components,
                monthly_relative_wealth_excluding_calendar_periods=exclusions,
                orders={k:v[1] for k,v in detail.items()},old_books_reconciled=8)
    (OUT/'attribution.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
