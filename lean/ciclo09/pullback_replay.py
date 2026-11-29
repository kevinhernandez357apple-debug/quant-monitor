"""Independent unlevered ETH/USDT replay with USD and USDT average-cost inventories."""
from collections import Counter
from datetime import timedelta
from math import floor
import numpy as np

MIN=60_000_000
HOUR=60*MIN
FEE=.001
LOT=.00001
MIN_ORDER=5.
STEPS={'base':(1,.10,.0001,.002),'lag3':(3,.10,.0001,.002),
       'lag3_cap2':(3,.02,.0001,.002),'lag3_cap2_impact4':(3,.02,.0004,.002),
       'stress':(3,.02,.0004,.005)}


def pull_signals(tape):
    closes=[]
    ready=[]
    times=[]
    for k in range(0,len(tape),60):
        hour=tape[k:k+60]
        start=hour[0,0];last=hour[-1]
        complete=(len(hour)==60 and np.all(hour[:,1]>0) and
                  0 < start+HOUR-last[3] <= 10e6)
        closes.append(last[7])
        ready.append(bool(complete))
        if len(closes)>=8 and all(ready[-8:]) and closes[-2]>closes[-8] and closes[-1]<closes[-2]:
            times.append(int(start+HOUR))
    return set(times)


def bridge_fields():
    return dict(usd_realized_eth=0.,usdt_realized_eth=0.,usd_realized_usdt_at_sell_fx=0.,
                usd_realized_fx_on_quote_spent=0.,spot_mid_move_usd=0.,fx_move_on_native_wealth_usd=0.,
                fees_fill_usd=0.,fees_mid_usd=0.,spread_usd=0.,slippage_usd=0.)


