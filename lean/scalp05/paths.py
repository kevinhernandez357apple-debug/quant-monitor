"""Generate instrument-level quote paths before admission, sizing and funding."""
import gzip, json
from datetime import date,timedelta
from itertools import groupby
from pathlib import Path
import numpy as np
from .data import OUT,CACHE

DAY=86400000
MIN=60000
DT=np.dtype([('t','<i8'),('b','<f8'),('a','<f8')])
START=date(2009,6,1); END=date(2026,11,13)
EPOCH=date(1970,1,1)
PLAN=json.loads((OUT/'protocollo.json').read_bytes())
TICK= CACHE/'ticks'
def costs(asset,case):
    return PLAN['policies']['costs'][asset]['stress' if case=='stress' else 'base']

def stream(asset,source=TICK,start=START,end=END):
    for f in sorted(source.glob(asset+'*.bin')): # monthly filenames
        month=f.stem[-6:]
        if month<start.strftime('%Y%m') or month>end.strftime('%Y%m'):continue
        data=np.memmap(f,dtype=DT,mode='r') if f.stat().st_size else np.empty(0,dtype=DT)
        if len(data)==0:continue
        # Slice by the 14UTC session, avoiding a fallback quote on the next UTC day.
        local_days=(data['t']-5*3600000)//DAY
        ix=np.r_[0,1+np.flatnonzero(np.diff(local_days)),len(data)]
        for left,right in zip(ix[:-1],ix[1:]):
            d=EPOCH+timedelta(days=int(local_days[left]))
            if start<=d<=end:yield d,data[left:right]

def setup(day,quotes):
    ms=(day-EPOCH).days*DAY+14*3600000
    ts=quotes['t']; bids=quotes['b']; asks=quotes['a']
    hi,lo=ts.searchsorted([ms+5*MIN,ms+25*MIN])
    if hi==0 or len(np.unique((ts[:hi]-ms)//MIN))!=5:return None,'incomplete_range'
    prices=(bids[:lo]+asks[:lo])*.5
    low,high=float(np.min(prices[:hi])),float(np.max(prices[:hi]))
    if high<=low:return None,'zero_range'
    hits=np.flatnonzero((prices[hi:]>high)|(prices[hi:]<low))
    if not len(hits):return None,'no_cross'
    k=hi+int(hits[0])
    return (k,1 if prices[k]>high else -1,high-low),'triggered'

def path(q,signal,rule,slip,delay,gate=None):
    k,direction,width=signal[:3]
    order=int(q['t'][k]) if len(signal)==3 else signal[3]
    times=q['t']
    if rule.startswith('MR'):direction=-direction
    if gate is not None and direction!=gate:return None,'direction_filter'
    hold=30 if '30' in rule else 5
    j=times.searchsorted(order+delay)
    if j>=len(q) or times[j]>order+delay+30000:return None,'entry_expired'
    buy=q['a'] if direction==1 else q['b']; sell=q['b'] if direction==1 else q['a']
    enter=int(times[j]);ep=float(buy[j]+direction*slip)
    after=j+1;deadline=enter+hold*MIN
    h=int(times.searchsorted(deadline))
    hits=np.flatnonzero(np.abs(sell[after:h]-ep)>=width)
    if len(hits):
        trigger=after+int(hits[0]);stamp=int(times[trigger]);reason='target' if direction*(sell[trigger]-ep)>0 else 'stop'
    else:
        stamp=deadline;reason='clock'
    out=int(times.searchsorted(stamp+delay))
    if out>=len(q):return None,'await_exit'
    end=int(times[out]);xp=float(sell[out]-direction*slip)
    observed=sell[j:out+1]-direction*slip
    half=lambda i:float((q['a'][i]-q['b'][i])*.5)
    gaps=times[j:out+1]
    return dict(signal=order,entry=enter,exit=end,direction=direction,entry_price=ep,exit_price=xp,reason=reason,
                entry_spread=half(j),exit_spread=half(out),slip=slip,width=width,best=float(np.max(direction*(observed-ep))),
                worst=float(np.min(direction*(observed-ep))),max_gap_ms=int(np.max(np.diff(gaps),initial=0)),
                stop_trigger_ms=stamp,entry_quote=float(buy[j]),exit_quote=float(sell[out])),None

def collect(asset,rules,source=TICK,start=START,end=END):
    from collections import Counter
    all_rows={};issues=Counter();days=[];waiting=[]; prior=[]
    cases={'base':(costs(asset,'base')[0],1000),'stress':(costs(asset,'stress')[0],3000),'delay5':(costs(asset,'base')[0],5000)}
    for day,q in stream(asset,source,start,end):
        days.append(str(day))
        # Realistic exits that were already pending when an archive or session ended.
        for record in waiting:
            record['quotes'].append(q)
        still=[]
        for item in waiting:
            z=np.concatenate(item['quotes']);case=item['case']; rule=item['rule']
            row,reason=path(z,item['signal'],rule,*cases[case],gate=item['gate'])
            if row:
                row['day']=item['day'];all_rows[rule,case].append(row)
            elif reason=='await_exit':still.append(item)
        waiting=still
        if day.weekday()>4:continue
        sig,quality=setup(day,q);issues[quality]+=1
        gate=None
        if len(prior)>=20:
            gate=int(np.sign(prior[-1]-prior[-20]))
        ms=(day-EPOCH).days*DAY+14*3600000
        session=q[q['t']<ms+60*MIN]
        if len(session):prior.append(float((session['b'][-1]+session['a'][-1])/2))
        if sig is None:continue
        for case,p in cases.items():
            for rule in rules:
                rows=all_rows.setdefault((rule,case),[])
                restriction=gate if rule.endswith('T') else None
                if rule.endswith('T') and gate is None:
                    issues[case+'_'+rule+'_warmup']+=1;continue
                row,why=path(q,sig,rule,*p,gate=restriction)
                if row:
                    row['day']=str(day);rows.append(row)
                elif why=='await_exit':
                    waiting.append(dict(day=str(day),rule=rule,case=case,signal=sig,quotes=[q.copy()],gate=restriction))
                    issues[case+'_'+rule+'_overnight_or_gap']+=1
                else:issues[case+'_'+rule+'_'+why]+=1
    if waiting:raise ValueError('Position still open at sample end; extend quote archive before scoring')
    return {r+'/'+c:sorted(v,key=lambda x:x['entry']) for (r,c),v in all_rows.items()},dict(issues),days

def write(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    raw=json.dumps(data,separators=(',',':'),allow_nan=False).encode()
    path.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0) if path.suffix=='.gz' else raw)
def read(path):return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())
