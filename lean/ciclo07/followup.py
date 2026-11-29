"""Prospective spread-crossing diagnostic, driven only by the existing public depth recorder."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import statistics
from lean.ciclo06 import depth
from lean.multi03.core import save, sha

ROOT=Path(__file__).resolve().parents[2]
PLAN=ROOT/'risultati/CICLO-07/LOTTO-SUCCESSIVO/protocollo.json'
LOCAL=depth.STORE.parent.parent/'campagna07/seguito'


def price(levels, quantity):
    left=quantity
    total=0.
    for p,v,*_ in levels:
        used=min(left,float(v))
        total+=float(p)*used
        left-=used
        if left<1e-10:return total
    return None


def fill_cost(asks, bids, budget, fee, extra):
    # Buy what the cash budget supports at all displayed offer levels, then sell that exact quantity.
    left=budget/(1+fee)/(1+extra)
    acquired=0.
    for p,v,*_ in asks:
        p,v=float(p),float(v)
        take=min(v,left/p);acquired+=take;left-=take*p
        if left<1.e-8:break
    if left>1.e-8:return None
    sale=price(bids,acquired)
    return sale*(1-fee)*(1-extra)-budget if sale is not None else None


def evaluate(books, start, stop):
    mids={k:(float(b['bids'][0][0])+float(b['asks'][0][0]))/2 for k,b in books.items()}
    events=[];last=-5;opportunities=0
    for k in range(start+96,stop-2):
        if any(j not in mids for j in range(k-96,k+3)):continue
        past=[math.log(mids[j]/mids[j-1]) for j in range(k-20,k)]
        sigma=statistics.stdev(past)
        if sigma<=0 or mids[k]<=mids[k-96] or math.log(mids[k]/mids[k-1])> -sigma:continue
        opportunities+=1
        if k<=last+1:continue
        last=k
        events.append(dict(slot=k,mid_change=mids[k+2]/mids[k+1]-1,
            pnl={f'{cash}/{extra}':fill_cost(books[k+1]['asks'],books[k+2]['bids'],cash,.008,extra)
                 for cash in (5000,10000) for extra in (0,.001)}))
    return opportunities, events


def main():
    plan=json.loads(PLAN.read_bytes());now=datetime.now(timezone.utc)
    slot=lambda s:int(datetime.fromisoformat(s).timestamp())//900
    first,last=slot(plan['start']),slot(plan['end_exclusive'])
    LOCAL.mkdir(mode=0o700,parents=True,exist_ok=True)
    status=LOCAL/'status.json';final=LOCAL/'esito.json'
    if final.exists():
        if json.loads(final.read_bytes())['protocol']!=sha(PLAN):raise ValueError('Protocol changed')
        return
    with sqlite3.connect(f'file:{depth.STORE}/depth.sqlite3?mode=ro',uri=True) as db:
        records=db.execute('select slot,data,protocol from log where slot>=? and slot<? order by slot',(first,last)).fetchall()
    expected=sha(depth.SPEC);books={}
    valid=[]
    for k,row,h in records:
        if h!=expected:raise ValueError('Collector protocol mismatch')
        r=json.loads(row)
        if r.get('accepted'):valid.append((k,r))
    info=dict(id=plan['id'],protocol=sha(PLAN),input_protocol=expected,expected_total=last-first,
              valid=len(valid),received=len(records),state='collecting' if now.timestamp()>=first*900 else 'waiting_first_slot')
    if now.timestamp()<last*900:
        save(status,info);return
    for k,r in valid:
        blob=gzip.decompress((depth.STORE/'raw'/(r['sha256']+'.gz')).read_bytes())
        if hashlib.sha256(blob).hexdigest()!=r['sha256']:raise ValueError('Receipt digest')
        books[k]=json.loads(blob)['result']['XETHZUSD']
    opportunities,events=evaluate(books,first,last)
    def complete(e):return all(x is not None for x in e['pnl'].values())
    usable=[e for e in events if complete(e)]
    info.update(events=len(events),valid_complete=len(usable),eligible_signals=opportunities,state='insufficient_coverage')
    if len(valid)>=.85*(last-first) and len(usable)>=30:
        ms={k:statistics.mean(e['pnl'][k] for e in usable) for k in usable[0]['pnl']}
        info.update(mean_usd=ms,state='eligible_for_simulation' if min(ms.values())>0 else 'archive')
    save(final,{**info,'observations':events});save(status,info)


if __name__=='__main__':main()
