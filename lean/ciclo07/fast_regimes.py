"""Split primary intraday and scalp exposure and USD trading costs by causal regime."""
import ast
import ctypes
import gzip
import hashlib
import inspect
import json
import subprocess
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
import numpy as np
from lean.ciclo07 import intraday_books as books, intraday_crypto as spot, intraday_quote as quotes
from lean.ciclo07.intraday_data import ROOT,CACHE,exness_hours,digest
from lean.multi03.core import save
from lean.multi04.margin_replay import inputs

LANES=('INTRADAY-01','SCALP-01')
OUTPUT=ROOT/'risultati/CICLO-07'


def read(f):return json.loads(gzip.decompress(f.read_bytes()))


def masks(regime,eligible):
    n=len(regime);recovery=np.zeros(n,bool);transition=np.zeros(n,bool);old=None;recover_count=count=0
    for i,phase in enumerate(regime):
        if not eligible[i]:continue
        if phase!=old and old is not None:
            count=5
            recover_count=20 if phase=='bull' else 0
        if count:transition[i]=True;count-=1
        if recover_count:recovery[i]=True;recover_count-=1
        old=phase
    return {**{label:regime==label for label in ('bull','bear','sideways','warmup')},
            'first_5_sessions_after_change':transition,'first_20_bull_sessions':recovery}


def summarize(book,phase,eligible,values,exposure_model):
    selections=masks(phase,eligible)
    split={}
    for name,mask in selections.items():
        section={'calendar_days':int(mask.sum()),'eligible':int(np.sum(eligible&mask))}
        if name in book['regimes'] and section['eligible']!=book['regimes'][name]['eligible_days']:
            raise ArithmeticError(('Regime dates changed',book['id'],name))
        for k,v in values.items():
            if v is None:section[k]=None
            elif k in ('fills','closed'):section[k]=int(round(v[mask].sum()))
            elif k=='exposure':
                section['exposure_calendar_average']=float(v[mask].mean()) if mask.any() else None
                valid=mask&eligible
                section['exposure_eligible_average']=float(v[valid].mean()) if valid.any() else None
                section['flat_eligible_days']=int(np.sum(valid & (v<=1e-12)))
            else:section[k]=float(v[mask].sum())
        split[name]=section
    n=len(phase);totals={k:None if v is None else float(v.sum()) for k,v in values.items()}
    wanted={'fees':book['fees'],'spread':book['spread'],'slippage':book['slippage'],
        'combined_spread_impact':book.get('combined_spread_impact'),'financing':book['financing'],
        'fills':book['orders'],'closed':book['closed'],'ending_reserve_change':book['ending_reserve'],
        'cash_cost':book['costs']-book['ending_reserve'],'including_end_reserve':book['costs'],'exposure':book['exposure']*n}
    gaps={}
    for k,b in wanted.items():
        if b is None:
            if values[k] is not None:raise ValueError(('Unidentified component',k))
            continue
        error=abs(totals[k]-b)
        gaps[k]=float(error)
        if error>1e-6+1e-9*abs(b):raise ValueError(('Totals',book['id'],k,totals[k],b))
    # Four disjoint phases sum to every included exposure-day, USD expense and fill.
    if not np.all(np.sum([selections[k] for k in ('bull','bear','sideways','warmup')],axis=0)==1):raise ValueError('Topology')
    return dict(id=book['id'],exposure_method=exposure_model,regimes=split,totals=totals,reconciliation_absolute_error=gaps)


def diffs(x):return np.diff(np.asarray(x,dtype=float),prepend=0.)


