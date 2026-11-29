"""Rebuild intraday rule signals from closed bars and execute against observed OTC quotes."""
from collections import defaultdict,deque
from datetime import date,timedelta
import math,sys
import numpy as np
from lean.scalp05 import paths
from lean.scalp05.next_wave import pressure
from lean.audit05 import scalp
from lean.audit05.scalp_data import QDIR
from lean.ciclo07.intraday_books import (RANGE,SEED,calendar_for,inflows,regimes,common_meta,quotes_active,cfd_benchmark,save,EPOCH)
from lean.ciclo07.intraday_data import ROOT,CACHE,digest,exness_hours
from lean.multi04.margin_replay import inputs

RANGE['HistDataMatched']=RANGE['Exness']
SCALPS=('BO5','BO30','MR5','MR30','BO5T','QI5')
INTRADAY={'ORB5':(10,35,'M5'),'FADE15':(15,50,'M15'),'MOM60':(0,55,'H1')}


def signals(p,fixed_minute,minute_open,minute_hi,minute_lo,minute_close,hour,history):
    """Signals use only closed minutes. None marks a missing minute."""
    output={}
    if all(m in minute_close for m in range(10)):
        hi=max(minute_hi[i] for i in range(5));lo=min(minute_lo[i] for i in range(5))
        close=minute_close[9]
        if close>hi or close<lo:output['ORB5']=1 if close>hi else -1
    if all(m in minute_close for m in range(15)):
        ret=math.log(minute_close[14]/minute_open[0])
        if ret and len(history)>=20 and abs(ret)>=float(np.median(history)):
            output['FADE15']=-1 if ret>0 else 1
        history.append(abs(ret))
    if hour:
        opening,closing=hour
        if opening!=closing:output['MOM60']=1 if closing>opening else -1
    return output


def ticks(venue,asset):
    if venue=='HistData':
        old=paths.read(ROOT/f'risultati/SCALP-05/receipt-{asset}.json')['tick_receipts']
        for ym,r in old.items():
            if '201910'<=ym<='202512' and digest(paths.TICK/(asset+ym+'.bin'))!=r['session_sha']:
                raise ValueError('Primary quotes changed')
        yield from paths.stream(asset,start=date(2019,10,1),end=date(2025,12,31))
    else:
        warm=paths.read(ROOT/'risultati/AUDIT-05/scalp-b.json.gz')['warmup']
        for rec in (r for r in warm if r['symbol']==asset and r['venue']=='Exness'):
            f,=QDIR.glob(f"Exness-{asset}-{rec['month']}-{rec['input_sha256'][:12]}-*.ticks")
            if digest(f)!=rec['stream_sha256']:raise ValueError('Warm-up changed')
            a=np.memmap(f,dtype=paths.DT,mode='r');ds=a['t']//paths.DAY
            bounds=np.r_[0,np.flatnonzero(np.diff(ds))+1,len(a)]
            for i,j in zip(bounds[:-1],bounds[1:]):yield EPOCH+timedelta(days=int(ds[i])),a[i:j]
        for k,q in scalp.sessions('Exness',asset):yield EPOCH+timedelta(days=k),q.view(paths.DT)


def timed(q,opening,side,rule,cost,asset):
    lag=1000 if cost=='base' else 3000;slip=paths.costs(asset,cost)[0]
    at,out,_=INTRADAY[rule];decision=opening+at*60000
    j,k=q['t'].searchsorted([decision+lag,opening+out*60000+lag])
    if j==len(q) or q['t'][j]>decision+lag+30000:return None
    if k>=len(q):raise ValueError(('No quote to exit',asset,rule,decision))
    take=q['a' if side>0 else 'b'][j]+side*slip
    sell=q['b' if side>0 else 'a'][j:k+1]-side*slip
    return dict(signal=decision,entry=int(q['t'][j]),exit=int(q['t'][k]),direction=side,
                entry_price=float(take),exit_price=float(sell[-1]),reason='clock',
                entry_spread=float(q['a'][j]-q['b'][j])*.5,exit_spread=float(q['a'][k]-q['b'][k])*.5,
                best=float(np.max(side*(sell-take))),worst=float(np.min(side*(sell-take))))


