"""Independent reconciliation of the three subsequent ETH allocation experiments."""
import gzip
import json
from .swing import COSTS, portfolio, source, signal
from .reconcile import get
from .venues import PUBLIC, REPO, STORE, sha


def run():
    directory = REPO/'risultati/SWING-05/lotto-b'
    specifications = json.loads((directory/'protocollo.json').read_text())
    data = get(directory/'conti.json.gz')
    check_against = get(STORE/'swing05/ledgers/ETH-D1-cap40.json.gz')['books']
    totals = []
    independent = []
    for venue in ('Kraken', 'Bitstamp'):
        bars = source(venue, 'ETH')['D1']
        weights = {key:[.4*value for value in series] for key,series in signal(bars).items()}
        for r in data:
            key = r['parent_id']
            left,right = r['start'],r['end']
            if venue=='Bitstamp' and left<'2018-01-01':
                continue
            book,fills = portfolio(bars, weights[key], left,right, 'ETH', COSTS[r['cost']], r['deposit'], r['delay'])
            case = {name:r[name] for name in ('rule','cost','deposit','delay','start','end')}
            if venue=='Bitstamp':
                independent.append(dict(**case,book=book))
                continue
            identity = '/'.join(str(v) for v in (r['rule'],left,right,r['cost'],r['deposit'],r['delay']))
            baseline = check_against[identity]
            if len(baseline)!=len(fills) or any(a[0]!=b[0] for a,b in zip(baseline,fills)):
                raise ValueError(f'Order sequence differences in {identity}')
            metrics=r['metrics']
            amounts=max((abs(a[1]-b[1]) for a,b in zip(baseline,fills)),default=0.)
            cash=max((abs(a[2]-b[3]) for a,b in zip(baseline,fills)),default=0.)
            totals.append(dict(**case,fills=len(fills),qty_difference=amounts,max_cash_difference=cash,
                               final_difference=book['nav']-metrics['final'],dd_difference=book['daily_drawdown']-metrics['dd']))
    out=dict(primary_prereg_sha256=sha(directory/'protocollo.json'),parent_head=specifications['utc'],
             checked=len(totals),fills=sum(r['fills'] for r in totals),max_nav_diff=max(abs(r['final_difference']) for r in totals),
             max_cash_diff=max(r['max_cash_difference'] for r in totals),max_qty_diff=max(r['qty_difference'] for r in totals),
             same_feed=totals,bitstamp=independent)
    if max(out['max_nav_diff'],out['max_cash_diff'])>.01 or out['max_qty_diff']>1e-8:
        raise ValueError('Mismatch in 40 percent sizing validation')
    (PUBLIC/'allocation-b.json.gz').write_bytes(gzip.compress(json.dumps(out,separators=(',',':')).encode(),mtime=0))
    print({k:v for k,v in out.items() if k not in ('same_feed','bitstamp')})


if __name__=='__main__':
    run()
