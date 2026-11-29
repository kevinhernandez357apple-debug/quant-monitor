"""Reference spot simulator for the SWING-05 experiment."""
from collections import deque
from datetime import date, datetime, timezone
from math import ceil, floor, log
from statistics import stdev
from bisect import bisect_left
from functools import lru_cache
from pathlib import Path
import gzip
import json

from .venues import aggregate, bitstamp, kraken, PUBLIC, STORE, DAY, END, sha

RULES=('PAC','EMA16','EMA16ENTRY2','EMA16C2','EMA16C2STRENGTH','BREAK40x20','BREAK40x10','PULL1','PULL075')
STARTS={'long_common':('2017-01-01','2026-09-30'),'venue_common':('2018-01-01','2026-09-30'),'external_window':('2024-01-01','2025-12-31'),'perpetual_common':('2020-01-01','2026-09-30')}
COSTS={'base':.005,'stress':.0105}
LEDGERS=STORE/'audit05/wallets'
UTC=timezone.utc


def signal(rows):
    results={rule:[] for rule in RULES}
    previous_returns=deque(maxlen=20)
    highs=deque(maxlen=40); lows=deque(maxlen=20); closes=deque(maxlen=126)
    long_state={k:False for k in RULES}
    short_ma=long_ma=rows[0][4]; previous_active=False; previous_close=None
    for index,(_,_,hi,lo,close,_) in enumerate(rows):
        short_ma=short_ma+(close-short_ma)*(2/17)
        long_ma=long_ma+(close-long_ma)*(2/65)
        active=index>=63 and short_ma>long_ma
        change=log(close/previous_close) if previous_close is not None else None
        p1=(1.0 if closes and close>1.1*closes[0] else
            .25 if closes and close<.90*closes[0] else .50) if len(closes)==126 else 0.
        if active and previous_active:
            long_state['EMA16ENTRY2']=long_state['EMA16C2']=True
        if not active:
            long_state['EMA16ENTRY2']=False
            if not previous_active:long_state['EMA16C2']=False
        if len(highs)==40:
            for key,period in [('BREAK40x20',20),('BREAK40x10',10)]:
                if close>max(highs):long_state[key]=True
                elif close<min(list(lows)[-period:]):long_state[key]=False
        if len(previous_returns)==20:
            sigma=stdev(previous_returns)
            for key,k in [('PULL1',1.),('PULL075',.75)]:
                if not active: long_state[key]=False
                elif change < -k*sigma:long_state[key]=True
        for key in RULES:
            w={'PAC':1.,'EMA16':float(active),'EMA16C2STRENGTH':float(long_state['EMA16C2'])*p1}.get(key,long_state[key])
            results[key].append(float(w))
        previous_active=active;previous_close=close
        if change is not None:previous_returns.append(change)
        closes.append(close);highs.append(hi);lows.append(lo)
    return results


class Drawdown:
    def __init__(self):
        self.peak=1.;self.drop=0.
    def observe(self,x):
        self.peak=max(self.peak,x);self.drop=max(self.drop,1.-x/self.peak)


def stamp(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())


