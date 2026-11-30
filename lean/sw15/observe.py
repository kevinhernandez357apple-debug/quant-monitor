"""Secondary research consumer of existing H4 and order-book receipts, never starts a collector."""
import hashlib
import gzip
import json
import sqlite3
import time
import zlib
import fcntl
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_DOWN
from urllib.request import urlopen
from .model import CACHE, DAY, epoch, np, TIERS, RATES
from pathlib import Path
import os
from lean.ciclo08.swing_forward import validate, evaluate

ROOT=Path.home()/'.local/share/quant-monitor'
START=epoch('2026-12-07');END=epoch('2027-03-08');STEP=14400
def stamp(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
def read_store(name):
    return sqlite3.connect((ROOT/name).as_uri()+'?mode=ro',uri=True)
def volumes(now):
    """First-observed closed Kraken M1 trade volumes. Versioned local archive, no second book."""
    folder=CACHE/'minute-volume';folder.mkdir(exist_ok=True)
    if now<END+12*3600:
        raw=urlopen('https://api.kraken.com/0/public/OHLC?pair=ETHUSD&interval=1',timeout=12).read()
        received=time.time();result=json.loads(raw)
        if result['error']:raise ValueError(result['error'])
        vals=result['result']['XETHZUSD']
        closed={int(x[0]):float(x[6]) for x in vals[:-1] if int(x[0])+60<=received}
        dest=folder/f'{int(received)}-{hashlib.sha256(raw).hexdigest()[:15]}.json'
        if not dest.exists():dest.write_text(json.dumps(dict(received=received,bars=closed)))
    result={}
    for file in sorted(folder.glob('*.json')):
        for t,v in json.loads(file.read_bytes())['bars'].items():
            result.setdefault(int(t),v)
    return result
def decision_stream(db,now):
    # The private receipt associates every signal with its actual first observation time.
    out=[];parent=None;entry=None;stop=None
    for slot,received,body,status in db.execute('select o.slot,o.observed,r.body,o.status from observation o left join receipt r on r.n=o.receipt where o.slot>=? and o.slot<? order by o.slot',(START,min(END,now+1))):
        if slot!=START+len(out)*STEP or status!='accepted' or not body:break
        bar=validate(json.loads(gzip.decompress(body)),received);c=bar[:,4]
        original,invalid=evaluate(bar);invite=False
        if parent is not None:
            if slot-parent>=7*DAY or (slot-parent>=DAY and invalid):parent=None
        elif original:
            parent=slot;invite=True
        if entry is not None:
            if c[-1]<=stop or c[-1]<c[-61:-1].min():
                entry=None
        elif invite:
            days=defaultdict(list)
            for x in bar:days[int(x[0])//DAY].append(x)
            daily=[np.array(v) for _,v in sorted(days.items()) if len(v)==6]
            if len(daily)<21:break
            daytr=[max(current[:,2].max()-current[:,3].min(),abs(current[:,2].max()-prev[-1,4]),abs(current[:,3].min()-prev[-1,4])) for prev,current in zip(daily,daily[1:])]
            stop=c[-1]-2*np.mean(daytr[-20:]);entry=slot
        out.append(dict(slot=slot,received=received,channel=int(entry is not None),parent=int(parent is not None),pac=1))
    return out

def paper(decisions,books,volume,name,stress):
    cash=D('10000');qty=D(0);basis=D(0);realized=D(0);fees=D(0);prev=None;fees30=[];closed=children=0
    pending=False;j=0;last_bid=None;vcount=0;eligible_since=None;high=D(10000);drawdown=D(0)
    model_rates=list(zip([D(str(x)) for x in TIERS],
                         [D(str(x)) for x in RATES]))
    for slot,received,book in books:
        ts=slot*60
        while j<len(decisions) and decisions[j]['received']<received:
            target=decisions[j][name]
            if target!=prev:pending=True;prev=target;eligible_since=received
            j+=1
        bid,ask=book['bids'],book['asks'];last_bid=D(bid[0][0])
        live_fee=max((v for v in model_rates if v[0]<=sum((x[1] for x in fees30 if x[0]>=ts-30*DAY),D(0))),key=lambda v:v[0])[1]
        marked=cash+qty*last_bid*(1-live_fee)
        high=max(high,marked);drawdown=max(drawdown,1-marked/high)
        if ts not in volume or ts-60 not in volume:continue
        vcount+=1
        if prev is None or not pending or (stress and received<eligible_since+55):continue
        cap=D('.001')*min(D(str(volume[ts])),D(str(volume[ts-60])))
        fees30=[v for v in fees30 if v[0]>=ts-30*DAY]
        nominal=sum((v[1] for v in fees30),D(0));rate=max((v for v in model_rates if v[0]<=nominal),key=lambda v:v[0])[1]
        spent=units=D(0);spread_extra=D('.0015') if stress else D(0)
        for price,size,_ in (ask if prev else bid):
            px=D(price)*(1+spread_extra if prev else 1-spread_extra)
            want=(cash/(1+rate)-spent)/px if prev else qty-units
            part=min(max(D(0),want),D(size)*D('.1'),max(D(0),cap-units)).quantize(D('.00000001'),rounding=ROUND_DOWN)
            units+=part;spent+=part*px
        if units<D('.002') or spent<D('.50'):continue
        fee=spent*rate;fees+=fee;fees30.append((ts,spent));children+=1
        if prev:
            basis=(basis*qty+spent+fee)/(qty+units);cash-=spent+fee;qty+=units
        else:
            cash+=spent-fee;realized+=spent-fee-basis*units;qty-=units
            if qty==0:closed+=1;basis=D(0);pending=False
        assert cash>=D('-0.000001') and qty>=0
        marked=cash+qty*last_bid*(1-rate);high=max(high,marked);drawdown=max(drawdown,1-marked/high)
    fee_end=max((v for v in model_rates if v[0]<=sum((x[1] for x in fees30 if x[0]>=((books[-1][0]*60 if books else 0)-30*DAY)),D(0))),key=lambda v:v[0])[1]
    marked_qty=qty*last_bid*(1-fee_end) if qty and last_bid else D(0)
    return dict(max_dd_on_available_book=float(drawdown),cash=float(cash),qty=float(qty),realized=float(realized),last_bid_mark_after_fee=float(cash+marked_qty),fees=float(fees),simulated_children=children,closed=closed,joint_minutes=vcount)
def run(now):
    now=int(now);vols=volumes(now);s=read_store('ciclo08/swing-forward/receipts.sqlite')
    ds=decision_stream(s,now);s.close()
    book=read_store('ciclo08/book/l2.sqlite3')
    books=[(k,r,json.loads(zlib.decompress(b))) for k,r,b in book.execute('select slot,received,book from sampling where asset="ETH" and accepted=1 and slot>=? and slot<? order by slot',(START//60,min(now,END)//60))]
    book.close()
    # Stop at the first missing H4 decision, keeping the unobservable suffix explicit.
    path=[b for b in books if ds and b[0]*60<ds[-1]['slot']+STEP]
    expected=max(0,(min(now,END)-START)//60);joint=sum(k*60 in vols and k*60-60 in vols for k,_,_ in path)
    btc_path=ROOT/'ciclo07/forward-crypto/tiers-latest.json';btc=json.loads(btc_path.read_bytes())['assets']['BTC']['last']
    report=dict(asof=stamp(now),start=stamp(START),end_exclusive=stamp(END),state='upcoming' if now<START else 'ended' if now>=END else 'collecting',
                elapsed_minutes=expected,eligible_h4_decisions=len(ds),joint_minutes=joint,coverage=joint/expected if expected else None,
                archived_m1_volume_rows=len(vols),first_seen_decisions=ds,accounts={},
                btc_existing={k:btc.get(k) for k in ('source_slot','quote_received','signal','signal_locked_at','target','missed_daily_slots','broker_fills','state')},
                btc_simulated_account={k:btc['funds']['MOM12'][k] for k in ('cash','qty','orders','fees')})
    if expected:
        report['accounts']={f'{n}-{stress}':paper(ds,path,vols,n,stress) for n in ('channel','parent','pac') for stress in [False,True]}
    report['vt_status']='unavailable before start' if now<START else 'same-period VT reference and dividend reconciliation due at weekly review; promotion remains gated'
    report['coverage_gate']=bool(now>=END and expected and joint/expected>=.95)
    report['promotion']='insufficient observations' if not report['coverage_gate'] else 'requires 20 cycles, risk, benchmark and independent verification'
    private=CACHE/'future-receipts';private.mkdir(exist_ok=True)
    p=private/(str(now)+'.json')
    if not p.exists():p.write_text(json.dumps(report,indent=2)+'\n')
    return report
if __name__=='__main__':
    os.umask(0o077)
    with (CACHE/'observer.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        print(json.dumps(run(time.time()),ensure_ascii=False))
