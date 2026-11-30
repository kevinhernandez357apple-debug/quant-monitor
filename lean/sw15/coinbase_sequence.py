"""Cross every historical child minute against a second venue. No transfer of size or fee eligibility."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import numpy as np
from .coinbase_feed import candles
from .model import CACHE, OUT, DAY, PERIODS, dataset, rules, invites, features, target, signals, epoch, save, table, bars_from_minute

def load_csv(name):
    with (OUT/name).open() as f:return list(csv.DictReader(f))
def tstamp(utc):return int(datetime.fromisoformat(utc).timestamp())
def main():
    lo,hi=PERIODS[0];stats={};per=[];events=[];entry_rows=load_csv('inviti-eth.csv')
    for asset,tf in [('BTC','D1'),('ETH','H4')]:
        tape,b,_,daily=dataset(asset,tf);w,_=rules(asset,tf,lo,hi);target_name='BREAK7-CHANNEL' if asset=='ETH' else 'MOM12'
        log=np.load(CACHE/(asset+'-fills.npy'),mmap_mode='r')
        ts=log[:,1].astype(int)-60
        extra=[int(v[k])-60 for v in entry_rows for k in ['ticket_entry','ticket_exit']] if asset=='ETH' else []
        required=np.unique(np.r_[ts,np.array(extra,dtype=int)])
        bucket=285*60;starts=np.unique((required//bucket)*bucket)
        def batch(s):return candles(asset,60,int(s),int(s+bucket))
        feed={}
        # Two I/O workers with sleeps in the public candle adapter, at most two CPU cores.
        with ThreadPoolExecutor(max_workers=2) as pool:
            for i,(s,block) in enumerate(zip(starts,pool.map(batch,starts))):
                subset=required[required.searchsorted(s):required.searchsorted(s+bucket)]
                feed.update({t:block[t] for t in subset if t in block})
                if i%200==0:print(asset,i,len(starts),flush=True)
        cp=np.array([feed[t][4] if t in feed else np.nan for t in ts]);ok=np.isfinite(cp)
        nom=log[:,3]*cp
        results=[r for r in load_csv('cicli.csv') if r['asset']==asset]
        for r in results:
            a,z=np.searchsorted(ts,[tstamp(r['entry_utc'])-60,tstamp(r['exit_utc'])]);take=log[a:z]
            comp=nom[a:z];isbuy=take[:,2]>0
            fees=take[:,6]+.001
            pnl=np.sum(np.where(isbuy,-comp*(1+fees),comp*(1-fees))) if np.all(ok[a:z]) else None
            per.append(dict(asset=asset,cycle=r['cycle'],entry_utc=r['entry_utc'],exit_utc=r['exit_utc'],children=z-a,matched=int(ok[a:z].sum()),
                kraken_net=float(r['pnl']),coinbase_same_qty_net=pnl,sign_agrees=bool(np.sign(pnl)==np.sign(float(r['pnl']))) if pnl is not None else None))
        slip=np.abs(cp[ok]/log[ok,4]-1)*1e4
        # Full signal replication on native venue closes and its own prior history.
        if tf=='H4':
            hourly=candles(asset,3600,epoch('2018-12-01'),epoch('2026-01-01'))
            source=np.array([hourly[t] for t in sorted(hourly)])
            cb,_=bars_from_minute(source,14400);cd,_=bars_from_minute(source,DAY)
            par=target(cb,tf,'BREAK7',epoch(lo),epoch(hi)+DAY,features(cb,tf))
            cpw=invites(cb,cd,par,lo,hi,6)[0]['CHANNEL']
        else:
            bars=candles(asset,DAY,epoch('2018-12-01'),epoch('2026-01-01'))
            cb=np.array([bars[t] for t in sorted(bars)])
            cpw=np.r_[0.,signals(cb,tf,asset)['MOM12'][:-1]]
        lookup={int(t):v for t,v in zip(cb[:,0],cpw)}
        periods=(b[:,0]>=epoch(lo))&(b[:,0]<epoch(hi)+DAY)
        native_times=b[periods,0];kw=w[target_name][periods]
        cw=np.array([lookup.get(int(t),np.nan) for t in native_times]);available=np.isfinite(cw)
        def starts(clock,weights):return set(clock[(weights>0)&np.r_[True,weights[:-1]<=0]])
        coin_period=(cb[:,0]>=epoch(lo))&(cb[:,0]<epoch(hi)+DAY)
        cstart=starts(cb[coin_period,0],cpw[coin_period]);kstart=starts(native_times,kw)
        funding=np.cumsum(-log[:,2]*nom-nom*(log[:,6]+.001))+10000 if ok.all() else None
        stats[asset]=dict(children=len(ts),matched_children=int(sum(ok)),missing_children=int(sum(~ok)),expected_bars=int((epoch(hi)+DAY-epoch(lo))//(14400 if tf=='H4' else DAY)),kraken_native_bars=len(native_times),coinbase_native_bars=int(coin_period.sum()),common_native_bars=int(sum(available)),matching_targets=int(sum(cw[available]==kw[available])),kraken_entries=len(kstart),coinbase_entries=len(cstart),same_start=len(kstart & cstart),
             matched_full_cycles=sum(r['asset']==asset and r['coinbase_same_qty_net'] is not None for r in per),same_sign_cycles=sum(r['asset']==asset and r['sign_agrees'] is True for r in per),
             abs_close_gap_median_bp=float(np.median(slip)),abs_close_gap_p99_bp=float(np.quantile(slip,.99)),min_cash_if_imported_quantities=float(np.min(funding)) if funding is not None else None)
        if asset=='ETH':
            for r in entry_rows:
                a=int(r['ticket_entry'])-60;z=int(r['ticket_exit'])-60
                k0,k1=tape[:,0].searchsorted([a,z])
                kr=tape[k1,4]/tape[k0,4]-1
                cb_move=feed[z][4]/feed[a][4]-1 if a in feed and z in feed else None
                events.append(dict(invitation=r['invitation'],kraken_price_move=kr,coinbase_price_move=cb_move,sign_agrees=bool(np.sign(kr)==np.sign(cb_move)) if cb_move is not None else None))
        print(asset,stats[asset],flush=True)
        save('coinbase.json',stats);table('coinbase-cicli.csv',per)
    table('coinbase-inviti.csv',events)
if __name__=='__main__':main()
