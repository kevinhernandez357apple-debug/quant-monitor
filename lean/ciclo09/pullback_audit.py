"""Paired Bybit ETH PULL60 economic audit of original quarter-window C08 receipts."""
from collections import Counter,defaultdict
from datetime import date
from pathlib import Path
import json
import statistics
import numpy as np
from lean.ciclo08.crypto_data import ROOT,PRIVATE,digest,store,windows
from lean.ciclo08.crypto_run import src_records,parse
from lean.ciclo08.crypto_engine import decisions,load_grid,phases,fx_grid
from .pullback_replay import run,pull_signals,STEPS

PUBLIC=ROOT/'risultati/CICLO-09/PULL60'
BASE=ROOT/'risultati/CICLO-08/CRYPTO'


def counts(xs):
    a=list(xs);green=sum(1 for x in a if x>1e-8);red=sum(1 for x in a if x< -1e-8)
    streak={};pos=neg=0
    for x in a:
        pos=pos+1 if x>1e-8 else 0
        neg=neg+1 if x< -1e-8 else 0
        streak['longest_wins']=max(streak.get('longest_wins',0),pos)
        streak['longest_losses']=max(streak.get('longest_losses',0),neg)
    return dict(total=len(a),green=green,red=red,zero=len(a)-green-red,**streak)


def aggregate(days,key):
    bucket=defaultdict(list)
    for day in days:bucket[key(day)].append(day)
    out={}
    for group,ds in bucket.items():
        amt=lambda k:sum(d[k] for d in ds)
        good=[d for d in ds if d['closed']]
        out[group]=dict(days=len(ds),days_with_closes=len(good),nav_pnl_usd=amt('nav_change'),closed_pnl_usd=amt('closed_usd'),
                        closed_pnl_usdt=amt('closed_usdt'),sale_realized_usd=amt('sale_realized_usd'),
                        orders=amt('order_buys')+amt('order_sells'),complete_trades=amt('closed'),raw_signals=amt('signals'),
                        completed_per_calendar_day=amt('closed')/len(ds),
                        nav_days=counts(d['nav_change'] for d in ds),closed_days=counts(d['closed_usd'] for d in ds),
                        fees=amt('fees_usd'),spread=amt('spread_usd'),slippage=amt('slippage_usd'),
                        mean_commit_usd=amt('avg_committed_usd')/len(ds),peak_commit_usd=max(d['peak_committed_usd'] for d in ds),
                        mean_marked_usd=amt('mean_spot_observed_usd')/len(ds),
                        peak_marked_usd=max(d['peak_spot_observed_usd'] for d in ds),hours_open=amt('held_seconds')/3600)
    return out


