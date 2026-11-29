"""Queued fixed research cohort; combine actual cashflow ledgers with no cross-sleeve netting."""
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import fcntl
import numpy as np

from lean.ciclo06.qqq import OUT, decisions, native, ledger
from lean.multi03.core import save, sha

DESIGN=OUT.parent/'ratei/protocollo.json'
STORE=Path.home()/'.local/share/quant-monitor/campagna06/ratei'


def evaluate(design):
    q,s,vt=native('NASDAQ100'),native('SP500'),native('GLOBAL')
    weights=decisions(q,s)
    rows=[]
    for period in design['periods']:
        lo,hi=map(date.fromisoformat,period)
        dates=[lo+timedelta(days=i) for i in range((hi-lo).days+1)]
        n=len(dates)
        for label,bp,flat in [('base',.0003,1.),('stress',.0006,2.)]:
            for flow in design['flows']:
                # By linearity, a book with 10k, triple the flat fee and identical
                # proportional costs is three times a sleeve with 10k/3.
                avg_nav=np.zeros(n)
                fees=0.; orders=0
                for schedule in ['Q','Q-FEB','Q-MAR']:
                    b,path,fills=ledger(q,weights[schedule],lo,hi,bp,3*flat,flow)
                    units=10000.;previous_unit=1.
                    for i,d in enumerate(dates):
                        if i and d.day==1:units+=flow/previous_unit
                        previous_unit=path[i][3]
                        avg_nav[i]+=units*previous_unit/3
                    fees+=b['fees']/3; orders+=len(fills)
                idx=np.ones(n);units=10000.
                for i,d in enumerate(dates):
                    if i and d.day==1:units+=flow/idx[i-1]
                    idx[i]=avg_nav[i]/units
                books={name:ledger(vt if name=='VT' else q,weights.get(name),lo,hi,bp,flat,flow)[0]
                       for name in ['Q','M','PAC','VT']}
                cuts=np.array([i for i,d in enumerate(dates) if (d.month,d.day)==(12,31) or i==n-1])
                annual=idx[cuts]/np.r_[1.,idx[cuts[:-1]]]-1
                high=np.maximum.accumulate(np.r_[1.,idx])[1:]
                rows.append(dict(period=period,cost=label,flow=flow,cagr=float(idx[-1]**(365.25/n)-1),
                                 dd=float(np.max(1-idx/high)),final=float(avg_nav[-1]),fees=fees,orders=orders,
                                 years={str(dates[i].year):r for i,r in zip(cuts,annual)},controls=books))
    return rows


def main():
    STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (STORE/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        p=json.loads(DESIGN.read_bytes())
        if p['evidence_sha256']!=sha(OUT/'attribution.json'):raise ValueError('Parent changed')
        result=STORE/'result.json'
        receipt=STORE/'receipt.json'
        if receipt.exists():
            old=json.loads(receipt.read_bytes())
            if (old['protocol'],old['result'],old['code'])!=(sha(DESIGN),sha(result),sha(Path(__file__))):
                raise ValueError('Changed experiment')
            return
        start=datetime.now(timezone.utc).isoformat()
        rows=evaluate(p)
        save(result,dict(rows=rows,shortlisted=all(r['dd']<=.35 and r['cagr']>r['controls']['PAC']['cagr'] for r in rows)))
        save(receipt,dict(start=start,end=datetime.now(timezone.utc).isoformat(),protocol=sha(DESIGN),
                          result=sha(result),code=sha(Path(__file__)),ledger=sha(Path(__file__).with_name('qqq.py')),
                          invocation=os.getenv('INVOCATION_ID'),accounts=len(rows),controls=len(rows)*4))


if __name__=='__main__':main()
