"""Audit immutable public-book observations. No orders and no writes to the collector."""
import argparse
import csv
import time
import json
import sqlite3
import zlib
from collections import Counter
from decimal import Decimal as D, ROUND_DOWN
from datetime import datetime
from .model import OUT, CACHE, np, save, table
from . import model
from lean.ciclo08.forward import FEE, PART, levels, replay

STORE=model.Path.home()/'.local/share/quant-monitor/ciclo08/book'
def walk(book,quantity,unit,consumed=None):
    left=quantity;usd=D(0);used={}
    for p,q,t in book:
        avail=PART*q
        if consumed:
            prev=consumed.get(p)
            if prev and t<=prev[0]:avail=max(D(0),avail-prev[1])
        now=min(avail,left).quantize(unit,rounding=ROUND_DOWN)
        left-=now;usd+=now*p;used[p]=(t,now)
        if left==0:break
    return usd,left,used
def main(prospective=False):
    spec=json.loads((OUT/'SC15-SPLIT.json').read_text());cut=int(datetime.fromisoformat(spec['registered']).timestamp())//60
    frozen=cut
    if prospective:cut=int(time.time())//60
    terms=json.loads((STORE/'contratti.json').read_text())['assets'];acc=[];split=[];records=[]
    prev_cut=29933297
    db=sqlite3.connect((STORE/'l2.sqlite3').as_uri()+'?mode=ro',uri=True);db.execute('BEGIN')
    for asset in ('BTC','ETH'):
        q={slot:(rec,elapsed,json.loads(zlib.decompress(body))) for slot,rec,elapsed,body in db.execute('select slot,received,elapsed,book from sampling where asset=? and accepted=1 and slot<?',(asset,cut))}
        first=db.execute('select min(slot) from sampling where asset=?',(asset,)).fetchone()[0]
        events=list(db.execute('select signal,resolved,outcome from event where asset=? and signal<? order by signal',(asset,cut)))
        bounds=[('after_split_freeze',frozen+1)] if prospective else [('cumulative',first),('since_SW14',prev_cut)]
        unit=D(1).scaleb(-int(terms[asset]['lot_decimals']));lot=D(terms[asset]['ordermin']);mincost=D(terms[asset]['costmin'])
        for name,start in bounds:
            eligible=[(s,json.loads(o)) for s,done,o in events if s>=start and done and s+6<cut]
            all_events=sum(s>=start for s,_,_ in events)
            snaps=[(s,*q[s]) for s in sorted(q) if s>=start]
            spread_bp=[];buy_depth=[];sell_depth=[]
            for _,_,_,bk in snaps:
                bids,asks=levels(bk);spread_bp.append(float(20000*(asks[0][0]-bids[0][0])/(asks[0][0]+bids[0][0])))
                buy_depth.append(float(PART*sum(p*x for p,x,_ in asks)));sell_depth.append(float(PART*sum(p*x for p,x,_ in bids)))
            received=db.execute('select count(*) from sampling where asset=? and slot>=? and slot<?',(asset,start,cut)).fetchone()[0]
            for capital in [100,1000,10000]:
                pnl=[];lags=[];parts=Counter();skips=Counter();delta=[];split_net=[];paired_org=[];share=[]
                for s,old in eligible:
                    w=old.get('wallets',{}).get(str(capital),{})
                    if w.get('status')!='priced':
                        skips['unpriced_original']+=1;continue
                    ent=q[s+1][2];later=q[s+2][2];ex=q[s+6][2]
                    x=replay(ent,ex,capital,terms[asset]);assert x['status']=='priced'
                    for k in ['gross','spread','depth_impact','fees','net']:assert abs(x[k]-w[k])<1e-8
                    pnl.append(x['net']);lags.append(q[s+1][0]-q[s][0])
                    for k in ['gross','spread','depth_impact','fees']:parts[k]+=x[k]
                    qty=D(str(x['qty']));asks=levels(ent)[1];asks2=levels(later)[1];bids=levels(ex)[0]
                    cost,left,_=walk(asks,qty,unit);sale,left_s,_=walk(bids,qty,unit)
                    assert left==left_s==0 and abs(float(sale-cost-(sale+cost)*FEE)-x['net'])<1e-7
                    half=(qty/2).quantize(unit,rounding=ROUND_DOWN);rest=qty-half
                    one,left,used=walk(asks,half,unit);two,left2,_=walk(asks2,rest,unit,used)
                    if min(half,rest)<lot or min(one,two)<mincost:skips['child_minimum']+=1;continue
                    if left or left2:skips['child_depth']+=1;continue
                    if (one+two)*(1+FEE)>capital:skips['budget']+=1;continue
                    new=float(sale*(1-FEE)-(one+two)*(1+FEE))
                    split_net.append(new);paired_org.append(x['net']);delta.append(new-x['net']);share.append(x['qty'])
                acc.append(dict(asset=asset,sample=name,capital=capital,minutes=cut-start,received=received,accepted=len(snaps),signals=all_events,eligible_at_cut=len(eligible),priced=len(pnl),green=sum(v>0 for v in pnl),net=sum(pnl),avg_net=np.mean(pnl) if pnl else None,**parts,
                      signal_to_entry_median_s=np.median(lags) if lags else None,signal_to_entry_p95_s=np.quantile(lags,.95) if lags else None,
                      http_elapsed_p50_s=np.median([x[2] for x in snaps]) if snaps else None,spread_median_bp=np.median(spread_bp) if snaps else None,displayed_10pct_ask_median_usd=np.median(buy_depth) if snaps else None,displayed_10pct_bid_median_usd=np.median(sell_depth) if snaps else None))
                split.append(dict(asset=asset,sample=name,capital=capital,eligible=len(eligible),paired=len(delta),
                           skipped_minimum=skips['child_minimum'],skipped_budget=skips['budget'],skipped_depth=skips['child_depth'],unpriced_original=skips['unpriced_original'],
                           mean_original=np.mean(paired_org) if delta else None,mean_split=np.mean(split_net) if delta else None,mean_delta=np.mean(delta) if delta else None,
                           positive=sum(v>0 for v in split_net)))
    db.close()
    if prospective:
        out=CACHE/'future-receipts';out.mkdir(exist_ok=True)
        dest=out/('sc15-'+str(cut)+'.json')
        if not dest.exists():
            dest.write_text(json.dumps(dict(first_minute=frozen+1,end_exclusive=cut,original=acc,split=split),indent=2)+'\n')
        print(dest)
    else:
        table('scalp-book.csv',acc);table('SC15-risultati.csv',split)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--prospective',action='store_true')
    main(parser.parse_args().prospective)
