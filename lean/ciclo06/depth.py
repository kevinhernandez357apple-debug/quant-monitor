"""Observe displayed ETH book capacity on both sides; no brokerage/account API."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
from time import monotonic
from urllib.request import urlopen

import numpy as np
from lean.multi03.core import save, sha

SPEC=Path(__file__).resolve().parents[2]/'risultati/CICLO-06/profondita/protocollo.json'
STORE=Path.home()/'.local/share/quant-monitor/campagna06/eth-l2'


def walk(levels, desired, mid, offer):
    remaining=desired
    cash=0.
    for p,s,_ in levels:
        used=min(s,remaining)
        cash+=used*p;remaining-=used
        if remaining<=1e-10:break
    full=remaining<=1e-10
    filled=desired-remaining
    direction=1 if offer else -1
    avg=cash/filled
    return dict(fraction=filled/desired,full=full,
                price_cost_bp=direction*10000*(avg/mid-1) if full else None,
                beyond_best_bp=direction*10000*(avg/levels[0][0]-1) if full else None)


def capture(spec):
    then=monotonic()
    with urlopen(spec['endpoint'],timeout=8) as response:body=response.read()
    stamp=datetime.now(timezone.utc)
    latency=monotonic()-then
    h=hashlib.sha256(body).hexdigest()
    archive=STORE/'raw'/(h+'.gz')
    if not archive.exists():archive.write_bytes(gzip.compress(body,mtime=0))
    data=json.loads(body)
    if data['error']:raise ValueError('Kraken reported an error')
    both={side:[tuple(map(float,x)) for x in data['result']['XETHZUSD'][side]] for side in ('bids','asks')}
    for side,levels in both.items():
        values=[x[0] for x in levels]
        if (not all(np.isfinite(x).all() and min(x)>0 for x in levels)
                or sorted(set(values),reverse=side=='bids')!=values):
            raise ValueError('Malformed order book')
    bid,ask=both['bids'][0],both['asks'][0];mid=(bid[0]+ask[0])/2
    ages=[stamp.timestamp()-level[2] for level in (bid,ask)]
    valid=0<bid[0]<=ask[0] and min(ages)>=-2 and max(ages)<=60 and latency<=5
    out=dict(utc=stamp.isoformat(),sha256=h,latency_s=latency,top_age_s=ages,accepted=valid)
    if valid:
        out['halfspread_bp']=(ask[0]-bid[0])/(2*mid)*10000
        out['cases']={f'{s}/{usd}':walk(levels,usd/mid,mid,s=='asks') for s,levels in both.items()
                      for usd in spec['sizes_usd']}
    return out


def main():
    (STORE/'raw').mkdir(mode=0o700,parents=True,exist_ok=True)
    spec=json.loads(SPEC.read_bytes());digest=sha(SPEC)
    start=datetime.fromisoformat(spec['registered']);stop=datetime.fromisoformat(spec['stop_utc'])
    now=datetime.now(timezone.utc);slot=int(now.timestamp())//900
    with sqlite3.connect(STORE/'depth.sqlite3',timeout=5) as db:
        db.execute('create table if not exists log(slot integer primary key, data text, protocol text)')
        db.execute('begin immediate')
        if any(row[0]!=digest for row in db.execute('select distinct protocol from log')):
            raise ValueError('Pilot specification changed')
        if now<stop and not db.execute('select 1 from log where slot=?',(slot,)).fetchone():
            try:obs=capture(spec)
            except (OSError,KeyError,ValueError,IndexError) as exc:
                obs=dict(utc=datetime.now(timezone.utc).isoformat(),accepted=False,error=type(exc).__name__)
            db.execute('insert into log values(?,?,?)',(slot,json.dumps(obs),digest))
        values=[json.loads(d) for (d,) in db.execute('select data from log order by slot')]
    valid=[v for v in values if v['accepted']]
    total=(min(slot,(int(stop.timestamp())-1)//900)-int(start.timestamp())//900)+1
    result=dict(protocol=digest,state='collecting' if now<stop else 'ended',expected_slots=total,
                received_slots=len(values),valid_slots=len(valid),last=values[-1] if values else None,
                missing_slots=total-len(values),executable_fills=0)
    if now>=stop and valid:
        summary={}
        for case in valid[0]['cases']:
            rows=[v['cases'][case] for v in valid]
            filled=[v for v in rows if v['full']]
            summary[case]={'full_fraction':len(filled)/len(rows),**{k:list(np.percentile([r[k] for r in filled],[50,95])) if filled else None for k in ['price_cost_bp','beyond_best_bp']}}
        result.update(by_size=summary,coverage_sufficient=len(valid)>=.5*total)
    save(STORE/'status.json',result)


if __name__=='__main__':main()