def run(tape,fx,signals,regimes,first,capital,scenario):
    lag,cap,impact,costfx=STEPS[scenario]
    col=12 if lag==1 else 18
    start=int(tape[1440,0]); fx0=fx[0][1440]
    cash=capital/((1+costfx)*fx0);cash_basis=cash*fx0
    entry_fx=capital-cash_basis
    qty=ethbasis=ethbasisusd=0.
    m=bridge_fields()
    trades={};orders=[];admissions={};daily=[];counters=Counter()
    prev_mid=tape[1439,7];prev_fx=fx0;best_bid=tape[1439,8]
    cycle=None;pending=False;peak_nav=capital;dd=0.;prev_nav=capital
    total_capital_area=0.;total_held_sec=0.;peak_cost=0.;peak_exposure=0.
    spot_mark_sum=0.;spot_mark_weight_sum=0.;peak_weight=0.
    dprev_m={k:0. for k in m}
    day=None
    orphan=Counter()
    def value_move(mid,rate):
        nonlocal prev_mid,prev_fx
        m['fx_move_on_native_wealth_usd']+=(cash+qty*prev_mid)*(rate-prev_fx)
        m['spot_mid_move_usd']+=qty*(mid-prev_mid)*rate
        prev_mid=mid;prev_fx=rate
    def exposure_cost(sec,basis):
        nonlocal total_capital_area
        value=sec*basis
        total_capital_area+=value;day['committed_cost_usd_seconds']+=value
    for i in range(1440,len(tape)):
        if (i-1440)%1440==0:
            nday=(i-1440)//1440;dy=first+timedelta(days=nday)
            day=dict(date=str(dy),regime=regimes[nday],signals=0,order_buys=0,order_sells=0,closed=0,
                     positive_closed=0,negative_closed=0,zero_closed=0,closed_usd=0.,closed_usdt=0.,
                     clipped_fills=0,rejected_exit_min=0,held_seconds=0.,committed_cost_usd_seconds=0.,
                     peak_committed_usd=ethbasisusd,peak_spot_observed_usd=0.,mean_spot_observed_usd=0.,
                     admission={},exit_orders=0)
        b=tape[i];boundary=int(b[0]);rate=fx[0][i]
        before=cycle;basis_before=ethbasisusd
        clock=None;tr=None
        if cycle and boundary>=cycle['entry_us']+180*MIN:pending=True
        if not cycle and qty>0 and qty*best_bid>=MIN_ORDER:pending=True
        sig=boundary in signals
        want_buy=bool(sig and cycle is None and not pending)
        if sig:
            day['signals']+=1
            if pending:admissions[boundary]='exit_pending'
            elif cycle is not None:admissions[boundary]='already_open'
        if want_buy or pending:
            t,bid,ask,bq,aq,mid=b[col:col+6]
            side=1 if want_buy else -1
            if not t:
                counters['no_quote']+=1
                if want_buy:admissions[boundary]='quote_missing'
            else:
                if t<boundary+lag*1e6 or t>boundary+(lag+10)*1e6:raise AssertionError('quote eligibility')
                px=(ask if want_buy else bid)*(1+side*impact)
                max_by_wallet=cash/px if want_buy else qty
                book_limit=cap*(aq if want_buy else bq)
                quantity=floor(min(max_by_wallet,book_limit)/LOT+1e-11)*LOT
                if quantity<LOT or quantity*px<MIN_ORDER:
                    counters['below_min']+=1
                    if want_buy:
                        admissions[boundary]='cash_below_min' if floor(max_by_wallet/LOT+1e-11)*LOT*px<MIN_ORDER else 'book_cap_below_min'
                    else:day['rejected_exit_min']+=1
                else:
                    clock=int(t)
                    value_move(mid,rate)
                    gross=quantity*px;fee=gross*FEE
                    actual_fee_mid=quantity*FEE*mid if want_buy else fee
                    m['fees_fill_usd']+=fee*rate;m['fees_mid_usd']+=actual_fee_mid*rate
                    m['slippage_usd']+=quantity*abs(px-(ask if want_buy else bid))*rate
                    m['spread_usd']+=quantity*(ask-bid)*.5*rate
                    clipped=quantity+LOT < max_by_wallet
                    if clipped:
                        day['clipped_fills']+=1;counters['clipped']+=1
                    if want_buy:
                        used_usd_basis=gross/cash*cash_basis
                        m['usd_realized_fx_on_quote_spent']+=gross*rate-used_usd_basis
                        cash_basis-=used_usd_basis;cash-=gross
                        qty+=quantity*(1-FEE);ethbasis+=gross;ethbasisusd+=gross*rate
                        if cycle is not None:raise AssertionError('illegal stack')
                        admissions[boundary]='filled_clipped' if clipped else 'filled_full'
                        day['order_buys']+=1
                        cycle=dict(signal=boundary,entry_us=clock,buy_qty=quantity,spent_usdt=gross,spent_usd=gross*rate,
                                   notional_requested_usdt=max_by_wallet*px,
                                   sold_qty=0.,cashout_usdt=0.,net_usdt=0.,strict_usd=0.,at_sell_fx_usd=0.,sells=0,
                                   open_day=day['date'],open_regime=day['regime'],fee_usd=fee*rate,
                                   spread_usd=quantity*(ask-bid)*.5*rate,
                                   slippage_usd=quantity*abs(px-ask)*rate)
                        trades[boundary]=cycle
                    else:
                        if qty<=0:raise AssertionError('zero sell')
                        ratio=quantity/qty;old=ethbasis*ratio;oldusd=ethbasisusd*ratio
                        cashout=gross-fee
                        qty-=quantity;ethbasis-=old;ethbasisusd-=oldusd
                        cash+=cashout;cash_basis+=cashout*rate
                        pnl_usdt=cashout-old;strict=cashout*rate-oldusd;atsell=pnl_usdt*rate
                        m['usd_realized_eth']+=strict;m['usdt_realized_eth']+=pnl_usdt
                        m['usd_realized_usdt_at_sell_fx']+=atsell
                        tr=cycle if cycle is not None else orphan
                        for k,v in [('sells',1),('net_usdt',pnl_usdt),('strict_usd',strict),('at_sell_fx_usd',atsell),
                                    ('sold_qty',quantity),('cashout_usdt',cashout),('fee_usd',fee*rate),
                                    ('spread_usd',quantity*(ask-bid)*.5*rate),('slippage_usd',quantity*abs(px-bid)*rate)]:
                            tr[k]+=v
                        day['order_sells']+=1;day['exit_orders']+=1
                        if qty<LOT or qty*bid<MIN_ORDER:
                            if cycle is not None:
                                cycle.update(exit_us=clock,close_day=day['date'],close_regime=day['regime'])
                                day['closed']+=1;day['closed_usd']+=cycle['strict_usd'];day['closed_usdt']+=cycle['net_usdt']
                                key='positive' if cycle['strict_usd']>1e-8 else 'negative' if cycle['strict_usd']< -1e-8 else 'zero'
                                day[key+'_closed']+=1
                            cycle=None;pending=False
                    if min(cash,qty)<-1e-7:raise AssertionError('insolvent')
                    orders.append((clock,side,quantity,px,fee,rate,cash,qty,FEE))
                    peak_exposure=max(peak_exposure,qty*mid*rate)
                    day['peak_spot_observed_usd']=max(day['peak_spot_observed_usd'],qty*mid*rate)
        if sig:
            k=admissions[boundary]
            day['admission'][k]=day['admission'].get(k,0)+1
        secs_before=(clock-boundary)/1e6 if clock is not None else 60.
        exposure_cost(secs_before,basis_before)
        exposure_cost(60-secs_before,ethbasisusd)
        held=secs_before*(before is not None)+(60-secs_before)*(cycle is not None)
        total_held_sec+=held;day['held_seconds']+=held
        peak_cost=max(peak_cost,ethbasisusd);day['peak_committed_usd']=max(day['peak_committed_usd'],ethbasisusd)
        if b[1]>0:
            best_bid=b[8];midclose=b[7]
        else:midclose=prev_mid
        endrate=fx[1][i];value_move(midclose,endrate)
        marketable=floor(max(qty,0.)/LOT+1e-11)*LOT
        if marketable*best_bid<MIN_ORDER:marketable=0.
        reserve_crypto=marketable*best_bid*(1-(1-impact)*(1-FEE))*endrate
        dust=(qty-marketable)*best_bid*endrate
        native=cash+marketable*best_bid*(1-impact)*(1-FEE)
        reserve_fx=native*endrate*costfx
        nav=native*endrate*(1-costfx)
        exposure=qty*midclose*endrate
        peak_exposure=max(peak_exposure,exposure)
        day['peak_spot_observed_usd']=max(day['peak_spot_observed_usd'],exposure)
        day['mean_spot_observed_usd']+=exposure/1440
        spot_mark_sum+=exposure
        wealth=(cash+qty*midclose)*endrate
        weight=exposure/wealth if wealth>0 else 0.
        spot_mark_weight_sum+=weight;peak_weight=max(peak_weight,weight)
        peak_nav=max(peak_nav,nav);dd=max(dd,1-nav/peak_nav)
        if (i+1)%1440==0:
            cash_fx=cash*endrate-cash_basis
            open_eth=qty*best_bid*endrate-ethbasisusd
            closing_spread=qty*(midclose-best_bid)*endrate
            direct=m['usd_realized_eth']+open_eth+m['usd_realized_fx_on_quote_spent']+cash_fx-entry_fx-dust-reserve_crypto-reserve_fx
            gross=m['spot_mid_move_usd']+m['fx_move_on_native_wealth_usd']-m['spread_usd']-m['slippage_usd']-m['fees_mid_usd']-entry_fx-reserve_fx-dust-reserve_crypto-closing_spread
            if max(abs(nav-capital-direct),abs(nav-capital-gross))>2e-6:raise AssertionError(('attribution',nav,direct,gross,capital))
            ending=dict(cash_usdt=cash,eth_qty=qty,eth_tradable_qty=marketable,usd_cash_cost_basis=cash_basis,
                        native_inventory_cost_basis=ethbasis,usd_inventory_cost_basis=ethbasisusd,inventory_at_bid_usd=qty*best_bid*endrate,
                        open_inventory_usdt=qty*best_bid-ethbasis,open_eth_bid_pnl_usd=open_eth,
                        unrealized_fx_cash_usd=cash_fx,usd_fx_initial_cost=entry_fx,terminal_exit_spread_usd=closing_spread,
                        terminal_exit_fee_impact_usd=reserve_crypto,terminal_dust_usd=dust,terminal_fx_usd=reserve_fx,
                        signed_nav_bridge_usd=direct,gross_nav_bridge_usd=gross,
                        max_bridge_err_usd=max(abs(nav-capital-direct),abs(nav-capital-gross)),
                        fx_at_mark=endrate,material_open_cycle=bool(cycle),**m)
            day.update(nav=nav,nav_change=nav-prev_nav,avg_committed_usd=day['committed_cost_usd_seconds']/86400,
                       sale_realized_usd=m['usd_realized_eth']-dprev_m['usd_realized_eth'],
                       realized_usdt=m['usdt_realized_eth']-dprev_m['usdt_realized_eth'],
                       fees_usd=m['fees_fill_usd']-dprev_m['fees_fill_usd'],
                       spread_usd=m['spread_usd']-dprev_m['spread_usd'],slippage_usd=m['slippage_usd']-dprev_m['slippage_usd'],
                       usd_realized_fx_sold_cash=m['usd_realized_fx_on_quote_spent']-dprev_m['usd_realized_fx_on_quote_spent'],
                       closing=ending)
            daily.append(day);prev_nav=nav;dprev_m=m.copy()
    seconds=len(daily)*86400
    return dict(daily=daily,ending=ending,orders=orders,trades=trades,admission=admissions,
                orphan=dict(orphan),counters=dict(counters),dd=dd,held_fraction=total_held_sec/seconds,
                avg_committed_usd=total_capital_area/seconds,peak_committed_usd=peak_cost,
                avg_marked_eth_usd=spot_mark_sum/(seconds/60),peak_observed_eth_usd=peak_exposure,
                avg_eth_weight=spot_mark_weight_sum/(seconds/60),peak_minute_eth_weight=peak_weight)
