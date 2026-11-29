"""Price daily breakout signals on USD-M contracts and reconcile every fill separately."""
import json
import math
from bisect import bisect_right
from datetime import date, timedelta
from pathlib import Path
from lean.multi03.core import Market, file_for, save, sha
from lean.multi04 import short_replay as exchange

OUT = Path(__file__).resolve().parents[2] / 'risultati/CICLO-05'
DAY = timedelta(days=1)


def fills(m, rule, inactive, bars, meta, fx, left, right, tariff, monthly, liquidation_details=None):
    """Independent cash/unrealized ledger. Compare against primary mark-to-market result."""
    taker, impact, conversion = exchange.COSTS[tariff]
    limits = {row['filterType']: row for row in meta['contract']['filters']}
    lot = limits['MARKET_LOT_SIZE']
    step = float(lot['stepSize'])
    tick = float(limits['PRICE_FILTER']['tickSize'])
    cash = qty = average = 0.
    last_weight = None
    opened = None
    durations = []
    ledger = []
    cash_flows = []
    curve = []
    index_path=[];shares=10000.;ruined=False;total_fees=impact_paid=funding_paid=conversion_paid=gross=turnover=0.
    stopped = None
    def check_margin(d, row):
        nonlocal cash, qty, average, opened, stopped
        if not qty:
            return
        adverse = row[4] if qty > 0 else row[3]
        notional = abs(qty) * adverse
        tier = next(t for t in meta['tiers']['riskBrackets'] if notional < float(t['bracketNotionalCap']))
        clear = float(meta['contract']['liquidationFee'])
        required = notional*float(tier['bracketMaintenanceMarginRate']) - float(tier['cumFastMaintenanceAmount'])
        if tariff == 'stress':
            required=max(required, .10*notional)
        equity=cash+qty*(adverse-average)
        if equity<=required+clear*notional:
            stopped = [int(row[0]),float(qty),float(adverse),float(clear*notional)]
            durations.append((d-opened).days)
            if liquidation_details is not None:
                liquidation_details.append(dict(date=str(d), previous_fx=rate, adverse_mark=adverse,
                    nominal_clearance_usd=clear*notional*rate,
                    charged_from_collateral_usd=min(max(equity,0.),clear*notional)*rate,
                    collateral_before_clearance_usd=equity*rate))
            cash=max(0., equity-clear*notional)
            qty=average=0.
            opened=None
    for d in exchange.dates(left, right):
        k = bisect_right(m.dates, d-DAY)-1
        w = 1. if m.raw[rule][k] else inactive
        rate = fx[str(d-DAY)]
        rows = bars[d]
        for h, row in enumerate(rows):
            ts, traded, mark, _, _, close, funding, settlement = row
            if funding is not None and qty:
                charge = qty * (settlement if settlement is not None else mark) * funding
                cash -= charge
                funding_paid -= charge*rate
            if h != 1:
                check_margin(d,row)
                continue
            contribution = 10000. if d == left else monthly if d.day == 1 else 0.
            if contribution:
                before=(cash+qty*(mark-average)-abs(qty)*mark*(taker+impact))*rate*(1-conversion)
                if d!=left and before>0 and not ruined:shares*=1+contribution/before
                cash += contribution / (rate * (1+conversion))
                conversion_paid+=contribution*conversion/(1+conversion)
                cash_flows.append((str(d), contribution))
            if stopped is not None or (last_weight == w and not contribution):
                check_margin(d,row)
                continue
            last_weight = w
            # Equity at trade price equals wallet plus open P&L on the old position.
            wallet = cash + qty*(traded-average)
            side = 1 if w * wallet / traded > qty else -1
            ideal = w * (wallet + side * qty * traded * (taker+impact)) / (traded*(1+side*w*(taker+impact)))
            new = math.copysign(math.floor(abs(ideal)/step+1e-11)*step, ideal)
            delta = round(new-qty,10)
            if not delta or abs(delta)+1e-12 < float(lot['minQty']):
                check_margin(d,row)
                continue
            if new != 0 and abs(delta)*traded < float(limits['MIN_NOTIONAL']['notional']):
                check_margin(d,row)
                continue
            assert abs(delta) <= float(lot['maxQty'])
            px = traded*(1+math.copysign(impact,delta))
            px = tick*(math.ceil(px/tick-1e-10) if delta>0 else math.floor(px/tick+1e-10))
            fee = abs(delta)*px*taker
            if qty*delta < 0:
                closed = math.copysign(min(abs(delta),abs(qty)),qty)
                cash += closed*(px-average)
            cash -= fee
            total_fees+=fee*rate;impact_paid+=abs(delta)*abs(px-traded)*rate;turnover+=abs(delta)*px*rate
            if qty and qty*new <= 0:
                durations.append((d-opened).days)
                opened=None
            if new == 0:
                average=0.
            elif qty*new <= 0:
                average=px
                opened=d
            elif new*delta>0:
                average=(abs(qty)*average+abs(delta)*px)/abs(new)
            qty = new
            ledger.append((int(ts),qty,delta,px,fee))
            check_margin(d,row)
        last_mark = rows[-1][5]
        value=(cash+qty*(last_mark-average)-abs(qty)*last_mark*(taker+impact))*fx[str(d)]*(1-conversion)
        curve.append(value)
        if value<=0:ruined=True
        index_path.append(0. if ruined else value/shares)
        gross+=abs(qty)*last_mark/(cash+qty*(last_mark-average)) if value>0 else 0.
    return dict(fills=ledger,liquidation=stopped,flows=cash_flows,nav_unit=index_path,fees=total_fees,impact=impact_paid,conversion=conversion_paid,funding=funding_paid,exposure=gross/len(curve),turnover=turnover,complete=len(durations),average_days=sum(durations)/len(durations) if durations else None,
                last_open=str(opened) if opened else None,final=curve[-1])


