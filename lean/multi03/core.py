"""Period-specific accounts at matched dates, using MULTI-01 native signals and fees."""
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
import ctypes
import gzip
import hashlib
import json
import os
import subprocess
import tempfile
import numpy as np
from scipy.optimize import brentq
from lean.multiasset.engine import load_series, raw_targets

DATA = Path.home()/'.local/share/quant-monitor/multi03'
OUT = Path(__file__).resolve().parents[2]/'risultati/MULTI-03'
SPECS = json.loads((OUT/'protocollo.json').read_text())
STOP = date.fromisoformat(SPECS['as_of'])
DAY = timedelta(days=1)
RULES = tuple(SPECS['base_configs'])
EPOCH = date(1970, 1, 1)
METRICS = ['final','deposited','cagr','twr','dd','dd_recovery_days','dd_unrecovered','longest_underwater_days','xirr','exposure','orders','fees','carry','closing_reserve','turnover','years','worst_full_year']
def shift(d, years):
    try:
        return d.replace(year=d.year+years)
    except ValueError:
        return d.replace(year=d.year+years,day=28)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    data=(json.dumps(obj,separators=(',',':'),allow_nan=False,ensure_ascii=False)+'\n').encode()
    if path.suffix=='.gz': data=gzip.compress(data,compresslevel=6,mtime=0)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    os.replace(f.name,path)

def signals(dates, prices, rule):
    if rule=='PAC': return np.ones(len(prices)),0
    if rule.startswith('EMA'):
        a,b=(16,64) if rule=='EMA16' else (32,128)
        return raw_targets(prices,'ema_cross',dict(fast=a,slow=b)), b
    if rule=='BRK100':return raw_targets(prices,'breakout',dict(enter=100,exit=50)),101
    if rule=='MOM12':
        prior=np.array([bisect_right(dates,shift(d,-1))-1 for d in dates])
        w=np.zeros(len(dates))
        valid=prior>=0
        w[valid]=prices[valid]>prices[prior[valid]]
        return w,int(np.flatnonzero(valid)[0])+1
    raise ValueError(rule)

@lru_cache(maxsize=1)
def runner():
    src=Path(__file__).with_name('account.cpp')
    out=DATA/'bin'/('replay-'+sha(src)[:18]+'.so')
    out.parent.mkdir(parents=True,exist_ok=True)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=out.parent) as root:
            target=Path(root)/'replay.so'
            subprocess.run(['c++','-std=c++17','-O2','-fPIC','-shared',str(src),'-o',str(target)],check=True)
            target.replace(out)
    lib=ctypes.CDLL(str(out))
    array=np.ctypeslib.ndpointer(dtype=np.float64,ndim=1,flags='C_CONTIGUOUS')
    flag=np.ctypeslib.ndpointer(dtype=np.uint8,ndim=1,flags='C_CONTIGUOUS')
    f=lib.replay
    f.argtypes=[ctypes.c_int,array,array,flag,flag]+[ctypes.c_double]*4+[array]*3
    f.restype=ctypes.c_int
    return f

@lru_cache(maxsize=32768)
def calendar(start,end):
    days=np.arange((start-EPOCH).days,(end-EPOCH).days+1).astype('datetime64[D]')
    months=days.astype('datetime64[M]')
    flows=(days==months.astype('datetime64[D]')).astype(np.uint8)
    flows[0]=0
    years=days.astype('datetime64[Y]').astype(int)+1970
    cuts=np.r_[np.where(np.diff(years))[0],len(days)-1]
    return flows,cuts,years[cuts]

def recovery(idx):
    # Earliest peak marking the worst excursion, then first return to that high.
    levels=np.r_[1.,idx]
    highs=np.maximum.accumulate(levels)
    draw=1-levels/highs
    trough=int(draw.argmax())
    if draw[trough]<=0: return 0.,0,False,0
    peak=int(np.flatnonzero(levels[:trough+1]>=highs[trough])[-1])
    recover=np.flatnonzero(levels[trough:]>=highs[trough])
    last=trough+int(recover[0]) if len(recover) else len(levels)-1
    peaks=np.flatnonzero(draw<=0)
    longest=int(np.diff(np.r_[peaks,len(levels)-1]).max(initial=0))
    return float(draw[trough]),last-peak,not bool(len(recover)),longest