@lru_cache
def events(venue,asset):
    source='HistData' if venue.startswith('HistData') else venue
    hourly=inputs(asset) if source=='HistData' else exness_hours(asset)
    opp,_,_=quotes.collect(source,asset,hourly)
    last=np.flatnonzero(np.r_[np.diff(hourly['time']//86400)!=0,True])
    prices={books.EPOCH+timedelta(days=int(hourly['time'][i]//86400)):
            .5*(hourly['bid_close'][i]+hourly['ask_close'][i]) for i in last}
    return hourly,opp,prices


@lru_cache
def underlying(venue,asset):
    # Matched and full HistData windows use one opportunity extraction.
    base='HistData' if venue.startswith('HistData') else venue
    hourly,opps,hist=events(base,asset);days=books.calendar_for(venue);ph=books.regimes(days,hist)
    # The date eligibility set is deliberately identical to the original CFD account.
    timestamps=hourly['time']
    native={int(x) for x in np.unique(timestamps//86400)}
    elig=np.array([d.weekday()<5 and (d-books.EPOCH).days in native for d in days])
    return hourly,opps,days,ph,elig


def active_cfd(row,transactions,public):
    a=row['asset'];hourly,all_events,days,phase,eligible=underlying(row['venue'],a)
    lookup=all_events[row['rule'],row['cost']];positions={d:i for i,d in enumerate(public['dates'])}
    f,bp,prop=books.costs(a,row['cost'])[:3];nav=np.asarray(public['nav'])
    fees=np.zeros(len(nav));spread=fees.copy();slip=fees.copy();weighted=fees.copy();closed=fees.copy()
    for date_string,side,quantity,pnl,reason in transactions:
        j=positions[date_string];e=lookup[date_string]
        if e['reason']!=reason or e['direction']!=side:raise ValueError(('Event changed',row['id'],date_string))
        ep,xp=e['entry_price'],e['exit_price'];charge=quantity*(2*bp+prop*(ep+xp))
        if abs(quantity*side*(xp-ep)-charge-pnl)>1e-7:raise ArithmeticError('Ticket P&L')
        before=row['initial'] if j==0 else nav[j-1]
        fees[j]+=charge;spread[j]+=quantity*(e['entry_spread']+e['exit_spread']);slip[j]+=2*f*quantity
        weighted[j]+=quantity*ep/before*(e['exit']-e['entry'])/86400000
        closed[j]+=1
    debit=fees+spread+slip;zero=np.zeros(len(nav))
    return summarize(row,phase,eligible,dict(fees=fees,spread=spread,slippage=slip,combined_spread_impact=None,
        financing=zero,cash_cost=debit,including_end_reserve=debit,ending_reserve_change=zero,
        fills=2*closed,closed=closed,exposure=weighted),'Gross entry-price exposure weighted by elapsed time from actual entry quote to exit quote; flat between trades.')


def instrument_cfd():
    # Insert one read-only observer after completion of each full day in the frozen loop.
    tree=ast.parse(inspect.getsource(books.cfd_benchmark))
    func=tree.body[0];loop,=[s for s in func.body if isinstance(s,ast.For)]
    loop.body.extend(ast.parse('probe(fees,spread,impact,carry,orders,stops,exposure,qty*(slip+fixed+(bid-slip)*prop+(ask-bid)/2) if bid is not None else 0.)').body)
    ast.fix_missing_locations(tree)
    return compile(tree,'<CFD daily observer>','exec')


@lru_cache
def passive_cfd(venue,a):
    hourly,_,days,ph,eligible=underlying(venue,a)
    samples=[]
    env=dict(books.cfd_benchmark.__globals__,probe=lambda *w:samples.append(w))
    exec(instrument_cfd(),env)
    curve,flag,_,=env['cfd_benchmark'](days,hourly,a,'base',10000.,np.zeros(len(days)))
    if not np.array_equal(flag,eligible):raise ValueError('Passive calendar')
    v=np.asarray(samples)
    fees,spread,slip,financing,orders,closed,exposure,reserve=[diffs(s) for s in v.T]
    total=fees+spread+slip+financing
    result=dict(fees=fees,spread=spread,slippage=slip,combined_spread_impact=None,financing=financing,
        cash_cost=total,including_end_reserve=total+reserve,ending_reserve_change=reserve,fills=orders,closed=closed,exposure=exposure)
    return np.asarray(curve),ph,eligible,result


@lru_cache
def native():
    import ctypes as c
    src=Path(spot.__file__).with_name('intraday_spot.cpp')
    base=src.read_text()
    old='double* out=daily+6*d;'
    if base.count(old)!=1:raise ValueError('Unknown spot reporting site')
    # Arithmetic, fills and valuation are left intact. Output six additional cumulative fields.
    code=base.replace(old,'''double* out=daily+12*d;
            out[6]=spent_fee;out[7]=drag;out[8]=fills;out[9]=settled;
            out[10]=exposure/86400.;out[11]=held/scale*b[4]*cost;''')
    stem='report-'+hashlib.sha256(code.encode()).hexdigest()[:16]
    tmp=CACHE/(stem+'.cpp');so=CACHE/(stem+'.so')
    if not so.exists():
        tmp.write_text(code);subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC',str(tmp),'-o',str(so)],check=True)
    fun=ctypes.CDLL(str(so)).account
    fun.argtypes=spot.runner().argtypes;fun.restype=c.c_int
    return fun


@lru_cache
def raw_coin(a):
    t=spot.bars(a);days=books.calendar_for('Kraken');sg,hist,_=spot.goals(t,days);sg['PAC']=np.ones(len(days),dtype='i4')
    start=(days[0]-books.EPOCH).days
    first,last=np.searchsorted(t[:,0],[start*86400,(start+len(days))*86400])
    return t[first-1:last],days,sg,books.regimes(days,hist),start


def active_or_passive_spot(row,public):
    a=row['asset'];t,days,sg,ph,start=raw_coin(a);n=len(days)
    flags=np.ones(n,bool);daily=np.zeros((n,12));stats=np.zeros(15);pnls=np.zeros(n+5)
    r=row['rule'];enter,leave,_=quotes.INTRADAY.get(r,(0,0,'M1'))
    if row['cost']!='base' or row['initial']!=10000 or row['monthly']:raise ValueError('Reference only')
    flag=native()(t,len(t),sg[r],np.zeros(n),start,n,840+enter,840+leave,int(r=='PAC'),0,row['cap'],.004,.001,
       10000.,100000 if a=='BTC' else 1000000,daily,stats,pnls)
    if flag or not np.allclose(daily[:,0],public['nav'],rtol=1e-10,atol=1e-7):raise ValueError(('Crypto equity discrepancy',row['id']))
    fees,drag,count,closed,exposure,res=map(diffs,daily[:,6:].T);debit=fees+drag
    return summarize(row,ph,flags,dict(fees=fees,spread=None,slippage=None,combined_spread_impact=drag,
        financing=np.zeros(n),cash_cost=debit,including_end_reserve=debit+res,ending_reserve_change=res,fills=count,closed=closed,exposure=exposure),
        'Time-weighted spot gross value at the last minute price divided by cash plus marked spot; no holdings outside filled slices. Time to next observed print uses the preceding position as in the frozen engine.')


def main():
    for lane in LANES:
        p=OUTPUT/lane
        spec=read(p/'accounts.json.gz');public=read(p/'curves.json.gz');logs=read(p/'transactions.json.gz')
        rows=[]
        for r in spec:
            if r['id'] not in public:continue
            curve=public[r['id']]
            if r['venue']=='Kraken':entry=active_or_passive_spot(r,curve)
            elif r['is_passive']:
                nav,phase,eligible,fields=passive_cfd(r['venue'],r['asset'])
                if not np.allclose(nav,curve['nav'],rtol=1e-10,atol=1e-7):raise ValueError('CFD NAV discrepancy')
                entry=summarize(r,phase,eligible,fields,'End-of-calendar-day gross quantity times last midpoint / liquidation NAV, matching the CFD passive account. Closed-day marks carried forward.')
            else:entry=active_cfd(r,logs.get(r['id'],[]),curve)
            rows.append(entry)
        if set(public)!={v['id'] for v in rows}:raise ArithmeticError('Missing reference')
        keys=sorted({k for v in rows for k in v['reconciliation_absolute_error']})
        maxerr={k:max(v['reconciliation_absolute_error'].get(k,0.) for v in rows) for k in keys}
        save(p/'costi-regimi.json.gz',dict(id=lane+' phase accounting',curve_sha=digest(p/'curves.json.gz'),accounts_sha=digest(p/'accounts.json.gz'),
            code_sha=digest(Path(__file__)),coverage=len(rows),definitions='All 10k zero-flow base public curves, including independent and matched venues. bull/bear/sideways/warmup partition every calendar day; strictly prior 126 observations and +/-10%. first_5_sessions_after_change / first_20_bull_sessions overlap underlying phases; they are diagnostics, never additive. charged CFD costs include measured half spreads, modeled slip/commission and financing; for Kraken use combined allowance, individual spread and slippage are unidentified. Frozen account costs include the terminal estimated reserve. Including_end_reserve is cash costs plus daily change in reserve; exposure totals are exposure-days; calendar/regime averages are also provided.',rows=rows,max_reconciliation_error=maxerr))
        print(lane,len(rows),maxerr,flush=True)


if __name__=='__main__':main()
