"""Independent isolated USD books on original Kraken spot BBO and a labelled H1 warm-up sensitivity."""
from collections import defaultdict
from datetime import date,datetime,timedelta
from functools import lru_cache
from math import floor
import gzip,json
import numpy as np
from lean.ciclo09.kraken_plan import OUT,ROOT,PRIVATE,RULES,digest
from lean.ciclo09.kraken_data import grid_for
from lean.ciclo08.crypto_data import store
from lean.ciclo08.crypto_engine import decisions,wallet,MIN,US,HOLD
from lean.ciclo08.crypto_run import params
from lean.ciclo07.swing_data import minute

def read(path):
    raw=path.read_bytes();return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)
@lru_cache(maxsize=2)
def tape(asset):return minute(asset)
def daily_regime(m,day):
    cutoff=int(datetime.fromisoformat(str(day)+'T00:00:00+00:00').timestamp());start,end=m[:,0].searchsorted([cutoff-86400,cutoff])
    if start==end or m[start,0]>cutoff-86400+300 or m[end-1,0]<cutoff-360:return 'unknown'
    change=m[end-1,4]/m[start,1]-1
    return 'bull' if change>.01 else 'bear' if change<-.01 else 'sideways'

def previous_hour(m,start):
    i,j=m[:,0].searchsorted([start,start+3600])
    if j==i or m[j-1,0]<start+3600-300:return None
    return float(m[j-1,4])
def warmer(grid,m):
    new=decisions(grid,'PULL60')[0].copy();t=int(grid[1440,0]/US)
    if m[-1,0]<t-3600 or m[0,0]>t-8*3600:return None,dict(reason='official native trade history ends before target')
    prev=[previous_hour(m,t+i*3600) for i in range(-8,0)]
    if any(p is None for p in prev):return None,dict(reason='missing prior 8 timely official trade hourly closes')
    bbo=[];trades=[]
    for k,fr in enumerate(grid[1440:].reshape(24,60,24)):
        usable=(fr[:,1]>0).all() and fr[-1,0]+MIN-fr[-1,3]<=10*US;bbo.append(float(fr[-1,7]) if usable else None)
        trades.append(previous_hour(m,t+k*3600))
    def rule(seq):return seq[-2]>seq[-8] and seq[-1]<seq[-2]
    for hour in range(8):
        history=(prev+bbo[:hour])[-8:]
        if all(x is not None for x in history):new[1440+hour*60]=rule(history)
    compared=[]
    for k in range(8,24):
        b=bbo[k-8:k];q=trades[k-8:k]
        if all(x is not None for x in b+q):compared.append((rule(b),rule(q)))
    return (new,np.zeros(len(new),bool)),dict(prior_trade_hours=8,early_added_signals=int(np.sum(new[1440:1920])),
        compared_post_warmup_native_hours=len(compared),both_buy=sum(a and b for a,b in compared),
        bbo_only=sum(a and not b for a,b in compared),trade_only=sum(b and not a for a,b in compared),
        disagreements=sum(a!=b for a,b in compared))
def signals_diagnostic(grid,signals,rule,cost,fee):
    lag=18 if cost=='stress' else 12;impact=.0004 if cost=='stress' else .0001
    h=HOLD[rule];entries=np.flatnonzero(signals[0][1440:])+1440;result=[];right=0;missing=0
    for i in entries:
        k=i+h
        if k>=len(grid):right+=1;continue
        if not grid[i,lag] or not grid[k,lag]:missing+=1;continue
        t0,b0,a0,bq0,aq0,m0=grid[i,lag:lag+6];t1,b1,a1,bq1,aq1,m1=grid[k,lag:lag+6]
        raw=m1/m0-1
        hurdle=(a0/m0)*(1+impact)*(1+fee)/((b1/m1)*(1-impact)*(1-fee))-1
        result.append([int(t0),int(t1),float(1e4*raw),float(1e4*hurdle),float(1e4*((1+raw)/(1+hurdle)-1))])
    return dict(eligible_signals=len(entries),observed=len(result),right_censored=right,missing_permitted_quotes=missing,
        mean_gross_bp=float(np.mean([r[2] for r in result])) if result else None,
        mean_hurdle_bp=float(np.mean([r[3] for r in result])) if result else None,
        mean_net_bp=float(np.mean([r[4] for r in result])) if result else None,rows=result)