def prep(a,original,period,private_logs):
    daily=a['daily'];end=a['ending'];strict=[v for v in a['trades'].values() if 'close_day' in v]
    complete=[t['strict_usd'] for t in strict]
    nav0=[d['nav'] for d in daily];current=nav0[-1]
    size=original['initial']
    row=dict(id=original['id'],initial=size,cost=original['cost'],window=period,final=current,
        net=current-size,passive_final=original['own_final'],reported_closed=original['closed'],round_trips=len(strict),
        entries=len(a['trades']),execution_count=len(a['orders']),day_count=len(daily),trades_per_calendar_day=len(strict)/len(daily),
        days_with_closed=sum(d['closed']>0 for d in daily),days_with_entry=sum(d['order_buys']>0 for d in daily),
        net_nav_per_day=(current-size)/len(daily),completed_strict_usd=sum(complete),
        completed_native_usdt=sum(t['net_usdt'] for t in strict),completed_native_at_exit_usd=sum(t['at_sell_fx_usd'] for t in strict),
        uncompleted_sales_strict_usd=sum(t['strict_usd'] for t in a['trades'].values() if 'close_day' not in t),
        orphan_sales_strict_usd=a['orphan'].get('strict_usd',0.),completed_usd_per_calendar_day=sum(complete)/len(daily),
        nav_day_counts=counts(d['nav_change'] for d in daily),closed_day_counts=counts(d['closed_usd'] for d in daily),
        closed_day_counts_on_active_days=counts(d['closed_usd'] for d in daily if d['closed']),
        round_trip_counts=counts(complete),average_net_closed_trade_usd=statistics.mean(complete) if complete else None,
        median_net_closed_trade_usd=statistics.median(complete) if complete else None,
        min_trade_usd=min(complete,default=None),max_trade_usd=max(complete,default=None),
        profit_factor_completed=(sum(max(0.,x) for x in complete)/(-sum(min(0.,x) for x in complete))) if any(x<0 for x in complete) else None,
        median_holding_hours=statistics.median((t['exit_us']-t['entry_us'])/3.6e9 for t in strict) if strict else None,
        overall=aggregate(daily,lambda x:'all')['all'],ending=end,counts=dict(Counter(a['admission'].values())),
        engine_rejections=a['counters'],market_peak_drawdown=a['dd'],exposure_fraction=a['held_fraction'])
    for k in ('avg_committed_usd','peak_committed_usd','avg_marked_eth_usd','peak_observed_eth_usd','avg_eth_weight','peak_minute_eth_weight'):row[k]=a[k]
    row['weeks']=aggregate(daily,lambda d:'%d-W%02d'%date.fromisoformat(d['date']).isocalendar()[:2])
    row['regimes']=aggregate(daily,lambda d:d['regime'])
    row['nav_week_counts']=counts(v['nav_pnl_usd'] for v in row['weeks'].values())
    row['closed_week_counts']=counts(v['closed_pnl_usd'] for v in row['weeks'].values())
    old_signalclose=abs(row['completed_native_at_exit_usd']-original['roundtrip_pnl_sum'])
    old_real=abs(end['usd_realized_usdt_at_sell_fx']-original['realized'])
    parent_orders=np.asarray(private_logs[original['id']]);orders=np.asarray(a['orders'])
    if len(parent_orders)!=len(orders):raise ValueError('old order count')
    per=np.abs(parent_orders-orders).max(axis=0).tolist()
    old_curve=original['nav']
    check=dict(max_event_differences=dict(zip(['timestamp_us','side','quantity','price','fee_usdt','fx','cash_usdt','spot_qty','fee_rate'],per)),
               max_daily_nav_difference=max(abs(x-y) for x,y in zip(nav0,old_curve)),
               parent_all_sale_realized_at_sell_fx_diff=old_real,parent_round_trip_realized_at_sell_fx_diff=old_signalclose,
               max_daily_reconciliation=max(d['closing']['max_bridge_err_usd'] for d in daily))
    if (max(per)>1e-6 or max(check['max_daily_nav_difference'],old_real,old_signalclose)>1e-6 or
        row['round_trips']!=original['closed'] or abs(row['exposure_fraction']-original['exposure'])>1e-8):raise ValueError(('Frozen outputs mismatch',original['id'],check))
    row['qa']=check
    return row


def paired(a,b,init):
    at={k:v for k,v in a['trades'].items() if 'close_day' in v};bt={k:v for k,v in b['trades'].items() if 'close_day' in v}
    shared=set(at)&set(bt);base_only=set(at)-shared;stress_only=set(bt)-shared
    # Attribute economic outcome conditional on the smaller common admitted gross
    # entry quantity. Realized strict USD includes actual acquisition basis and FX.
    matched=extra=0.;freq=Counter()
    for key in shared:
        t,h=at[key],bt[key]
        q=min(t['buy_qty'],h['buy_qty'])
        diff=q*(h['strict_usd']/h['buy_qty']-t['strict_usd']/t['buy_qty'])
        matched+=diff
        extra+=h['strict_usd']-t['strict_usd']-diff
    selection=sum(bt[k]['strict_usd'] for k in stress_only)-sum(at[k]['strict_usd'] for k in base_only)
    for key in a['admission']:
        freq[a['admission'][key]+' -> '+b['admission'][key]]+=1
    dnav=b['daily'][-1]['nav']-a['daily'][-1]['nav']
    dr=sum(t['strict_usd'] for t in bt.values())-sum(t['strict_usd'] for t in at.values())
    if abs(matched+extra+selection-dr)>2e-7:raise AssertionError('matched attribution')
    return dict(common_all_raw_signals=len(a['admission']),shared_completed=len(shared),base_only_completed=len(base_only),
                stress_only_completed=len(stress_only),matched_min_quantity_pnl_difference_usd=matched,
                extra_quantities_pnl_difference_usd=extra,unmatched_completions_difference_usd=selection,
                closed_pnl_difference_usd=dr,all_other_nav_components_difference_usd=dnav-dr,
                stress_minus_base_final_usd=dnav,signal_status_transition_counts=dict(freq))


