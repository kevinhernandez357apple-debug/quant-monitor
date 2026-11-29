"""Paired prospective M/Q EOD index books. Receipts from the existing ETF collector only."""
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
import sqlite3

from lean.ciclo05.forward_etf import NY, STORE as INBOX, SYMBOLS
from lean.multi03.core import save, sha
from lean.multiasset.data import equity

PUBLIC = Path(__file__).resolve().parents[2]/'risultati/CICLO-06/qqq'
PRIVATE = INBOX.parents[1]/'campagna06/qqq-forward'
START = date(2027,1,4)
STOP = date(2027,12,31)
# NYSE/Arca U.S. holiday calendar, 2027. Earlier date permits the first anchor.
HOLIDAYS = set('2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24'.split())
SCHEMA = """
create table if not exists anchor(day text primary key, utc text, target integer, inputs text);
create table if not exists book(day text primary key, accounts text, inputs text);
create table if not exists protocol(digest text primary key);
create table if not exists received(utc text primary key, status text);
"""


def next_session(day):
    day += timedelta(days=1)
    while day.weekday()>=5 or str(day) in HOLIDAYS:
        day += timedelta(days=1)
    return day


def mark(accounts, day, previous, locked, marks):
    first = day.month!=previous.month or day.year!=previous.year
    for rule in ['M','Q','QQQ','VT']:
        symbol = 'VT' if rule=='VT' else 'QQQ'
        price = float(marks[symbol][day])
        for label,bp,flat in [('base',.0003,1.),('stress',.0006,2.)]:
            for deposit in [0,500]:
                key = f'{rule}|{label}|{deposit}'
                initial = key not in accounts
                b = accounts.setdefault(key,dict(cash=10000.,qty=0.,paid=10000.,units=10000.,
                                                 nav=10000.,target=0,orders=0,fees=0.))
                if first:
                    flow = 0 if initial else deposit
                    b['units'] *= 1+flow/b['nav']
                    b['cash'] += flow
                    b['paid'] += flow
                    if rule in ('QQQ','VT'):
                        b['target']=1
                    elif rule=='M' or day.month in (1,4,7,10):
                        b['target']=locked
                    if b['target'] and b['cash']>flat:
                        principal = (b['cash']-flat)/(1+bp)
                        b['qty'] += principal/price
                        b['cash']=0.
                    elif not b['target'] and b['qty']*price>flat:
                        principal = b['qty']*price
                        b['cash']+=principal*(1-bp)-flat
                        b['qty']=0.
                    else:
                        principal=0.
                    if principal:
                        b['fees']+=principal*bp+flat
                        b['orders']+=1
                b['nav']=b['cash']+max(0.,b['qty']*price*(1-bp)-flat)
                b['unit_nav']=b['nav']/b['units']


def consume(db, marks, stamp, raw_receipt, hashes):
    dates = sorted(set.intersection(*(set(x) for x in marks.values())))
    dates=[d for d in dates if datetime.combine(d,time(16),NY)<=raw_receipt]
    if len(dates)<253:
        return {'state':'incomplete_history'}
    d=dates[-1]
    for series in marks.values():
        if [t for t in sorted(series) if dates[-253]<=t<=d] != dates[-253:]:
            return {'state':'calendar_mismatch'}
    l=dates[-253]
    target=int(marks['QQQ'][d]/marks['QQQ'][l] > marks['SPY'][d]/marks['SPY'][l])
    js=json.dumps(hashes,sort_keys=True)
    db.execute('insert or ignore into anchor values(?,?,?,?)',(str(d),stamp.isoformat(),target,js))
    prior=db.execute('select day,accounts from book order by day desc limit 1').fetchone()
    summary={'latest_common':str(d),'records_since_freeze':0 if not prior else
             db.execute('select count(*) from book').fetchone()[0],
             'last_valued':prior[0] if prior else None,'executable_fills':0}
    if d<START:return dict(summary,state='awaiting_2027-01-04')
    if d>STOP:return dict(summary,state='closed_review_due')
    last=date.fromisoformat(prior[0]) if prior else None
    expected=next_session(last) if last else START
    if d<expected:return dict(summary,state='awaiting_next_session')
    if d!=expected:return dict(summary,state='suspended_missing_session',expected=str(expected))
    # Use the actual early close time in staleness tests; admission always waits until 16:00.
    close_hour=13 if d==date(2027,11,26) else 16
    closing=datetime.combine(d,time(close_hour),NY)
    if (stamp-closing).total_seconds()>36*3600 or (stamp-raw_receipt).total_seconds()>36*3600:
        return dict(summary,state='suspended_stale')
    p=dates[-2]
    if p!=(last or date(2026,12,31)):
        return dict(summary,state='suspended_predecessor',previous=str(p))
    first=(p.year,p.month)!=(d.year,d.month)
    record=db.execute('select utc,target from anchor where day=?',(str(p),)).fetchone()
    if first and (not record or datetime.fromisoformat(record[0])>=datetime.combine(d,time(9,30),NY)):
        return dict(summary,state='suspended_no_prior_intention')
    accounts=json.loads(prior[1]) if prior else {}
    mark(accounts,d,p,record[1] if first else None,marks)
    db.execute('insert into book values(?,?,?)',(str(d),json.dumps(accounts),js))
    return dict(summary,state='paper_marked',records_since_freeze=summary['records_since_freeze']+1,
                last_valued=str(d),accounts=accounts)


def run():
    PRIVATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    raw=json.loads((INBOX/'status.json').read_bytes())
    original_stamp=datetime.fromisoformat(raw['received_utc'])
    now=datetime.now(timezone.utc)
    stamp=now.isoformat()
    spec=sha(PUBLIC/'protocollo.json')
    with sqlite3.connect(PRIVATE/'paired.sqlite3',timeout=5) as db:
        db.executescript(SCHEMA)
        db.execute('begin immediate')
        db.execute('insert or ignore into protocol values(?)',(spec,))
        if db.execute('select count(*) from protocol').fetchone()[0]!=1:
            raise ValueError('Changed preregistration')
        age=(now-original_stamp).total_seconds()
        if (not 0<=age<=36*3600 or not raw.get('latest_common_close') or
            any(k.startswith('suspended') or k=='missing_sources' for k in raw)):
            status={'state':'unavailable_or_stale_upstream','executable_fills':0}
        else:
            hashes={s:raw['sources'][s]['series']['sha256'] for s in SYMBOLS}
            marks={}
            for s,h in hashes.items():
                path=INBOX/'raw'/h
                if sha(path)!=h:raise ValueError('ETF raw input mismatch')
                marks[s]=equity(path.read_bytes(),s)
            status=consume(db,marks,now,original_stamp,hashes)
            status['input_sha256']=hashes
        status.update(protocol_sha256=spec,processed_utc=stamp,upstream_receipt=raw['received_utc'])
        db.execute('insert into received values(?,?)',(stamp,json.dumps(status)))
    save(PRIVATE/'status.json',status)
    print(json.dumps({k:v for k,v in status.items() if k not in ('accounts','input_sha256')}))


if __name__=='__main__': run()
