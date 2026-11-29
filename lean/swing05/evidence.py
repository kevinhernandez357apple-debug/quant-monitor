"""Release trade records for the common primary accounts and dependence on start date."""
import gzip
import hashlib
import json
from datetime import date,timedelta
from pathlib import Path

import numpy as np
from lean.multi03.core import save
from .inputs import OUT,digest,load_market
from .engine import PRIVATE,create_signals,book,COST,RULES
from .run import COMMON,vt
def read(path):return json.loads(gzip.decompress(path.read_bytes()))
def records():
    all_books=read(OUT/'conti.json.gz')+read(OUT/'lotto-b/conti.json.gz')
    ranked=[r for r in all_books if r['period']=='common' and (r['delay'],r['cost'],r['deposit'])==(2,'base',0)]
    for file in sorted((PRIVATE/'ledgers').glob('*.json.gz')):
        doc=read(file);wanted='/'+'/'.join(map(str,COMMON))+'/base/0/2'
        keep={k.split('/')[0]:v for k,v in doc['books'].items() if k.endswith(wanted)}
        a,tf,*rest=file.name.split('.')[0].split('-')
        for name,rows in keep.items():
            metric=next(x['metrics'] for x in ranked if (x['asset'],x['timeframe'],x['rule'])==(a,tf,name))
            if len(rows)!=metric['orders'] or abs(sum(r[4] for r in rows)-metric['fees'])>1e-4:raise ValueError(name)
        save(OUT/'registri'/file.name,dict(source_sha256=digest(file),columns=doc['columns'],fee='base',deposit=0,delay=2,period=list(map(str,COMMON)),books=keep))
    rank=lambda subset:sorted(subset,key=lambda v:-v['metrics']['cagr'])
    save(OUT/'classifiche.json.gz',{'rows':rank(ranked),'daily_DD35':rank([r for r in ranked if r['metrics']['dd']<=.35]),'intrabar_DD35':rank([r for r in ranked if r['metrics']['dd_intra_upper']<=.35])})
def rolling():
    output={}
    for a in ('BTC','ETH'):
        for tf in ('D1','H4'):
            bars,_=load_market(a,tf)
            signals=create_signals(bars)
            if a=='ETH' and tf=='D1':
                for parent in ('BREAK40x20','EMA16C2STRENGTH','PAC'):signals[parent+'CAP40']=signals[parent]*.4
            for y in (3,5):
                lefts=[date(year,month,1) for year in range(COMMON[0].year,COMMON[1].year-y+1) for month in (1,4,7,10) if date(year+y,month,1)-timedelta(days=1)<=COMMON[1]]
                for l in lefts:
                    h=date(l.year+y,l.month,l.day)-timedelta(days=1)
                    for t in COST:
                        for name in signals:
                            m,_,_=book(a,bars,signals,name,l,h,COST[t],0,2)
                            output.setdefault(a+'/'+tf+'/'+name,[]).append([str(l),str(h),t,m['cagr'],m['dd'],vt(l,h,t,0)['cagr']])
    save(OUT/'partenze.json.gz',dict(columns=['start','end','cost','cagr','daily_dd','vt_cagr'],design='Fresh 10k accounts, zero flows every calendar quarter with 3 and 5 full years available on common dates. Overlapping descriptive windows.',books=output))
if __name__=='__main__':
    records()
    rolling()
