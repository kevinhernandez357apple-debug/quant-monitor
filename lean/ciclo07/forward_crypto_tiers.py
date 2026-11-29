"""Consume the existing received D1/Depth journal. Four distinct volume-tier paper wallets."""
from bisect import bisect_right
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import gzip
import json
import math
import os
import sqlite3

from lean.ciclo07.forward_crypto import DAY, IMPACT, NAMES, PRIVATE, PUBLIC, orderbook, utc
from lean.multi03.core import save, sha

SCHEMA = """
create table if not exists observations(asset text, slot integer, original_depth text, payload text,
                                         primary key(asset,slot));
create table if not exists protocol(hash text primary key);
create table if not exists attempts(received text primary key,status text);
"""


def taker(volume, schedule):
    thresholds = [threshold for threshold, _ in schedule]
    return schedule[bisect_right(thresholds, volume)-1][1]


def mark(prior, target, stamp, book, minimum, schedule):
    bids, asks = book
    mid = (bids[0][0]+asks[0][0])/2.
    prior = prior or dict(cash=10000., qty=0., target=None, partial=False,
                          volume_window=[], fees=0., impact=0., orders=0, turnover=0.)
    # Same-time replays are excluded by the unique observation key. The order
    # spanning multiple displayed levels receives one rate, decided before sizing.
    retained = [[ts, amount] for ts, amount in prior['volume_window'] if stamp-30*DAY <= ts < stamp]
    previous_volume = sum(v for _, v in retained)
    rate = taker(previous_volume, schedule)
    cash, qty = prior['cash'], prior['qty']
    fill = gross = drag = 0.
    partial = False
    if target != prior['target'] or prior['partial']:
        delta = (cash+qty*mid)*target/mid-qty
        side = 1 if delta>0 else -1
        remaining = abs(delta)
        available = cash
        for level, size, _ in asks if side>0 else bids:
            price = level*(1+side*IMPACT)
            wanted = min(remaining, .25*size)
            if side>0:
                wanted=min(wanted,available/(price*(1+rate)))
            amount=math.floor(max(0.,wanted)*1e8)/1e8
            fill += amount
            gross += amount*price
            drag += amount*abs(price-level)
            remaining -= amount
            if side>0:
                available-=amount*price*(1+rate)
            if remaining<1e-8:
                break
        partial=bool(remaining>=minimum and
                     (side<0 or available>=minimum*asks[0][0]*(1+IMPACT)*(1+rate)))
        if fill>=minimum:
            qty+=side*fill
            cash-=side*gross+rate*gross
            retained.append([stamp,float(gross)])
        else:
            fill=gross=drag=0.
    if cash < -1e-7 or qty < -1e-7:
        raise ArithmeticError("negative unlevered position")
    reserve_rate=taker(previous_volume+gross,schedule)
    return dict(cash=cash,qty=qty,partial=partial,target=target,turnover=prior['turnover']+gross,
                impact=prior['impact']+drag,fees=prior['fees']+gross*rate,
                orders=prior['orders']+int(fill>0), volume_window=retained,
                prior_30d_volume=previous_volume,pre_order_rate=rate,mark_rate=reserve_rate,
                model_nav=cash+qty*bids[0][0]*(1-IMPACT)*(1-reserve_rate),
                last_order=dict(qty=fill,notional=gross,fee=rate*gross,impact=drag,
                                side='buy' if fill and side==1 else 'sell' if fill else None))


