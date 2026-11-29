"""Replay the robust candidates on the two distinct spot venues and QQQ issuer NAV."""
import json
import numpy as np
from .core import *
from .matrix import SCENARIOS
from .venues import volume_audit
def child(m,rule):
    w=m.raw['EMA16'];c=np.zeros(len(w))
    for i in range(1,len(w)):
        c[i]=w[i] if w[i]==w[i-1] else c[i-1]
    m.add(rule,c,65)
def main():
    results=[]
    for a,feeds,rules in [('ETH',['BITSTAMP','KRAKEN'],['EMA16','EMA16-confirm2']),('NASDAQ100',['INVESCO_NAV','YAHOO_TR'],['MOM12'])]:
        ms={f:Market(a,DATA/'venues'/f/(a+'.csv')) for f in feeds}
        primary=Market(a,file_for(a))
        for m in [primary,*ms.values()]:
            if a=='ETH':child(m,'EMA16-confirm2')
        for rule in rules:
            start=max(date(2016,8,9),*(m.starts[rule] for m in ms.values()));end=min([primary.last]+[m.last for m in ms.values()])
            for feed,m in [*ms.items(),('PRIMARY',primary)]:
                for t,dep in SCENARIOS:
                    results.append(dict(asset=a,rule=rule,source=feed,start=str(start),end=str(end),tariff=t,deposit=dep,book=m.account(rule,start,end,t,dep),own=m.account('PAC',start,end,t,dep),input_sha256=sha(m.path),capacity=volume_audit(m,rule,start,end,m.path.with_name('ETH.volume.csv'),t,dep) if a=='ETH' and feed!='PRIMARY' else None))
    save(OUT/'leader-fonti.json',results)
if __name__=='__main__':main()
