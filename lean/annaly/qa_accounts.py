"""Replica indipendente della contabilità e sensibilità della ripartizione in once intere."""
import argparse
from collections import defaultdict, Counter
import json
from math import floor
from pathlib import Path

import numpy as np

from .qa_replay import CUT, START, DAY, DTYPE, DEFAULT, MODELS, epoch


def event_quotes(market, times, mult):
    t = np.array(times)
    bids, asks = np.full(len(t),np.nan), np.full(len(t),np.nan)
    for raw in sorted(market.glob('*.ticks')):
        arr = np.memmap(raw, DTYPE, 'r')
        valid = np.flatnonzero(t>=arr['ms'][0])
        if not len(valid):
            continue
        ii = np.searchsorted(arr['ms'],t[valid],side='right')-1
        b,a = arr['bid'][ii], arr['ask'][ii]
        half = (a-b)*mult/2
        bids[valid],asks[valid] = (a+b)/2-half,(a+b)/2+half
    if not np.isfinite(bids).all() or not np.isfinite(asks).all():
        raise ValueError('Quotazione precedente mancante')
    return zip(bids, asks)


def minute_ends(market):
    pieces = []
    for p in sorted(market.glob('*.ticks')):
        q = np.memmap(p,DTYPE,'r')
        times = q['ms'][np.searchsorted(q['ms'],START):np.searchsorted(q['ms'],CUT+1)]
        if len(times):
            # Last observation preceding a change of minute, preserving exact provider time.
            i = np.flatnonzero(np.r_[np.diff(times//60_000)!=0, True])
            pieces.extend(map(int,times[i]))
    return pieces


def allocate(total, balanced):
    size, extra = divmod(total,3)
    return [size+int(extra>0),size+int(extra>1),size] if balanced else [size,size,size+extra]


def run(paths,market,minutes,dep,mult,slip,fee,fin,balanced):
    roll = set(range((START//DAY+1)*DAY,CUT+1,DAY))
    inflows = {epoch('2026-10-01T00:00:00+00:00'):dep,epoch('2026-11-01T00:00:00+00:00'):dep}
    open_ = defaultdict(list)
    exits = defaultdict(list)
    for p in paths:
        if 'entry' in p:
            open_[p['entry']].append(p)
            for i,e in enumerate(p['exits']):
                exits[e['t']].append((p,i,e))
    times = sorted(set(minutes)|set(inflows)|roll|set(open_)|set(exits)|{START,CUT})
    held = {}
    cash = 10_000.
    curve = peak = 1.
    prior = cash
    mdd = 0.
    realized = []
    fees = financing = 0.
    counts = Counter()
    sizes = Counter()

    def value(b,a):
        net = cash
        gross = 0.
        risk = 0.
        for v in held.values():
            p = v['p']
            n = sum(v['legs'])
            sign = p['side']
            mark = (b if sign==1 else a) - sign*slip
            net += n*(sign*(mark-p['entry_px'])-fee)
            gross += n*mark
            risk += n*p['distance']
        return net,gross,risk

    def close_(p,order):
        nonlocal cash, fees
        v = held.get(p['id'])
        if v is None:
            return
        qty = v['legs']
        if order['action']=='partial':
            remain = floor(sum(qty)*order['fraction']+1e-12)
            remove = []
            for leg in qty:
                q = min(leg,remain)
                remove.append(q)
                remain -= q
        elif order['action']=='target':
            remove = [q if k==order['leg'] else 0 for k,q in enumerate(qty)]
        else:
            remove = qty.copy()
        n = sum(remove)
        cashflow = n*(p['side']*(order['px']-p['entry_px'])-fee)
        cash += cashflow
        fees += n*fee
        v['result'] += cashflow
        v['legs'] = [q-n for q,n in zip(qty,remove)]
        if not sum(v['legs']):
            realized.append(v['result'])
            del held[p['id']]

    for t,(b,a) in zip(times,event_quotes(market,times,mult)):
        if t in roll:
            for v in held.values():
                charge = sum(v['legs'])*(a+b)/2*fin/365.25
                cash -= charge
                v['result'] -= charge
                financing += charge
        flow = inflows.get(t,0)
        cash += flow
        exiting = sorted(exits.get(t,[]), key=lambda row:(row[0]['id'],row[1]))
        for p,_,o in exiting:
            if p['entry']<t:
                close_(p,o)
        for p in sorted(open_.get(t,[]),key=lambda row:row['id']):
            nav,gross,risk = value(b,a)
            budget = min(.005*nav,max(0.,.02*nav-risk))
            n = max(0,floor(min(budget/p['distance'],(3*nav-gross)/p['entry_px'])))
            if not n:
                counts['skips'] += 1
                continue
            cash -= n*fee
            fees += n*fee
            held[p['id']] = dict(legs=allocate(n,balanced),p=p,result=-n*fee)
            counts['opens'] += 1
            sizes[n] += 1
        for p,_,o in exiting:
            if p['entry']==t:
                close_(p,o)
        nav = value(b,a)[0]
        curve *= nav/(prior+flow)
        peak = max(peak,curve)
        mdd = max(mdd,1-curve/peak)
        prior = nav
    positive = sum(v for v in realized if v>0)
    negative = -sum(v for v in realized if v<0)
    return dict(ending_usd=float(prior),executed=counts['opens'],closed=len(realized),risk_skips=counts['skips'],
                win_rate=sum(v>0 for v in realized)/len(realized) if realized else None,
                profit_factor=positive/negative if negative else None,drawdown_1m=mdd,TWR=curve-1,
                commission_usd=fees,funding_usd=financing,
                tickets_under_3_oz=sum(n for size,n in sizes.items() if size<3),
                tickets_uneven_split=sum(n for size,n in sizes.items() if size%3!=0))


def main(opts):
    study=opts.private/'TELEGRAM-ANNALY-01'
    market=opts.private/'market'
    models=json.loads((study/'replay-private.json').read_text())
    original=json.loads((opts.public/'replay.json').read_text())
    mins=minute_ends(market)
    report={}
    for name,(_,mult,slip,fee,fin) in MODELS.items():
        report[name]={}
        for dep in (0,500):
            paths=models[name]['model_paths']
            base=run(paths,market,mins,dep,mult,slip,fee,fin,False)
            source=original['scenarios'][name]['accounts'][str(dep)]
            deltas={k:round(base[k]-source[k],8) for k in base if k in source and source[k] is not None}
            balanced=run(paths,market,mins,dep,mult,slip,fee,fin,True)
            report[name][str(dep)]=dict(primary_replica=base,primary_replica_minus_engine=deltas,
                                       balanced=balanced,difference_to_primary_usd=balanced['ending_usd']-base['ending_usd'])
    doc={'selection':'All positions and quote paths already generated by the primary engine. Only account replay/benchmark accounting are independent. Post-hoc sensitivity uses all positions with the same path assumptions.',
         'design':'Primary floors first two thirds and assigns residual to final tranche. Balanced scenario assigns residual ounces to TP1 then TP2. Both close discretionary fractions from earlier legs first.','accounts':report}
    (opts.public/'audit'/'accounts.json').write_text(json.dumps(doc,indent=2,allow_nan=False)+'\n')
    for name, scenarios in report.items():
        for dep, account in scenarios.items():
            print(name,dep,'primary',round(account['primary_replica']['ending_usd'],2),'balanced',round(account['balanced']['ending_usd'],2),
                  'PF',round(account['balanced']['profit_factor'],3),
                  'differences', {k:v for k,v in account['primary_replica_minus_engine'].items() if abs(v)>1e-6})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('public',type=Path)
    parser.add_argument('--private',type=Path,default=DEFAULT)
    main(parser.parse_args())
