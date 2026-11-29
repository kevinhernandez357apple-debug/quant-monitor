"""One pre-registered Kraken Level-I OFI screen. Only derived statistics leave the machine."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / 'risultati/CICLO-09'
OUT = R / 'OFI'
CACHE = Path.home() / '.local/share/quant-monitor/ciclo09/kraken'
MIN = 60_000_000
SIZES = (100, 1000, 10000)
COSTS = {'base': (1, 0.10, 0.0001), 'stress': (3, 0.02, 0.0004)}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def contribution(b0, b1, qb0, qb1, a0, a1, qa0, qa1):
    return ((b1 >= b0) * qb1 - (b1 <= b0) * qb0
            - (a1 <= a0) * qa1 + (a1 >= a0) * qa0)


def minute_grid(rec, start):
    path = CACHE / f"{rec['asset']}-{rec['day']}.csv.gz"
    source = path.with_suffix('.bbo')
    if digest(path) != rec['sha256'] or digest(source) != rec['decoded_sha256']:
        raise ValueError('Frozen raw tape or quote anchors changed')
    # gzip validates CRC. The matching frozen receipt checks native product/symbol as well.
    with gzip.open(path, 'rb') as f:
        assert f.readline().strip() == b'exchange,symbol,timestamp,local_timestamp,ask_amount,ask_price,bid_price,bid_amount'
        a = np.loadtxt(f, delimiter=',', usecols=(3, 4, 5, 6, 7))
    raw = len(a)
    t = a[:, 0].astype(np.int64)
    monotone = t >= np.maximum.accumulate(t)
    backwards = int((~monotone).sum())
    a = a[monotone]
    same = a[:-1, 0] == a[1:, 0]
    a = a[np.r_[~same, True]]
    a = a[(a[:, 0] >= start) & (a[:, 0] < start + 1440*MIN)]
    t = a[:, 0].astype(np.int64)
    aq, ask, bid, bq = a[:, 1:].T
    valid = np.isfinite(a).all(axis=1) & (bid > 0) & (ask > bid) & (bq > 0) & (aq > 0)
    k = (t-start)//MIN
    chain = valid[1:] & valid[:-1] & (np.diff(t) <= MIN)
    ev = contribution(bid[:-1], bid[1:], bq[:-1], bq[1:], ask[:-1], ask[1:], aq[:-1], aq[1:])
    ofi = np.bincount(k[1:][chain], weights=ev[chain], minlength=1440)
    # Independently verify the vectorized four-indicator formula with a case-based classifier.
    def side(p0, p1, q0, q1, better):
        if p0 == p1:
            return q1-q0
        return q1 if better*(p1-p0) > 0 else -q0
    for i in np.flatnonzero(chain)[::997]:
        manual = side(bid[i], bid[i+1], bq[i], bq[i+1], 1)-side(ask[i], ask[i+1], aq[i], aq[i+1], -1)
        if not math.isclose(manual, ev[i], abs_tol=1e-9):
            raise ValueError('OFI arithmetic')
    gaps = np.bincount(k[1:][~chain], minlength=1440) + np.bincount(k[~valid], minlength=1440)
    gaps[k[0]] += 1
    t = t[valid]; k = k[valid]
    bid, ask, bq, aq = bid[valid], ask[valid], bq[valid], aq[valid]
    counts = np.bincount(k, minlength=1440)
    depth = np.bincount(k, weights=(bq+aq)/2, minlength=1440) / np.maximum(counts, 1)
    end = start + (np.arange(1440)+1)*MIN
    j = np.searchsorted(t, end)-1
    end_gap = (j < 0) | (end-t[j] > 10_000_000)
    close = (bid[j]+ask[j])/2
    eligible = (counts > 0) & ~end_gap & np.r_[False, ~end_gap[:-1]] & (gaps == 0)
    previous_depth = np.r_[np.nan, depth[:-1]]
    norm = np.divide(ofi, previous_depth, out=np.full(1440,np.nan), where=eligible & (previous_depth>0))
    # Reconstruct the first state received after each decision delay, then reconcile
    # timestamps, both prices, and sizes with the separately compiled parent grid.
    grid = np.memmap(source, dtype='float64',mode='r').reshape(-1,24)
    grid = grid[(grid[:,0]>=start)&(grid[:,0]<start+1440*MIN)]
    anchor = {}
    for name,(seconds, _, _) in COSTS.items():
        boundary = end-MIN+seconds*1_000_000
        idx = np.searchsorted(t,boundary)
        use = (idx<len(t)) & (t[np.minimum(idx,len(t)-1)] <= boundary+10_000_000)
        oi = idx[use]
        x = np.zeros((1440,5))
        x[use] = np.column_stack((t[oi],bid[oi],ask[oi],bq[oi],aq[oi]))
        off = 12 if name=='base' else 18
        reference = np.zeros_like(x)
        reference[((grid[:,0]-start)/MIN).astype(int)] = grid[:,off:off+5]
        if not np.allclose(x,reference, rtol=0,atol=1e-10):
            raise ValueError('Underlying anchor disagreement')
        anchor[name] = x
    qa=dict(raw=raw, collapsed_timestamps=int(same.sum()),backwards=backwards,
            invalid_states=int((~valid).sum()),gap_transitions_over_60s=int((np.diff(a[:,0])>MIN).sum()),
            eligible_normalized_minutes=int(np.isfinite(norm).sum()), compared_anchor_minutes=2880,
            coverage=int((counts>0).sum()))
    return norm, close, anchor, qa


def greedy(norm):
    next_minute=0
    for i in range(60,1434):
        history = norm[i-60:i]
        if i<next_minute or not np.isfinite(norm[i]) or not np.isfinite(history).all():
            continue
        sd = history.std()
        if sd == 0:
            continue
        z = (norm[i]-history.mean())/sd
        if abs(z)>=2:
            yield i, (1 if z>0 else -1)
            next_minute=i+6


def probe(budget, op, cl, contract, cost):
    _, cap, impact = COSTS[cost]
    fee = contract['rates'][0]
    step = contract['lot']
    def lots(q):
        return math.floor(q/step+1e-10)
    def accepted(q,p):
        return q+1e-12>=contract['min_qty'] and q*p>=contract['min_notional']
    _, _, ask, _, ask_size = op
    _, bid, _, bid_size, _ = cl
    buy = ask*(1+impact); sell = bid*(1-impact)
    n = lots(budget/(buy*(1+fee)))
    q = n*step
    if not accepted(q,buy) or n>lots(cap*ask_size):
        return {'entry':False}
    m = min(n,lots(cap*bid_size))
    if not accepted(m*step,sell):
        m=0
    s=m*step
    cost_basis=q*buy*(1+fee)
    cash_from_sale=s*sell*(1-fee)
    residual_value=(q-s)*sell*(1-fee)
    theoretical=cash_from_sale+residual_value-cost_basis
    gross=q*(np.mean(cl[1:3])-np.mean(op[1:3]))
    spread=q*((ask-np.mean(op[1:3]))+(np.mean(cl[1:3])-bid))
    slip=q*(ask*impact+bid*impact)
    commissions=q*(buy+sell)*fee
    if abs(gross-spread-slip-commissions-theoretical)>1e-8:
        raise ValueError('Cost bridge')
    return dict(entry=True, complete=(n==m), spent=cost_basis,
                pnl_marked=theoretical, pnl_residual_zero=cash_from_sale-cost_basis,
                residual_mark=residual_value, gross=gross,spread=spread,impact=slip,fees=commissions)


def observations(rec, spec):
    start=int(datetime.fromisoformat(rec['day']+'T00:00:00+00:00').timestamp()*1e6)
    norm, close, anchors, qa = minute_grid(rec, start)
    rows=[]
    for i,sign in greedy(norm):
        e = dict(sign=sign, minute=i+1, contemporaneous=sign*(close[i]/close[i-1]-1)*10000)
        for cost,x in anchors.items():
            op,cl=x[i+1],x[i+6]
            if op[0] == 0 or cl[0] == 0:
                continue
            assert start+(i+1)*MIN<op[0]<cl[0]<start+(i+7)*MIN
            mid0,mid1=np.mean(op[1:3]),np.mean(cl[1:3])
            fut=sign*(mid1/mid0-1)*10000
            e[cost]=dict(future=fut,
                         probes={k:probe(k,op,cl,spec,cost) for k in SIZES} if sign==1 else {})
        rows.append(e)
    if len(rows)>1 and min(np.diff([r['minute'] for r in rows]))<6:
        raise ValueError('Overlapping observations')
    return rows,qa


def stats(x):
    if not x:
        return dict(n=0,mean_bp=None,median_bp=None,positive_pct=None)
    return dict(n=len(x),mean_bp=float(np.mean(x)),median_bp=float(np.median(x)),
                positive_pct=100*sum(v>0 for v in x)/len(x))


def summarize(rows):
    valid=[r for r in rows if all(c in r for c in COSTS)]
    result={'selected':len(rows),'joint_anchors':len(valid),
            'missing_quote':{c:sum(c not in r for r in rows) for c in COSTS}}
    for direction in ['both','up','down']:
        sel=[r for r in valid if direction=='both' or (direction=='up')==(r['sign']==1)]
        result[direction]={'concurrent':stats([r['contemporaneous'] for r in sel]),
                **{c:stats([r[c]['future'] for r in sel]) for c in COSTS}}
    longs=[r for r in valid if r['sign']==1]
    result['long_tickets']={}
    for cap in SIZES:
        paired=[r for r in longs if all(r[c]['probes'][cap].get('complete') for c in COSTS)]
        result['long_tickets'][cap]={}
        for c in COSTS:
            p=[r[c]['probes'][cap] for r in longs]
            entries=[v for v in p if v['entry']]
            complete=[v for v in entries if v['complete']]
            matched=[r[c]['probes'][cap] for r in paired]
            result['long_tickets'][cap][c] = dict(signals=len(p),entries=len(entries),
                full_exits=len(complete), capacity_rejected=len(p)-len(entries),
                incomplete_exits=len(entries)-len(complete),
                net_usd_full_exits=sum(v['pnl_marked'] for v in complete),
                net_bp_full_exits=stats([1e4*v['pnl_marked']/v['spent'] for v in complete]),
                net_bp_same_full_exits_both_costs=stats([1e4*v['pnl_marked']/v['spent'] for v in matched]),
                total_usd_independent_probes={k:sum(v[k] for v in entries) for k in [
                        'spent','gross','spread','impact','fees','pnl_marked','residual_mark','pnl_residual_zero']})
    return result


def main():
    freeze=json.loads((OUT/'protocollo.json').read_text())
    mp=R/'KRAKEN/fonti-complete.json'; cp=R/'KRAKEN/contratti.json'
    assert digest(mp)==freeze['sources']['tapes_manifest_sha256'] and digest(cp)==freeze['sources']['contracts_sha256']
    manifest=json.loads(mp.read_text()); contracts=json.loads(cp.read_text())
    ready=Counter(r['day'] for r in manifest if r['accepted'])
    groups=defaultdict(list); days=[]; quality=[]
    for r in manifest:
        if ready[r['day']]!=2:
            continue
        grouped,qa=observations(r,contracts[r['asset']])
        assert qa['coverage']>=1152
        group='early' if r['day']<'2026-07-01' else 'late'
        groups[r['asset'],group].extend(grouped)
        days.append(dict(asset=r['asset'],day=r['day'],group=group,**summarize(grouped)))
        quality.append(dict(asset=r['asset'],day=r['day'],sha256=r['sha256'],**qa))
    cohorts=[dict(asset=a,group=g,**summarize(e)) for (a,g),e in sorted(groups.items())]
    outcome={}
    for a in contracts:
        paired=[r for r in cohorts if r['asset']==a]
        outcome[a]=bool(len(paired)==2 and all(
            (s:=r['long_tickets'][k]['stress'])['full_exits']>0 and
            s['net_usd_full_exits']>0 and s['net_bp_full_exits']['mean_bp']>0 and
            s['total_usd_independent_probes']['pnl_residual_zero']>0
            for r in paired for k in SIZES))
    obj={'id':freeze['id'],'freeze_sha256':digest(OUT/'protocollo.json'),
         'script_sha256':digest(Path(__file__)),'advance_account':outcome,
         'cohorts':cohorts,'days':days,'checks':quality}
    dest=OUT/'screen.json'
    payload=json.dumps(obj,indent=2,allow_nan=False)+'\n'
    if dest.exists() and dest.read_text()!=payload:
        raise RuntimeError('Frozen result changed; write a new version')
    dest.write_text(payload)
    print(outcome, len(days), sum(r['selected'] for r in days))


if __name__=='__main__':
    main()
