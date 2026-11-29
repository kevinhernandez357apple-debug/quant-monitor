"""Comparable daily statistics for distinct, funded portfolios; isolated days stay isolated."""
from collections import defaultdict
import csv
import gzip
import itertools
import json
from pathlib import Path
from statistics import mean

import numpy as np
from lean.ciclo08.crypto_data import digest, store, ROOT
from lean.ciclo08.integrate import holm

BASE=ROOT/'risultati/CICLO-09'
EPS=1e-8


def read(path):
    with gzip.open(path,'rt') as f:return json.load(f)


def wins(values):
    return sum(v>EPS for v in values)


def path(values,contiguous):
    gain=[v for v in values if v>EPS];loss=[v for v in values if v< -EPS]
    longest=run=0
    for p in values:
        run=run+1 if p< -EPS else 0
        longest=max(longest,run)
    return dict(positive_days=len(gain),negative_days=len(loss),zero_days=len(values)-len(gain)-len(loss),
        mean_positive_day=mean(gain) if gain else None,mean_negative_day=mean(loss) if loss else None,
        worst_day=min(values),longest_calendar_loss_run=longest if contiguous else None,
        green_complete_7d=sum(sum(values[i:i+7])>EPS for i in range(0,len(values),7) if len(values[i:i+7])==7) if contiguous else None,
        complete_7d=len(values)//7 if contiguous else None)


def wallet_row(venue, rule, asset, initial, cost, first, last, pnl, closed_pnl, closed, own, locked, peak, contiguous):
    n=len(pnl)
    assert len(closed_pnl)==len(own)==n
    r=dict(venue=venue,asset=asset,rule=rule,start=first,end_inclusive=last,capital_usd=initial,cost=cost,
        continuous_wallet=contiguous,observed_days=n,round_trips=closed,round_trips_per_day=closed/n,
        mtm_usd_per_day=mean(pnl),realized_cycles_usd_per_day=mean(closed_pnl),
        realized_usd_per_cycle=sum(closed_pnl)/closed if closed else None,passive_usd_per_day=mean(own),
        cash_usd_per_day=0,avg_deployed_usd=locked,peak_deployed_usd=peak)
    if contiguous:r.update(final_usd=initial+sum(pnl),own_final_usd=initial+sum(own))
    else:r.update(mean_end_of_day_usd=initial+mean(pnl),own_mean_end_of_day_usd=initial+mean(own))
    for label,series in [('nav',pnl),('realized',closed_pnl)]:
        r.update({label+'_'+k:v for k,v in path(series,contiguous).items()})
    return r


def bybit():
    out=[];oct_root=ROOT/'risultati/CICLO-08/CRYPTO'
    old_curves=read(oct_root/'curves.json.gz')
    new_books=read(BASE/'CONTINUO/conti.json.gz')
    new_own={(r['start'],r['initial'],r['cost']):r['nav'] for r in new_books if r['rule']=='PAC'}
    for folder,accountfile in [('PULL60','conti'),('CONTINUO','utili-chiusi')]:
        accounts=read(BASE/folder/(accountfile+'.json.gz'))
        journal=read(BASE/folder/'giorni.json.gz')
        for r in accounts:
            key=r['id'];d=journal[key];cap=r['initial']
            native=old_curves[key]['own_nav'] if folder=='PULL60' else new_own[r['window'],cap,r['cost']]
            own=np.diff(native,prepend=cap)
            row=wallet_row('Bybit Global','PULL60','ETH',cap,r['cost'],d[0]['date'],d[-1]['date'],
                 [v['nav_change'] for v in d],[v['closed_usd'] for v in d],r['round_trips'],own,
                 r['avg_committed_usd'],r['peak_committed_usd'],True)
            for kind in ('nav','closed'):
                stats=r[kind+'_week_counts'];name='realized' if kind=='closed' else 'nav'
                row[name+'_positive_iso_weeks_including_partial']=stats['green']
                row[name+'_iso_weeks_including_partial']=stats['total']
            row.update(fees_usd=r['ending']['fees_fill_usd'],spread_usd=r['ending']['spread_usd'],
                       slippage_usd=r['ending']['slippage_usd'],fx_entry_usd=r['ending']['usd_fx_initial_cost'],
                       fx_terminal_reserve_usd=r['ending']['terminal_fx_usd'],capital_basis='time-weighted ETH acquisition cost in USD',
                       validation='seen-C08' if folder=='PULL60' else 'untouched-for-rule historical continuation')
            if abs(row['final_usd']-r['final'])>EPS or abs(row['own_final_usd']-r['passive_final'])>EPS:
                raise ArithmeticError(key)
            out.append(row)
    return out


def kraken():
    grouped=defaultdict(list)
    for r in read(BASE/'KRAKEN/accounts.json.gz'):
        if r['primary'] and not r['is_passive']:
            grouped[r['cohort'],r['asset'],r['rule'],r['initial'],r['cost']].append(r)
    out=[]
    for (cohort,asset,rule,initial,cost),group in sorted(grouped.items()):
        group.sort(key=lambda r:r['start'])
        row=wallet_row('Kraken USD',rule,asset,initial,cost,group[0]['start'],group[-1]['start'],
             [r['final']-initial for r in group],[r['roundtrip_pnl_sum'] for r in group],sum(r['closed'] for r in group),
             [r['own_final']-initial for r in group],mean(r['avg_deployed_usd'] for r in group),
             max(r['peak_deployed_usd'] for r in group),False)
        row.update(validation='isolated-'+cohort,native_dates='|'.join(r['start'] for r in group),
               capital_basis='minute-marked spot exposure (USD), fresh capital each date',fees_usd=sum(r['fees'] for r in group),
               spread_usd=sum(r['spread'] for r in group),slippage_usd=sum(r['slippage'] for r in group),fx_entry_usd=0,
               fx_terminal_reserve_usd=0)
        out.append(row)
    return out


def sign_p(blocks):
    observed=sum(blocks)
    values=[sum(sign*x for sign,x in zip(signs,blocks)) for signs in itertools.product((-1,1),repeat=len(blocks))]
    return sum(s>=observed-1e-12 for s in values)/len(values)


def bootstrap():
    r=read(BASE/'CONTINUO/conti.json.gz')
    records={}
    for initial,cost in itertools.product((100,1000,10000),('base','stress')):
        ids=[x for x in r if x['initial']==initial and x['cost']==cost]
        bins=[];adv=[]
        for start in sorted({x['start'] for x in ids}):
            a=next(x for x in ids if x['start']==start and x['rule']=='PULL60')
            b=next(x for x in ids if x['start']==start and x['rule']=='PAC')
            if a['dates']!=b['dates'] or len(a['dates'])!=21:raise ValueError('Unmatched window')
            p=np.diff(a['nav'],prepend=initial)/initial
            q=np.diff(b['nav'],prepend=initial)/initial
            bins.extend(p.reshape(3,7).sum(axis=1));adv.extend((p-q).reshape(3,7).sum(axis=1))
        pc=sign_p(bins);pp=sign_p(adv)
        records[f'{initial}-{cost}']=dict(cash=pc,own=pp,joint=max(pc,pp),blocks=6)
    adjusted=holm({k:v['joint'] for k,v in records.items()})
    for k,v in records.items():v['holm']=adjusted[k]
    return records


def screen(rows):
    tests=[]
    for venue in ('Kraken USD','Bybit Global'):
        periods=['isolated-early','isolated-late'] if venue=='Kraken USD' else ['2026-02-22','2026-03-15']
        keys={(r['asset'],r['rule'],r['capital_usd']) for r in rows if r['venue']==venue}
        for asset,rule,capital in sorted(keys):
            subsets=[]
            for p in periods:
                sample=[r for r in rows if r['venue']==venue and r['asset']==asset and r['rule']==rule
                        and r['capital_usd']==capital and p in (r['validation'],r['start'])]
                assert {r['cost'] for r in sample}=={'base','stress'} and len(sample)==2
                both=all(r['mtm_usd_per_day']>EPS and r['realized_cycles_usd_per_day']>EPS for r in sample)
                subsets.append(dict(period=p,both_costs_profit=both,also_beat_own=both and all(
                       r['mtm_usd_per_day']>r['passive_usd_per_day']+EPS for r in sample)))
            tests.append(dict(venue=venue,asset=asset,rule=rule,initial=capital,periods=subsets,
                         profitable_later_base_and_stress=subsets[-1]['both_costs_profit'],
                         profitable_both_periods=all(v['both_costs_profit'] for v in subsets)))
    return tests


def run():
    rows=bybit()+kraken()
    out=BASE/'conti-giornalieri.csv'
    cols=list(dict.fromkeys(k for r in rows for k in r))
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols,lineterminator='\n');w.writeheader();w.writerows(rows)
    tests=screen(rows)
    store(BASE/'verdetto.json',dict(matched=len(tests),positive_later_in_stress=sum(t['profitable_later_base_and_stress'] for t in tests),
        tests=tests,sign_test_holdout=bootstrap(),csv_sha256=digest(out)))


if __name__=='__main__':
    run()
