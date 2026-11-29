"""One entry-threshold change to PULL60 after the initial negative high-frequency batch."""
from datetime import datetime,timezone
import json
import time
import numpy as np
from .crypto_data import PUBLIC,PRIVATE,digest,store
from .crypto_run import cases,src_records,params,parse
from .crypto_engine import load_grid,phases,fx_grid,decisions,wallet


def shock(grid,enter):
    extra=np.zeros(len(enter),bool);hour=grid.reshape(-1,60,24)
    for j in range(2,len(hour)):
        extra[j*60]=hour[j-1,-1,7]<=.99*hour[j-2,-1,7]
    return enter & extra


def run():
    folder=PRIVATE/'runs'
    rows=[];curves={}
    for case in cases():
        label='-'.join(map(str,case));original=folder/(label+'-accounts.json.gz')
        if not original.exists():continue
        paired=case[-1]=='paired';venue,asset,left,right,_=case;records=src_records(*case[:4])
        grid=load_grid(records,left,right);phase=phases(grid,left,venue,asset)
        if paired and venue=='Bybit':grid[:1440,1:]=0.
        fx=fx_grid(grid,venue);spec=params(asset,venue)
        enter,leave=decisions(grid,'PULL60')
        new=(shock(grid,enter),leave);previous=parse(original);base= parse(folder/(label+'-curves.json.gz'))
        logs={}
        for parent in previous:
            if parent['rule']!='PULL60':continue
            init,cost=parent['initial'],parent['cost']
            row,curve,fills=wallet(grid,new,asset,venue,'PULL60',left,right,init,cost,spec,fx,phase)
            ident=parent['id'].replace('|PULL60|','|DISLOC60|')
            row.update(id=ident,rule='DISLOC60',parent_id=parent['id'],parent_final=parent['final'],
                       additional_entry_threshold=-.01,own_final=parent['own_final'],
                       own_advantage_usd=row['final']-parent['own_final'],period=parent['period'],
                       min_notional=spec['min_notional'],base_qty_step=spec['lot'],venue_minimum_qty=spec['min_qty'],
                       sample_dates=len(curve['nav']),share_at_or_above_50_usd=float(np.mean(np.diff([init]+curve['nav'])>=50)))
            curve.update(own_nav=base[parent['id']]['own_nav'],eligible=base[parent['id']]['eligible'])
            rows.append(row);curves[ident]=curve;logs[ident]=fills
        store(folder/(label+'-disloc-ledgers.json.gz'),logs)
    return rows,curves


if __name__=='__main__':
    while not (PUBLIC/'ricevute.json').exists():time.sleep(1)
    # Preserve originals before combining for the coordinator's single matrix.
    a=parse(PUBLIC/'accounts.json.gz');c=parse(PUBLIC/'curves.json.gz')
    parents=[p for p in a if p['rule']!='DISLOC60'];prior={p['id']:c[p['id']] for p in parents}
    new,x=run()
    store(PUBLIC/'accounts.json.gz',parents+new);store(PUBLIC/'curves.json.gz',{**prior,**x})
    store(PUBLIC/'esecuzione-disloc.json',dict(freeze=digest(PUBLIC/'protocollo-disloc.json'),
        run_at=datetime.now(timezone.utc).isoformat(),original_accounts=len(parents),child_accounts=len(new),
        original_families=4,additional_rules=1))
