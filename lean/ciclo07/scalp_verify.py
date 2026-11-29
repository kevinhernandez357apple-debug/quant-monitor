"""Check original CFD parent orders, prices-through-P&L and terminal cash over the new window."""
from collections import Counter
from datetime import datetime,timezone
import json
from lean.ciclo07.intraday_data import ROOT,CACHE
from lean.scalp05.paths import read
from lean.multi03.core import save


def run():
    out=ROOT/'risultati/CICLO-07/SCALP-01'
    allrows=read(out/'accounts.json.gz');detail=read(out/'transactions.json.gz')
    start,end='2020-01-01','2025-12-31'
    orig=CACHE.parents[1]/'scalp05/livres'
    sums=[]
    for r in allrows:
        if r['venue']!='HistData' or r['initial']!=10000 or r['is_passive']:continue
        f=orig/(f"{r['asset']}_{r['rule']}_{r['cost']}_{r['monthly']}_derivatives.json.gz")
        data=read(f)['rows']
        previous={datetime.fromtimestamp(x['entry']/1000,timezone.utc).date().isoformat():x for x in data}
        traded=[(d,v) for d,v in previous.items() if start<=d<=end]
        profit=sum(v['net'] for _,v in traded)
        delta=abs(r['final']-r['deposited']-profit)
        if len(traded)!=r['closed'] or delta>1e-6:raise ValueError((r['id'],delta))
        compared=0;worst=None
        if r['id'] in detail:
            prior=detail[r['id']]
            if len(prior)!=len(traded):raise ValueError('Order ledger count')
            diffs=[]
            for (date,side,size,net,why),(d,v) in zip(prior,traded,strict=True):
                if [date,side,size,why]!=[d,v['direction'],v['qty'],v['reason']]:raise ValueError('Original admission or execution differs')
                diffs.append(abs(net-v['net']))
            worst=max(diffs,default=0.)
            if worst>1e-6:raise ValueError('Unexpected monetary error')
            compared=len(traded)
        sums.append(dict(id=r['id'],closed=r['closed'],cash_reconciliation_usd=delta,orders_checked_individually=compared,max_net_diff_usd=worst))
    peers={}
    for src in ('scalp-conti','scalp-b'):
        for x in read(ROOT/('risultati/AUDIT-05/'+src+'.json.gz'))['rows']:
            symbol=x.get('symbol',x.get('asset'));flow=x.get('monthly',x.get('deposit'));fee=x.get('tariff',x.get('cost'))
            peers[x['venue'],symbol,x['rule'],fee,flow]=x['book']
    checks=[]
    for r in allrows:
        if r['venue'] not in ('HistDataMatched','Exness') or r['initial']!=10000 or r['is_passive']:continue
        market='HistData' if r['venue']=='HistDataMatched' else 'Exness'
        ref=peers[market,r['asset'],r['rule'],r['cost'],r['monthly']]
        delta=abs(r['final']-ref['final'])
        if delta>1.e-6 or ref['round_trips']!=r['closed']:raise ValueError((r['id'],delta))
        checks.append(dict(id=r['id'],final_usd_diff=delta,fills=r['orders']))
    save(out/'replica.json',dict(reference='Original 2020-01-01 account truncated on 2025-12-31, no reset; audit 2023/24 independent venue implementation. Fee/step/parameters shared. Underlying quotes indicative.',
                                  primary_accounts=sums,secondary_accounts=checks))


if __name__=='__main__':run()
