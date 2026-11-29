"""Replicate signal availability on Bitstamp and independently account for Kraken child fills."""
import argparse
import ctypes
import hashlib
import os
import subprocess
from collections import deque
from datetime import date, datetime, timezone
from functools import lru_cache
import numpy as np
from lean.audit05.venues import bitstamp, aggregate
from lean.ciclo08.swing_trace import STORAGE,PARENT,PARENT_HASH,crypto_replay
from lean.ciclo08.swing_rules import RULES,features,target,DAY
from lean.ciclo08.swing_plan import OUT,HERE,sha
from lean.ciclo08.swing_run import read
from lean.ciclo07.swing_books import EPOCH
from lean.ciclo07.swing_data import minute,bars_from_minute
from lean.multi03.core import recovery,save


def freeze():
    path=OUT/'controlli-protocollo.json'
    if path.exists():raise FileExistsError(path)
    save(path,dict(utc=datetime.now(timezone.utc).isoformat(),file_sha=sha(HERE/'swing_verify.py'),parent=sha(OUT/'prereg.json'),
         sample=['2020-01-01','2025-12-31'],assets=['BTC','ETH'],tf=['H4','D1'],initial=10000,cap=.0025,cost=['base','stress'],
         scope='Tutte le configurazioni crypto e i loro controlli sui segnali Bitstamp e sullo stesso esecutore Kraken. '+
               'Giornale di ogni fill Kraken nel controllo 10k/base su tutte le regole, NAV e soglie ricalcolati in Python. '+
               'Dati OHLCV Kraken e modello di scelta dei child fill condivisi. La verifica degli eseguiti storici del conto resta indisponibile.'))


@lru_cache
def fill_kernel():
    if sha(PARENT)!=PARENT_HASH:raise ValueError('Unexpected source')
    s=PARENT.read_text()
    before='double* tier_volume) {'
    a='double* tier_volume,double* prints,int capacity) {'
    before2='                    ++fills;'
    b='''                    if(fills>=capacity)return 6;
                    double* r=prints+fills*4; r[0]=ts+60;r[1]=side*quantity;r[2]=px;r[3]=fee;
                    ++fills;'''
    if s.count(before)!=1 or s.count(before2)!=1:raise ValueError('Instrumentation drift')
    src=s.replace(before,a).replace(before2,b)
    final=STORAGE/('verified-'+hashlib.sha256(src.encode()).hexdigest()[:16]+'.so')
    if not final.exists():
        tmp=final.with_suffix(f'.{os.getpid()}.so')
        subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC','-x','c++','-','-o',str(tmp)],input=src,text=True,check=True);tmp.replace(final)
    fn=ctypes.CDLL(str(final)).tier_full
    fr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');ir=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    fn.argtypes=[fr,fr,ir,fr,fr]+[ctypes.c_int]*4+[ctypes.c_double]*5+[ctypes.c_int]+[fr]*5+[ctypes.c_int,fr,fr,ctypes.c_int]
    fn.restype=ctypes.c_int
    return fn


