"""Read-only round-trip instrumentation on the hashed 07 spot kernel."""
import ctypes
import os
import subprocess
from functools import lru_cache
from pathlib import Path
import numpy as np
from lean.ciclo07.swing_data import CACHE, digest
from lean.ciclo07.swing_books import EPOCH, DAY
from lean.ciclo07.swing_tier_full import replay as parent_replay

PARENT = Path(__file__).resolve().parents[1]/'ciclo07/swing_tier_full.cpp'
PARENT_HASH = '80c50bf2337831478d8b7cc46b729ff787ee6ee8cb53706fae47058655dde746'
STORAGE = CACHE.parent.parent/'ciclo08/swing'


@lru_cache
def trace_kernel():
    if digest(PARENT) != PARENT_HASH: raise ValueError('Unexpected parent kernel')
    src = PARENT.read_text()
    for before, after in [
        ('double* tier_volume) {', 'double* tier_volume, double *cycles) {'),
        ('closedpnl[closed++]=cycle_pnl;', 'cycles[2*closed]=entry;cycles[2*closed+1]=ts+60;closedpnl[closed++]=cycle_pnl;')]:
        if src.count(before) != 1: raise ValueError('Unrecognized instrumentation point')
        src = src.replace(before,after)
    STORAGE.mkdir(parents=True,exist_ok=True,mode=0o700)
    so=STORAGE/('trace-'+digest(Path(__file__))[:16]+'.so')
    if not so.exists():
        temp=so.with_suffix(f'.{os.getpid()}.so')
        subprocess.run(['c++','-std=c++17','-O3','-fPIC','-shared','-x','c++','-','-o',str(temp)],input=src,text=True,check=True)
        temp.replace(so)
    f=ctypes.CDLL(str(so)).tier_full
    floats=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    index=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    f.argtypes=[floats,floats,index,floats,floats]+[ctypes.c_int]*4+[ctypes.c_double]*5+[ctypes.c_int]+[floats]*5+[ctypes.c_int,floats,floats]
    f.restype=ctypes.c_int
    return f


def crypto_replay(asset,m,b,g,w,lo,hi,initial,cost,cap,rates,thresholds,crosscheck):
    first=(lo-EPOCH).days
    a,z=np.searchsorted(b[:,0],[first*DAY,((hi-EPOCH).days+1)*DAY])
    n=(hi-lo).days+1
    f=np.zeros(n);d=np.zeros((n,14));t=np.zeros(12);pnl=np.zeros(z-a+1);dates=np.zeros((z-a+1,2))
    vol=np.zeros(len(rates));stress=cost=='stress'
    rc=trace_kernel()(m,b,g,w,f,int(a),int(z),first,n,initial,.001 if asset=='BTC' else .01,cap,0.,.0025 if stress else .001,
                      stress,d,t,pnl,thresholds,rates,len(rates),vol,dates)
    if rc: raise ValueError(('Kernel',asset,lo,rc))
    completed=int(t[0]);out=pnl[:completed];dates=dates[:completed]
    if crosscheck:
        dd,tt,pp,vv=parent_replay(m,b,g,w,initial,f,lo,hi,cap,asset,stress,thresholds,rates)
        for actual,baseline in [(d,dd),(t,tt),(out,pp),(vol,vv)]:
            if not np.array_equal(actual,baseline): raise ValueError('Tracing changed execution')
    extra=dict(max_actual_volume_participation=t[5],canceled_targets=int(t[6]),clipped_minutes=int(t[3]),
               missed_minimum_child_minutes=int(t[4]),target_transitions=int(t[7]),pending_at_end=bool(t[8]),
               turnover=t[9],max_prior_volume_30d=t[10],highest_tier=int(t[11])+1,effective_fee_bp=d[-1,7]*10000/t[9] if t[9] else None,
               fx_cost=0.,financing=0.,fees=d[-1,7],spread=d[-1,8],slippage=d[-1,9])
    return d,out,dates,extra
