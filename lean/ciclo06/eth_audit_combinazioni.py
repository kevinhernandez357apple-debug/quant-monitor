"""Native minute capacity transfer for two already-frozen daily combinations."""
from datetime import date,timedelta
from hashlib import sha256
import gzip
import json
from pathlib import Path
import numpy as np
from lean.audit05.swing import source,signal,stamp
from lean.swing05.inputs import load_market
from .swing_signals import build
from .eth_audit_matrix import executable,native,wallet
from .eth_audit_ledger import put
from .eth_audit_data import PUBLIC,digest

RULES=('PAC','EMA16','BREAK40x20','BLEND','AGREE')


def targets():
    daily=source('Kraken','ETH')['D1']
    reference=np.asarray(daily)
    primary=load_market('ETH','D1')[0]
    last=stamp('2026-09-30')
    primary=primary[primary[:,0]<=last]
    reference=reference[reference[:,0]<=last]
    if not np.array_equal(primary,reference):raise ValueError('Different D1 candles')
    second=signal(reference)
    fast=np.array(second['EMA16']);breakout=np.array(second['BREAK40x20'])
    goals=dict(PAC=np.ones(len(reference)),EMA16=fast,BREAK40x20=breakout,
               BLEND=.5*fast+.5*breakout,AGREE=np.minimum(fast,breakout))
    primary_goals=build(primary,{})
    for name,w in goals.items():
        if not np.array_equal(w,primary_goals[name]):raise ValueError(f'Different targets {name}')
    return reference,goals


def main():
    spec=json.loads((PUBLIC/'protocollo-combinazioni.json').read_text())
    repo=PUBLIC.parents[2]
    for path,h in spec['input_hashes'].items():
        if digest(PUBLIC.parent/path)!=h:raise ValueError(f'Source changed {path}')
    for path,h in spec['unchanged_engine_hashes'].items():
        if digest(repo/path)!=h:raise ValueError(f'Engine changed {path}')
    engine=executable();b=native();d,full=targets()
    with gzip.open(PUBLIC/'esecuzioni-frazionate.json.gz','rt') as source_file:
        frozen={(r['start'],r['rule'],r['cap'],r['cost'],r['deposit'],r['adverse_price']):r for r in json.load(source_file)
                if r['venue']=='Kraken' and r['resolution_s']==60 and r['start'] in ('2017-01-01','2020-01-01')}
    out=[];traces={}; checks=0; max_delta=0.
    clock=d[:,0]; prices=d[:,4]; weights_digest={}
    for key,w in full.items():
        weights_digest[key]=sha256(np.column_stack([clock,w]).astype('<f8').tobytes()).hexdigest()
    for left in ('2017-01-01','2020-01-01'):
        right='2026-09-30';begin,end=map(date.fromisoformat,(left,right))
        days=[begin+timedelta(days=i) for i in range((end-begin).days+1)]
        stamps=np.arange(stamp(left),stamp(right)+1,86400)
        today=clock.searchsorted(stamps)
        prior=today-1
        close_change=prices[prior]/prices[prior-126]-1.
        labels=np.where(close_change>.10,'bull',np.where(close_change<-.10,'bear','sideways'))
        goal={k:w[today-2] for k,w in full.items()}
        months=np.array([float(i!=0 and day.day==1) for i,day in enumerate(days)])
        dates=[str(day) for day in days]
        traces[left]=dict(dates=dates,nav_unit={})
        for cap in spec['capacity']:
            for cost,(fee,impact) in spec['costs'].items():
                for deposit in (0,500):
                    flow=months*deposit
                    for extreme in (False,True):
                        books={};profiles={}
                        for rule in RULES:
                            retained={}
                            def capture(*args):
                                code=engine(*args)
                                retained['nav']=args[-2][:,0].copy()
                                return code
                            book=wallet(capture,b,60,goal[rule],flow,days,left,right,cap,fee,impact,extreme)
                            curve=retained['nav'];books[rule]=book
                            logret=np.diff(np.log(np.r_[1.,curve]))
                            profiles[rule]={z:dict(days=int((labels==z).sum()),compounded=np.expm1(logret[labels==z].sum())) for z in ('bull','bear','sideways')}
                            if rule in ('PAC','EMA16','BREAK40x20'):
                                old=frozen[(left,rule,cap,cost,deposit,extreme)]['book']
                                delta=abs(book['final']-old['final']);max_delta=max(max_delta,delta);checks+=1
                                if delta>1e-6 or abs(book['daily_dd']-old['daily_dd'])>1.e-11 or book['orders']!=old['orders']:
                                    raise ValueError('Parent results differ')
                            elif cost=='base' and not deposit and not extreme:
                                traces[left]['nav_unit'][f'{rule}|{cap}']=curve.tolist()
                        vt=frozen[(left,'PAC',cap,cost,deposit,extreme)]['vt_cagr']
                        for rule in ('BLEND','AGREE'):
                            book=books[rule]
                            delta={k:100*(book['cagr']-books[k]['cagr']) for k in RULES if k!=rule}
                            annual={k:{year:100*(ret-books[k]['annual'][year]) for year,ret in book['annual'].items()} for k in ('PAC','EMA16','BREAK40x20','BLEND') if k!=rule}
                            wins={p:dict(above=sum(v>1e-8 for y,v in years.items() if y<'2026'),below=sum(v< -1e-8 for y,v in years.items() if y<'2026')) for p,years in annual.items()}
                            out.append(dict(venue='Kraken',resolution_s=60,rule=rule,start=left,end=right,cap=cap,cost=cost,deposit=deposit,adverse_price=extreme,
                                            parents=['EMA16','BREAK40x20'] if rule=='BLEND' else ['BLEND'],book=book,regimes=profiles[rule],annual_excess_pp=annual,
                                            own_cagr=books['PAC']['cagr'],vt_cagr=vt,excess_pp=delta['PAC'],full_year_wins_losses=wins,
                                            control_cagr={k:books[k]['cagr'] for k in RULES if k!=rule},control_dd={k:books[k]['daily_dd'] for k in RULES if k!=rule},excess_vs_controls_pp=delta))
    if len(out)!=96 or checks!=144 or sum(len(v['nav_unit']) for v in traces.values())!=12:
        raise ValueError('Unexpected result size')
    put(PUBLIC/'esecuzioni-combinazioni.json.gz',out)
    put(PUBLIC/'curve-combinazioni.json.gz',dict(units='USD NAV per unit, 1 before the first open.',filters='Kraken ETH/USD M1 base close zero flows',windows=traces))
    put(PUBLIC/'verifica-combinazioni.json',dict(prereg_sha256=digest(PUBLIC/'protocollo-combinazioni.json'),
            data_rows=len(clock),first_utc_s=clock[0],last_utc_s=clock[-1],matched_ohlcv_fields=6,signal_differences=0,signal_sha256_with_utc_seconds=weights_digest,
            signal_frequencies={k:{str(state):int(np.sum(w==state)) for state in np.unique(w)} for k,w in full.items()},
            parents_replayed=checks,max_parent_nav_difference_usd=max_delta,children_cases=len(out),curves=12,
            result_sha256=digest(PUBLIC/'esecuzioni-combinazioni.json.gz'),curve_sha256=digest(PUBLIC/'curve-combinazioni.json.gz')))


if __name__=='__main__':main()
