"""One-minute public order book feasibility experiment. All observed orders are hypothetical."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from hashlib import sha256
import json
import os
from pathlib import Path
from contextlib import closing
import sqlite3
import time
from urllib.request import Request, urlopen
import zlib

from lean.multi03.core import save,sha

ROOT=Path(__file__).resolve().parents[2]
SPEC=ROOT/'risultati/CICLO-08/FORWARD/protocollo.json'
STORE=Path.home()/'.local/share/quant-monitor/ciclo08/book'
ASSETS={'BTC':'XBTUSD','ETH':'ETHUSD'}
CAPITAL=(100,1000,10000)
FEE=Decimal('.008')
PART=Decimal('.10')
SCHEMA="""
create table if not exists sampling(asset text, slot integer, received real, elapsed real,
   accepted integer, reason text, hash text, book blob, primary key(asset,slot));
create table if not exists event(asset text, signal integer, resolved integer, outcome text,
   primary key(asset,signal));
create table if not exists meta(key text primary key, value text);
"""


def fetch(path):
    req=Request('https://api.kraken.com/0/public/'+path,headers={'User-Agent':'QuantMonitorResearch/8'})
    with urlopen(req,timeout=6) as body:raw=body.read()
    obj=json.loads(raw)
    if obj['error']:raise ValueError('market-data error')
    return obj['result'],sha256(raw).hexdigest()


def minimums():
    p=STORE/'contratti.json'
    if not p.exists():
        pairs,h=fetch('AssetPairs?pair=XBTUSD,ETHUSD')
        by_name={v['altname']:v for v in pairs.values()}
        data={k:{field:by_name[v][field] for field in ('ordermin','costmin','lot_decimals')} for k,v in ASSETS.items()}
        save(p,{'source_sha':h,'observed':datetime.now(timezone.utc).isoformat(),'assets':data})
    return json.loads(p.read_bytes())['assets']


def levels(book):
    return [[(Decimal(p),Decimal(q),int(t)) for p,q,t in book[s]] for s in ('bids','asks')]


def verified(raw,stamp):
    book=next(iter(raw.values()))
    bids,asks=levels(book)
    if not bids or not asks or bids[0][0]>=asks[0][0]:raise ValueError('crossed')
    for side,reverse in [(bids,True),(asks,False)]:
        if min(v for p,q,t in side for v in (p,q))<=0 or [p for p,_,_ in side]!=sorted(set(x[0] for x in side),reverse=reverse):
            raise ValueError('invalid quotes')
        if not -2<=stamp-side[0][2]<=60:raise ValueError('stale top')
    return book


def replay(entry,exit_,initial,contract):
    b0,a0=levels(entry);b1,a1=levels(exit_)
    mid0=(b0[0][0]+a0[0][0])/2;mid1=(b1[0][0]+a1[0][0])/2
    unit=Decimal(1).scaleb(-int(contract['lot_decimals']))
    budget=Decimal(initial)/(1+FEE);qty=spent=Decimal(0)
    for p,q,_ in a0:
        bought=min(budget/p,PART*q).quantize(unit,rounding=ROUND_DOWN)
        qty+=bought;spent+=bought*p;budget-=bought*p
    if qty<Decimal(contract['ordermin']) or spent<Decimal(contract['costmin']):return {'status':'below_minimum'}
    left=qty;sale=Decimal(0)
    for p,q,_ in b1:
        sold=min(left,PART*q).quantize(unit,rounding=ROUND_DOWN)
        sale+=sold*p;left-=sold
        if not left:break
    if left or sale<Decimal(contract['costmin']):return {'status':'exit_depth_or_minimum'}
    fee=(spent+sale)*FEE
    spread=qty*((a0[0][0]-mid0)+(mid1-b1[0][0]))
    impact=spent-qty*a0[0][0]+qty*b1[0][0]-sale
    gross=qty*(mid1-mid0);net=sale-spent-fee
    if abs(gross-spread-impact-fee-net)>Decimal('0.0000001'):raise ArithmeticError('P&L attribution')
    return dict(status='priced',net=float(net),gross=float(gross),fees=float(fee),spread=float(spread),
        depth_impact=float(impact),qty=float(qty),fraction_used=float(spent*(1+FEE)/Decimal(initial)),
        clipped=bool(budget>=unit*a0[0][0]))


def sample(db,asset,slot):
    if db.execute('select 1 from sampling where asset=? and slot=?',(asset,slot)).fetchone():return
    tic=time.monotonic();h='';book=None;accepted=0;reason=None
    try:
        data,h=fetch('Depth?pair='+ASSETS[asset]+'&count=25')
        stamp=time.time()
        if time.monotonic()-tic>5 or int(stamp)//60!=slot or stamp%60>30:raise ValueError('late capture')
        book=verified(data,stamp);accepted=1
    except (OSError,ValueError,KeyError,IndexError) as err:
        stamp=time.time();reason=str(err)[:80]
    payload=zlib.compress(json.dumps(book,separators=(',',':')).encode()) if book else None
    db.execute('insert or ignore into sampling values(?,?,?,?,?,?,?,?)',
               (asset,slot,stamp,time.monotonic()-tic,accepted,reason,h,payload))


def advance(db,asset,slot,contract,allow_signal=True):
    pending=db.execute('select signal from event where asset=? and resolved=0 and signal+6<=? order by signal',(asset,slot)).fetchall()
    for (signal,) in pending:
        rows=db.execute('select slot,book from sampling where asset=? and accepted=1 and slot between ? and ? order by slot',
                        (asset,signal+1,signal+6)).fetchall()
        if len(rows)!=6:out={'status':'unpriced_missing_slot'}
        else:
            buy,sell=[json.loads(zlib.decompress(rows[i][1])) for i in (0,-1)]
            out={'status':'complete','wallets':{n:replay(buy,sell,n,contract) for n in CAPITAL}}
        db.execute('update event set resolved=1,outcome=? where asset=? and signal=?',(json.dumps(out),asset,signal))
    if not allow_signal:return
    row=db.execute('select book from sampling where asset=? and slot=? and accepted=1',(asset,slot)).fetchone()
    if not row:return
    latest=db.execute('select max(signal) from event where asset=?',(asset,)).fetchone()[0]
    if latest is not None and slot<=latest+6:return
    b,a=levels(json.loads(zlib.decompress(row[0])));q0,q1=b[0][1],a[0][1]
    if (q0-q1)/(q0+q1)>=Decimal('.60'):db.execute('insert into event values(?,?,0,null)',(asset,slot))


def run():
    STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=STORE/'l2.sqlite3';spec=json.loads(SPEC.read_bytes())
    first=int(datetime.fromisoformat(spec['registered_utc']).timestamp())//60+1;end=first+28*1440
    now=int(time.time())//60
    if now<first:return
    if path.exists() and path.stat().st_size>=500*1024**2:
        save(STORE/'status.json',{'state':'storage_budget','max_mib':500});return
    terms=minimums()
    with closing(sqlite3.connect(path,timeout=3)) as db, db:
        db.executescript(SCHEMA)
        db.execute('insert or ignore into meta values(?,?)',('protocol',sha(SPEC)))
        if db.execute("select value from meta where key='protocol'").fetchone()[0]!=sha(SPEC):raise ValueError('Protocol drift')
        for asset in ASSETS:
            if now<end:sample(db,asset,now)
            advance(db,asset,min(now,end-1),terms[asset],allow_signal=now<end)
            if now>=end:
                db.execute('update event set resolved=1,outcome=? where asset=? and resolved=0',
                           (json.dumps({'status':'end_of_window'}),asset))
        count=db.execute('select asset,count(*),sum(accepted) from sampling group by asset').fetchall()
        overview={}
        for asset in ASSETS:
            obs=next(((n,ok) for a,n,ok in count if a==asset),(0,0))
            resolved=[json.loads(s) for s, in db.execute('select outcome from event where asset=? and resolved=1',(asset,))]
            pending=db.execute('select count(*) from event where asset=? and resolved=0',(asset,)).fetchone()[0]
            event_days=[(s//1440,json.loads(o)) for s,o in db.execute('select signal,outcome from event where asset=? and resolved=1',(asset,))]
            cash={}
            for n in CAPITAL:
                trades=[e['wallets'][str(n)] for e in resolved if e['status']=='complete']
                good=[v for v in trades if v['status']=='priced']
                dated=len({day for day,e in event_days if e['status']=='complete' and e['wallets'][str(n)]['status']=='priced'})
                cash[n]=dict(priced=len(good),mean_net_usd=sum(v['net'] for v in good)/len(good) if good else None,
                    clipped=sum(v['clipped'] for v in good),depth_or_minimum=len(trades)-len(good),
                    descriptive_gate=bool(dated>=14 and len(good)>=200))
            expected=max(0,min(now,end-1)-first+1)
            overview[asset]=dict(expected=expected,received=obs[0],usable=obs[1],missed=expected-obs[0],
              pending=pending,unpriced=sum(x['status']!='complete' for x in resolved),resolved=len(resolved),independent_notionals=cash)
        save(STORE/'status.json',dict(protocol=sha(SPEC),state='ended' if now>=end else 'collecting',
            observed_utc=datetime.now(timezone.utc).isoformat(),start_slot=first,end_exclusive=end,broker_orders=0,assets=overview))


if __name__=='__main__':run()