def portfolio(market,weights,left,right,coin,fee,monthly,delay=2,passive=False):
    start=bisect_left(market, (stamp(left),))
    stop=bisect_left(market, (stamp(right)+DAY,))
    cost=0.; cash=10000.;amount=0.;units=10000.;net_flows=10000.;inventory=0;fills=[]; completed=[]
    cycle=None;carry=False;last_w=None;previous_month=None;min_order=.001 if coin=='BTC' else .01
    nav_close=1.;daily=Drawdown();lower=Drawdown();upper=Drawdown();capped=0;max_share=0.
    for i in range(start,stop):
        t,opening,high,low,closing,volume=market[i]
        this_month=t//DAY
        this_month=date.fromordinal(date(1970,1,1).toordinal()+this_month).strftime('%Y-%m')
        before=cash+amount*opening*(1-fee)
        lower.observe(before/units);upper.observe(before/units)
        contribution=monthly if previous_month is not None and this_month!=previous_month else 0
        if contribution:
            units+=contribution/(before/units);cash+=contribution;net_flows+=contribution
        previous_month=this_month
        w=1. if passive else (weights[i-delay] if i>=delay else 0.)
        if carry or w!=last_w or contribution:
            amount_before=amount
            value=cash+amount*opening
            gap=w*value-amount*opening
            direction=1. if gap>0 else -1.
            desired=abs(gap/(opening*(1+direction*w*fee)))
            size_limit=.01*market[i-1][-1] if i else 0.
            precision=100_000_000
            lot=round(min_order*precision)
            wanted=floor(desired*precision+1e-8)
            if direction<0:
                wanted=inventory if w==0. else min(inventory,wanted)
            cap=floor(size_limit*precision+1e-8)
            count=min(wanted,cap)
            carry=wanted>=lot and cap<wanted
            if carry:capped+=1
            if direction<0 and w==0. and count<inventory and inventory-count<lot:
                count=max(0,inventory-lot)
            if count>=lot:
                change=count if direction>0 else -count
                inventory+=change
                qty=change/precision;paid=abs(qty)*opening*fee
                cash-=qty*opening+paid;amount=inventory/precision;cost+=paid
                if cash < -1e-5 or amount < -1e-10:raise ArithmeticError('Unfunded')
                if amount_before<1e-10 and amount>0:cycle=t
                if amount==0 and cycle is not None:completed.append(t-cycle);cycle=None
                fills.append((t,qty,opening,cash,amount))
                max_share=max(max_share,abs(qty)/volume)
        last_w=w
        def index(price):return (cash+amount*price*(1-fee))/units
        lower.observe(index(opening));upper.observe(index(opening))
        lower.observe(index(low));lower.observe(index(high))
        upper.observe(index(high));upper.observe(index(low))
        nav_close=index(closing);lower.observe(nav_close);upper.observe(nav_close)
        if i==stop-1 or t//DAY!=market[i+1][0]//DAY:daily.observe(nav_close)
    elapsed=(date.fromisoformat(right)-date.fromisoformat(left)).days+1
    book=dict(start=left,end=right,nav=nav_close*units,twr=nav_close-1,cagr=nav_close**(365.25/elapsed)-1,external_flows=net_flows,
              fees=cost,fee_reserve=amount*closing*fee,orders=len(fills),closed=len(completed),mean_hold_days=sum(completed)/len(completed)/DAY if completed else None,
              daily_drawdown=daily.drop,drawdown_lower=lower.drop,drawdown_upper=upper.drop,volume_limited_bars=capped,peak_current_participation=max_share)
    return book,fills


@lru_cache(maxsize=4)
def source(venue,coin):
    if venue=='Kraken':return kraken(coin)[0]
    h4,_=bitstamp(coin)
    return {'H4':h4,'D1':aggregate(h4,DAY)}


def run():
    LEDGERS.mkdir(mode=0o700, parents=True,exist_ok=True)
    summary=[]
    for coin in ('BTC','ETH'):
        for venue in ('Kraken','Bitstamp'):
            for interval,market in source(venue,coin).items():
                targets=signal(market)
                key=(venue,coin,interval)
                for win,dates in STARTS.items():
                    if venue=='Bitstamp' and win=='long_common' and coin=='ETH':continue
                    for tariff,rate in COSTS.items():
                        for monthly in (0,500):
                            for rule in RULES:
                                book,fills=portfolio(market,targets[rule],*dates,coin,rate,monthly,passive=rule=='PAC')
                                tag='-'.join([*key,win,tariff,str(monthly),rule])
                                payload=gzip.compress(json.dumps(fills,separators=(',',':'),allow_nan=False).encode(),mtime=0)
                                path=LEDGERS/(tag+'.json.gz')
                                path.write_bytes(payload)
                                summary.append(dict(venue=venue,coin=coin,interval=interval,window=win,cost=tariff,monthly=monthly,rule=rule,book=book,fills_sha256=sha(path)))
    (PUBLIC/'swing-conti.json.gz').write_bytes(gzip.compress(json.dumps(summary,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    print(len(summary),'independent swing accounts')


if __name__=='__main__':run()