def reconcile(asset,m,b,g,w,record,limits,rates):
    lo=date.fromisoformat(record['start']);hi=date.fromisoformat(record['end']);first=(lo-EPOCH).days;end=(hi-EPOCH).days+1
    a,z=np.searchsorted(b[:,0],[first*DAY,end*DAY])
    n=end-first;cash=record['initial'];cap=record['cap']
    d=np.zeros((n,14));t=np.zeros(12);buf=np.zeros(z-a+1);terms=np.zeros(len(rates));prints=np.empty((max(1,record['orders']),4))
    minq=.001 if asset=='BTC' else .01
    rc=fill_kernel()(m,b,g,w,np.zeros(n),int(a),int(z),first,n,cash,minq,cap,0.,.001,0,
                    d,t,buf,limits,rates,len(rates),terms,prints,record['orders'])
    if rc or int(t[1])!=record['orders']:raise ValueError('Child ledger',rc)
    tape=prints[:record['orders']];qcoins=0;roll=0.;purchases=deque();fee_sum=impact=0.;maxcap=0.;j=0
    minutes=np.asarray(m[:,0]);idx=np.searchsorted(minutes,tape[:,0]-60)
    daily_mark=np.searchsorted(minutes,np.arange(first+1,end+1)*DAY)-1
    def tier(now):
        nonlocal roll
        while purchases and purchases[0][0] < now-30*DAY:
            roll-=purchases.popleft()[1]
        return rates[np.searchsorted(limits,max(0.,roll),side='right')-1]
    err=0.
    for day in range(n):
        until=(first+day+1)*DAY
        while j<len(tape) and tape[j,0]<=until:
            stamp,q,px,fee=tape[j];i=idx[j];turn=abs(q)*px
            if (minutes[i]!=stamp-60 or minutes[i-1]!=stamp-120 or abs(q)+1e-10<minq or turn < .5 or abs(px-m[i,4])>1e-8 or
                abs(q*1e8-round(q*1e8))>1e-3 or abs(fee-tier(stamp))>1e-12):raise AssertionError('Price, tier, time or minimum')
            part=abs(q)/min(m[i,5],m[i-1,5]);maxcap=max(maxcap,part)
            if part>cap+1e-10:raise AssertionError('Volume')
            cash-=q*px+turn*(fee+.001);qcoins+=round(q*1e8);fee_sum+=turn*fee;impact+=turn*.001
            if cash< -1e-7 or qcoins<0:raise AssertionError('Cash/inventory')
            roll+=turn;purchases.append((stamp,turn));j+=1
        last=daily_mark[day];nav=cash+qcoins/1e8*m[last,4]*(1-tier(minutes[last]+60)-.001)
        err=max(err,abs(nav-d[day,0]))
    if (err>1e-5 or abs(d[-1,0]-record['final'])>1e-6 or abs(fee_sum-record['fees'])>1e-6 or
        abs(impact-record['spread'])>1e-6):raise AssertionError(('Reconciliation',record['id'],err))
    return dict(id=record['id'],fills=len(tape),max_daily_usd_error=err,max_volume_participation=maxcap,
                exchange_fees=fee_sum,modeled_impact=impact,sha256_fill_f64=tape.astype('<f8').tobytes() and hashlib.sha256(tape.astype('<f8').tobytes()).hexdigest() or hashlib.sha256(b'').hexdigest())


def run():
    proto=read(OUT/'controlli-protocollo.json');plan=read(OUT/'prereg.json')
    if sha(HERE/'swing_verify.py')!=proto['file_sha']:raise ValueError('Verification drift')
    records={r['id']:r for r in read(OUT/'accounts.json.gz')}
    limits=np.array(plan['tariff']['thresholds']);rates=np.array(plan['tariff']['taker'])
    l,h=proto['sample'];lo=date.fromisoformat(l);hi=date.fromisoformat(h);start=(lo-EPOCH).days*DAY;end=((hi-EPOCH).days+1)*DAY
    full=[];aud=[];stamps={}
    for asset in proto['assets']:
        h4,receipt=bitstamp(asset);m=minute(asset);stamps[asset]={'pages':len(receipt['files']),'page_list_sha256':hashlib.sha256(''.join(x['sha256'] for x in receipt['files']).encode()).hexdigest()}
        for tf in proto['tf']:
            step=DAY if tf=='D1' else DAY//6
            b,ids=bars_from_minute(m,step);g=np.r_[ids,len(m)].astype('int64')
            alt=np.asarray(aggregate(h4,DAY) if tf=='D1' else h4)
            # External target is its own close at the preceding bar; forward-fill only decisions already available.
            at=np.searchsorted(alt[:,0],b[:,0],side='right')-1
            use=(b[:,0]>=start)&(b[:,0]<end);native_features=features(b,tf);foreign_features=features(alt,tf)
            for rule in RULES:
                native=target(b,tf,rule,start,end,native_features);external=target(alt,tf,rule,start,end,foreign_features)
                on_kraken=np.where(at>=0,external[np.maximum(0,at)],0.)
                for cost in proto['cost']:
                    ident='|'.join(map(str,('SWING08',asset,tf,rule,l,h,10000,cost,.0025)))
                    row=records[ident];d,tr,_,_=crypto_replay(asset,m,b,g,on_kraken,lo,hi,10000,cost,.0025,rates,limits,False)
                    full.append(dict(id=ident,checked_slots=int(use.sum()),decision_disagreements=int(np.sum(native[use]!=on_kraken[use])),
                                    original_final=row['final'],bitstamp_signal_final=d[-1,0],original_dd=row['dd'],bitstamp_signal_dd=recovery(d[:,1])[0],
                                    delta_cagr_pp=100*((d[-1,0]/10000)**(365.25/len(d))-1-row['cagr']),closed=len(tr)))
                    if cost=='base':aud.append(reconcile(asset,m,b,g,native,row,limits,rates))
    save(OUT/'controlli.json.gz',dict(completed=datetime.now(timezone.utc).isoformat(),protocol=sha(OUT/'controlli-protocollo.json'),
                                     alternative_venue=full,independent_wallet=aud,bitstamp=stamps))
    print('Second venue',len(full),'reference ledgers',len(aud),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run']);action=p.parse_args().action
    freeze() if action=='freeze' else run()
