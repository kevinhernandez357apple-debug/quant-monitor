"""Change only the venue of the signal and keep Kraken's minute execution and fee rules."""
import json
from datetime import date,datetime,timezone
import numpy as np
from lean.audit05.swing import source
from lean.multi03.core import save,recovery
from .swing_data import OUT,minute,bars_from_minute,digest
from .swing_run import DAY,EPOCH,stamps,pack,key
from .swing_books import crypto
from .swing_rules import signals


def freeze():
    f=OUT/'venue-prereg.json'
    if f.exists():raise FileExistsError(f)
    save(f,dict(created=datetime.now(timezone.utc).isoformat(),selection='Leaders from frozen primary 2020-25 comparison plus the inherited H4 leader from the longer start. Exchange replacement at 10k, 0 and 500 monthly, two costs, three caps; same UTC dates, ETH D1 BLEND / EMAVOL, ETH H4 EMA16, BTC D1 MOM12 and PAC.',
        question='Are target decisions robust if derived on Bitstamp in place of Kraken and executed unchanged through the same Kraken minute wallet? This checks signals only. Separately, re-read selected cumulative child fills to verify cash, quantities, minimum sizes, actual-minute volume and net USD effects; distinguish shared input from independent implementation.',
        interval=['2020-01-01','2025-12-31'],source='AUDIT-05 Bitstamp USD spot H4 archive aggregated to D1. Use most recent completed observation, never a future quote. Data are already observed and historical transaction sizes are not an order-book replay.',parent=digest(OUT/'prereg.json')))


def run():
    f=OUT/'venue-prereg.json';json.loads(f.read_bytes())
    results=[];auds=[]
    lo=date(2020,1,1);hi=date(2025,12,31);dates=stamps(lo,hi)
    rows={r['id']:r for r in pack(OUT/'accounts.json.gz')}
    for a,tf,chosen in [('ETH','D1',['BLEND','EMAVOL','PAC']),('ETH','H4',['EMA16','PAC']),('BTC','D1',['MOM12','PAC'])]:
        observed=np.array(source('Bitstamp',a)[tf]);m=minute(a);step=DAY if tf=='D1' else 14400
        bars,idx=bars_from_minute(m,step);orig=signals(bars,tf,a);alt=signals(observed,tf,a);starts=np.r_[idx,len(m)].astype('int64')
        prior=np.searchsorted(observed[:,0]+step,bars[:,0],side='right')-1
        selected=(bars[:,0]>=(lo-EPOCH).days*DAY)&(bars[:,0]<((hi-EPOCH).days+1)*DAY)
        if prior[selected].min()<365:raise ValueError('Secondary history short')
        for rule in chosen:
            foreign=np.asarray(alt[rule][np.maximum(prior,0)],float)
            own=np.r_[float(rule=='PAC'),orig[rule][:-1]]
            for dep in (0,500):
                flow=np.array([dep if j and d.day==1 else 0. for j,d in enumerate(dates)])
                for fee in ('base','stress'):
                    for cap in (.001,.0025,.01):
                        ident=key(a,tf,rule,lo,hi,10000,dep,fee,cap)
                        ref=rows[ident]
                        b,out,_,_=crypto(a,m,bars,starts,foreign,lo,hi,10000,flow,cap,fee,False)
                        nav=out[:,0];cagr=out[-1,1]**(365.25/len(out))-1
                        results.append(dict(id=ident,native_bars=int(selected.sum()),signal_differences=int(np.count_nonzero(abs(own[selected]-foreign[selected])>1e-10)),
                            kraken_cagr=ref['cagr'],bitstamp_signal_cagr=cagr,bitstamp_signal_dd=recovery(out[:,1])[0],
                            delta_final=nav[-1]-ref['final'],kraken_dd=ref['dd'],orders=b['orders']))
            from .swing_run import CACHE,hashlib
            ident=key(a,tf,rule,lo,hi,10000,0,'base',.0025)
            fills=pack(CACHE/'fills'/(hashlib.sha256(ident.encode()).hexdigest()+'.json.gz'))
            cash=10000.;q=0.;maxgap=0.;max_now=max_prev=0.;minq=.01 if a=='ETH' else .001
            for t,signed,px,charge,wallet,units,_ in fills:
                k=np.searchsorted(m[:,0],t-60)
                if m[k,0]!=t-60 or m[k-1,0]!=t-120:raise ValueError('Non-contiguous M1 order')
                if abs(m[k,4]-px)>1e-8 or abs(signed)+1e-10<minq:raise ArithmeticError('Bad base fill or lot')
                cash-=signed*px+charge;q+=signed
                maxgap=max(maxgap,abs(wallet-cash),abs(units-q))
                max_now=max(max_now,abs(signed)/m[k,5]);max_prev=max(max_prev,abs(signed)/m[k-1,5])
            if maxgap>1e-6 or max(max_now,max_prev)>.0025+1e-10:raise ArithmeticError('Independent cash/participation error')
            auds.append(dict(id=ident,orders=len(fills),max_current_participation=max_now,max_previous_participation=max_prev,
                max_cash_or_qty_error=maxgap))
    save(OUT/'venue-verifica.json.gz',dict(prereg=digest(f),cases=results,independent_fill_checks=auds))
    print(len(results),len(auds))

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['freeze']:freeze()
    else:run()
