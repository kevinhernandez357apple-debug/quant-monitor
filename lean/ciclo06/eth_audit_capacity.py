"""Upper bound on trading flow available at and after all 534 simulated daily opening fills."""
from datetime import datetime, timezone
import numpy as np
from .eth_audit_matrix import native
from .eth_audit_ledger import put
from .eth_audit_data import PUBLIC,CACHE,digest
from lean.audit05.swing import portfolio,signal,source


def run():
    d=source('Kraken','ETH')['D1']; targets=signal(d)
    _,orders=portfolio(d,targets['EMA16C2STRENGTH'],'2017-01-01','2026-09-30','ETH',.005,0)
    market=native();ticks=market[:,0]
    cases=[]
    for t,q,price,cash,held in orders:
        start,end=ticks.searchsorted([t,t+86400])
        minute=market[start:end]
        if not len(minute):raise ValueError('Order on empty day')
        cumulative=np.cumsum(minute[:,5])
        rec=dict(day=datetime.fromtimestamp(t,timezone.utc).date().isoformat(),legacy_quantity_eth=q,
                 daily_open=price,first_minute_open=minute[0,1],same_price=bool(abs(minute[0,1]-price)<1e-8),
                 delay_minutes_to_first_traded_slot=(minute[0,0]-t)/60.,
                 day_total_eth=cumulative[-1],day_participation=abs(q)/cumulative[-1])
        for seconds in (60,300,3600):
            n=minute[:,0].searchsorted(t+seconds)
            rec[f'volume_{seconds}s_eth']=float(cumulative[n-1]) if n else 0.
        for cap in (.001,.0025,.01):
            j=cumulative.searchsorted(abs(q)/cap)
            rec[f'minutes_until_volume_{cap}']=int((minute[j,0]-t)/60+1) if j<len(minute) else None
        cases.append(rec)
    counts={}
    for h in (60,300,3600):
        for cap in (1.,.01):
            counts[f'orders_exceeding_{cap}_of_{h}s_volume']=sum(abs(r['legacy_quantity_eth'])>cap*r[f'volume_{h}s_eth'] for r in cases)
    for cap in (.001,.0025,.01):
        key=f'minutes_until_volume_{cap}'; time=[r[key] for r in cases if r[key] is not None]
        counts[key]=dict(complete_in_day=len(time),insufficient_in_day=len(cases)-len(time),
                         median_if_completed=float(np.median(time)),p95_if_completed=float(np.percentile(time,95)))
    local=CACHE/'legacy-534-volume.json.gz'
    put(local,cases)
    by_year={}
    for r in cases:
        y=by_year.setdefault(r['day'][:4],dict(fills=0,more_than_first_5min=0,more_than_one_pct_full_day=0))
        y['fills']+=1
        y['more_than_first_5min']+=int(abs(r['legacy_quantity_eth'])>r['volume_300s_eth'])
        y['more_than_one_pct_full_day']+=int(r['minutes_until_volume_0.01'] is None)
    put(PUBLIC/'capacita-genitore.json.gz',dict(total=len(cases),counts=counts,by_year=by_year,local_ledger_sha256=digest(local),
        same_daily_and_first_minute_price=sum(r['same_price'] for r in cases),
        method='Only observations of total printed spot ETH volume in a window. An upper participation bound does not verify accessible size, bid/ask or market impact.',units='ETH'))
    print(counts)


if __name__=='__main__':run()