def replay(grid,initial,cost,spec,log):
    lag=18 if cost=='stress' else 12;impact=.0004 if cost=='stress' else .0001
    cash=float(initial);qty=basis=rolling=0.;mark=initial;deployed=[];peak=initial;dd=0.;return_path=[]
    sign=0;streak=0;cycles=[];real=0.;trade=0.;active=False;fe=sp=sl=0.;last_bid=0.
    logmap={int(r[0]):r for r in log}
    for g in grid[1440:]:
        rec=logmap.get(int(g[lag]))
        if rec is not None:
            t,side,size,price,charge,fx,refcash,refqty,rate=rec
            bid,ask,bq,aq,mid=g[lag+1:lag+6];volume_limit=(.02 if cost=='stress' else .1)*(aq if side==1 else bq)
            fee=spec['rates'][max(0,int(np.searchsorted(spec['thresholds'],rolling,side='right'))-1)]
            px=(ask if side==1 else bid)*(1+side*impact)
            want=(cash/(px*(1+fee)) if side==1 else qty);lim=min(want,volume_limit)
            v=floor(lim/spec['lot']+1e-11)*spec['lot']
            if v<spec['min_qty'] or v*px<spec['min_notional'] or abs(size-v)>spec['lot']/20 or abs(px-price)>1e-7 or abs(fee-rate)>1e-10:raise AssertionError('Independent admission/size/price/fee')
            paid=v*px*fee;fe+=paid;sp+=v*abs((ask if side==1 else bid)-mid);sl+=v*abs(px-(ask if side==1 else bid))
            rolling+=v*px
            if side==1:
                basis+=v*px+paid;qty+=v;cash-=v*px+paid
                if not active:trade=0.;active=True
            else:
                old_basis=basis*v/qty;basis-=old_basis;qty-=v;profit=v*px-paid-old_basis;cash+=v*px-paid;real+=profit;trade+=profit
                if qty<spec['lot'] or qty*bid<spec['min_notional']:
                    if active:cycles.append(trade)
                    active=False
            if abs(cash-refcash)>1e-6 or abs(refqty-qty)>1e-9:raise AssertionError('Independent inventory')
        if g[1]>0:last_bid=g[8]
        if last_bid:
            v=floor(max(0.,qty)/spec['lot']+1e-11)*spec['lot']
            if v<spec['min_qty'] or v*last_bid<spec['min_notional']:v=0.
            fee=spec['rates'][max(0,int(np.searchsorted(spec['thresholds'],rolling,side='right'))-1)]
            mark=cash+v*last_bid*(1-impact)*(1-fee)
        peak=max(peak,mark);dd=max(dd,1-mark/peak);deployed.append(qty*last_bid);return_path.append(float(mark))
    for x in cycles:
        sign=sign+1 if x< -1e-8 else 0;streak=max(sign,streak)
    return dict(mean_held_usd=float(np.mean(deployed)),peak_held_usd=float(max(deployed)),end_held_usd=float(deployed[-1]),
        closed_pnl=cycles,max_consecutive_losing_roundtrips=streak,independent_nav=mark,independent_dd=dd,
        independent_realized=real,independent_fees=fe,independent_spread=sp,independent_slippage=sl,
        minute_nav_sha=__import__('hashlib').sha256(np.asarray(return_path,dtype='<f8').tobytes()).hexdigest())
