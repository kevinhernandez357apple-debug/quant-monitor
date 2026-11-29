"""Compare independently computed timestamps, positions, prices and NAV against both primaries."""
import gzip
import json
from collections import Counter
from pathlib import Path
from .venues import STORE,PUBLIC,REPO,sha
from .swing import LEDGERS
from .scalp import PRIVATE

def get(p):
    return json.loads(gzip.decompress(p.read_bytes()))


def peak(rows):
    return max(rows,default=0.)


def swing():
    primary=get(REPO/'risultati/SWING-05/conti.json.gz')
    metrics={(v['asset'],v['timeframe'],v['rule'],v['cost'],v['deposit'],v['start'],v['end']):v['metrics'] for v in primary if v['delay']==2}
    books=get(PUBLIC/'swing-conti.json.gz')
    caches={}; out=[]
    for r in books:
        a,tf,k,c,m=(r[q] for q in ('coin','interval','rule','cost','monthly'))
        if r['venue']!='Kraken':continue
        b=r['book'];left,right=b['start'],b['end'];key=(a,tf,k,c,m,left,right)
        if key not in metrics:continue
        primary_book=metrics[key]
        if (a,tf) not in caches:
            p=STORE/f'swing05/ledgers/{a}-{tf}.json.gz'
            caches[a,tf]=get(p)['books']
        lookup=f'{k}/{left}/{right}/{c}/{m}/2'
        primary_fills=caches[a,tf].get(lookup)
        rec={'asset':a,'timeframe':tf,'rule':k,'tariff':c,'monthly':m,'period':[left,right],
             'net_usd_diff':b['nav']-primary_book['final'],'difference_order_count':b['orders']-primary_book['orders'],
             'difference_round_trips':b['closed']-primary_book['round_trips'],'dd_abs_diff':abs(b['daily_drawdown']-primary_book['dd']),
             'bound_abs_diff':max(abs(b['drawdown_lower']-primary_book['dd_intra_lower']),abs(b['drawdown_upper']-primary_book['dd_intra_upper'])),
             'twr_abs_diff':abs(b['twr']-primary_book['twr'])}
        if primary_fills is not None:
            p=LEDGERS/f"Kraken-{a}-{tf}-{r['window']}-{c}-{m}-{k}.json.gz"
            if sha(p)!=r['fills_sha256']:raise ValueError('changed reference orders')
            ours=get(p)
            aligned=len(ours)==len(primary_fills) and all(x[0]==y[0] for x,y in zip(ours,primary_fills))
            rec.update(orders_verified=len(ours) if aligned else 0,timestamps_match=aligned)
            if aligned:
                rec.update(max_qty_diff=peak(abs(x[1]-y[1]) for x,y in zip(ours,primary_fills)),max_cash_diff=peak(abs(x[3]-y[2]) for x,y in zip(ours,primary_fills)),max_inventory_diff=peak(abs(x[4]-y[3]) for x,y in zip(ours,primary_fills)))
        out.append(rec)
    return out


def scalp():
    rows=get(PUBLIC/'scalp-conti.json.gz')['rows'];out=[]
    for r in rows:
        if r['venue']!='HistData':continue
        a,k,c,m=(r[z] for z in ('symbol','rule','tariff','monthly'))
        pp=STORE/f'scalp05/livres/{a}_{k}_{c}_{m}_audit23.json.gz'
        p=PRIVATE/f'HistData-{a}-{k}-{c}-{m}.json.gz'
        if sha(p)!=r['ledger_sha256']:raise ValueError('changed reference books')
        primary=get(pp); bb=primary['summary'];their=primary['rows'];ours=get(p);b=r['book']
        secondary={x[0]:x for x in ours}
        diffs=[];matched=0
        for y in their:
            x=secondary.get(y['entry'])
            if x is None:continue
            matched+=1
            diffs.append((abs(x[1]-y['exit']),abs(x[2]-y['direction']),abs(x[3]-y['qty']),max(abs(x[4]-y['entry_price']),abs(x[5]-y['exit_price'])),abs(x[6]-y['cash_after']),('clock' if x[7]=='time' else x[7])!=y['reason']))
        out.append(dict(asset=a,rule=k,tariff=c,monthly=m,matched_fills=2*matched,ours=len(ours),primary=len(their),unique_on_one_side=len(ours)+len(their)-2*matched,
                        max_exit_time_difference_ms=peak(x[0] for x in diffs),max_direction_difference=peak(x[1] for x in diffs),
                        max_qty_difference=peak(x[2] for x in diffs),max_price_difference=peak(x[3] for x in diffs),
                        max_cash_difference=peak(x[4] for x in diffs),reason_disagreements=sum(x[5] for x in diffs),
                        net_usd_diff=b['final']-bb['final'],fees_diff=b['fees']-bb['fees'],dd_abs_diff=abs(b['drawdown']-bb['dd']),twr_abs_diff=abs(b['twr']-bb['twr'])))
    return out


def run():
    rows=swing();other=scalp()
    fmt=lambda r:max(abs(x) for x in r)
    out=dict(swing=dict(accounts=len(rows),fills=sum(r.get('orders_verified',0) for r in rows),
                        max_final_nav_diff_usd=fmt(r['net_usd_diff'] for r in rows),max_cash_diff_usd=fmt(r.get('max_cash_diff',0) for r in rows),
                        max_qty_diff=fmt(r.get('max_qty_diff',0) for r in rows),max_dd_diff=fmt(r['dd_abs_diff'] for r in rows),
                        max_intraday_dd_bound_diff=fmt(r['bound_abs_diff'] for r in rows),round_trip_count_mismatches=sum(r['difference_round_trips']!=0 for r in rows),rows=rows),
             scalping=dict(accounts=len(other),fills=sum(r['matched_fills'] for r in other),unique_on_one_side=sum(r['unique_on_one_side'] for r in other),
                          max_final_nav_diff_usd=fmt(r['net_usd_diff'] for r in other),max_dd_diff=fmt(r['dd_abs_diff'] for r in other),
                          max_price_diff=fmt(r['max_price_difference'] for r in other),max_qty_diff=fmt(r['max_qty_difference'] for r in other),
                          max_exit_ms_diff=fmt(r['max_exit_time_difference_ms'] for r in other),sum_reason_mismatches=sum(r['reason_disagreements'] for r in other),rows=other))
    (PUBLIC/'riconciliazione.json.gz').write_bytes(gzip.compress(json.dumps(out,allow_nan=False,separators=(',',':')).encode(),mtime=0))
    for k,v in out.items():print(k,{j:w for j,w in v.items() if j!='rows'})
if __name__=='__main__':run()
