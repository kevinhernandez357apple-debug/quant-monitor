"""Prospective signal-only observation for the frozen ETH/USD H4 BREAK7 recipe."""
import argparse
import fcntl
import gzip
import hashlib
import inspect
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from lean.ciclo08.forward import fetch
from lean.ciclo08.swing_plan import OUT, HERE, sha
from lean.ciclo08.swing_rules import features
from lean.multi03.core import save

STEP = 4*3600
WINDOW = 180
WARM = 195
ENDPOINT = 'OHLC?pair=ETHUSD&interval=240'
STORE = Path.home()/'.local/share/quant-monitor/ciclo08/swing-forward'
SPEC = OUT/'prospettico-protocollo.json'
PUBLIC = OUT/'prospettico-ricevuta.json'

DDL = """
CREATE TABLE IF NOT EXISTS metadata (spec TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS receipt (n INTEGER PRIMARY KEY, requested REAL NOT NULL,
 received REAL NOT NULL, remote_sha TEXT, digest TEXT UNIQUE NOT NULL,
 status TEXT NOT NULL, reason TEXT, bars INTEGER, last_close INTEGER, body BLOB);
CREATE TABLE IF NOT EXISTS bars (slot INTEGER PRIMARY KEY, close REAL NOT NULL,
 first_seen INTEGER NOT NULL REFERENCES receipt(n));
CREATE TABLE IF NOT EXISTS observation (slot INTEGER PRIMARY KEY, observed REAL NOT NULL,
 receipt INTEGER NOT NULL REFERENCES receipt(n), status TEXT NOT NULL, action TEXT,
 entry_slot INTEGER, entry_seen REAL, target_days REAL, receipt_days REAL, reason TEXT);
"""


def stamp(t):return datetime.fromtimestamp(t,timezone.utc).isoformat() if t is not None else None
def as_json(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()


def freeze():
    spec=dict(id='SWING08-ETH-H4-BREAK7-OBS-v1',freeze_utc=stamp(time.time()),stage='post-selection on the published 08 historical sample',
        model='ETHUSD spot Kraken BREAK7 H4, target 0/1; no orders, fills, cash account, prices of execution, NAV or P&L in this observational study.',
        research_sha=sha(OUT/'prereg.json'),historical_recalculation_sha=sha(OUT/'minimi-ricevuta.json'),
        source_sha=sha(Path(__file__)),rule_sha=sha(HERE/'swing_rules.py'),collector_sha=digest(inspect.getsource(fetch).encode()),
        pair='XETHZUSD',endpoint='https://api.kraken.com/0/public/'+ENDPOINT,interval_seconds=STEP,max_seconds_after_boundary=WINDOW,
        data='Public OHLC collector. First 195 exact consecutive completed positive-volume H4 bars are context, last live bar ignored. Raw HTTP response SHA and compressed decoded body private. Stop if prior observed close changes or if timestamps/quality violate protocol.',
        signal='Enter only on first close above previous 120 closes when preceding close did not also break out. Exit at 7 days target age, or after at least one day if prior close under previous 30 closes. No entry on the same boundary as an exit. Target clock measured on UTC boundary; actual first receipt also recorded separately.',
        chronology='New inception flat. First eligible decision at first H4 boundary strictly later than freeze. For each boundary record at most one first valid receipt within 180s after close; retries may fill same interval. No historical decision backfill. Mark any missed boundary as a gap. If the state was long, the path becomes unresolved and the first newly observed segment starts flat.',
        revisions='Keep the first observed historical close, never revise a prior receipt. If the current 195-bar window conflicts with an already recorded close, do not make a decision. If the window is not restored, gaps persist until data reconcile or the affected bar leaves the window.',
        publication='Only counts, coverage, hash, observation dates and outstanding target. Raw local SQLite rows INSERT only. Immutable simulated observations; future edits start their own protocol.',
        cadence='At service activation plus 10s after minutes 00,01,02,03 of every UTC H4 boundary. 03:10 seals a missed boundary. No return is published.')
    data=json.dumps(spec,ensure_ascii=False,indent=2)+'\n'
    with SPEC.open('x') as f:f.write(data)


def initialize(db,spec_hash):
    db.execute('PRAGMA foreign_keys=ON');db.executescript(DDL)
    for table in ('metadata','receipt','bars','observation'):
        for verb in ('UPDATE','DELETE'):
            db.execute(f"CREATE TRIGGER IF NOT EXISTS no_{verb}_{table} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'append-only'); END")
    values=list(db.execute('SELECT spec FROM metadata'))
    if not values:db.execute('INSERT INTO metadata VALUES (?)',(spec_hash,))
    elif values!=[(spec_hash,)]:raise ValueError('Private observer bound to another protocol')


def validate(data,now):
    rows=data['XETHZUSD'];slot=int(now)//STEP*STEP
    if len(rows)<WARM+1 or int(rows[-1][0])!=slot or int(rows[-2][0])+STEP!=slot:
        raise ValueError('stale response or missing current/closed boundary')
    tape=np.array([[int(r[0]),float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[6])] for r in rows[-WARM-1:-1]])
    if not np.isfinite(tape).all() or np.any(tape[:,0]%STEP) or np.any(np.diff(tape[:,0])!=STEP):
        raise ValueError('invalid timestamp, gap or non-finite H4 bars')
    if (np.any(tape[:,1:]<=0) or np.any(tape[:,2]<tape[:,[1,4]].max(axis=1)) or np.any(tape[:,3]>tape[:,[1,4]].min(axis=1))
            or np.any([int(r[7])<=0 for r in rows[-WARM-1:-1]])):
        raise ValueError('no trades or invalid OHLC')
    return tape


