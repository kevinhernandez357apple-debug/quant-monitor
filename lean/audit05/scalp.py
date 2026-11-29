"""Replay each room-free intraday rule directly against timestamped bid/offer quotes."""
import gzip
import json
from bisect import bisect_left
from datetime import date, timedelta
from math import floor
from pathlib import Path
import numpy as np
from .venues import PUBLIC,STORE,sha
from .scalp_data import QDIR
from .swing import Drawdown

RAW=np.dtype([('t','<i8'),('bid','<f8'),('ask','<f8')])
MS=86400000
SYMBOLS=('XAUUSD','EURUSD')
TARIFFS={'XAUUSD':{'base':(.05,.05,0,1000),'stress':(.20,.10,0,3000)},'EURUSD':{'base':(.00001,0.,.000035,1000),'stress':(.00004,0.,.000070,3000)}}
RULES=('BO5','BO30','MR5','MR30')
PRIVATE=STORE/'audit05/quotes-ledgers'


def sessions(venue,symbol):
    receipt=json.loads((PUBLIC/'fonti-tick.json').read_text())
    material=[r for r in receipt if r['symbol']==symbol and r['venue']==venue and not r.get('error')]
    if len(material)!=24:raise ValueError(f'Incomplete set for {symbol} {venue}')
    for row in material:
        data=next(QDIR.glob(f"{venue}-{symbol}-{row['month']}-{row['input_sha256'][:12]}-*.ticks"))
        if sha(data)!=row['stream_sha256']:raise ValueError('Quote stream changed')
        inp=np.memmap(data,RAW,'r')
        days=inp['t']//MS
        for i,j in zip(np.r_[0,np.flatnonzero(np.diff(days))+1],np.r_[np.flatnonzero(np.diff(days))+1,len(days)]):
            yield int(days[i]),inp[i:j]


def events(q,slippage,delay):
    t=q['t'];bid=q['bid'];ask=q['ask'];opening=int(t[0]//MS)*MS+14*3600000
    range_end=opening+5*60000
    first=np.searchsorted(t,opening);last=np.searchsorted(t,range_end)
    seconds=(t[first:last]-opening)//60000
    if len(np.unique(seconds))!=5:return 'missing_minute',{}
    midpoint=(ask+bid)*.5
    low,high=np.min(midpoint[first:last]),np.max(midpoint[first:last]);width=high-low
    if width<=0:return 'zero_range',{}
    until=np.searchsorted(t,opening+25*60000)
    breaks=np.flatnonzero((midpoint[last:until]>high)|(midpoint[last:until]<low))
    if not len(breaks):return 'no_break',{}
    sig=last+int(breaks[0]);sgntime=int(t[sig])
    at=np.searchsorted(t,sgntime+delay)
    if at==len(t) or t[at]>sgntime+delay+30000:return 'entry_expired',{}
    entry_ms=int(t[at]);follow=1 if midpoint[sig]>high else -1
    records={}
    for rule in RULES:
        d=follow if rule.startswith('BO') else -follow
        hold=int(rule[2:])*60000
        px=ask[at]+slippage if d>0 else bid[at]-slippage
        executable=bid if d>0 else ask
        due=entry_ms+hold
        right=np.searchsorted(t,due,side='right')
        after=executable[at+1:right]
        signed=d*(after-px)
        crossed=np.flatnonzero((signed<=-width)|(signed>=width))
        if len(crossed):
            idx=at+1+int(crossed[0]);why='stop' if d*(executable[idx]-px)<=-width else 'target'
            trigger=min(due,int(t[idx]))
        else:
            trigger=due;why='time'
        ex=np.searchsorted(t,trigger+delay)
        if ex>=len(t):
            raise ValueError(f'Open beyond extracted session {entry_ms} {rule}; extend raw quotes')
        out=executable[ex]-d*slippage
        marked=executable[at:ex+1]-d*slippage
        worst=float(marked.min() if d>0 else marked.max())
        records[rule]=(sgntime,entry_ms,int(t[ex]),d,float(px),float(out),why,worst)
    return 'signalled',records


def account(dates,evs,rule,symbol,cost,monthly):
    slip,fixed,prop,_=TARIFFS[symbol][cost]
    step=1 if symbol=='XAUUSD' else 1000
    cash=10000.;units=cash;orders=[];fees=0.;close_dd=Drawdown();worst_tick=0.;funds=10000
    start=date(2023,1,1);stop=date(2024,12,31);old_month=None;clock=0;wins=0
    for k in range((stop-start).days+1):
        day=start+timedelta(days=k);day_number=(day-date(1970,1,1)).days
        add=monthly if old_month is not None and old_month!=day.month else 0
        if add:
            units+=add/(cash/units);cash+=add;funds+=add
        old_month=day.month
        v=evs.get(day_number,{}).get(rule)
        if v:
            _,etime,xtime,d,px,ex,why,adverse=v
            qty=step*floor(.5*cash/((1+prop)*px+fixed)/step)
            if qty:
                entry_fee=qty*(fixed+px*prop);exit_fee=qty*(fixed+ex*prop)
                change=qty*d*(ex-px)-entry_fee-exit_fee
                worst_tick=max(worst_tick,1-(cash+qty*d*(adverse-px)-entry_fee-qty*(fixed+adverse*prop))/(units*close_dd.peak))
                cash+=change;fees+=entry_fee+exit_fee;clock+=xtime-etime;wins+=change>0
                orders.append((etime,xtime,d,qty,px,ex,cash,why))
        close_dd.observe(cash/units)
    return dict(final=cash,twr=cash/units-1,cagr=(cash/units)**(365.25/((stop-start).days+1))-1,drawdown=close_dd.drop,
                worst_tick_vs_prior_close_peak=worst_tick,round_trips=len(orders),orders=len(orders)*2,fees=fees,won=wins,
                duration_minutes=(clock/len(orders)/60000 if orders else None),deposited=funds),orders


def run():
    PRIVATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    result=[];profiles={}
    for venue in ('HistData','Exness'):
        for symbol in SYMBOLS:
            events_by_cost={f:{} for f in TARIFFS[symbol]};counts={k:{} for k in TARIFFS[symbol]}
            counts_dst={m:0 for m in ('before','after')}
            for day,quotes in sessions(venue,symbol):
                if (day+3)%7>=5:continue
                for f,tariff in TARIFFS[symbol].items():
                    why,bar=events(quotes,tariff[0],tariff[3])
                    if day in events_by_cost[f]:raise ValueError('duplicate UTC session')
                    counts[f][why]=counts[f].get(why,0)+1
                    events_by_cost[f][day]=bar
            profiles[venue+'-'+symbol]=counts
            for f,evs in events_by_cost.items():
                for rule in RULES:
                    for monthly in (0.,500.):
                        b,o=account(sorted(evs),evs,rule,symbol,f,monthly)
                        key='-'.join((venue,symbol,rule,f,str(int(monthly))))
                        p=PRIVATE/(key+'.json.gz');p.write_bytes(gzip.compress(json.dumps(o,separators=(',',':')).encode(),mtime=0))
                        result.append(dict(venue=venue,symbol=symbol,rule=rule,tariff=f,monthly=int(monthly),book=b,ledger_sha256=sha(p)))
    output=dict(period=['2023-01-01','2024-12-31'],profiles=profiles,rows=result)
    (PUBLIC/'scalp-conti.json.gz').write_bytes(gzip.compress(json.dumps(output,separators=(',',':')).encode(),mtime=0))
    print(len(result),'intraday accounts')
if __name__=='__main__':run()
