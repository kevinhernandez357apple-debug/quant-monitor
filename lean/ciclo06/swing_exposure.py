"""Effective closing position weights in regimes classified using prior closes."""
from collections import defaultdict
from datetime import date, timedelta
import gzip
import json
import numpy as np
from lean.multi03.core import save
from lean.swing05.engine import COST,book,time_index
from lean.swing05.inputs import DAY,utc_day
from .swing_calendar import account
from .swing_run import END, OUT, build, calendar_regimes,crypto,equities,etf_book


def inventory_history(bars, events, fills, year, asset, monthly):
    lo=date(year,1,1)
    etf=asset=='QQQ'
    n=(END-lo).days+1
    start=time_index(lo)
    days=(bars[:,0]//DAY).astype(int)
    first=int(start//DAY)
    # Each event contains signed fill quantity, post-trade cash and quantity.
    close_map={d:c for d,c in zip(days,bars[:,4]) if first<=d<first+n}
    opening=dict(zip(days,bars[:,1]))
    pos=np.searchsorted(days,first)
    last_close=bars[pos-1,4]
    if etf:
        logs={time_index(date.fromisoformat(x[0]))//DAY:(x[3]*x[4],x[5],x[6],x[7],x[8]) for x in fills}
    else:
        logs={int(t//DAY):(dq,opening[int(t//DAY)],fee,cash,q) for t,dq,cash,q,fee,_ in fills}
    due=defaultdict(float)
    cash=10000.
    qty=claims=0.
    previous_month=None
    out=[]
    for j in range(n):
        d=lo+timedelta(days=j);i=first+j
        if etf and j and d.day==1:cash+=monthly
        if not etf and i in close_map:
            month=(d.year,d.month)
            if previous_month and month!=previous_month:cash+=monthly
            previous_month=month
        if d in events:
            pay,per=events[d];due[pay]+=per*qty;claims+=per*qty
        paid=due.pop(d,0.);cash+=paid;claims-=paid
        if i in logs:
            dq,px,fee,record_cash,record_qty=logs[i]
            cash-=dq*px+fee;qty+=dq
            if abs(cash-record_cash)>1e-6*max(1.,record_cash) or abs(qty-record_qty)>1e-6:
                raise ValueError(('Fill position mismatch',asset,d))
            qty=record_qty
        last_close=close_map.get(i,last_close)
        notional=qty*last_close
        out.append(notional/(cash+claims+notional))
    return np.array(out)


def split(exposure,phases):
    groups={}
    for name in ('bull','bear','sideways'):
        w=exposure[phases==name]
        groups[name]=dict(days=len(w),mean_gross=float(w.mean()),flat_days=int((w<=1e-12).sum()),
                          flat_fraction=float((w<=1e-12).mean()),min=float(w.min()),max=float(w.max()))
    return groups


def main():
    original=json.loads(gzip.decompress((OUT/'conti.json.gz').read_bytes()))
    lookup={(r['asset'],r['year'],r['cap'],r['tariff'],r['monthly'],r['rule']):r['account']['exposure']
            for r in original if r['venue']!='Bitstamp' and not r['delayed']}
    follow=json.loads(gzip.decompress((OUT/'controllo-calendario-conti.json.gz').read_bytes()))
    b_lookup={(r['asset'],r['year'],r['cap'],r['fee'],r['monthly'],k):v['exposure'] for r in follow['cases'] for k,v in r['accounts'].items()}
    rows=[];max_error=0.
    for asset in ('ETH','BTC','QQQ'):
        if asset=='QQQ':
            _,events,_,b,peer=equities()
        else:
            b=crypto('Kraken',asset);p=crypto('Kraken','BTC' if asset=='ETH' else 'ETH')
            peer=dict(zip(p[:,0],p[:,4]));events={}
        weights=build(b,peer)
        for year in (2017,2020):
            lo=date(year,1,1);phases=calendar_regimes(b,lo)
            for cap in ([None] if asset=='QQQ' else [.01,.0001]):
                bc=b.copy()
                if cap is not None:bc[:,5]*=cap/.01
                for tariff in ('base','stress'):
                    for dep in (0,500):
                        for rule,w in weights.items():
                            key=(asset,year,cap,tariff,dep,rule)
                            if asset=='QQQ':
                                _,_,fills=etf_book(w,lo,tariff,dep,False)
                            else:
                                _,_,fills=book(asset,bc,weights,rule,lo,END,COST[tariff],dep,2)
                            x=inventory_history(b,events,fills,year,asset,dep)
                            for label,ref in [('original',lookup),('shared-clock',b_lookup)]:
                                if key not in ref:continue
                                if label=='shared-clock':
                                    actual=[]
                                    account(b,events,weights,rule,asset,year,cap,tariff,dep,True,actual)
                                    x=np.array(actual)
                                ga=abs(float(x.mean())-ref[key])
                                max_error=max(max_error,ga)
                                if ga>1e-8 or x.min() < -1e-9 or x.max()>1+1e-9:
                                    raise ValueError(('Gross exposure mismatch',key,label,ga))
                                groups=split(x,phases)
                                rows.append(dict(lot=label,asset=asset,year=year,cap=cap,tariff=tariff,monthly=dep,rule=rule,
                                    gross_mean=float(x.mean()),regime=groups))
    save(OUT/'esposizione-regimi.json.gz',dict(method='Daily close, gross position value / marked pre-liquidation equity (cash + share/coin value + ETF dividend receivables). No leverage or short. Flat day = zero holdings at close. Includes weekends with last seen QQQ close, credited flows/dividends retained on actual date. Day regime uses only prior dates. All independent exposure means are checked against original archived account means. Primary venues Kraken and US ETF; excludes Bitstamp and delay sensitivities here.',
        max_mean_error=max_error,rows=rows))
    print(len(rows),max_error)

if __name__=='__main__':main()
