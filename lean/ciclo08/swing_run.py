"""Recompute each registered account and publish the complete results with benchmark and diary."""
import argparse
import gzip
import json
from collections import Counter
from datetime import date, datetime, timezone
import numpy as np
from lean.multi03.core import save, recovery
from lean.ciclo07.swing_books import DAY, EPOCH, equity, equity_data
from lean.ciclo07.swing_run import stamps, regimes, phase_book, META
from lean.ciclo07.metrics import summarize
from lean.ciclo07.swing_data import minute, bars_from_minute, source_receipts
from lean.ciclo08.swing_plan import OUT, HERE, sha
from lean.ciclo08.swing_rules import features, target
from lean.ciclo08.swing_trace import STORAGE, crypto_replay

def read(p):
    data=p.read_bytes()
    return json.loads(gzip.decompress(data) if p.suffix=='.gz' else data)

def gold_replay(b,w,l,h,initial,cost):
    extra,d,pnl,fills=equity('GOLD_ETC',b,w,l,h,initial,np.zeros((h-l).days+1),cost,True)
    dates=[];entry=None
    for stamp,q,_,_,cash,held,_ in fills:
        if entry is None and q>0:entry=stamp
        if not held:
            dates.append((entry,stamp));entry=None
    return d,pnl,np.asarray(dates).reshape((-1,2)),extra