def consume(raw, previous, spec):
    quote=raw['depth']; receipt=datetime.fromisoformat(quote['received']); stamp=receipt.timestamp()
    state=raw['state']; snapshot=dict(source_slot=raw['slot_utc'],source_level2_sha256=quote['sha256'],
             source_ohlc_sha256=raw['ohlc']['sha256'],quote_received=receipt.isoformat(),
             target=raw['target'], signal=raw['rule'],signal_locked_at=raw['decision_locked_utc'],
             missed_daily_slots=raw['missed_daily_slots'], funds={}, broker_fills=0)
    cutoff=datetime.fromisoformat(spec['registered_at']).timestamp()
    if datetime.fromisoformat(raw['slot_utc']).timestamp()<=cutoff or state=='bootstrap_no_performance':
        return dict(snapshot,state='bootstrap_no_performance')
    previous=previous or {}
    if state=='late_quote_no_paper_action':
        return dict(snapshot, funds=previous.get('funds',{}), state=state,
                    valued_at=previous.get('valued_at'))
    if state not in ('first_post_freeze_quoted_wallets','paper_quoted'):
        raise ValueError('Unrecognized parent daily observation')
    if datetime.fromisoformat(raw['decision_locked_utc'])>datetime.fromisoformat(quote['requested']):
        raise ValueError('Quote request preceded signal')
    archive=PRIVATE/'raw'/(quote['sha256']+'.gz')
    original=gzip.decompress(archive.read_bytes())
    if sha256(original).hexdigest()!=quote['sha256']:
        raise ValueError('Quote hash mismatch')
    asset=snapshot['signal']
    symbol='BTC' if asset=='MOM12' else 'ETH'
    data=json.loads(original)['result'][NAMES[symbol][1]]
    levels=orderbook(data,receipt)
    if (levels[0][0][0],levels[1][0][0])!=(raw['bid'],raw['ask']):
        raise ValueError('Top of book changed')
    books={r:mark(previous.get('funds',{}).get(r),goal,stamp,levels,NAMES[symbol][2],
                  spec['spot_taker_tiers']) for r,goal in [(asset,raw['target']),('PAC',1.)]}
    return dict(snapshot,funds=books,state='paper_quoted_volume_tiers',valued_at=receipt.isoformat())


def run():
    os.umask(0o077)
    specpath=PUBLIC/'protocollo-fasce.json'
    spec=json.loads(specpath.read_bytes())
    expected=spec['fixed_parent_sha256']
    if sha(PUBLIC/'protocollo.json')!=expected:
        raise ValueError('Parent freeze changed')
    accepted={}
    failures={}
    with sqlite3.connect(f'file:{PRIVATE}/observations.sqlite3?mode=ro',uri=True) as source, \
            sqlite3.connect(PRIVATE/'tiers.sqlite3',timeout=5) as db:
        if source.execute('select hash from protocol').fetchall()!=[(expected,)]:
            raise ValueError('Source protocol mismatch')
        db.executescript(SCHEMA)
        db.execute('begin immediate')
        db.execute('insert or ignore into protocol values(?)',(sha(specpath),))
        if db.execute('select count(*) from protocol').fetchone()[0]!=1:
            raise ValueError('Fee protocol changed')
        for symbol in NAMES:
            prior=db.execute('select slot,payload from observations where asset=? order by slot desc limit 1',(symbol,)).fetchone()
            latest=json.loads(prior[1]) if prior else None
            query='select slot,body from seen where asset=? and slot>? order by slot'
            new=0
            for slot,source_body in source.execute(query,(symbol,prior[0] if prior else -1)):
                try:
                    candidate=consume(json.loads(source_body),latest,spec)
                except (OSError,ValueError,KeyError,IndexError) as e:
                    failures[symbol]=str(e)
                    break
                db.execute('insert into observations values(?,?,?,?)',
                           (symbol,slot,candidate['source_level2_sha256'],json.dumps(candidate,allow_nan=False)))
                latest=candidate
                new+=1
            accepted[symbol]=dict(new_slots=new,last=latest)
        report=dict(received=utc().isoformat(),protocol=sha(specpath),assets=accepted,errors=failures,
                    additional_market_data_calls=0,source='immutable parent daily observations and raw L2')
        db.execute('insert into attempts values(?,?)',(report['received'],json.dumps(report)))
    save(PRIVATE/'tiers-latest.json',report)
    print(json.dumps({a:x['new_slots'] for a,x in accepted.items()}),flush=True)
    return 1 if failures else 0


if __name__=='__main__':
    raise SystemExit(run())