@lru_cache(maxsize=20000)
def flow_times(start,end):
    f,_,_=calendar(start,end)
    ix=np.r_[0,np.flatnonzero(f)]
    return (len(f)-ix)/365.

def annual_irr(start,end,deposit,nav):
    times=flow_times(start,end)
    if not deposit:return (nav/10000)**(1/times[0])-1
    def npv(y):
        vals=np.exp(np.clip(y*times,-680,680))
        return 10000*vals[0]+deposit*vals[1:].sum()-nav
    return float(np.expm1(brentq(npv,-100.,100.,xtol=1e-10)))

class Market:
    def __init__(self,asset,path):
        self.asset=asset
        self.path=path
        self.series=load_series(path,STOP)
        self.dates=self.series.dates
        self.first,self.last=self.dates[0],self.dates[-1]
        self.ordinals=np.array([(d-self.first).days for d in self.dates])
        self.native=np.zeros((self.last-self.first).days+1,dtype=np.uint8)
        self.native[self.ordinals]=1
        self.lookup=np.cumsum(self.native)-1
        self.prices=np.ascontiguousarray(self.series.prices[self.lookup])
        self.starts={}
        self.weights={}
        self.raw={}
        for rule in ('PAC',*RULES):
            raw,warm=signals(self.dates,self.series.prices,rule)
            self.add(rule,raw,warm)
    def add(self,rule,raw,warm):
        self.raw[rule]=raw
        self.starts[rule]=self.dates[warm]
        lag=np.r_[raw[0] if rule=='PAC' else 0.,raw[:-1]]
        self.weights[rule]=np.ascontiguousarray(lag[self.lookup])
    def account(self,rule,start,end,tariff='base',deposit=0,trace=False):
        if start<self.starts[rule] or end>self.last+timedelta(days=6) or start>end:
            raise ValueError((self.asset,rule,start,end,self.starts[rule],self.last))
        flow,cuts,years=calendar(start,end)
        k=(start-self.first).days
        n=len(flow)
        bars=self.native[k:k+n]
        target=self.weights[rule][k:k+n]
        prices=self.prices[k:k+n]
        if len(bars)<n:
            extra=n-len(bars)
            bars=np.r_[bars,np.zeros(extra,dtype=np.uint8)]
            target=np.pad(target,(0,extra),mode='edge')
            prices=np.pad(prices,(0,extra),mode='edge')
        nav=np.empty(n);idx=np.empty(n); totals=np.empty(6)
        fee,flat=SPECS['tariffs'][tariff][self.asset]
        apr=.0036 if self.asset=='GOLD_ETC' else (.02 if self.asset in ('EURUSD','GBPUSD','JPYUSD') and tariff=='stress' else 0)
        rc=runner()(n,prices,target,bars,flow,fee/10000,flat,apr,deposit,nav,idx,totals)
        if rc: raise ArithmeticError((rc,self.asset,rule,start,end))
        if trace:return nav,idx,totals
        yearly=idx[cuts]/np.r_[1,idx[cuts[:-1]]]-1
        full=[float(v) for v,y in zip(yearly,years) if start<=date(int(y),1,1) and date(int(y),12,31)<=end]
        dd,duration,open_dd,longest=recovery(idx)
        return dict(zip(METRICS,[float(nav[-1]),int(10000+deposit*int(flow.sum())),float(idx[-1]**(365.25/n)-1),float(idx[-1]-1),dd,duration,open_dd,longest,annual_irr(start,end,deposit,nav[-1]),float(totals[3]),int(totals[0]),float(totals[1]),float(totals[2]),float(totals[5]),float(totals[4]),dict(zip(map(str,years),map(float,yearly))),min(full) if full else None],strict=True))

def prefix_test(m):
    for rule in RULES:
        for n in (len(m.dates)//2,4*len(m.dates)//5):
            r,_=signals(m.dates[:n],m.series.prices[:n],rule)
            if not np.array_equal(m.raw[rule][:n],r):raise AssertionError((m.asset,rule,n))

def file_for(a):
    p=DATA/'data'/(a+'.csv')
    return p if p.is_file() else DATA.parent/'multiasset/daily'/(a+'.csv')
