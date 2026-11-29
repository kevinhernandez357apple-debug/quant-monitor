"""Run every registered ETH child order and compare fixed periods and capital flows."""
import ctypes as ct
import gzip
import json
import subprocess
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from lean.audit05.swing import source,signal,stamp
from lean.multi03.core import annual_irr, Market, file_for
from .eth_audit_ledger import WINDOWS,RULES,put
from .eth_audit_data import PUBLIC,CACHE,digest


def native():
    fp=CACHE/'ETHUSD_1.csv'
    proof=json.loads((PUBLIC/'fonti.json').read_text())
    if digest(fp)!=proof['sha256']:raise ValueError('Minute hash mismatch')
    cache=fp.with_name('m1-'+proof['sha256'][:16]+'.npy')
    if not cache.exists():
        a=np.loadtxt(fp,delimiter=',',usecols=(0,1,2,3,4,5))
        if len(a)==0 or np.any(np.diff(a[:,0])<=0) or np.any(a[:,0]%60):raise ValueError('time ordering')
        if np.any(a[:,2]<a[:,[1,4]].max(axis=1)) or np.any(a[:,3]>a[:,[1,4]].min(axis=1)) or np.any(a[:,3]<=0):raise ValueError('OHLC validation')
        a=a[a[:,5]>0];np.save(cache,a)
    return np.load(cache,mmap_mode='r')


def executable():
    src=Path(__file__).with_name('eth_audit_wallet.cpp')
    so=CACHE/f'eth-{digest(src)[:12]}.so'
    if not so.exists():
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(src),'-o',str(so)],check=True)
    f=ct.CDLL(str(so)).simulate
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    f.argtypes=[ptr,ct.c_int,ptr,ptr,ct.c_int,ct.c_int,ct.c_double,ct.c_double,ct.c_double,ct.c_int,ct.c_int,ptr,ptr]
    return f


def wallet(engine,bars,step,weights,flow,days,left,right,cap,fee,impact,adverse):
    nr=len(days);opening=stamp(left);end=stamp(right)+86400
    first=max(0,bars[:,0].searchsorted(opening)-1);last=bars[:,0].searchsorted(end)
    sub=bars[first:last];out=np.empty((nr,12));stats=np.zeros(9)
    code=engine(sub,len(sub),weights,flow,opening//86400,nr,cap,fee,impact,adverse,step,out,stats)
    if code:raise ValueError(f'Native execution failed {code} {left}/{right}')
    equity=out[:,0];peak=np.maximum.accumulate(np.r_[1.,equity])[1:]
    dd=1.-equity/peak
    turnover,paid,combined,slippage=out[-1,5:9]
    final=out[-1,1];duration,native_part,skips,binding,releases,cancel,pending,inside,exposure=stats
    native_end=out[-1];years={};last_unit=1.
    for i,day in enumerate(days):
        if i==len(days)-1 or days[i+1].year!=day.year:
            years[str(day.year)]=float(equity[i]/last_unit-1.);last_unit=equity[i]
    low=int(np.argmax(dd));prior=equity[:low+1];high=float(peak[low])
    reached=np.flatnonzero(equity[low:]>=high)
    peak_indices=np.flatnonzero(prior>=high)
    recovery=(low+int(reached[0])-(int(peak_indices[-1]) if len(peak_indices) else -1)) if len(reached) else None
    return dict(cagr=equity[-1]**(365.25/nr)-1,twr=equity[-1]-1,final=final,contributed=10000.+sum(flow),
                xirr=annual_irr(days[0],days[-1],float(flow.max()),final),daily_dd=float(dd.max()),intrabar_upper=inside,
                peak_to_recovery_days=recovery,exposure=exposure,annual=years,cash=native_end[2],eth=native_end[3],
                final_reserve=native_end[4],gross_turnover=turnover,exchange_fee=paid,combined_spread_impact=combined,
                execution_price_vs_prior_close_usd=slippage,orders=int(native_end[9]),closed=int(native_end[10]),
                mean_days=duration/86400/native_end[10] if native_end[10] else None,
                max_realized_participation=native_part,subminimum_children=int(skips),capped_retries=int(binding),
                parent_orders_released=int(releases),pending_targets_replaced=int(cancel),pending_at_end=bool(pending))


def run():
    f=executable();result=[]; vt=Market('GLOBAL',file_for('GLOBAL'));vt_books={}
    for venue,step in [('Kraken',60),('Kraken',14400),('Bitstamp',14400)]:
        d=source(venue,'ETH')['D1']
        b=native() if step==60 else np.asarray(source(venue,'ETH')['H4'])
        w=signal(d);dclock=np.array([z[0] for z in d])
        for start,end in WINDOWS:
            if venue=='Bitstamp' and start<'2018-01-01':continue
            left,right=map(date.fromisoformat,(start,end))
            days=[left+timedelta(days=i) for i in range((right-left).days+1)]
            indices=dclock.searchsorted(np.arange(stamp(start),stamp(end)+1,86400))
            expected=np.arange(stamp(start),stamp(end)+1,86400)
            missing=set(expected[dclock[indices]!=expected])
            if missing-{stamp('2018-01-12')}:raise ValueError('Unexpected native data gap')
            targets={k:np.asarray(w[k])[indices-2] for k in RULES}
            months=np.array([0.]+[float(day.day==1) for day in days[1:]])
            for cap in (.001,.0025,.01):
                for cost,(fee,drag) in [('base',(.004,.001)),('stress',(.008,.0025))]:
                    for dep in (0,500):
                        amount=months*dep
                        vkey=(start,end,cost,dep)
                        if vkey not in vt_books:vt_books[vkey]=vt.account('PAC',left,right,cost,dep)
                        global_pac=vt_books[vkey]
                        for adverse in (False,True):
                            controls={}
                            for rule in RULES:
                                controls[rule]=wallet(f,b,step,targets[rule],amount,days,start,end,cap,fee,drag,adverse)
                            for rule,book in controls.items():
                                passive=controls['PAC']
                                years=[str(y) for y in range(left.year,right.year+1) if left<=date(y,1,1) and date(y,12,31)<=right]
                                margins=[book['annual'][y]-passive['annual'][y] for y in years]
                                result.append(dict(venue=venue,resolution_s=step,rule=rule,start=start,end=end,deposit=dep,
                                            cost=cost,adverse_price=adverse,cap=cap,own_cagr=passive['cagr'],vt_cagr=global_pac['cagr'],vt_final=global_pac['final'],
                                            excess_pp=100*(book['cagr']-passive['cagr']),won_full_years=sum(r>1e-12 for r in margins),
                                            lost_full_years=sum(r < -1e-12 for r in margins),complete_years=len(years),
                                            worst_annual_excess_pp=100*min(margins),book=book))
    put(PUBLIC/'esecuzioni-frazionate.json.gz',result)
    print(len(result),'books')


if __name__=='__main__':run()
