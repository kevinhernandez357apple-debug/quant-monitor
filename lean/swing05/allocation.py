"""Apply the registered one-step notional cap to two existing ETH signals and a passive control."""
from datetime import datetime,timezone
from pathlib import Path
import json
import numpy as np
from lean.multi03.core import save
from .inputs import OUT,load_market,digest,utc_day
from .engine import COST,WARM,PRIVATE,book,create_signals
from .run import compare,vt,ranges,native_start,COMMON

PATH=OUT/'lotto-b'
PARENTS=('BREAK40x20','EMA16C2STRENGTH','PAC')

def run():
    spec=json.loads((PATH/'protocollo.json').read_bytes())
    bars,hashes=load_market('ETH','D1')
    assert spec['inputs']==hashes and spec['code']==digest(Path(__file__))
    signals=create_signals(bars);records=[];traces={};register={}
    for parent in PARENTS:
        child=parent+'CAP40'
        signals[child]=signals[parent]*.4
        for lag in (2,3):
            left=native_start(bars,parent,lag)
            if parent=='PAC':
                # Floor for shifted .4 targets on the first possible native re-entry.
                left=max(left,utc_day(bars[lag+1,0]))
            for window,(l,h) in ranges('ETH',left,utc_day(bars[-1,0])).items():
                for t,f in COST.items():
                    for dep in (0,500):
                        m,idx,orders=book('ETH',bars,signals,child,l,h,f,dep,lag)
                        p=book('ETH',bars,signals,parent,l,h,f,dep,lag)[0]
                        own=book('ETH',bars,signals,'PAC',l,h,f,dep,lag)[0];v=vt(l,h,t,dep)
                        records.append(dict(asset='ETH',timeframe='D1',rule=child,parent_id=parent,period=window,start=str(l),end=str(h),cost=t,deposit=dep,delay=lag,metrics=m,own=compare(m,own,l,h),parent=compare(m,p,l,h),vt=compare(m,dict(v,annual=v['years']),l,h)))
                        key='/'.join(map(str,(child,l,h,t,dep,lag)))
                        register[key]=orders.tolist()
                        if (l,h)==COMMON and dep==0 and t=='base' and lag==2:traces['ETH/D1/'+child]=idx.tolist()
    ledger=PRIVATE/'ledgers/ETH-D1-cap40.json.gz';save(ledger,dict(columns=['timestamp','signed_quantity','cash_after','quantity_after','cost','target'],books=register))
    save(PATH/'daily-common.json.gz',dict(nav_unit=traces))
    save(PATH/'conti.json.gz',records)
    save(PATH/'esecuzione.json',dict(utc=datetime.now(timezone.utc).isoformat(),cases=len(records),ledger_sha256=digest(ledger),prereg_sha256=digest(PATH/'protocollo.json')))
if __name__=='__main__':run()
