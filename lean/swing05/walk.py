"""Train on three prior calendar years. Switch observed raw targets prospectively in each fold."""
from datetime import date,timedelta,datetime,timezone
import json
import numpy as np
from lean.multi03.core import save
from .run import COMMON,COVER,SPECS,compare,vt
from .inputs import OUT,load_market,digest
from .engine import RULES,COST,time_index,book,create_signals

def run():
    spec=json.loads((OUT/'walk-protocollo.json').read_bytes())
    choices=[];result=[]
    for a in ('BTC','ETH'):
        for tf in ('D1','H4'):
            b,h=load_market(a,tf)
            assert h==SPECS['markets'][a+'/'+tf]['sha256']
            signals=create_signals(b)
            for policy in ('return','daily-DD35'):
                signals[policy]=np.zeros(len(b))
            for y in range(2020,2027):
                left,right=date(y-3,1,1),date(y,1,1)-timedelta(days=1)
                perf={k:book(a,b,signals,k,left,right,COST['base'],0,2)[0] for k in ('PAC',*RULES)}
                first=np.searchsorted(b[:,0],time_index(date(y,1,1)))
                last=np.searchsorted(b[:,0],time_index(date(y+1,1,1)))
                for policy in ('return','daily-DD35'):
                    eligible=[k for k,p in perf.items() if policy=='return' or p['dd']<=.35]
                    winner=sorted(eligible,key=lambda k:(-perf[k]['cagr'],k))[0] if eligible else 'CASH'
                    if winner!='CASH':
                        signals[policy][first:last]=signals[winner][first:last]
                    choices.append(dict(asset=a,timeframe=tf,year=y,policy=policy,selected=winner,training=[str(left),str(right)],
                       training_cagr=None if not eligible else perf[winner]['cagr'],training_dd=None if not eligible else perf[winner]['dd']))
            for policy in ('return','daily-DD35'):
                l,h=COVER
                for t in COST:
                    for d in (0,500):
                        m=book(a,b,signals,policy,l,h,COST[t],d,2)[0]
                        p=book(a,b,signals,'PAC',l,h,COST[t],d,2)[0];v=vt(l,h,t,d)
                        result.append(dict(asset=a,timeframe=tf,policy=policy,cost=t,deposit=d,metrics=m,own=compare(m,p,l,h),vt=compare(m,dict(v,annual=v['years']),l,h)))
    save(OUT/'walk-forward.json.gz',dict(spec_sha256=digest(OUT/'walk-protocollo.json'),completed=datetime.now(timezone.utc).isoformat(),choices=choices,accounts=result))

if __name__=='__main__':run()
