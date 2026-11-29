"""Separate landed trade samples from the same spot venue, never use them as our fills."""
from datetime import datetime,timezone
import json
import time
from urllib.request import urlopen
from .eth_audit_data import CACHE,PUBLIC,digest
from .eth_audit_ledger import put


def getpage(since):
    folder=CACHE/'trades'
    folder.mkdir(mode=0o700,exist_ok=True)
    path=folder/f'{since}.json'
    url=f'https://api.kraken.com/0/public/Trades?pair=ETHUSD&since={since}&count=1000'
    if not path.exists():
        for try_num in range(5):
            with urlopen(url,timeout=20) as f:raw=f.read()
            data=json.loads(raw)
            if not data.get('error'):break
            time.sleep(2**try_num)
        else:raise ValueError(data['error'])
        path.write_bytes(raw)
    data=json.loads(path.read_bytes())['result']
    return int(data['last']),data['XETHZUSD'],dict(url=url,sha256=digest(path))


def run():
    examples=json.loads((CACHE/'trades-sample.json').read_text());out=[]; sources=[]
    for candidate in examples:
        start=candidate['t'];end=start+300;cursor=start*10**9-1;rows=[]
        while not rows or rows[-1][2]<end:
            next_cursor,items,receipt=getpage(cursor)
            if next_cursor<=cursor or not items:raise ValueError('Stalled trades')
            sources.append(receipt);cursor=next_cursor;rows.extend(items)
        if len({r[6] for r in rows})!=len(rows):raise ValueError('Duplicated executions')
        day=datetime.fromtimestamp(start,timezone.utc).date().isoformat()
        item=dict(day=day,simulated_legacy_qty_eth=candidate['quantity'],legacy_open_usd=candidate['price'],legacy_turnover_usd=candidate['gross'],daily_volume_fraction=candidate['participation'])
        first=next(r for r in rows if r[2]>=start)
        item['first_actual_trade_delay_s']=first[2]-start;item['first_actual_trade_qty_eth']=float(first[1])
        item['first_actual_trade_price_usd']=float(first[0])
        for n in (60,300):
            used=[r for r in rows if start<=r[2]<start+n]
            volumes=[float(r[1]) for r in used]
            same_side='b' if candidate['quantity']>0 else 's'
            willing=sum(float(r[1]) for r in used if r[3]==same_side)
            q=abs(candidate['quantity']);total=sum(volumes)
            item[f's{n}']=dict(count=len(used),eth_volume=total,actual_same_taker_side_eth=willing,
                                 low=min((float(r[0]) for r in used),default=None),high=max((float(r[0]) for r in used),default=None),
                                 simulated_qty_divided_by_actual_total=q/total if total else None,
                                 quantity_over_one_pct_realized=q>total*.01)
        out.append(item)
    put(PUBLIC/'campione-scambi.json',dict(method='Same daily order at the nominal slot open, before any additional execution delay. Printed quantities represent third-party taker flow; top of book and accessible depth are unknown.',examples=out,sources=sources))
    print(len(out),'execution dates')


if __name__=='__main__':run()
