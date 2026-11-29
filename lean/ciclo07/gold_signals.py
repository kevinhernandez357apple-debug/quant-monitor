"""Signals from completed UTC midquote bars; executable paths come from original quotes."""
import ctypes as ct
import subprocess
from datetime import datetime,timezone
from pathlib import Path
import sys,json
import numpy as np
from .gold_data import PUBLIC,CACHE,RAW,CODE,sha,save,ENDS

MS15=900_000;DAY=86_400_000;ARMS=('BO','CONF','RETEST','FILTER')
Q=np.dtype([('time','<i8'),('bid','<i4'),('ask','<i4')])
FEEDS=('HistData','Exness')


def library():
    CACHE.mkdir(exist_ok=True,parents=True,mode=0o700)
    src=CODE/'gold_ticks.cpp';p=CACHE/('ticks-'+sha(src)[:12]+'.so')
    if not p.exists():
        tmp=p.with_suffix('.'+str(__import__('os').getpid()));subprocess.run(['g++','-shared','-fPIC','-O3','-std=c++17',str(src),'-o',str(tmp)],check=True);tmp.replace(p)
    lib=ct.CDLL(str(p));ptr=np.ctypeslib.ndpointer(dtype='float64',flags='C_CONTIGUOUS')
    lib.bars.argtypes=[ct.c_void_p,ct.c_int,ptr,ct.c_int]
    lib.replay.argtypes=[ct.c_void_p,ct.c_int,ptr,ct.c_int,ct.c_double,ct.c_int,ptr];lib.replay.restype=None
    return lib


def files(venue):
    rows=json.loads((PUBLIC/f'feed-{venue}.json').read_text())
    if rows[-1]['month']!=ENDS[venue]:raise ValueError(f'Data acquisition incomplete: {venue}')
    if any(r.get('missing') for r in rows):raise ValueError('Incomplete monthly feed; review coverage')
    path=[next(RAW.glob(f"{venue}-{r['month']}-{r['input_sha256'][:12]}-*.bin")) for r in rows]
    return rows,path


def construct(b):
    out={k:[] for k in ARMS};stage=None;retest=None
    prices=b[:,6];tr=np.maximum(b[:,4]-b[:,5],np.maximum(np.abs(b[:,4]-np.r_[prices[0],prices[:-1]]),np.abs(b[:,5]-np.r_[prices[0],prices[:-1]])))
    ranges=np.lib.stride_tricks.sliding_window_view(b[:,4],20).max(axis=1)
    floors=np.lib.stride_tricks.sliding_window_view(b[:,5],20).min(axis=1)
    atr=np.r_[np.full(19,np.nan),np.lib.stride_tricks.sliding_window_view(tr,20).mean(axis=1)]
    average=np.r_[np.full(49,np.nan),np.lib.stride_tricks.sliding_window_view(prices,50).mean(axis=1)]
    for i in range(21,len(b)):
        t=int(b[i,0]);now=t+MS15;c=prices[i];hour=now//3600000%24
        eligible=(now//DAY+3)%7<5 and 7<=hour<16
        if t-b[i-1,0]!=MS15:stage=None;retest=None
        def issue(key,side):
            if eligible and atr[i]>0:out[key].append((now,side,atr[i]))
        if retest:
            first,level,side,band=retest
            if i-first>8 or side*(c-level)<=0:retest=None
            elif b[i,5]<=level+band and b[i,4]>=level-band:
                issue('RETEST',side)
                if i>=55 and (c-average[i])*side>0 and (average[i]-average[i-5])*side>0:issue('FILTER',side)
                retest=None
        if stage:
            last,level,side,band=stage
            if i==last+1 and side*(c-level)>0:
                issue('CONF',side)
                retest=(i,level,side,band)
            stage=None
        hi,lo=ranges[i-20],floors[i-20]
        side=1 if c>hi and prices[i-1]<=ranges[i-21] else -1 if c<lo and prices[i-1]>=floors[i-21] else 0
        if side:
            issue('BO',side);stage=(i,hi if side>0 else lo,side,.1*atr[i])
    return {k:np.asarray(v,dtype=float).reshape(-1,3) for k,v in out.items()}


def scan(venue):
    meta,paths=files(venue);lib=library();bars=[]
    for info,path in zip(meta,paths):
        if path.stat().st_size!=info['count']*16:raise ValueError('Incomplete quote file')
        q=np.memmap(path,dtype=Q,mode='r')
        buffer=np.empty((3300,15))
        n=lib.bars(q.ctypes.data,len(q),buffer,len(buffer))
        if n<=0:raise ValueError('Bad month')
        bars.append(buffer[:n].copy())
    b=np.concatenate(bars);np.save(CACHE/f'{venue}-M15.npy',b)
    if np.any(np.diff(b[:,0])<=0):raise ValueError('Out-of-order M15 bars')
    arms=construct(b);ends=np.array([r['end'] for r in meta]);bundle={};summary={}
    for tariff,(slip,lag) in {'base':(.05,1000),'stress':(.20,3000)}.items():
        tmp={k:[] for k in ARMS}
        locations={k:ends.searchsorted(data[:,0]+lag) for k,data in arms.items()}
        for mm,path in enumerate(paths):
            q=np.memmap(path,dtype=Q,mode='r')
            if mm+1<len(paths):
                tail=np.memmap(paths[mm+1],dtype=Q,mode='r')
                n=tail['time'].searchsorted(tail[0]['time']+8*DAY)
                q=np.concatenate((q,tail[:n]))
            for arm in ARMS:
                sig=arms[arm][locations[arm]==mm]
                if not len(sig):continue
                o=np.empty((len(sig),16))
                lib.replay(q.ctypes.data,len(q),sig,len(sig),slip,lag,o)
                tmp[arm].append(o)
        for arm,arrays in tmp.items():
            a=np.concatenate(arrays); complete=a[a[:,0]==1]
            if len(complete) and any(np.diff(complete[:,4])<0):raise ValueError('Unsorted entries')
            key=tariff+'_'+arm;bundle[key]=complete
            summary[key]=dict(signals=len(arms[arm]),complete_paths=len(complete),entry_expired=int((a[:,0]==0).sum()),
                              missing_exit=int((a[:,0]==-1).sum()),after_last_quote=int((locations[arm]>=len(paths)).sum()),
                              exit_delayed_over_minute=int((complete[:,15]>60_000).sum()),max_exit_delay_s=float(complete[:,15].max()/1000))
    np.savez_compressed(CACHE/f'{venue}-paths.npz',**bundle)
    save(PUBLIC/f'coverage-{venue}.json',dict(bars=len(b),ticks=int(b[:,13].sum()),first_bar=b[0,0],last_bar=b[-1,0],
                  absent_15min_slots=int(((b[-1,0]-b[0,0])//MS15+1)-len(b)),market_paths=summary,prereg_sha256=sha(PUBLIC/'protocollo.json'),
                  normalized_bars_sha256=sha(CACHE/f'{venue}-M15.npy'),paths_sha256=sha(CACHE/f'{venue}-paths.npz')))
    print(venue,len(b),len(bundle),'tick paths frozen')


if __name__=='__main__':scan(sys.argv[1])
