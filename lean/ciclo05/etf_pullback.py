"""Transfer one frozen crypto pullback to QQQ and SPY without optimizing thresholds."""
from datetime import date
from pathlib import Path
import numpy as np
from lean.multi03.core import file_for, sha
from .relative import market,binary_ledger

ASSETS=('NASDAQ100','SP500')


def weights(prices,trend):
    returns=np.diff(np.log(prices),prepend=np.nan)
    out=np.zeros(len(prices))
    for i in range(63,len(prices)):
        threshold=np.std(returns[i-20:i],ddof=1)
        out[i]=bool(trend[i]) and (out[i-1] or returns[i] < -threshold)
    return out


def inputs():
    return {a:sha(file_for(a)) for a in (*ASSETS,'GLOBAL')}


def evaluate():
    cases=[]
    for asset in ASSETS:
        m=market(asset)
        m.add('C05-PULL-ETF',weights(m.series.prices,m.raw['EMA16']),64)
        for year in (2017,2020):
            lo,hi=date(year,1,1),date(2026,9,30)
            for cost in ('base','stress'):
                for money in (0,500):
                    vt=market('GLOBAL').account('PAC',lo,hi,cost,money)
                    books={}
                    for rule in ('C05-PULL-ETF','EMA16','PAC'):
                        b=m.account(rule,lo,hi,cost,money)
                        _,units,_=m.account(rule,lo,hi,cost,money,trace=True)
                        fills,durations,replica=binary_ledger(m,rule,lo,hi,cost,money)
                        error=float(np.max(np.abs(units-replica)))
                        if error>1e-8 or len(fills)!=b['orders']:raise ValueError('ETF replication mismatch')
                        books[rule]=dict(account=b,closed=len(durations),mean_days=float(np.mean(durations)) if durations else None,
                                         max_unit_gap=error,fills=fills)
                    cases.append(dict(asset=asset,period=[str(lo),str(hi)],tariff=cost,monthly=money,books=books,vt=vt))
    return cases