def evaluate(tape):
    c=tape[:,4]
    breakout=c[-1]>max(c[-121:-1]);prior=c[-2]>max(c[-122:-2])
    entry=bool(breakout and not prior);exit_=bool(c[-1]<min(c[-31:-1]))
    original=features(tape,'H4')['BREAK']
    if (entry,exit_)!=(bool(original[0][-1]),bool(original[1][-1])):
        raise AssertionError('Native signal disagrees with direct close interpretation')
    return entry,exit_


def advance(db,first,slot,seen,n,flags,reason):
    last=db.execute('SELECT slot,status,entry_slot,entry_seen FROM observation ORDER BY slot DESC LIMIT 1').fetchone()
    due=last[0]+STEP if last else first
    if due>slot:return
    entry,entry_seen=(last[2],last[3]) if last else (None,None)
    while due<slot or (due==slot and seen-slot>WINDOW):
        detail='missed confirmation; prior open episode unresolved' if entry is not None else 'no timely validated live receipt'
        db.execute('INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)',(due,seen,n,'gap',None,None,None,None,None,detail))
        entry=entry_seen=None;due+=STEP
    if due!=slot or flags is None or seen<slot:return
    enter,leave=flags
    age=(slot-entry)/86400 if entry is not None else None
    elapsed=(seen-entry_seen)/86400 if entry_seen is not None else None
    if entry is not None and (age>=7 or (age>=1 and leave)):
        action='exit';entry=entry_seen=None
    elif entry is None and enter:
        action='enter';entry=slot;entry_seen=seen
    else:action='hold_long' if entry is not None else 'hold_cash'
    db.execute('INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)',(slot,seen,n,'accepted',action,entry,entry_seen,age,elapsed,reason))


