"""Observe frozen ETH spot rules. Paper fills use locally received, recent Kraken quotes."""
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import json
import math
import sqlite3
from urllib.parse import urlencode
from urllib.request import urlopen
from pathlib import Path
import numpy as np
from lean.swing05.engine import create_signals
from lean.swing05.inputs import load_market
from lean.multi03.core import save, sha

PUBLIC=Path(__file__).resolve().parents[2]/'risultati/CICLO-05'
LOCAL=Path.home()/'.local/share/quant-monitor/campagna05/forward'
DAY=86400

def now():return datetime.now(timezone.utc)

def get(endpoint, args):
    url='https://api.kraken.com/0/public/'+endpoint+'?'+urlencode(args)
    with urlopen(url,timeout=15) as reply:raw=reply.read()
    stamp=now()
    data=json.loads(raw)
    if data['error']:raise ValueError(data['error'])
    digest=hashlib.sha256(raw).hexdigest()
    path=LOCAL/'raw'/(digest+'.gz')
    if not path.exists():path.write_bytes(gzip.compress(raw,mtime=0))
    return stamp,digest,data['result']['XETHZUSD']

def run():
    (LOCAL/'raw').mkdir(parents=True,exist_ok=True,mode=0o700)
    plan=PUBLIC/'prospettico.json';design=json.loads(plan.read_bytes());sig=sha(plan)
    checked=now()
    with sqlite3.connect(LOCAL/'osservazioni.sqlite3',timeout=20) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS bar_versions(day INTEGER, seen TEXT, shape TEXT, digest TEXT,PRIMARY KEY(day,shape));
        CREATE TABLE IF NOT EXISTS targets(rule TEXT, day INTEGER, eligible INTEGER, received TEXT, weight REAL, previous_volume REAL, protocol TEXT, PRIMARY KEY(rule,day));
        CREATE TABLE IF NOT EXISTS accounts(rule TEXT,cost TEXT,monthly INTEGER,cash REAL,qty REAL,requested REAL,waiting INTEGER,month TEXT,contributed REAL,units REAL,PRIMARY KEY(rule,cost,monthly));
        CREATE TABLE IF NOT EXISTS samples(rule TEXT,cost TEXT,monthly INTEGER,observed TEXT,price REAL,nav REAL,unit_nav REAL,flow REAL,qty_delta REAL,fee REAL,quote_sha TEXT,PRIMARY KEY(rule,cost,monthly,observed));
        """)
        if any(p!=sig for (p,) in db.execute('select distinct protocol from targets')):raise ValueError('Forward version changed')
        base,_=load_market('ETH','D1')
        seed_day=int(base[-1,0])//DAY
        stored=db.execute('select max(day) from bar_versions').fetchone()[0]
        since=(max(seed_day,stored or seed_day)-2)*DAY
        received,rawhash,rawbars=get('OHLC',{'pair':'ETHUSD','interval':1440,'since':since})
        daynow=int(received.timestamp())//DAY
        for row in rawbars:
            day=int(row[0])//DAY
            if day>=daynow or float(row[6])<=0 or int(row[7])<=0:continue
            shape=json.dumps([int(row[0]),*map(float,row[1:5]),float(row[6])])
            db.execute('insert or ignore into bar_versions values(?,?,?,?)',(day,received.isoformat(),shape,rawhash))
        series={int(b[0])//DAY:list(b) for b in base}
        for day,shape in db.execute('select day,shape from bar_versions order by seen,day'):
            if day>int(base[-1,0])//DAY:series[day]=json.loads(shape)
        last=max(series)
        if last!=daynow-1 or any(d not in series for d in range(seed_day+1,last+1)):
            raise ValueError('Missing market days after the frozen price archive')
        bars=np.array([series[k] for k in sorted(series)]); signals=create_signals(bars)
        for rule in design['rules']:
            db.execute('insert or ignore into targets values(?,?,?,?,?,?,?)',(rule,last,max(last+2,daynow+1),received.isoformat(),float(signals[rule][-1]),float(bars[-1,5]),sig))
        db.commit()
        seen,qhash,q=get('Depth',{'pair':'ETHUSD','count':1})
        a,b=q['asks'][0],q['bids'][0]
        ask,bid=float(a[0]),float(b[0])
        sizes={1:float(a[1]),-1:float(b[1])}
        age=max(seen.timestamp()-float(a[2]),seen.timestamp()-float(b[2]))
        quote_ok=0<bid<=ask and min(sizes.values())>0 and age<=60 and min(seen.timestamp()-float(side[2]) for side in (a,b))>=-2
        acted=0
        if quote_ok:
            for rule in design['rules']:
                target=db.execute('select weight,previous_volume from targets where rule=? and eligible<=? and received<? order by day desc limit 1',(rule,int(seen.timestamp())//DAY,seen.isoformat())).fetchone()
                if not target:continue
                weight,volume=target
                for label,fee,impact in [('base',.004,.001),('stress',.008,.0025)]:
                    for monthly in (0,500):
                        ident=(rule,label,monthly);month=seen.strftime('%Y-%m')
                        acct=db.execute('select cash,qty,requested,waiting,month,contributed,units from accounts where rule=? and cost=? and monthly=?',ident).fetchone()
                        cash,qty,prior,waiting,prev_month,paid,shares=acct or (10000.,0.,-1.,1,month,10000.,10000.)
                        # If a poll was missed, inject each elapsed month's cash when we next observe the market.
                        y,m=map(int,prev_month.split('-'))
                        flow=monthly*((seen.year-y)*12+seen.month-m)
                        sell=bid*(1-impact);buy=ask*(1+impact)
                        nav_before=cash+qty*sell*(1-fee)
                        if flow:
                            shares*=1+flow/nav_before
                            cash+=flow;paid+=flow
                        delta=charge=0.
                        if waiting or flow or prior!=weight:
                            ref=buy if weight*(cash+qty*buy)>qty*buy else sell
                            side=1 if weight*(cash+qty*ref)>qty*ref else -1
                            ideal=(weight*(cash+qty*ref)-qty*ref)/(ref*(1+side*weight*fee))
                            available=min(abs(ideal),.01*volume,sizes[side],cash/(ref*(1+fee)) if side>0 else qty)
                            amount=math.floor(available*1e8)/1e8
                            waiting=int(abs(ideal)-amount>=.01)
                            if amount>=.01:
                                delta=side*amount;charge=amount*ref*fee
                                cash-=delta*ref+charge;qty+=delta;acted+=1
                        nav=cash+qty*sell*(1-fee)
                        db.execute('insert or replace into accounts values(?,?,?,?,?,?,?,?,?,?)',(*ident,cash,qty,weight,waiting,month,paid,shares))
                        db.execute('insert into samples values(?,?,?,?,?,?,?,?,?,?,?)',(*ident,seen.isoformat(),bid,nav,nav/shares,flow,delta,charge,qhash))
        accounts=[dict(rule=r,cost=c,monthly=m,contributed=v,unit_nav=x) for r,c,m,v,x in db.execute('select a.rule,a.cost,a.monthly,a.contributed,(select s.unit_nav from samples s where (s.rule,s.cost,s.monthly)=(a.rule,a.cost,a.monthly) order by observed desc limit 1) from accounts a')]
        counts={n:db.execute('select count(*) from '+n).fetchone()[0] for n in ('bar_versions','targets','samples','accounts')}
        db.commit()
        save(LOCAL/'status.json',dict(protocol=sig,utc=seen.isoformat(),latest_closed_day=datetime.fromtimestamp(last*DAY,timezone.utc).date().isoformat(),observed_bid=bid,observed_ask=ask,quote_age_s=age,quote_eligible=quote_ok,market_data_sha=rawhash,book_sha=qhash,counts=counts,paper_fills_this_poll=acted,books=accounts))

if __name__=='__main__':run()
