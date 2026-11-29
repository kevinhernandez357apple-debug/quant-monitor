"""Independent reference wallet on three months of native 1m slices.
Compare daily positions/cash through changes of target, contributions, gaps and residuals.
"""
from datetime import date,timedelta
from math import floor
import numpy as np
from lean.audit05.swing import signal,source,stamp
from .eth_audit_matrix import native,executable
from .eth_audit_ledger import RULES,put
from .eth_audit_data import PUBLIC

SCALE=100_000_000
LOT=1_000_000


def reference(bars,day0,targets,flows,cap,fee,adverse):
    cash=10000.;held=0;supply=10000.;last_w=None;orders=0;turnover=0.
    start_t,previous_px,previous_vol=None,None,0.
    cleanup=False;prev_day=None;daily={}
    for clock,op,hi,lo,px,volume in bars:
        d=int(clock//86400-day0)
        if d>=0:
            wt=targets[d]
            if d!=prev_day:
                if flows[d]:
                    supply+=supply*flows[d]/(cash+held/SCALE*op*(1-fee))
                    cash+=flows[d]
                cleanup=cleanup or wt!=last_w or flows[d]>0
                prev_day=d;last_w=wt
            if cleanup and start_t==clock-60:
                desired_cash=wt*(cash+previous_px*held/SCALE)
                delta_usd=desired_cash-held/SCALE*previous_px
                buy=delta_usd>0
                denominator=previous_px*(1+(1 if buy else -1)*wt*fee)
                desired=floor(abs(delta_usd)*SCALE/denominator+1e-8)
                if not buy:desired=held if wt==0 else min(held,desired)
                exec_px=(hi if buy else lo) if adverse else px
                avail=floor(cap*min(volume,previous_vol)*SCALE)
                steps=min(desired,avail)
                if buy:steps=min(steps,floor(cash*SCALE/((1+fee)*exec_px)+1e-8))
                if not buy and wt==0 and held-steps<LOT and held!=steps:steps=max(0,held-LOT)
                cleanup=desired>=LOT and steps<desired
                if steps>=LOT:
                    notional=steps/SCALE*exec_px
                    cash-=notional*((1 if buy else -1)+fee)
                    held+=steps if buy else -steps
                    orders+=1;turnover+=notional
            daily[d]=(cash,held/SCALE,(cash+held/SCALE*px*(1-fee))/supply,orders,turnover)
        start_t=clock;previous_px=px;previous_vol=volume
    return np.asarray([v for _,v in sorted(daily.items())])


def run():
    bars=native()
    left,right=date(2024,1,1),date(2024,3,31)
    t0,t1=[stamp(str(x)) for x in (left,right)]
    b=bars[max(0,bars[:,0].searchsorted(t0)-1):bars[:,0].searchsorted(t1+86400)]
    k=source('Kraken','ETH')['D1'];signs=signal(k);dt=np.asarray([r[0] for r in k])
    clocks=np.arange(t0,t1+1,86400);day0=t0//86400;days=len(clocks)
    ix=dt.searchsorted(clocks)-2
    assert np.array_equal(dt[ix+2],clocks)
    f=executable();cases=[]
    for rule in RULES:
        wt=np.array(signs[rule])[ix]
        for dep in (0,500):
            flow=np.array([float(dep) if d and (left+timedelta(days=d)).day==1 else 0. for d in range(days)])
            for adverse in (False,True):
                output=np.empty((days,12));stats=np.zeros(9)
                if f(b,len(b),wt,flow,day0,days,.0025,.004,.001,adverse,60,output,stats):raise ValueError('Native wallet rejected sample')
                expected=reference(b,day0,wt,flow,.0025,.005,adverse)
                diff=np.abs(expected-output[:,[2,3,0,9,5]]).max(axis=0)
                if not np.all(diff<np.array([.0001,.000001,1e-8,.5,.0001])):raise ValueError((rule,dep,adverse,diff))
                cases.append(dict(rule=rule,deposit=dep,adverse_price=adverse,fills=int(expected[-1,3]),
                           days=days,max_cash_diff_usd=diff[0],max_qty_diff=diff[1],max_unit_nav_diff=diff[2],max_orders_diff=diff[3],max_turnover_diff_usd=diff[4]))
    put(PUBLIC/'controllo-indipendente.json',dict(period=[str(left),str(right)],cap=.0025,cost='base',
          independent_logic='Different reference implementation for order sizing, round lots, spendable balances, flow unitization, cash and inventory. Shares target array, fees, minute bars, timing, and volume allocation assumptions with C++.',rows=cases))
    print('reference portfolios',len(cases),'fills',sum(r['fills'] for r in cases))


if __name__=='__main__':run()