def collect(venue,asset,hourly):
    events=defaultdict(dict);history=deque(maxlen=20);prior=deque(maxlen=20)
    tt=hourly['time'];seen_dates=set();prices={}
    for day,q in ticks(venue,asset):
        if day.weekday()>4:continue
        open_ms=(day-EPOCH).days*paths.DAY+14*3600000
        t=q['t'];m=(t-open_ms)//60000
        if not len(t):continue
        end=t.searchsorted(open_ms+3600000)
        if not end:continue
        seen_dates.add(day)
        mid=(q['b']+q['a'])*.5
        prices[day]=float(mid[end-1])
        cut=np.r_[0,1+np.flatnonzero(np.diff(m[:end])),end]
        ox={};cx={};hx={};lx={}
        for j,k in zip(cut[:-1],cut[1:]):
            ix=m[j];ox[ix]=mid[j];cx[ix]=mid[k-1];hx[ix]=mid[j:k].max();lx[ix]=mid[j:k].min()
        h=int(tt.searchsorted(open_ms//1000-3600));hb=None
        if h<len(tt) and tt[h]==open_ms//1000-3600 and hourly['first_tick_utc'][h]-tt[h]<=300 and open_ms//1000-hourly['last_tick_utc'][h]<=300 and hourly['ticks'][h]>=2:
            hb=((hourly['bid_open'][h]+hourly['ask_open'][h])*.5,(hourly['bid_close'][h]+hourly['ask_close'][h])*.5)
        direct=signals(day,open_ms,ox,hx,lx,cx,hb,history)
        brk,_=paths.setup(day,q);qi,_=pressure(day,q)
        gate=int(prior[-1]>prior[0])-int(prior[-1]<prior[0]) if len(prior)==20 else None
        prior.append(prices[day])
        for tariff,lag in [('base',1000),('stress',3000)]:
            for rule,side in direct.items():
                e=timed(q,open_ms,side,rule,tariff,asset)
                if e:events[rule,tariff][str(day)]=e
            for rule in SCALPS:
                sig=qi if rule=='QI5' else brk
                if sig is None or rule=='BO5T' and sig[1]!=gate:continue
                e,why=paths.path(q,sig,rule,paths.costs(asset,tariff)[0],lag)
                if why=='await_exit':raise ValueError(('Need next quote',day,rule))
                if e:events[rule,tariff][str(day)]=e
    return events,seen_dates,prices


def run(asset,venue):
    hourly=inputs(asset) if venue=='HistData' else exness_hours(asset)
    events,seen,prices=collect(venue,asset,hourly);out={}
    # Use a prior-observation 126-session close regime; include preperiod H1 prices to initialize.
    indices=np.flatnonzero(np.r_[np.diff(hourly['time']//86400)!=0,True])
    marks={EPOCH+timedelta(days=int(hourly['time'][i]//86400)):float((hourly['bid_close'][i]+hourly['ask_close'][i])*.5) for i in indices}
    for name in (['HistData','HistDataMatched'] if venue=='HistData' else ['Exness']):
        days=calendar_for(name);states=regimes(days,marks)
        for lane,rules in [('INTRADAY-01',tuple(INTRADAY)),('SCALP-01',SCALPS)]:
            out[lane]={'accounts':[],'curves':{},'transactions':{}}
        for cost in ('base','stress'):
            for initial in SEED:
                for monthly in (0,500):
                    flows=inflows(days,monthly)
                    own,eligible,bench_info=cfd_benchmark(days,hourly,asset,cost,initial,flows)
                    product='OTC gold CFD, USD margin' if asset=='XAUUSD' else 'OTC EUR/USD margin contract'
                    for lane,rules in [('INTRADAY-01',tuple(INTRADAY)),('SCALP-01',SCALPS)]:
                        save_to=out[lane]
                        for rule in ('PAC',*rules):
                            if rule=='PAC':nav=own;pnl=None;info=bench_info;fill=[];tf='H1'
                            else:
                                nav,pnl,info,fill=quotes_active(days,events[rule,cost],asset,cost,initial,flows)
                                tf=INTRADAY[rule][2] if rule in INTRADAY else ('session / 30m timeout' if '30' in rule else 'session / 5m timeout')
                            row=common_meta(days,nav,flows,initial,own,cost,rule,tf,asset,product,name,None,monthly,eligible,states,pnl,info)
                            row['eligible_sessions_missing_signal_quotes']=int(sum(i and d not in seen for d,i in zip(days,eligible)))
                            save_to['accounts'].append(row)
                            if cost=='base' and not monthly and initial==10000:
                                save_to['curves'][row['id']]={'dates':list(map(str,days)),'nav':list(nav),'own_nav':list(own)}
                                if fill:save_to['transactions'][row['id']]=fill
        for lane,folder in out.items():
            save(CACHE/(lane+'-'+name+'-'+asset+'.json.gz'),folder)
        print(asset,name,sum(len(k['accounts']) for k in out.values()),flush=True)


if __name__=='__main__':run(sys.argv[1],sys.argv[2])
