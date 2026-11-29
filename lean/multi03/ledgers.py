"""Rebuild order journals for the two canonical periods and reconcile every daily NAV."""
from datetime import timedelta
from concurrent.futures import ProcessPoolExecutor
import json
import numpy as np
from .core import DATA, OUT, RULES, SPECS, Market, calendar, date, file_for, save, sha
from .matrix import SCENARIOS


def journal(m, rule, start, end, tariff, contribution):
    rate, fixed = SPECS['tariffs'][tariff][m.asset]
    rate /= 10000
    charge = .0036 if m.asset == 'GOLD_ETC' else .02 if tariff == 'stress' and m.asset in ('EURUSD','GBPUSD','JPYUSD') else 0.
    flows = calendar(start,end)[0]
    nav, index, totals = m.account(rule,start,end,tariff,contribution,trace=True)
    cash, units, last_target = 10000., 0., None
    pending = True
    records, months = [], []
    observed = np.empty(len(nav))
    offset = (start-m.first).days
    for i, flow_flag in enumerate(flows):
        j = i+offset
        price, weight = m.prices[j], m.weights[rule][j]
        flow = int(flow_flag)*contribution
        cash += flow
        pending = pending or flow != 0
        if charge: units -= units*charge/365.25
        position = units*price
        equity = cash+position
        day = start+timedelta(days=i)
        if m.native[j] and (pending or last_target!=weight):
            change = weight*(equity-fixed)-position
            side = 1 if change>0 else -1
            budget = max(0.,cash-fixed)/(1+rate) if side>0 else position
            notional = min(budget,abs(change/(1+side*weight*rate)))
            if equity>fixed and notional>max(1e-7,fixed):
                fee = fixed+rate*notional
                cash = max(0.,cash-side*notional-fee)
                units = 0. if side<0 and notional==position else max(0., units+side*notional/price)
                if units*price<1e-9: units=0.
                records.append([str(day),side,price,notional/price,fee,cash,units])
            pending=False
            last_target=weight
        observed[i] = cash+max(0.,units*price*(1-rate)-fixed)
        if i==len(nav)-1 or (day+timedelta(days=1)).day==1:
            months.append([str(day),round(nav[i],2),round(index[i],12)])
    np.testing.assert_allclose(observed,nav,rtol=1e-12,atol=1e-7)
    np.testing.assert_allclose(sum(r[4] for r in records),totals[1],rtol=1e-12,atol=1e-7)
    assert len(records)==int(totals[0])
    return records,months,len(nav)


def market(asset):
    m=Market(asset,file_for(asset))
    common=tuple(map(date.fromisoformat,json.loads((OUT/'classifiche.json').read_text())['common']))
    directory=DATA/'ledgers'
    directory.mkdir(mode=0o700,exist_ok=True)
    journals, monthly, receipts = {}, {}, []
    for rule in ('PAC',*RULES):
        for window,span in [('common',common),('maximum',(m.starts[rule],m.last))]:
            for tariff,dep in SCENARIOS:
                key='/'.join(map(str,(rule,window,tariff,dep)))
                records,months,n=journal(m,rule,*span,tariff,dep)
                journals[key]=records
                monthly[key]=months
                receipts.append([key,n,len(records)])
    private=directory/(asset+'.json.gz')
    save(private,dict(columns=['date','side','mark','quantity','fee','cash','units'],accounts=journals))
    out=OUT/'registri'/(asset+'.json.gz')
    save(out,dict(columns=['date','net_usd','twr_index'],accounts=monthly))
    return dict(asset=asset,orders_sha256=sha(private),months_sha256=sha(out),accounts=receipts)

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=5) as pool:
        results=list(pool.map(market,SPECS['assets']))
    save(OUT/'registri.json',dict(columns=['rule/window/tariff/monthly_usd','daily_nav_checks','orders'],assets=results))
