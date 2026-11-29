"""Chronological signals, spot cash inventory and filled-quantity accounting on recorded BBO."""
from bisect import bisect_right
from collections import defaultdict, deque
from datetime import date,datetime,timedelta,timezone
from math import floor
import json
import numpy as np
from .crypto_data import PRIVATE,DAY

US=1000000; MIN=60*US
RULES={'PAC':1,'IMB1':1,'BR5':5,'FADE15':15,'PULL60':60}
HOLD={'IMB1':5,'BR5':45,'FADE15':90,'PULL60':180}
EPOCH=date(1970,1,1)


def epoch(d):return (d-EPOCH).days*DAY


def load_grid(records,left,right):
    """Merge the two boundary fragments produced by consecutive exchange ZIP files."""
    first=(epoch(left)-DAY)*US; last=(epoch(right)+DAY)*US
    grid=np.zeros(((last-first)//MIN,24));grid[:,0]=np.arange(first,last,MIN)
    for rec in sorted(records,key=lambda r:r['date']):
        if not rec.get('minute_rows'):continue
        src=np.memmap(PRIVATE/rec['path'],dtype='float64',mode='r').reshape(-1,24)
        sub=src[(src[:,0]>=first)&(src[:,0]<last)]
        if not len(sub):continue
        idx=((sub[:,0]-first)/MIN).astype(int)
        overlap=np.flatnonzero(grid[idx,1]>0); empty=grid[idx,1]==0
        grid[idx[empty]]=sub[empty]
        for k in overlap:
            a=grid[idx[k]];b=sub[k]
            if a[3]>b[2]:raise ValueError('Overlapping unordered minute fragments')
            duplicate=a[3]==b[2]
            a[1]+=b[1]-duplicate;a[3]=b[3];a[5]=max(a[5],b[5]);a[6]=min(a[6],b[6]);a[7:12]=b[7:12]
            for j in (12,18):
                if not a[j] or (b[j] and b[j]<a[j]):a[j:j+6]=b[j:j+6]
    return grid


def decisions(grid,rule):
    n=len(grid);step=RULES[rule]
    enter=np.zeros(n,bool);leave=np.zeros(n,bool)
    if rule=='PAC':
        enter[:]=True
        return enter,leave
    frame=grid.reshape(-1,step,24);present=(frame[:,:,1]>0).all(axis=1)
    boundary=frame[:,-1,0]+MIN
    ok=present & (boundary-frame[:,-1,3]<=10*US)
    close=frame[:,-1,7]
    high=frame[:,:,5].max(axis=1);low=frame[:,:,6].min(axis=1)
    wick=frame[:,-1,10]>=4*frame[:,-1,11]
    # A tick at the boundary is not available in an earlier candle.
    for j in range(1,len(frame)):
        i=j*step;old=j-1
        if not ok[old]:continue
        if rule=='IMB1' and old>=1 and ok[old-1]:
            enter[i]=wick[old] and wick[old-1] and close[old]>close[old-1]
        elif rule=='BR5' and old>=6 and ok[old-6:old].all():
            enter[i]=close[old]>max(high[old-6:old])
            leave[i]=close[old]<min(low[old-3:old])
        elif rule=='FADE15' and old>=12 and ok[old-12:old].all():
            tail=close[old-12:old];log=np.log(tail);z=np.log(close[old])
            enter[i]=z<log.mean()-1.5*log.std(ddof=1)
            leave[i]=z>=log.mean()
        elif rule=='PULL60' and old>=7 and ok[old-7:old].all():
            enter[i]=close[old-1]>close[old-7] and close[old]<close[old-1]
    return enter,leave


def fx_grid(grid,venue):
    if venue=='Kraken':return np.ones(len(grid)),np.ones(len(grid))
    fx=np.loadtxt(PRIVATE/'usdt-usd-h1.csv',delimiter=',',usecols=(0,4))
    # The real Kraken close is available only at end of its timestamped hour.
    clock=fx[:,0]+3600
    def prices(ts):
        i=np.searchsorted(clock,ts,side='right')-1
        if (i<0).any() or np.max(ts-clock[i])>6*3600:raise ValueError('USD valuation feed missing')
        return fx[i,1]
    return prices(grid[:,0]/US),prices(grid[:,0]/US+60)


def phases(grid,left,venue,asset):
    ph=[]
    a=grid.reshape(-1,1440,24)
    # Kraken sparse observations never imply an observed previous day. Its published
    # complete last-day USD OHLC from the private frozen median-free native trade tape
    # can supply market context before the sampled day (same venue and instrument).
    if venue=='Kraken':
        ref=_kraken_daily(asset)
    for d,data in enumerate(a[:-1]):
        good=data[data[:,1]>0]
        if len(good)>=1400:r=good[-1,7]/good[0,4]-1
        elif venue=='Kraken':
            k=epoch(left+timedelta(days=d-1))
            if k not in ref:ph.append('unknown');continue
            r=ref[k]
        else:ph.append('unknown');continue
        ph.append('bull' if r>.01 else 'bear' if r<-.01 else 'sideways')
    return ph


from functools import lru_cache
@lru_cache(maxsize=2)
def _kraken_daily(asset):
    from lean.ciclo07.swing_data import bars_from_minute,minute
    b=bars_from_minute(minute(asset),DAY)[0]
    return {int(r[0]):r[4]/r[1]-1 for r in b}


def wallet(grid,signals,asset,venue,rule,left,right,initial,cost,params,fx,phase):
    stress=cost=='stress';j=18 if stress else 12;lag=3 if stress else 1
    impact=.0004 if stress else .0001; cap=.02 if stress else .10
    fxrate=(.005 if stress else .002) if venue=='Bybit' else 0.
    base_fee=.001; tiers=params['thresholds'];rates=params['rates']
    lot,min_notional=params['lot'],params['min_notional']
    buy_fee_in_base=venue=='Bybit'
    entered,sold=signals;openfx,endfx=fx
    cash=initial/(openfx[1440]*(1+fxrate));qty=0.;basis=0.;cycle=False;exit_pending=False
    fees=slip=spread=realized=trade_realized=held=0.;entry_time=0;rejected=ambiguous=partials=0
    own_turnover=0.;last_bid=0.;high=initial;worst=0.;fees_volume=deque();rolling=0.;fee=base_fee
    traces=[];pnls=[];nav=[];day_orders=defaultdict(int);day_closes=defaultdict(int);day_hold=defaultdict(float)
    untradable=0;fx_entry=initial-cash*openfx[1440];terminal_fx=0.;terminal_crypto=0.;dust=0.;resume_stamp=None
    attempted=unfilled=0;chronology=[]
    prev_t=grid[1440,0]; marked=initial
    for i in range(1440,len(grid)):
        boundary=grid[i,0];day=(i-1440)//1440; last_mid=grid[i,7]
        if venue=='Kraken':
            while fees_volume and fees_volume[0][0] < boundary-30*DAY*US:
                rolling-=fees_volume.popleft()[1]
            fee=rates[max(0,bisect_right(tiers,max(rolling,0.))-1)]
        had=cycle;is_passive=rule=='PAC'
        if cycle and not is_passive and (sold[i] or boundary>=entry_time+HOLD[rule]*MIN):exit_pending=True
        # A residual too small at last sale may become sellable at a later price.
        if not cycle and qty and last_bid*qty>=min_notional and not is_passive:exit_pending=True
        buy=not exit_pending and ((is_passive and cash>=min_notional) or (not cycle and entered[i]))
        wants=buy or exit_pending
        fillstamp=None
        if wants:
            attempted+=1
            t,bid,ask,bq,aq,mid=grid[i,j:j+6]
            if not t:unfilled+=1
            else:
                side=1 if buy else -1;quoted=ask if buy else bid
                if t<boundary+lag*US or t>boundary+(lag+10)*US:raise ValueError('Invalid quote chronology')
                px=quoted*(1+side*impact);commission=fee if venue=='Kraken' else base_fee
                if buy:
                    wanted=cash/(px*(1. if buy_fee_in_base else 1.+commission))
                    limit=min(wanted,cap*aq)
                else:
                    wanted=qty;limit=min(wanted,cap*bq)
                amount=floor(limit/lot+1e-11)*lot
                if amount>0 and amount*px>=min_notional and amount>=params['min_qty']:
                    usd_fx=openfx[i];notional=amount*px
                    commission_cash=notional*commission
                    if amount+lot < wanted:partials+=1
                    if buy:
                        added=amount*(1-commission) if buy_fee_in_base else amount
                        spent=notional*(1. if buy_fee_in_base else 1.+commission)
                        basis+=spent;qty+=added;cash-=spent
                        if not cycle:
                            cycle=True;entry_time=t;trade_realized=0.
                    else:
                        paid=amount/qty*basis;basis-=paid;qty-=amount
                        proceeds=notional-commission_cash;cash+=proceeds
                        realized+=(proceeds-paid)*usd_fx;trade_realized+=(proceeds-paid)*usd_fx
                        if qty<lot or qty*bid<min_notional:
                            if cycle:
                                pnls.append(trade_realized);day_closes[day]+=1
                            cycle=False;exit_pending=False
                    own_turnover+=notional*usd_fx
                    fees+=commission_cash*usd_fx
                    slip+=amount*abs(px-quoted)*usd_fx
                    spread+=amount*abs(quoted-mid)*usd_fx
                    if venue=='Kraken':fees_volume.append((t,notional));rolling+=notional
                    fillstamp=t;day_orders[day]+=1
                    traces.append([int(t),side,amount,px,commission_cash,usd_fx,cash,qty,fee])
                    if cash < -.00001 or qty < -1e-12:raise ValueError('Negative spot balance')
                else:rejected+=1
        if had and cycle:
            held_us=MIN
        elif not had and cycle:held_us=(boundary+MIN-fillstamp)
        elif had and not cycle:held_us=fillstamp-boundary
        else:held_us=0
        held+=held_us/US;day_hold[day]+=held_us/US
        if grid[i,1]>0:last_bid=grid[i,8]
        if last_bid:
            mark_fee=(rates[max(0,bisect_right(tiers,max(rolling,0.))-1)] if venue=='Kraken' else base_fee)
            # An unmarketable isolated residual is retained in the wallet at zero
            # liquidation value until it again passes both lot and notional rules.
            tradable=floor(max(qty,0.)/lot+1e-11)*lot
            if tradable*last_bid<min_notional or tradable<params['min_qty']:tradable=0.
            asset_value=tradable*last_bid*(1-impact)*(1-mark_fee)
            dust=(qty-tradable)*last_bid*endfx[i]
            terminal_crypto=(tradable*last_bid-asset_value)*endfx[i]
            terminal_fx=(cash+asset_value)*endfx[i]*fxrate
            marked=(cash+asset_value)*endfx[i]*(1-fxrate)
        else:
            marked=cash*endfx[i]*(1-fxrate)
        high=max(high,marked);worst=max(worst,1-marked/high)
        if (i+1)%1440==0:
            nav.append(marked)
    dates=[str(left+timedelta(days=k)) for k in range(len(nav))]
    nav=np.asarray(nav);daily=np.diff(np.r_[initial,nav]);ret=nav[-1]/initial-1
    ddaily=max(1-nav/np.maximum.accumulate(np.r_[initial,nav])[1:])
    regime={}
    for name in ('bull','bear','sideways','unknown'):
        ids=[idx for idx,r in enumerate(phase) if r==name]
        regime[name]=dict(days=len(ids),net_usd=float(daily[ids].sum()),orders=sum(day_orders[d] for d in ids),
            closed=sum(day_closes[d] for d in ids),held_hours=sum(day_hold[d] for d in ids)/3600)
    weekly=defaultdict(float)
    for dt,change in zip(dates,daily):
        iso=date.fromisoformat(dt).isocalendar();weekly[f'{iso.year}-W{iso.week:02}']+=float(change)
    active_minutes=int(np.sum(grid[1440:,1]>0))
    note='Recorded native bid/ask and best size; one IOC on the signal, zero maker fills. Conservative 10/2% BBO sizes, not private executions. FX uses prior completed Kraken hourly trade close (global USDT venue only).'
    row=dict(asset=asset,product='Bybit Global '+asset+'/USDT Spot' if venue=='Bybit' else 'Kraken '+asset+'/USD Spot',venue=venue,rule=rule,
        tf='M1' if RULES[rule]==1 else 'M'+str(RULES[rule]) if RULES[rule]<60 else 'H1',start=str(left),end=str(right),initial=initial,cost=cost,final=float(nav[-1]),net_percent=100*ret,
        dd=float(worst),dd_daily=float(ddaily),closed=len(pnls),orders=len(traces),exposure=held/((right-left).days*DAY+DAY),
        exposure_definition='fraction of calendar seconds between first admission and last marketable sell, ignoring residual inventory below minimum',
        fees=fees,spread=spread,slippage=slip,financing=0.,realized=realized,unrealized=float(nav[-1]-initial-realized),
        unrealized_definition='Residual USD P&L incl. open inventory, FX translation, conversion charge and liquidation reserves',
        mean_trade=float(np.mean(pnls)) if pnls else None,positive_days=int((daily>1e-8).sum()),negative_days=int((daily< -1e-8).sum()),
        zero_days=int((np.abs(daily)<=1e-8).sum()),days=len(nav),mean_day=float(daily.mean()),mean_win_day=float(daily[daily>1e-8].mean()) if np.any(daily>1e-8) else None,
        mean_loss_day=float(daily[daily< -1e-8].mean()) if np.any(daily<-1e-8) else None,worst_day=float(daily.min()),weeks=len(weekly),weeks_usd=dict(weekly),regimes=regime,note=note,
        cap=cap,orders_sent=attempted,missing_fill_quote=unfilled,declined_below_minimum=rejected,size_clipped=partials,quote_minutes=active_minutes,holding_hours=held/3600,
        turnover_usd=own_turnover,fx_conversion_initial=fx_entry,fx_terminal_reserve=terminal_fx,spot_terminal_reserve=terminal_crypto,unmarketable_dust_usd=dust,
        remaining_qty=qty,remaining_cash_native=cash,positive_roundtrips=int(sum(x>0 for x in pnls)),roundtrip_pnl_sum=sum(pnls),capital_unit='USD',account_base_currency='USDT' if venue=='Bybit' else 'USD',
        sample='contiguous continuous multiweek' if venue=='Bybit' else 'isolated exchange day; fresh wallet each date',is_passive=rule=='PAC',annualized=None)
    return row,dict(dates=dates,nav=nav.tolist()),traces
