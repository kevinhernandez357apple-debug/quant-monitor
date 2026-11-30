"""Bound the effect of missing minute trades using high/low from the independent venue."""
import numpy as np
from .model import *
from .coinbase_sequence import load_csv,tstamp
from .coinbase_feed import candles
def main():
    total=[];cycle=[]
    for asset in ('ETH','BTC'):
        log=np.load(CACHE/(asset+'-fills.npy'),mmap_mode='r');times=log[:,1].astype(int)-60
        groups=times//(285*60);cb={};prior={}
        for k in np.unique(groups):
            a=int(k)*285*60;feed=candles(asset,60,a,a+285*60)
            prior.update({t:row[5] for t,row in feed.items()})
            cb.update({t:feed[t][4] for t in times[groups==k] if t in feed})
        start=epoch('2018-12-01' if asset=='ETH' else '2019-12-30')
        hours=candles(asset,3600,start,epoch('2026-01-01'))
        low=np.array([cb[t] if t in cb else hours[t//3600*3600][3] if t//3600*3600 in hours else np.nan for t in times])
        high=np.array([cb[t] if t in cb else hours[t//3600*3600][2] if t//3600*3600 in hours else np.nan for t in times])
        own_observed=np.array([t in cb for t in times])
        sell=log[:,2]<0;scale=log[:,3]*(np.where(sell,1-log[:,6]-.001,1+log[:,6]+.001))
        lower=scale*np.where(sell,low,-high);upper=scale*np.where(sell,high,-low)
        for row in load_csv('cicli.csv'):
            if row['asset']!=asset:continue
            i,z=times.searchsorted([tstamp(row['entry_utc'])-60,tstamp(row['exit_utc'])]);net=float(row['pnl'])
            ok=np.isfinite(lower[i:z]).all();lo=lower[i:z].sum() if ok else None;hi=upper[i:z].sum() if ok else None
            cycle.append(dict(asset=asset,cycle=int(row['cycle']),children=z-i,exact_minute=int(own_observed[i:z].sum()),bounded_missing=int((~own_observed[i:z]).sum()),kraken_pnl=net,
                lower_usd=lo,upper_usd=hi,sign_supported=bool(lo>0 if net>0 else hi<0) if ok else None))
        nominal=log[:,3]*log[:,4];cap=np.array([.0025*min(prior[t],prior[t-60]) if t in prior and t-60 in prior else np.nan for t in times])
        both=np.isfinite(cap);fits=both & (log[:,3]<=cap+1e-10)
        native_expected=2192*24;first=epoch('2020-01-01')
        present={int(t) for t in hours if first<=t<epoch('2026-01-01')}
        partial_h4=sum(any(t+j*3600 not in present for j in range(4)) for t in range(first,epoch('2026-01-01'),14400))
        total.append(dict(asset=asset,children=len(log),exact=int(own_observed.sum()),exact_notional_share=float(nominal[own_observed].sum()/nominal.sum()),
             checked_both_native_volumes=int(both.sum()),within_coinbase_cap=int(fits.sum()),exceed_coinbase_cap=int((both & ~fits).sum()),unknown_coinbase_cap=int((~both).sum()),
             hour_coverage=len(present),expected_hours=native_expected,incomplete_4hour_blocks=partial_h4,all_cycle_signs_supported=sum(r['sign_supported'] is True for r in cycle if r['asset']==asset),
             partial_interval_bounds_are_prices_only=True))
    table('coinbase-intervalli.csv',cycle);save('coinbase-capacita.json',total)
if __name__=='__main__':main()
