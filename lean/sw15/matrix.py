"""Compare complete previous spot families on a common venue and clock."""
from datetime import date
from collections import defaultdict
import numpy as np
from .model import *

def benchmarks(lo,hi,asset="VT",rule="PAC"):
    tape=equity_data(asset)[0];nd=(epoch(hi)-epoch(lo))//DAY+1
    weights=np.ones(len(tape))
    if rule=='REL':
        from lean.ciclo07.etf import targets
        months=targets('QQQ')[0]
        ds=[date.fromordinal(EPOCH.toordinal()+int(t)//DAY) for t in tape[:,0]]
        weights=np.array([months.get((dt.year,dt.month),{}).get('REL',0.) for dt in ds],float)
    _,d,tr,_=equity(asset,tape,weights,date.fromisoformat(lo),date.fromisoformat(hi),10000,np.zeros(nd),'base',False)
    return dict(asset=asset,tf='D1',rule=rule,aliases='',final=d[-1,0],cagr=(d[-1,0]/10000)**(365.25/nd)-1,dd_close=recovery(d[:,0]/10000)[0],dd_minute=None,dd_upper=d[-1,12],cycles=len(tr))

def main():
    lo,hi=PERIODS[0];ranks=[benchmarks(lo,hi)];seen={};scenarios=[];balance_checks=[]
    for asset in ['ETH','BTC']:
        for tf in ['D1','H4']:
            for pair in (PERIODS if (asset,tf) in [('ETH','H4'),('BTC','D1')] else [PERIODS[0]]):
                l,h=pair;w,ep=rules(asset,tf,l,h)
                if pair==PERIODS[0]:
                    b=dataset(asset,tf)[1];ix=(b[:,0]>=epoch(lo))&(b[:,0]<epoch(hi)+DAY)
                    for name,weights in w.items():
                        digest=hashlib.sha256(weights[ix].tobytes()).hexdigest();key=(asset,tf,digest)
                        if key in seen:
                            seen[key]['aliases']+=' '+name
                            continue
                        row,*_=replay(asset,tf,weights,l,h,marks=True)
                        r=dict(asset=asset,tf=tf,rule=name,aliases='',**row);seen[key]=r;ranks.append(r)
                if (asset,tf) not in [('ETH','H4'),('BTC','D1')]:continue
                cand='BREAK7-CHANNEL' if asset=='ETH' else 'MOM12'
                for cap in [.001,.0025,.01]:
                    for stressed in [False,True]:
                        for delay in ([0,1,5] if cap==.0025 else [0]):
                            cases={}
                            for name in [cand,'PAC']:
                                data,*_=replay(asset,tf,w[name],l,h,cap=cap,stress=stressed,drag=.0025 if stressed else .001,delay=delay)
                                cases[name]=data
                            s=cases[cand];p=cases['PAC']
                            scenarios.append(dict(asset=asset,tf=tf,candidate=cand,lo=l,hi=h,capital=10000,participation=cap,adverse=stressed,added_minutes=delay,
                                 **s,pac_final=p['final'],pac_cagr=p['cagr'],pac_dd=p['dd_close'],excess_pp=100*(s['cagr']-p['cagr'])))
            print(asset,tf,flush=True)
    for asset,rule in [('QQQ','PAC'),('QQQ','REL'),('SPY','PAC'),('GOLD_ETC','PAC')]:
        ranks.append(benchmarks(lo,hi,asset,rule))
    # PAC across timeframes can differ for the same symbol when orders persist; only merge equal results.
    used={};kept=[]
    for r in ranks:
        key=(r['asset'],r['rule'],round(r['final'],7),round(r['dd_close'],9))
        if r['rule'] in ('PAC','08-CASH') and key in used:
            used[key]['aliases']+=' '+r['tf']+'/'+r['rule'];continue
        kept.append(r);used[key]=r
    kept.sort(key=lambda r:-r['cagr'])
    for i,r in enumerate(kept,1):
        r['rank']=i
        own=next(q for q in ranks if q['asset']==r['asset'] and q['rule']=='PAC')
        r['own_cagr']=own['cagr'];r['excess_pp']=100*(r['cagr']-own['cagr'])
        r['vt_cagr']=ranks[0]['cagr']
        r['intraday_status']='sopra limite' if r['dd_close']>.35 or (r['dd_minute'] is not None and r['dd_minute']>.35) else 'entro limite nel modello' if r['dd_upper']<=.35 else 'sequenza non risolta'
    table('classifica.csv',kept);table('classifica-dd35.csv',[r for r in kept if r['dd_close']<=.35])
    table('scenari.csv',scenarios)
if __name__=='__main__':main()
