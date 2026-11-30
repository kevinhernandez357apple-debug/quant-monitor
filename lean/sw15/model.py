"""Replay the frozen spot rules with additional accounting instrumentation."""
import ctypes
import csv
import hashlib
import json
import os
import subprocess
from functools import lru_cache
from datetime import date
from pathlib import Path
import numpy as np

from lean.ciclo07.swing_books import DAY, EPOCH, equity, equity_data
from lean.ciclo07.swing_data import minute, bars_from_minute
from lean.ciclo07.swing_rules import signals
from lean.ciclo08.swing_rules import features, target, RULES as RULES08
from lean.swing05.engine import create_signals
from lean.multi03.core import recovery

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/SW15'
CACHE=Path(os.environ.get('QM_SW15_CACHE',Path.home()/'.local/share/quant-monitor/sw15'))
CACHE.mkdir(parents=True,exist_ok=True)
OLD=ROOT/'risultati/CICLO-08/SWING'
tariff=json.loads((OLD/'prereg.json').read_bytes())['tariff']
minimum=json.loads((OLD/'minimi-protocollo.json').read_bytes())['limits']
RATES=np.array(tariff['taker'])
TIERS=np.array(tariff['thresholds'],float)
PERIODS=[('2020-01-01','2025-12-31'),('2020-01-01','2022-12-31'),('2023-01-01','2025-12-31'),('2026-01-01','2026-09-30'),('2017-01-01','2026-09-30')]
ARMS=('FIX','TRAIL','CHANNEL','TREND','PARTIAL')
def epoch(s):
    return (date.fromisoformat(s)-EPOCH).days*DAY

def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False,default=lambda v:v.item())+'\n')

def table(name,rows):
    names=list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,names,lineterminator="\n");writer.writeheader();writer.writerows(rows)

def ema(x,n):
    a=2/(n+1);y=x.copy()
    for i in range(1,len(y)):
        y[i]=y[i-1]+a*(x[i]-y[i-1])
    return y

def predictors(b,daily,n):
    c=b[:,4];p=daily[:,4];last=np.r_[daily[0,1],p[:-1]]
    tr=np.maximum.reduce([daily[:,2]-daily[:,3],abs(daily[:,2]-last),abs(daily[:,3]-last)])
    v=np.r_[np.full(19,np.nan),np.convolve(tr,np.ones(20)/20,'valid')]
    prior=np.searchsorted(daily[:,0]+DAY,b[:,0],side='right')-1
    risk=v[np.maximum(0,prior)];risk[prior<0]=np.nan
    span=10*n
    breaks=np.r_[np.zeros(span,bool),c[span:]<np.min(np.lib.stride_tricks.sliding_window_view(c[:-1],span),axis=1)]
    return risk,breaks,ema(c,16*n)<=ema(c,64*n)

def invites(b,daily,parent,lo,hi,n):
    a,z=np.searchsorted(b[:,0],[epoch(lo),epoch(hi)+DAY])
    vol,breaks,weak=predictors(b,daily,n)
    starts=np.flatnonzero((parent[a:z]>0)&np.r_[True,parent[a:z-1]==0])+a
    out={k:np.zeros(len(b)) for k in ARMS};ends=dict.fromkeys(ARMS,a-1);episodes=[]
    for i in starts:
        anchor=b[i-1,4];v=b[i:z-1,4];sig=vol[i]
        if not np.isfinite(sig):raise ValueError('ATR warm-up incomplete')
        stop=v<=anchor-2*sig;hit=v>=anchor+2*sig
        trail=stop|(v<=np.maximum.accumulate(np.r_[anchor,v])[1:]-3*sig)
        def exit_at(mask):
            found=np.flatnonzero(mask)
            return i+1+int(found[0]) if len(found) else z
        ex=dict(FIX=exit_at(stop|hit),TRAIL=exit_at(trail),CHANNEL=exit_at(stop|breaks[i:z-1]),TREND=exit_at(stop|weak[i:z-1]))
        ex['PARTIAL']=ex['TRAIL'];half=exit_at(hit)
        episodes.append((int(i),int(ex['CHANNEL']),int(ends['CHANNEL'])))
        for arm,end in ex.items():
            if i<=ends[arm]:continue
            out[arm][i:end]=1.
            if arm=='PARTIAL' and half<end:out[arm][half:end]=-.5
            ends[arm]=end
    return out,episodes

