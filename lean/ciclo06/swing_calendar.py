"""Common rebalance clock for the exposure-matched diagnostic."""
from collections import defaultdict
from datetime import date, timedelta
from math import floor
import json
import numpy as np
from lean.multi03.core import annual_irr,recovery,save
from lean.swing05.engine import COST,MINIMUM,time_index
from lean.swing05.inputs import DAY,digest,utc_day
from .swing_run import crypto,equities,calendar_regimes,attribution,build,END,OUT,VT
from .swing_signals import PARENTS


def account(bars, events, states, rule, asset, year, cap, tariff, monthly, shared=True, exposure_trace=None):
    equity=asset=='QQQ'
    fee,flat=((.0003,1.) if tariff=='base' else (.0006,2.)) if equity else (COST[tariff],0.)
    scale=1 if equity else 10**8
    minimum=1 if equity else round(MINIMUM[asset]*scale)
    initial=date(year,1,1)
    axis={int(t)//DAY:i for i,t in enumerate(bars[:,0])}
    last_px=bars[np.searchsorted(bars[:,0],time_index(initial))-1,4]
    n=(END-initial).days+1
    cash=shares=10000.
    fee_paid=notional=claims=dividends=gross=0.
    nav=initial_cash=10_000.;added=0.;inventory=0;previous=None;pending=False
    fills=[];curve=[];units_given=0;max_cash_gap=0.;transfers=defaultdict(float)
    first_month=None
    for j in range(n):
        d=initial+timedelta(days=j)
        i=axis.get(time_index(d)//DAY)
        qty=inventory/scale
        # Raw ETF dividends accrue to shares held overnight. They become available on payment.
        if d in events:
            pay,per=events[d];entitlement=per*qty
            transfers[pay]+=entitlement;claims+=entitlement
        paid=transfers.pop(d,0.);cash+=paid;claims-=paid;dividends+=paid
        flow=monthly if equity and j and d.day==1 else 0.
        if not equity and i is not None and first_month and first_month!=(d.year,d.month):flow=monthly
        if flow:
            if equity:price=nav
            else:price=cash+qty*bars[i,1]*(1-fee)
            shares+=flow/(price/shares)
            cash+=flow;added+=flow
        if i is not None:
            # QQQ decision from previous close, crypto from two bars before the open.
            prev=i-(1 if equity else 2);state=tuple(states[k][prev] for k in ('EMA16','BREAK40x20'))
            w=states[rule][prev]
            opening=bars[i,1];last_px=bars[i,4]
            key=(d.year,d.month)
            clock=(state!=previous or first_month!=key) if shared else previous!=w
            if clock or pending or flow:
                val=cash+qty*opening
                gap=w*(val-flat)-qty*opening
                side=1 if gap>0 else -1
                desired=abs(gap)/(opening*(1+side*w*fee))
                limit=(max(0.,cash-flat)/(opening*(1+fee)) if side>0 else qty)
                want=floor(min(desired,limit)*scale+1e-8)
                if not equity and side<0 and w==0:want=inventory
                avail=want if equity else floor(bars[i-1,5]*cap*scale+1e-8)
                size=min(want,avail)
                pending=want>=minimum and size<want
                if not equity and side<0 and w==0 and size<inventory and inventory-size<minimum:
                    size=max(0,inventory-minimum)
                if size>=minimum and size/scale*opening>flat:
                    fill=size/scale*side
                    charge=abs(fill)*opening*fee+flat
                    cash-=fill*opening+charge;inventory+=side*size;fee_paid+=charge
                    notional+=fill*opening;units_given+=side*size
                    fills.append([str(d),fill,charge])
                    if cash<-.00001 or inventory<0:raise ArithmeticError('Unfunded buy or sale')
            first_month=key;previous=state if shared else w
        qty=inventory/scale
        nav=cash+claims+max(0.,qty*last_px*(1-fee)-flat)
        reconstructed=initial_cash+added+dividends-notional-fee_paid
        max_cash_gap=max(max_cash_gap,abs(reconstructed-cash))
        if units_given!=inventory or max_cash_gap>1e-6*max(nav,initial_cash):
            raise ArithmeticError('Net cash or quantity reconciliation')
        fraction=qty*last_px/(cash+claims+qty*last_px)
        gross+=fraction
        if exposure_trace is not None:exposure_trace.append(fraction)
        curve.append(nav/shares)
    x=np.asarray(curve)
    dd,recover,is_open,longest=recovery(x)
    return dict(cagr=float(x[-1]**(365.25/n)-1),final=nav,twr=x[-1]-1,xirr=annual_irr(initial,END,monthly,nav),
        funded=initial_cash+added,dd=dd,recovery_days=recover,open_dd=is_open,orders=len(fills),fees=fee_paid,
        exposure=gross/n,ledger_gap=max_cash_gap),x


def main():
    plan=OUT/'controllo-calendario.json';spec=json.loads(plan.read_bytes())
    if digest(OUT/'conti.json.gz')!=spec['predecessor_accounts_sha']:raise ValueError('First cycle changed')
    cases=[];controls=[]
    for a in spec['assets']:
        if a=='QQQ':
            _,events,_,bars,peer=equities()
        else:
            bars=crypto('Kraken',a);other=crypto('Kraken','BTC' if a=='ETH' else 'ETH')
            peer=dict(zip(other[:,0],other[:,4]));events={}
        sig=build(bars,peer)
        for y in (2017,2020):
            lo=date(y,1,1);regime=calendar_regimes(bars,lo)
            for cap in ([None] if a=='QQQ' else [.01,.0001]):
                for fee in ('base','stress'):
                    for dep in (0,500):
                        all_rows={}
                        for name in spec['rules']:
                            row,path=account(bars,events,sig,name,a,y,cap,fee,dep)
                            row['regime']=attribution(path,regime)
                            all_rows[name]=row
                            if a!='QQQ' and y==2017 and fee=='base' and name in ('PAC','BLEND50'):
                                from lean.swing05.engine import book
                                modified=bars.copy();modified[:,5]*=cap/.01
                                m,ref,_=book(a,modified,sig,name,lo,END,COST[fee],dep,2)
                                old,oldpath=account(bars,events,sig,name,a,y,cap,fee,dep,False)
                                gap=float(np.max(abs(oldpath-ref)))
                                if gap>1e-7 or abs(old['final']-m['final'])>1e-6*m['final']:
                                    raise ValueError(('Independent reconstruction',a,name,dep,gap))
                                controls.append(dict(asset=a,cap=cap,rule=name,monthly=dep,gap=gap))
                        vt=VT.account('PAC',lo,END,fee,dep)['cagr']
                        cases.append(dict(asset=a,year=y,cap=cap,fee=fee,monthly=dep,vt=vt,accounts=all_rows))
    save(OUT/'controllo-calendario-conti.json.gz',dict(protocollo=digest(plan),accounts=len(cases)*len(spec['rules']),checks=controls,cases=cases))
    print(len(cases)*len(spec['rules']),len(controls))

if __name__=='__main__':main()