def main():
    spec=json.loads((PUBLIC/'protocollo.json').read_bytes())
    if any(digest(ROOT/p)!=h for p,h in spec['digests'].items()):raise ValueError('Frozen input changed')
    accounts=parse(BASE/'accounts.json.gz');curves=parse(BASE/'curves.json.gz')
    results=[];paired_results=[];days={};trips={};exclusions={};proof=[]
    hidden=PRIVATE.parent.parent/'ciclo09/pullback';hidden.mkdir(parents=True,mode=0o700,exist_ok=True)
    order_count=0
    for left,right in windows():
        case=('Bybit','ETH',left,right,'continuous')
        files=src_records('Bybit','ETH',left,right)
        for f in files:
            if digest(PRIVATE/f['path'])!=f['decoded_sha256']:raise ValueError('frozen minute input drift')
        grid=load_grid(files,left,right)
        fx=fx_grid(grid,'Bybit');reg=phases(grid,left,'Bybit','ETH');sig=pull_signals(grid)
        normal={int(t) for t in grid[decisions(grid,'PULL60')[0],0]}
        if {s for s in sig if s<grid[-1,0]+60e6}!=normal:raise ValueError('frozen signal mismatch')
        for stop in (1440*5,1440*11,1440*20):
            prefix=pull_signals(grid[:stop])
            if {s for s in sig if s<=grid[stop,0]}!=prefix:raise ValueError('future dependence')
        label='-'.join(map(str,case));f=PRIVATE/'runs'/(label+'-ledgers.json.gz');oldbooks=parse(f)
        proof.append(dict(window=str(left),private_original_ledgers_sha=digest(f),signals=len([s for s in sig if grid[1440,0]<=s<=grid[-1,0]]),
                       signals_match_c08=True,causal_prefixes=3,minute_hashes=[x['decoded_sha256'] for x in sorted(files,key=lambda t:t['date'])]))
        for init in [100,1000,10000]:
            book={key:run(grid,fx,sig,reg,left,init,key) for key in STEPS}
            for endpoint in ('base','stress'):
                a=book[endpoint];ident=f'CBBO08|Bybit|ETH|PULL60|{left}|{right}|{init}|{endpoint}|continuous'
                p=next(r for r in accounts if r['id']==ident).copy();p['nav']=curves[ident]['nav']
                row=prep(a,p,str(left),oldbooks);results.append(row);order_count+=len(a['orders'])
                days[ident]=a['daily'];trips[ident]=[dict(index=i+1,entry_day=t['open_day'],exit_day=t.get('close_day'),entry_regime=t['open_regime'],
                    exit_regime=t.get('close_regime'),strict_usd=t['strict_usd'],native_usdt=t['net_usdt'],native_at_sale_usd=t['at_sell_fx_usd'],
                    fee_usd=t['fee_usd'],spread_usd=t['spread_usd'],slippage_usd=t['slippage_usd'],
                    entry_capital_usd=t['spent_usd'],requested_entry_usdt=t['notional_requested_usdt'],
                    received_exit_usdt=t['cashout_usdt'],sale_count=t['sells'],
                    holding_minutes=(t['exit_us']-t['entry_us'])/60e6 if 'exit_us'in t else None,closed='exit_us' in t) for i,t in enumerate(a['trades'].values())]
                exclusions[ident]=[dict(date=d['date'],raw_signals=d['signals'],statuses=d['admission'],rejected_exit_min=d['rejected_exit_min']) for d in a['daily']]
                store(hidden/(ident+'.json.gz'),dict(signal_status=a['admission'],admitted=a['trades'],orders=a['orders'],orphan=a['orphan']))
            stages=[];prev=None
            for k,a in book.items():
                e=a['ending'];v=a['daily'][-1]['nav']
                stages.append(dict(case=k,nav=v,delta_previous=(v-prev) if prev is not None else 0.,
                    admitted=len(a['trades']),complete=sum('exit_us' in t for t in a['trades'].values()),orders=len(a['orders']),
                    fees_usd=e['fees_fill_usd'],spot_spread_usd=e['spread_usd'],impact_usd=e['slippage_usd']))
                prev=v
            paired_results.append(dict(start=str(left),initial=init,path=stages,matched=paired(book['base'],book['stress'],init)))
    for name,data in [('conti',results),('giorni',days),('round-trips',trips),('esclusi',exclusions),('confronti',paired_results),('settimane',{r['id']:r['weeks'] for r in results})]:store(PUBLIC/(name+'.json.gz'),data)
    store(PUBLIC/'verifica.json',dict(accounts=len(results),counterfactual_books=18,frozen_endpoint_orders=order_count,
       max_daily_delta_usd=max(r['qa']['max_daily_nav_difference'] for r in results),
       max_bridge_usd=max(r['qa']['max_daily_reconciliation'] for r in results),input_proofs=proof,
       shared='Independent causal signal, account sizing and multicurrency cost-basis engines; original market snapshots, FX closes, regime labels and contract rules shared. The earlier raw BBO verification remains applicable. Additional counterfactual books use the identical eligible hourly signals.'))
    print('OK',len(results),order_count)


if __name__=='__main__':main()