@lru_cache(maxsize=1)
def dataset(asset,tf):
    m=minute(asset);n=6 if tf=='H4' else 1
    b,g=bars_from_minute(m,DAY//n)
    daily=bars_from_minute(m,DAY)[0] if n==6 else b
    return m,b,np.r_[g,len(m)].astype('int64'),daily

@lru_cache(maxsize=2)
def daily_closes(asset):
    tape=bars_from_minute(minute(asset),DAY)[0]
    return {int(row[0]):row[4] for row in tape}

def relative_month(asset,b):
    own=daily_closes(asset);peer=daily_closes('BTC' if asset=='ETH' else 'ETH')
    common=np.array(sorted(own.keys() & peer.keys()))
    prev=None;rel=absolute=0.;out=np.empty(len(b));other=np.empty(len(b))
    for i,t in enumerate(b[:,0].astype(int)):
        d=date.fromordinal(EPOCH.toordinal()+int(t)//DAY);key=(d.year,d.month)
        if key!=prev:
            j=common.searchsorted(t)-1
            if j>=252:
                earlier,later=common[j-252],common[j];x=own[later]/own[earlier]
                rel=float(x>peer[later]/peer[earlier]);absolute=float(x>1)
            prev=key
        out[i]=rel;other[i]=absolute
    return out,other

def rules(asset,tf,lo,hi):
    _,b,_,d=dataset(asset,tf);n=6 if tf=='H4' else 1
    f=features(b,tf);p=target(b,tf,'BREAK7',epoch(lo),epoch(hi)+DAY,f)
    advanced=signals(b,tf,asset);orig=create_signals(b)
    w={k:np.r_[0.,v[:-1]] for k,v in {**orig,**advanced}.items() if k!='PAC'}
    # Include earlier half-exposure/consensus controls on the same decision lag.
    w.update(AGREE=w['EMA16']*w['BR40'],PAC50=np.full(len(b),.5),EMA50=.5*w['EMA16'],BREAK50=.5*w['BR40'],BLEND50=.5*w['BLEND'])
    if tf=='D1':
        from lean.multi04.longcash import targets as legacy_target, PLAN
        from lean.multi03.core import signals as initial_rule
        dates=[date.fromordinal(EPOCH.toordinal()+int(t)//DAY) for t in b[:,0]]
        for k in ('EMA32','BRK100'):
            w['03-'+k]=np.r_[0.,initial_rule(dates,b[:,4],k)[0][:-1]]
        w['05-REL-month'],w['05-ABS-month']=relative_month(asset,b)
        if asset=='ETH':
            u=np.full(len(b),np.nan);u[126:]=b[126:,4]/b[:-126,4]
            scale=np.select([u>1.10,u<.90,np.isfinite(u)],[1.,.25,.75],0.)
            w['04-EMA2-neutral75']=np.r_[0.,(orig['EMA16C2']*scale)[:-1]]
        for job in PLAN['jobs']:
            if job['asset']!=asset:continue
            parent=job['parent'];name=job['change']
            source=orig['EMA16C2'] if parent=='EMA16-confirm2' else advanced[parent]
            new,_=legacy_target(source,b[:,4],name,True)
            w['04-'+parent+'-'+name]=np.r_[0.,new[:-1]]
    for k in RULES08:
        if k!='PAC':w['08-'+k]=target(b,tf,k,epoch(lo),epoch(hi)+DAY,f)
    w['PAC']=np.ones(len(b))
    episodes=[]
    if (asset,tf) in [('ETH','H4'),('BTC','D1')]:
        arms,episodes=invites(b,d,p,lo,hi,n)
        w.update({'BREAK7-'+k:v for k,v in arms.items()})
    if tf=='D1':
        parent='EMA16C2' if asset=='ETH' else 'MOM12'
        arms,_=invites(b,d,w[parent],lo,hi,n)
        w.update({parent+'-'+k:v for k,v in arms.items()})
    return w,episodes

@lru_cache
def kernel():
    src=Path(__file__).with_name('wallet.cpp')
    binary=CACHE/('wallet-'+hashlib.sha256(src.read_bytes()).hexdigest()[:16]+'.so')
    if not binary.exists():
        tmp=binary.with_suffix('.'+str(os.getpid())+'.so')
        subprocess.run(['c++','-shared','-O3','-fPIC',str(src),'-o',str(tmp)],check=True)
        tmp.replace(binary)
    fn=ctypes.CDLL(str(binary)).tier_full
    fl=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    ix=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    integer=ctypes.c_int
    fn.argtypes=[fl,fl,ix,fl,fl]+[integer]*4+[ctypes.c_double]*5+[integer]+[fl]*5+[integer,fl,fl,integer,integer,fl,integer,fl,fl]
    return fn

def replay(asset,tf,w,lo,hi,cap=.0025,drag=.001,stress=False,delay=0,flat=None,marks=False,record=False,capital=10000,flow=None):
    m,b,g,_=dataset(asset,tf)
    st,en=epoch(lo),epoch(hi)+DAY;a,z=np.searchsorted(b[:,0],[st,en]);n=(en-st)//DAY
    d=np.zeros((n,14));total=np.zeros(12);pnl=np.zeros(z-a+1);tr=np.zeros((len(pnl),7))
    rate=RATES if flat is None else np.full(len(RATES),flat)
    hist=np.zeros_like(rate);detail=np.zeros(1);state=np.zeros((z-a,3))
    limit=800000 if record else 0;log=np.zeros((max(limit,1),12))
    if flow is None:flow=np.zeros(n)
    if np.any(flow) and np.any(w<0):raise ValueError('Partial-sales contribution policy not used by either candidate')
    err=kernel()(m,b,g,w,flow,int(a),int(z),st//DAY,n,capital,minimum[asset],cap,0.,drag,int(stress),d,total,pnl,TIERS,rate,len(rate),hist,tr,delay,int(marks),log,limit,state,detail)
    assert not err and np.allclose(d[:,0],capital+np.cumsum(flow)+d[:,4]+d[:,5],rtol=0,atol=2e-5)
    k=int(total[0]);filled=int(total[1])
    assert np.allclose(tr[:k,3]-tr[:k,2],pnl[:k],rtol=0,atol=1e-5)
    dd,days,under,_=recovery(d[:,1]);nom=total[9]
    row=dict(final=d[-1,0],cagr=d[-1,1]**(365.25/n)-1,dd_close=dd,dd_upper=d[-1,12],dd_minute=detail[0] if marks else None,
             recovery_days=days,still_under=under,cycles=k,fills=filled,turnover=nom,fee=d[-1,7],allowance=d[-1,8],signed_price_gap=d[-1,9],
             fee_bp=1e4*d[-1,7]/nom if nom else None,realized=d[-1,4],marked=d[-1,5],max_part=total[5],low_volume_minutes=int(total[4]),exposure=d[:,6].mean())
    return row,d,tr[:k],log[:filled] if record else None,state