def summarize_book(rule,asset,tf,dates,b,d,pnl,ends,extra,initial,cost,cap,reg,eligible):
    lo,hi=dates[0],dates[-1];iso=list(map(str,dates));n=len(d)
    net=d[-1,0]-initial;simerr=np.max(abs(d[:,0]-initial-d[:,4]-d[:,5]))
    if simerr > 1e-6*max(d[:,0]): raise ValueError(('Equity reconciliation',simerr))
    if len(ends)!=len(pnl):raise ValueError('Trade count')
    duration=(ends[:,1]-ends[:,0])/DAY
    book=summarize(iso,d[:,0],np.zeros(n),initial,eligible,pnl)
    phases=phase_book(d,reg,initial,np.zeros(n))
    # UTC close 00:00 marks the final minute of the previous day on Kraken. ETC dates are session labels.
    end_indices=((ends[:,1]-(asset!='GOLD_ETC'))//DAY).astype(int)-(lo-EPOCH).days
    fees=np.diff(d[:,7],prepend=0.);impact=np.diff(d[:,8],prepend=0.)
    for label,value in [('bull',1),('bear',-1),('sideways',0)]:
        selected=reg[end_indices]==value
        phases[label].update(closed=int(selected.sum()),realized_closed=float(pnl[selected].sum()),
                             fees_usd=fees[reg==value].sum(),impact_or_fx_usd=impact[reg==value].sum())
    byyear={};net0=initial
    for y in range(lo.year,hi.year+1):
        select=np.array([dt.year==y for dt in dates])
        end_nav=d[select,0][-1];byyear[str(y)]=end_nav/net0-1;net0=end_nav
    weeks=book['positive_weeks']+book['negative_weeks']+book['zero_weeks']
    dd,restore,open_dd,longest=recovery(d[:,0]/initial)
    win=pnl>1e-8;loss=pnl< -1e-8
    name='|'.join(map(str,('SWING08',asset,tf,rule,lo,hi,initial,cost,cap)))
    exposure=d[:,6].mean();avg=float(pnl.mean()) if len(pnl) else None
    row=dict(id=name,rule=rule,tf=tf,asset=asset,product=META[asset],venue='Xetra' if asset=='GOLD_ETC' else 'Kraken',
             start=str(lo),end=str(hi),initial=initial,monthly=0,cost=cost,cap=cap,primary_cap=asset=='GOLD_ETC' or cap==.0025,
             control=rule.startswith('CLOCK') or rule in ('PAC','CASH'),own_final=None,final=d[-1,0],cagr=(d[-1,0]/initial)**(365.25/n)-1,
             twr=net/initial,dd=dd,within_dd_upper=d[-1,12],recovery_days=restore,still_underwater_at_end=open_dd,longest_underwater_days=longest,
             closed=len(pnl),orders=int(d[-1,10]),exposure=exposure,mean_trade=avg,
             realized=d[-1,4],unrealized=d[-1,5],position_at_end=d[-1,3],liquidation_reserve=d[-1,11],reconciliation_usd=simerr,
             positive_days=book['positive'],negative_days=book['negative'],zero_days=book['zero'],days=book['days'],
             mean_day=book['mean_day_usd'],mean_win_day=book['avg_win_usd'],mean_loss_day=book['avg_loss_usd'],worst_day=book['worst_day_usd'],
             weeks=weeks,regimes=phases,annual=byyear,daily_stats=book,profit_factor=pnl[win].sum()/-pnl[loss].sum() if loss.any() else None,
             win_rate=float(win.mean()) if len(pnl) else None,winning_trades=int(win.sum()),losing_trades=int(loss.sum()),
             best_trade=float(pnl.max()) if len(pnl) else None,worst_trade=float(pnl.min()) if len(pnl) else None,
             mean_hold_days=float(duration.mean()) if len(pnl) else None,median_hold_days=float(np.median(duration)) if len(pnl) else None,
             min_hold_days=float(duration.min()) if len(pnl) else None,max_hold_days=float(duration.max()) if len(pnl) else None,
             realized_holds_1_to_10_days=int(np.sum((duration>=1)&(duration<=10))),
             closed_per_week=len(pnl)/weeks,closed_per_year=len(pnl)*365.25/n,
             note='UTC. NAV di liquidazione, scenari storici già esaminati. Diari in cicli.json.gz. Minuti Kraken OHLCV, apertura ETC e cambio ECB proxy. Nessuna garanzia di quotazione al fill.')
    row.update(extra)
    trades=[[int(opened),int(closed),round(float(v),9)] for (opened,closed),v in zip(ends,pnl)]
    return row,trades


def run(asset):
    plan=read(OUT/'prereg.json')
    if any(sha(HERE/n)!=v for n,v in plan['code'].items()):raise ValueError('Source drift')
    kraken=asset!='GOLD_ETC'
    if kraken:m=minute(asset);daily=bars_from_minute(m,DAY)[0]
    else:daily=equity_data(asset)[0]
    rows=[];curves={};ledger={};checks=[]
    thresholds=np.asarray(plan['tariff']['thresholds'],float);rates=np.asarray(plan['tariff']['taker'],float)
    for tf in plan['markets'][asset]:
        if kraken:
            b,idx=bars_from_minute(m,DAY if tf=='D1' else DAY//6);g=np.r_[idx,len(m)].astype('int64')
        else:b=daily
        fts=features(b,tf)
        k=len(b)//2;prefix=features(b[:k],tf)
        if any(not np.array_equal(v[:k],prefix[name][i]) for name,ind in fts.items() for i,v in enumerate(ind)):raise ValueError('Lookahead in indicators')
        for series,(l,h) in enumerate(plan['periods']):
            lo,hi=map(date.fromisoformat,(l,h));dates=stamps(lo,hi);names=list(map(str,dates))
            start=(lo-EPOCH).days*DAY;end=((hi-EPOCH).days+1)*DAY
            eligible=np.isin(np.arange(start//DAY,end//DAY),np.unique(b[:,0]//DAY))
            reg=regimes(daily,dates)
            weights={r:target(b,tf,r,start,end,fts) for r in plan['rules']}
            cap_s=plan['cap_sensitivity']
            for initial in plan['initial']:
                for cost in plan['costs']:
                    caps=[plan['primary_cap']] if kraken else [None]
                    if kraken and not series and initial==cap_s['capital'] and cost==cap_s['cost']:caps+=cap_s['cap']
                    for cap in caps:
                        group={}
                        for rule,w in weights.items():
                            cross=kraken and series==0 and cap==.0025 and initial==1000 and cost=='base'
                            args=crypto_replay(asset,m,b,g,w,lo,hi,initial,cost,cap,rates,thresholds,cross) if kraken else gold_replay(b,w,lo,hi,initial,cost)
                            d,pnl,ends,extra=args
                            row,tr=summarize_book(rule,asset,tf,dates,b,d,pnl,ends,extra,initial,cost,cap,reg,eligible)
                            if cross:checks.append(row['id'])
                            group[rule]=(row,d[:,0].copy());ledger[row['id']]=tr
                        for rule,(row,nav) in group.items():
                            own,ownnav=group['PAC'];parent=({'3':'CLOCK3','7':rule[:-1]+'3'}.get(rule[-1]) if not row['control'] else None)
                            if parent:row.update(parent=group[parent][0]['id'],parent_final=group[parent][0]['final'])
                            row.update(own_final=own['final'],own_id=own['id'],own_cagr=own['cagr'],cash_final=initial)
                            row['excess_annual']={y:v-own['annual'][y] for y,v in row['annual'].items()}
                            row['years_won']=sum(v>1e-10 for y,v in row['excess_annual'].items() if date(int(y),1,1)>=lo and date(int(y),12,31)<=hi)
                            row['years_lost']=sum(v< -1e-10 for y,v in row['excess_annual'].items() if date(int(y),1,1)>=lo and date(int(y),12,31)<=hi)
                            rows.append(row)
                            if not series:
                                curves[row['id']]=dict(dates=names,nav=nav.round(8).tolist(),own_nav=ownnav.round(8).tolist(),eligible=eligible.tolist())
    for nm,obj in [('accounts',rows),('curves',curves),('cicli',ledger),('checks',checks)]: save(STORAGE/f'{asset}-{nm}.json.gz',obj)
    print(asset,len(rows),len(curves),len(checks),flush=True)


def join():
    plan=read(OUT/'prereg.json');paths=source_receipts()
    if any(paths[n]!=h for n,h in plan['inputs'].items()):raise ValueError('Frozen input changed')
    for nm in ['accounts','curves','cicli','checks']:
        out=[] if nm in ('accounts','checks') else {}
        for a in plan['markets']:
            part=read(STORAGE/f'{a}-{nm}.json.gz')
            if isinstance(out,list):out.extend(part)
            else:out.update(part)
        save(OUT/f'{nm}.json.gz',out)
    save(OUT/'ricevuta.json',dict(finished=datetime.now(timezone.utc).isoformat(),freeze=sha(OUT/'prereg.json'),
        exports={p.name:sha(p) for p in OUT.glob('*.gz')}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('asset',choices=['BTC','ETH','GOLD_ETC','join'])
    a=p.parse_args().asset
    if a=='join':join()
    else:run(a)
