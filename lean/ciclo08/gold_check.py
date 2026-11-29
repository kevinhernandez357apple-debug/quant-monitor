"""Reconstruct posted financing and daily position value from the admitted dated gold orders."""
import gzip
import json
from collections import defaultdict
from datetime import date,datetime,timezone
import numpy as np
from lean.ciclo08.gold import OUT,Feed,SOURCE,calendar,ny_cutoff,DAY,EPOCH
from lean.multi03.core import save,sha


def read(name):return json.loads(gzip.decompress((OUT/(name+'.json.gz')).read_bytes()))


def run():
    accounts=read('accounts');curves=read('curves');orders=read('orders')
    maxgap=fee_gap=0.;checks=receipts=0
    for venue in ('HistData-EU','Exness'):
        f=Feed(venue);checked={}
        for r in (v for v in accounts if v['venue']==venue):
            entity=r['product'].split()[2];tariffs=calendar(SOURCE,entity.lower())
            key=r['id'];ds=curves[key]['dates'];flow=defaultdict(list)
            for stamp,side,q,px,fee,action in orders[key]:
                flow[datetime.fromtimestamp(stamp/1000,timezone.utc).date().isoformat()].append((stamp,side,q,px,fee,action))
            cash=float(r['initial']);position=0.;weighted_entry=0.;paid=roll=0.
            slip,per=(.05,.05) if r['cost']=='base' else (.20,.10)
            for d,expected in zip(ds,curves[key]['nav']):
                day=date.fromisoformat(d);start=(day-EPOCH).days*DAY
                if d not in checked:
                    fix=f.quote(ny_cutoff(day)*1000,False);mark=f.quote(start+DAY,False)
                    checked[d]=(fix,(mark[1],mark[2]))
                fix,(bid,ask)=checked[d]
                for t,s,q,price,fee,action in flow[d]:
                    quote=f.quote(start+DAY//2+(1000 if r['cost']=='base' else 3000),True)
                    if quote[0]!=t or abs(price-(quote[2]+slip if s>0 else quote[1]-slip))>1e-8:raise ValueError('Quote mismatch')
                    paid+=fee;cash-=fee
                    if action=='entry':
                        if position:raise ValueError('Overlapping positions')
                        weighted_entry=price;position=q*s
                    else:
                        if abs(position+q*s)>1e-9:raise ValueError('Closing amount')
                        cash+=position*(price-weighted_entry);position=0.
                    receipts+=1
                record=tariffs[ny_cutoff(day)]
                rate=record.long if position>0 else record.short
                daily=abs(position)*rate*(.1 if entity=='BVI' else .5*(fix[1]+fix[2])*record.days/36000)
                cash+=daily;roll-=daily
                liquidation=((bid-slip if position>0 else ask+slip)-weighted_entry)*position-abs(position)*per
                gap=abs(expected-cash-liquidation)
                if gap>.00001:raise ValueError((key,d,gap))
                maxgap=max(maxgap,gap);checks+=1
            fee_gap=max(fee_gap,abs(paid-r['fees']),abs(roll-r['financing']))
    if fee_gap>1e-6:raise ValueError('Fee or funding')
    save(OUT/'verifica.json',dict(wallets=len(accounts),daily_balances=checks,quote_timestamps=receipts,max_daily_nav_difference_usd=maxgap,
        max_fee_or_funding_difference_usd=fee_gap,inputs_shared='Published signal admissions, simulated quantities, same underlying two tick feeds, tariff calendars and valuation convention. Separate cost, funding, inventory, cash and daily NAV implementation.',sha={f:sha(OUT/f) for f in ['accounts.json.gz','orders.json.gz','curves.json.gz','protocollo.json']}))


if __name__=='__main__':run()
