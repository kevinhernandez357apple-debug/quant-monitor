"""An independent raw-quote pass checks all first eligible marketable fills used by the ledgers."""
import gzip
import json
from collections import defaultdict
import numpy as np
from lean.ciclo09.kraken_plan import OUT,PRIVATE
from lean.ciclo09.kraken_run import read
from lean.ciclo08.crypto_data import store
from lean.ciclo08.crypto_engine import MIN

def raw_quotes(path,due):
    # Requests for the same decision tick across wallets are coalesced; no decoded minute bar is used.
    cuts=iter(sorted(due));target=next(cuts,None);found={};prior_time=None;last=None
    def push(t,fields,target):
        if target is None or t<target:return target
        aq,ask,bid,bq=map(float,fields)
        if not ask>bid>0 or min(aq,bq)<=0:return target
        while target is not None and target<=t:
            if t<=target+10_000_000:found[target]=(t,bid,ask,bq,aq)
            target=next(cuts,None)
        return target
    with gzip.open(path,'rb') as f:
        if b'local_timestamp' not in next(f):raise ValueError('Schema')
        for line in f:
            # Keeping prices as bytes until a requested instant saves unnecessary conversions.
            p=line.rstrip().split(b',');t=int(p[3])
            if prior_time is not None:
                if t<prior_time:continue
                if t!=prior_time and last is not None:
                    target=push(prior_time,last,target)
                    if target is None:break
            prior_time=t;last=p[4:8]
        if target is not None and prior_time is not None:push(prior_time,last,target)
    return found
def run():
    logs=read(OUT/'eseguiti.json.gz')['rows'];accounts=read(OUT/'accounts.json.gz')
    grouped=defaultdict(list)
    for r in accounts:
        if r['orders']:
            grouped[r['asset'],r['start']].append(r)
    ver=[]
    for (asset,day),rows in sorted(grouped.items()):
        due=set()
        for r in rows:
            lag=(3 if r['cost']=='stress' else 1)*1_000_000
            for t,*_ in logs[r['id']]:due.add(t//MIN*MIN+lag)
        found=raw_quotes(PRIVATE/f'{asset}-{day}.csv.gz',due)
        if set(found)!=due:raise ValueError(('Some fills missing at raw source',asset,day))
        ct=0;gap=0.;liq=0.
        for r in rows:
            adv=r['cost']=='stress';lag=(3 if adv else 1)*1_000_000
            for rec in logs[r['id']]:
                ts,side,qty,price,*_=rec;t,bid,ask,bq,aq=found[ts//MIN*MIN+lag]
                impact=.0004 if adv else .0001;cap=.02 if adv else .10;size=aq if side==1 else bq
                expect=(ask if side==1 else bid)*(1+side*impact)
                if t!=ts or qty>cap*size+1.e-9:raise ValueError(('Wrong first quote / size',r['id'],ts))
                gap=max(gap,abs(expect-price));liq=max(liq,qty/size/cap);ct+=1
        if gap>1.e-7:raise ValueError(('Wrong fill price',day,gap))
        ver.append(dict(asset=asset,day=day,unique_receipt_instants=len(found),fills_with_repeated_scenarios=ct,
                        max_model_price_difference=gap,max_fraction_of_permitted_quote_size=liq))
        print(asset,day,ct,flush=True)
    store(OUT/'verifica-nastro.json',dict(note='Independent Python pass groups equal receiver timestamps and chooses first valid recorded quote after 1/3s. Checks price/participation for every fill of every wallet. C08 signal generation and normalization, data vendor and fee schedule are shared assumptions.',per_day=ver))
if __name__=='__main__':run()
