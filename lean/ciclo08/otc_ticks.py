"""Build direction/clock opportunity tapes; no capital or fill quantity enters this module."""
from collections import Counter,defaultdict,deque
from datetime import date,timedelta
import math
import numpy as np
from lean.ciclo07.gold_signals import files,Q
from lean.ciclo07.intraday_quote import ticks
from lean.ciclo07.intraday_data import exness_hours
from lean.multi04.margin_replay import inputs
from lean.scalp05.paths import DT,MIN,DAY,costs,EPOCH
from lean.ciclo08.otc_plan import OUT,ROOT,SPECS,sha,load,save

def gold_source(venue):
    rows,paths=files(venue)
    for row,p in zip(rows,paths):
        if not '201911'<=row['month']<='202512':continue
        if sha(p)!=row['normalized_sha256']:raise ValueError(('quote drift',p.name))
        q=np.memmap(p,Q,'r');stamps=q['time']
        lo=date.fromisoformat(row['month'][:4]+'-'+row['month'][4:]+'-01')
        for i in range(-1,34):
            d=lo+timedelta(days=i)
            if d.month!=lo.month or d.weekday()>4:continue
            ms=(d-EPOCH).days*DAY+14*3600000
            left,center,right=stamps.searchsorted([ms-3600000,ms,ms+3600000])
            if right==center:continue
            # Keep the first later native tick for exits requested during a quote outage.
            right=min(len(q),right+1)
            hour=None
            if center-left>=2 and stamps[left]-(ms-3600000)<=300000 and ms-stamps[center-1]<=300000:
                hour=((int(q[left]['bid'])+int(q[left]['ask']))/2e5,(int(q[center-1]['bid'])+int(q[center-1]['ask']))/2e5)
            z=np.empty(right-center,DT)
            z['t']=stamps[center:right]
            z['b']=q['bid'][center:right]/1e5;z['a']=q['ask'][center:right]/1e5
            yield d,z,hour

def euro_source(venue,hours):
    stamp=hours['time']
    for d,q in ticks(venue,'EURUSD'):
        if d.weekday()>4:continue
        ms=(d-EPOCH).days*DAY+14*3600000
        i=int(stamp.searchsorted(ms//1000-3600));hour=None
        if i<len(stamp) and stamp[i]==ms//1000-3600 and hours['first_tick_utc'][i]-stamp[i]<=300 and ms//1000-hours['last_tick_utc'][i]<=300 and hours['ticks'][i]>=2:
            hour=((hours['bid_open'][i]+hours['ask_open'][i])*.5,(hours['bid_close'][i]+hours['ask_close'][i])*.5)
        yield d,q,hour

def minute_bars(t,mid,ms):
    ids=(t-ms)//MIN
    borders=np.r_[0,np.flatnonzero(np.diff(ids))+1,len(t)]
    return {int(ids[a]):(mid[a],np.max(mid[a:b]),np.min(mid[a:b]),mid[b-1]) for a,b in zip(borders[:-1],borders[1:]) if 0<=ids[a]<60}

def signals(bars,hour,memory):
    out={}
    if hour and hour[0]!=hour[1]:out['MOM60']=(0,55,1 if hour[1]>hour[0] else -1)
    if all(i in bars for i in range(5)):
        top=max(bars[i][1] for i in range(5));low=min(bars[i][2] for i in range(5));side=0
        for m in range(5,30):
            if m not in bars:break
            _,hi,lo,close=bars[m]
            if not side:
                if close>top or close<low:
                    side=1 if close>top else -1;level=top if side==1 else low;cross=m
            elif m-cross>5 or side*(close-level)<=0:break
            elif lo<=level<=hi:
                out['RETEST1']=(m+1,55,side);break
        if all(i in bars for i in range(5,10)):
            end=bars[9][3];side=int(end>top)-int(end<low)
            if side:
                out['ORB5']=(10,35,side)
                if hour and side*(hour[1]-hour[0])>0 and side*(bars[4][3]-bars[0][0])<0:
                    out['PULL5']=(10,40,side)
    if all(i in bars for i in range(15)):
        ret=math.log(bars[14][3]/bars[0][0])
        if len(memory)==20:
            sd=np.std(memory,ddof=1)
            if sd>0:
                z=(ret-np.mean(memory))/sd
                if abs(z)>=2:out['REV15']=(15,50,-1 if z>0 else 1)
        memory.append(ret)
    return out

def collect(asset,venue,hourly):
    seen=set();mem=deque(maxlen=20);events=defaultdict(dict);issues=Counter()
    source=gold_source(venue) if asset=='XAUUSD' else euro_source(venue,hourly)
    for d,q,hour in source:
        ms=(d-EPOCH).days*DAY+14*3600000;t=q['t']
        if len(t)==0:continue
        if d in seen:raise ValueError(('overlapping day',d))
        seen.add(d);mid=(q['a']+q['b'])*.5
        setups=signals(minute_bars(t,mid,ms),hour,mem)
        for rule,(decision,clock,side) in setups.items():
            for tariff,lag in [('base',1000),('stress',3000)]:
                slip=costs(asset,tariff)[0]
                j,k=t.searchsorted([ms+decision*MIN+lag,ms+clock*MIN+lag])
                if j>=len(t) or t[j]>ms+decision*MIN+lag+30000:
                    issues[rule+'_'+tariff+'_entry_expired']+=1;continue
                if k>=len(t):raise ValueError(('Next quote after clock not present: investigate',asset,venue,d,rule))
                if (t[k]//DAY!=t[j]//DAY or t[k]-ms>=7*3600000):raise ValueError('Unmodeled financing event')
                entry=float(q['a' if side==1 else 'b'][j]+side*slip)
                quotes=q['b' if side==1 else 'a'][j:k+1]-side*slip; exit_px=float(quotes[-1])
                events[rule,tariff][d]=dict(signal=int(ms+decision*MIN),entry=int(t[j]),exit=int(t[k]),
                    side=side,mid0=float(mid[j]),mid1=float(mid[k]),price0=entry,price1=exit_px,
                    spread=float((q[j]['a']-q[j]['b']+q[k]['a']-q[k]['b'])*.5),
                    worst=float(np.min(side*(quotes-entry))),best=float(np.max(side*(quotes-entry))),
                    max_tick_gap_s=float(np.max(np.diff(t[j:k+1]),initial=0))/1000)
    return seen,events,dict(issues)
