"""Roll up the original frozen ETH ledger from independently generated orders and native daily bars."""
import gzip
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from statistics import mean
from lean.audit05.swing import portfolio, signal, source
from .eth_audit_data import PUBLIC,CACHE,digest

RULES=('EMA16','EMA16C2','EMA16C2STRENGTH','BREAK40x20','PAC')
WINDOWS=(('2017-01-01','2026-09-30'),('2018-01-01','2026-09-30'),
         ('2020-01-01','2026-09-30'),('2024-01-01','2025-12-31'))


def put(path, data):
    content=json.dumps(data,allow_nan=False,separators=(',',':')).encode()
    if path.suffix=='.gz':path.write_bytes(gzip.compress(content,mtime=0))
    else:path.write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')


def rollup(rows,orders,left,right,monthly,fee,impact):
    cash=10000.;held=0.;prev_nav=10000.;record=None;last_month=None
    ledger={r[0]:r for r in orders};years=[];daily=[];examples=[];nav_per_unit=1.;units=10000.;last_close=None
    for t,opening,high,low,c,vol in rows:
        current=datetime.fromtimestamp(t,timezone.utc).date()
        if not left<=str(current)<=right:continue
        before=cash+held*opening*(1.-fee-impact)
        if record is None or current.year!=record['year']:
            record=dict(year=current.year,start_nav=prev_nav,start_cash=cash,start_eth=held,buys_usd=0.,sells_usd=0.,flows_usd=0.,traded_eth=0.,fills=0,price_pnl_usd=0.,opening_reserve_usd=held*(last_close or opening)*(fee+impact))
            years.append(record);daily=[]
        if last_month!=current.month and last_month is not None and monthly:
            units+=monthly/(before/units)
            cash+=monthly;record['flows_usd']+=monthly
        qty=0.
        if t in ledger:
            _,qty,px,other_cash,other_qty=ledger[t]
            if abs(px-opening)>1e-12:raise ValueError('Different fill price')
            money=qty*px
            cash-=money+abs(money)*(fee+impact)
            held=round(held+qty,8)
            if abs(cash-other_cash)>1e-5 or abs(held-other_qty)>1e-7:raise ValueError('Wallet out of balance')
            record['buys_usd']+=max(0.,money);record['sells_usd']+=max(0.,-money)
            record['traded_eth']+=abs(qty);record['fills']+=1
            examples.append(dict(t=t,gross=abs(money),quantity=qty,participation=abs(qty)/vol,price=px))
        record['price_pnl_usd']+=(held-qty)*(opening-(last_close or opening))+held*(c-opening)
        nav=cash+held*c*(1-fee-impact);daily.append(nav);nav_per_unit=nav/units
        reserve=held*c*(fee+impact);turnover=record['buys_usd']+record['sells_usd']
        record.update(end_cash=cash,end_eth=held,close_usd_per_eth=c,end_nav=nav,gross_mark_before_reserve=cash+held*c,
                      average_daily_net_equity_usd=sum(daily)/len(daily),turnover_usd=turnover,
                      exchange_fee_usd=fee*turnover,combined_spread_slippage_impact_usd=impact*turnover,
                      closing_reserve_usd=reserve,closing_reserve_exchange_fee_usd=held*c*fee,
                      closing_reserve_spread_impact_usd=held*c*impact,ending_unit_nav=nav_per_unit)
        record['turnover_over_average_nav']=turnover/record['average_daily_net_equity_usd']
        predicted=(record['start_nav']+record['flows_usd']+record['price_pnl_usd']-
                   turnover*(fee+impact)+record['opening_reserve_usd']-reserve)
        record['balance_residual_usd']=nav-predicted
        if abs(nav-predicted)>1e-5:raise ValueError('NAV bridge failed')
        prev_nav=nav;last_close=c;last_month=current.month
    return years, examples


def run():
    target='EMA16C2STRENGTH'
    b=source('Kraken','ETH')['D1'];w=signal(b)
    cases=[]; wanted=[]
    for start,end in WINDOWS:
        for tariff,fee,drag in [('base',.004,.001),('stress',.008,.0025)]:
            for monthly in (0,500):
                for rule in RULES:
                    book,orders=portfolio(b,w[rule],start,end,'ETH',fee+drag,monthly,passive=rule=='PAC')
                    cases.append(dict(market='Kraken',rule=rule,period=[start,end],cost=tariff,deposit=monthly,book=book))
                    if (rule,start,monthly,tariff)==(target,'2017-01-01',0,'base'):
                        annual,all_fills=rollup(b,orders,start,end,0,fee,drag)
                        if abs(sum(row['exchange_fee_usd']+row['combined_spread_slippage_impact_usd'] for row in annual)-1272719.1776363184)>1.e-5:raise ValueError('Archived cost checkpoint failed')
                        start_nav=1.
                        for row in annual:
                            row['annual_twr']=row['ending_unit_nav']/start_nav-1;start_nav=row['ending_unit_nav']
                        put(PUBLIC/'costi-annuali.json',dict(rule=target,units='equity and notional USD, quantity ETH',totals=book,years=annual))
                        by_year=defaultdict(list)
                        for fill in all_fills:
                            by_year[datetime.fromtimestamp(fill['t'],timezone.utc).year].append(fill)
                        book_examples=sorted(all_fills,key=lambda x:x['gross'],reverse=True)[:6]+sorted(all_fills,key=lambda x:x['participation'],reverse=True)[:6]+[max(v,key=lambda x:x['gross']) for v in by_year.values()]
                        wanted=[v for _,v in sorted({x['t']:x for x in book_examples}.items())]
    put(PUBLIC/'genitori.json.gz',cases);put(CACHE/'trades-sample.json',wanted)
    print(len(cases),len(wanted))


if __name__=='__main__':run()