def observe(db,spec):
    started=time.time();raw_sha=None;body=None;tape=None;flags=None;reason=None;status='rejected'
    try:
        result,raw_sha=fetch(ENDPOINT);received=time.time();body=as_json(result)
        if received-started>15 or received<started:raise ValueError('clock jitter or slow response')
        tape=validate(result,received)
        old=dict(db.execute('SELECT slot,close FROM bars WHERE slot>=? AND slot<=?',(int(tape[0,0]),int(tape[-1,0]))))
        revisions=[int(t) for t,p in tape[:,[0,4]] if int(t) in old and abs(p-old[int(t)])>1e-9]
        if revisions:raise ValueError('previously received close differs '+','.join(map(str,revisions[:4])))
        flags=evaluate(tape);status='accepted'
    except Exception as err:
        received=time.time();reason=f'{type(err).__name__}: {str(err)[:220]}'
    slot=int(received)//STEP*STEP;first=(int(datetime.fromisoformat(spec['freeze_utc']).timestamp())//STEP+1)*STEP
    prev=db.execute('SELECT n,digest FROM receipt ORDER BY n DESC LIMIT 1').fetchone()
    n,chain=(prev[0]+1,prev[1]) if prev else (1,sha(SPEC))
    count=len(tape) if tape is not None else 0;last=int(tape[-1,0])+STEP if count else None
    chain=digest(as_json([chain,n,started,received,status,raw_sha,digest(body) if body else None,reason,count,last]))
    db.execute('INSERT INTO receipt VALUES (?,?,?,?,?,?,?,?,?,?)',
               (n,started,received,raw_sha,chain,status,reason,count,last,gzip.compress(body,mtime=0) if body else None))
    if status=='accepted':
        db.executemany('INSERT OR IGNORE INTO bars VALUES (?,?,?)',((int(row[0]),row[4],n) for row in tape))
    advance(db,first,slot,received,n,flags,reason)
    return n,status


def summary(db,spec):
    rec=db.execute('SELECT n,requested,received,remote_sha,digest,status,reason,bars,last_close FROM receipt ORDER BY n DESC LIMIT 1').fetchone()
    first=(int(datetime.fromisoformat(spec['freeze_utc']).timestamp())//STEP+1)*STEP
    ob=db.execute('SELECT slot,status,entry_slot,entry_seen FROM observation ORDER BY slot DESC LIMIT 1').fetchone()
    count=dict(db.execute('SELECT status,count(*) FROM receipt GROUP BY status'))
    decisions=dict(db.execute("SELECT coalesce(action,status),count(*) FROM observation GROUP BY coalesce(action,status)"))
    due=db.execute('SELECT COUNT(*) FROM observation').fetchone()[0];gaps=decisions.get('gap',0)
    save(PUBLIC,dict(asof_utc=stamp(time.time()),protocol_sha=sha(SPEC),freeze=spec['freeze_utc'],scope='frozen signal targets only',
        first_eligible_close_utc=stamp(first),next_due_close_utc=stamp(ob[0]+STEP if ob else first),
        receipt_counts=count,first_receipt_utc=stamp(db.execute('SELECT min(received) FROM receipt').fetchone()[0]),
        last_receipt=dict(sequence=rec[0],requested_utc=stamp(rec[1]),received_utc=stamp(rec[2]),http_sha256=rec[3],chain_sha256=rec[4],status=rec[5],reason=rec[6],
                          warm_closed_bars=rec[7],latest_observed_h4_close_utc=stamp(rec[8])) if rec else None,
        scheduled_boundaries_finalized=due,accepted_boundaries=due-gaps,coverage=(due-gaps)/due if due else None,
        target_actions=decisions,gaps=gaps,unresolved_long_episodes=db.execute("select count(*) from observation where reason like '%open episode unresolved%'").fetchone()[0],
        open_target=bool(ob and ob[2] is not None),completed_target_episodes=decisions.get('exit',0),
        realized_fills=None,performance=None,reason='Prices and durations of target signals only. No trade fill or account execution model is activated.'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['freeze','observe','snapshot']);a=parser.parse_args().action
    if a=='freeze':return freeze()
    os.umask(0o077);STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
    spec=json.loads(SPEC.read_text())
    if (spec['source_sha']!=sha(Path(__file__)) or spec['rule_sha']!=sha(HERE/'swing_rules.py') or
        spec['collector_sha']!=digest(inspect.getsource(fetch).encode())):raise ValueError('Frozen observer code drift')
    with (STORE/'run.lock').open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with sqlite3.connect(STORE/'receipts.sqlite',timeout=10) as db:
            initialize(db,sha(SPEC))
            if a=='observe':
                n,status=observe(db,spec);print(f'receipt {n}: {status}',flush=True)
            else:summary(db,spec)
if __name__=='__main__':main()