def run():
    source=exchange.ROOT/'conversion.json'
    refs=json.loads((exchange.OUT/'sources.json').read_bytes())
    if sha(source)!=refs['conversion_sha']:
        raise ValueError('USD/USDT input drift')
    fx=json.loads(source.read_bytes())
    vt=Market('GLOBAL',file_for('GLOBAL'))
    receipts=[]; logs=[]; traces={}
    for a in ('BTC','ETH'):
        m=Market(a,file_for(a))
        bars,terms=exchange.source_bars(a)
        # The delayed diagnostic changes the decision by one native spot bar only.
        import numpy as np
        m.add('BRK100-lag',np.r_[0.,m.raw['BRK100'][:-1]],102)
        periods=[(date(2020,1,1),exchange.END),(date(2020,1,1),date(2026,9,30)),(date(2024,1,1),date(2026,9,30))]
        for left,right in periods:
            for cost in exchange.COSTS:
                for money in (0,500):
                    comparison=vt.account('PAC',left,right,cost,money)
                    for name,rule,off in [('PAC','PAC',0.),('L','BRK100',0.),('LS','BRK100',-.5),('L-delay','BRK100-lag',0.),('LS-delay','BRK100-lag',-.5)]:
                        curve=[]
                        secondary=fills(m,rule,off,bars,terms,fx,left,right,cost,money)
                        independently_priced=secondary.pop('nav_unit')
                        try:
                            primary=exchange.run(m,rule,bars,terms,fx,left,right,cost,money,off,daily_trace=curve)
                        except (ZeroDivisionError,ArithmeticError,ValueError) as exc:
                            if not secondary['liquidation'] or 0 not in independently_priced:
                                raise
                            # The legacy return engine cannot divide by zero after total loss.
                            # Keep the failed run. For zero NAV retain a ruined unit index;
                            # subsequent external cash remains as idle cash after liquidation.
                            from datetime import datetime,timezone
                            day=datetime.fromtimestamp(secondary['liquidation'][0]/1000,timezone.utc).date()
                            before=[]
                            check=exchange.run(m,rule,bars,terms,fx,left,day-DAY,cost,money,off,daily_trace=before)
                            if not np.allclose(before,independently_priced[:len(before)],rtol=1e-9,atol=1e-9):
                                raise ValueError('Pre-liquidation discrepancy')
                            curve=independently_priced
                            years={}
                            for j,d in enumerate(exchange.dates(left,right)):
                                y=str(d.year)
                                acc=years.setdefault(y,{'starting':curve[j-1] if j else 1,'last':1})
                                acc['last']=curve[j]
                            annual={y:{'net_twr':x['last']/x['starting']-1 if x['starting'] else None} for y,x in years.items()}
                            primary=dict(final=secondary['final'],deposited=sum(f[1] for f in secondary['flows']),twr=-1.,cagr=-1.,
                              xirr=exchange.annual_irr(left,right,money,secondary['final']) if secondary['final']>0 else -1.,
                              dd_daily=1.,dd_recovery_days=None,unrecovered=True,hourly_mark_dd_lower=1.,hourly_mark_dd_upper=1.,
                              mean_gross_exposure=secondary['exposure'],orders=len(secondary['fills']),fees_usd=secondary['fees'],
                              funding_net_usd=secondary['funding'],execution_impact_usd=secondary['impact'],conversion_costs_paid_usd=secondary['conversion'],
                              final_reserves_usd=0. if not secondary['final'] else secondary['final']*exchange.COSTS[cost][2]/(1-exchange.COSTS[cost][2]),annual=annual,
                              liquidation={'date':str(day),'legacy_error':type(exc).__name__,'pre_liquidation_days_checked':len(before),'wallet_after':secondary['final']})
                        else:
                            if not np.allclose(curve,independently_priced,rtol=1e-9,atol=1e-9):
                                raise ArithmeticError(('daily reconstruction',a,name))

                        if bool(primary['liquidation'])!=bool(secondary['liquidation']):raise ArithmeticError('Margin disagreement')
                        err=abs(primary['final']-secondary['final'])
                        if err>max(1e-5,abs(primary['final'])*1e-10) or len(secondary['fills'])!=primary['orders']:
                            raise ArithmeticError((a,name,err,len(secondary['fills']),primary['orders']))
                        key='|'.join(map(str,(a,name,left,right,cost,money)))
                        logs.append(dict(key=key,ledger=secondary))
                        if cost=='base' and money==0:traces[key]=curve
                        receipts.append(dict(key=key,asset=a,rule=name,period=[str(left),str(right)],cost=cost,deposit=money,
                            book=primary,check_usd=err,complete=secondary['complete'],mean_days=secondary['average_days'],
                            trade_rate=secondary['complete']*365.25/((right-left).days+1),vt=comparison,spot=m.account('PAC',left,right,cost,money)))
    save(OUT/'perpetual/conti.json.gz',receipts);save(OUT/'perpetual/eseguiti.json.gz',logs);save(OUT/'perpetual/curve.json.gz',traces)
    print('Books',len(receipts),'max USD error',max(r['check_usd'] for r in receipts))


if __name__=='__main__':run()