def run():
    known=read(OUT/'fonti-complete.json');prof=json.loads((OUT/'protocollo.json').read_text())
    assert digest(ROOT/'lean/ciclo08/crypto_engine.py')==prof['source']['C08_signal_wallet']
    rows=[];curves={};fills={};verify=[];diagnostics=[];warmdata=[];specs={};sigs=[]
    for rec in known:
        if not rec['accepted']:continue
        day=date.fromisoformat(rec['day']);asset=rec['asset'];grid=grid_for(rec);spec=params(asset,'Kraken');specs[asset]=spec
        group='early' if day.month<=6 else 'late';reg=daily_regime(tape(asset),day);phase=[reg];fx=(np.ones(len(grid)),np.ones(len(grid)))
        signalsets={rule:decisions(grid,rule) for rule in RULES}
        signalsets['CASH']=(np.zeros(len(grid),bool),np.zeros(len(grid),bool))
        warm,qual=warmer(grid,tape(asset));warmdata.append(dict(day=str(day),asset=asset,**qual))
        if warm is not None:signalsets['PULL60_WARM']=warm
        for name,signals in signalsets.items():
            if name in ('PAC','CASH'):continue
            rule='PULL60' if name in ('PULL60_WARM','CASH') else name
            sigs.append(dict(day=str(day),asset=asset,rule=name,eligible_signals=int(signals[0][1440:].sum())))
            for cost in ('base','stress'):
                diagnostics.append(dict(day=str(day),asset=asset,cohort=group,rule=name,cost=cost,
                    **signals_diagnostic(grid,signals,rule,cost,spec['rates'][0])))
        for init in (100,1000,10000):
            for cost in ('base','stress'):
                bench=None
                for name,signals in signalsets.items():
                    rule='PULL60' if name in ('PULL60_WARM','CASH') else name
                    r,c,log=wallet(grid,signals,asset,'Kraken',rule,day,day,init,cost,spec,fx,phase)
                    if name=='CASH':r.update(tf='USD',is_passive=True,note='USD cash control. No orders or paid interest.')
                    if name=='PAC':bench=r['final']
                    if bench is None:raise ValueError('Missing passive baseline')
                    k='|'.join(map(str,['K09',asset,name,day,init,cost]))
                    stat=replay(grid,init,cost,spec,log)
                    errors=[abs(stat['independent_nav']-r['final']),abs(stat['independent_realized']-r['realized']),abs(stat['independent_fees']-r['fees']),
                        abs(stat['independent_spread']-r['spread']),abs(stat['independent_slippage']-r['slippage'])]
                    if max(errors)>1e-6 or abs(stat['independent_dd']-r['dd'])>1e-9 or len(stat['closed_pnl'])!=r['closed']:raise ValueError(('Independent difference',k,errors))
                    verify.append(dict(id=k,orders=len(log),max_usd_error=max(errors),dd_error=abs(stat['independent_dd']-r['dd']),minute_nav_sha=stat['minute_nav_sha']))
                    year,week,_=day.isocalendar()
                    r.update(id=k,rule=name,cohort=group,primary=name!='PULL60_WARM',own_final=bench,cash_final=init,cash_pnl=0.,excess_over_cash=r['final']-init,
                        own_excess=r['final']-bench,fees_plus_spread_slippage=r['fees']+r['spread']+r['slippage'],gross_before_execution_charges_marked=r['final']-init+r['fees']+r['spread']+r['slippage']+r['spot_terminal_reserve'],net_per_trade=r['mean_trade'],
                        usd_per_observed_day=r['final']-init,roundtrips_per_observed_day=r['closed'],observed_iso_week=f'{year}-W{week:02d}',
                        week_has_one_observed_day=True,full_week_trade_rate=None,consecutive_calendar_day_streak=None,
                        counted_trading_days=1,borrow=0.,fee_start=spec['rates'][0],max_loss_streak_trades=stat['max_consecutive_losing_roundtrips'],
                        avg_deployed_usd=stat['mean_held_usd'],peak_deployed_usd=stat['peak_held_usd'],terminal_gross_holdings_usd=stat['end_held_usd'],
                        liquidatable_inventory_usd=r['final']-r['remaining_cash_native'],regime=reg,gate_quote_minutes=rec['minutes'],
                        fill_count=len(log),min_qty=spec['min_qty'],min_notional=spec['min_notional'],min_step=spec['lot'])
                    c.update(own_nav=[bench],cash_nav=[init],eligible=[True])
                    rows.append(r);curves[k]=c;fills[k]=log
    for file,data in [('accounts.json.gz',rows),('curves.json.gz',curves),('eseguiti.json.gz',dict(columns=['time_us','side','qty','price','fee_USD','quote_to_USD','cash','holdings','applied_taker_rate'],rows=fills)),
                      ('midpoint.json.gz',diagnostics),('controllo.json.gz',verify),('warmup.json',warmdata),('segnali.json.gz',sigs),('contratti.json',specs)]:
        store(OUT/file,data)
    print('books',len(rows),'orders',sum(r['orders'] for r in rows),'max independent error',max(v['max_usd_error'] for v in verify))
if __name__=='__main__':run()
