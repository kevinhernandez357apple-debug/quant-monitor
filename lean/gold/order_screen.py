"""Confronto causale degli ordini su tutte le opportunità H1, inclusi i ribilanciamenti."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3

import numpy as np

from .coordinator import ROOT, atomic, hash_obj
from .engine import _assign_orders, prepare
from .funding_check import checked_package
from .run_job import json_bytes


def fingerprint(plan, orders, band):
    scheduled, rejected = _assign_orders(plan, orders)
    # The execution engine uses arrival time, size, style and stop. Decision times
    # are retained separately as evidence; expired or replaced orders cannot fill.
    effective = [(i, weight, style, stop) for i, (_, weight, style, stop) in sorted(scheduled.items())]
    return dict(requests=hashlib.sha256(json_bytes(sorted(orders.items()))).hexdigest(),
                calendar=hash_obj([float(band), effective]), assigned=len(effective), rejected=rejected)


def grid(root):
    with sqlite3.connect(root/'queue.sqlite3') as db:
        fr=json.loads(db.execute('SELECT freeze FROM versions ORDER BY rowid LIMIT 1').fetchone()[0])
    with np.load(fr['grid']) as f:
        use=f['time']>=fr['warmup_epoch']
        bars={k:f[k][use] for k in f.files}
    return bars, prepare(bars,fr['start'],fr['end']), fr


def baseline(root=ROOT):
    bars, plan, _=grid(root)
    with sqlite3.connect(root/'queue.sqlite3') as db:
        rows=db.execute("SELECT id,alias,version,config FROM jobs WHERE artifact IS NOT NULL ORDER BY rowid").fetchall()
    cache={}
    path=root/'verifiche/astra/baseline-ordini.json'
    cache_path=root/'verifiche/astra/ordini-cumulativi.json'
    existing=cache_path if cache_path.exists() else path
    fingerprints=json.loads(existing.read_text()) if existing.exists() else {}
    for job,alias,version,raw in rows:
        if alias in fingerprints and fingerprints[alias]['job']==job:
            continue
        doc=json.loads((root/'jobs'/job/'result.json').read_text())
        if version not in cache:
            release=root/'versions'/version
            cache[version]=checked_package(release,json.loads((release/'freeze.json').read_text()))[0]
        cfg=json.loads(raw)
        orders=cache[version].build_orders(bars,cfg)
        fp=fingerprint(plan,orders,cfg.get('rebalance_band',0))
        if fp['requests']!=doc['signal_digest']:
            raise ValueError('Il digest storico non corrisponde: '+alias)
        fingerprints[alias]=dict(fp,version=version,job=job)
    atomic(cache_path if path.exists() else path,fingerprints)


def screen(root,configs,builder):
    folder=root/'verifiche/astra'
    latest=folder/'ordini-cumulativi.json'
    old=json.loads((latest if latest.exists() else folder/'baseline-ordini.json').read_text())
    for prereg in sorted(folder.glob('prereg-*.json')):
        # Named previews do not reserve their own calendars before registration.
        if not re.fullmatch(r'prereg-[0-9a-f]{16}',prereg.stem):
            continue
        doc=json.loads(prereg.read_text())
        for cfg in doc['configs']:
            old.setdefault(cfg['id'],doc['screen'][cfg['id']])
    prior=defaultdict(list)
    for alias,row in old.items():
        prior[row['calendar']].append(alias)
    bars,plan,fr=grid(root)
    cuts=(fr['prefix_cutoff_epoch'],1483228800)
    prefixes=[{k:v[bars['time']+3600<=t] for k,v in bars.items()} for t in cuts]
    result={}
    for cfg in configs:
        alias=cfg['id']
        orders=builder(bars,cfg)
        for cutoff,sub in zip(cuts,prefixes):
            trunc=builder(sub,cfg)
            if {t:v for t,v in orders.items() if t<cutoff}!={t:v for t,v in trunc.items() if t<cutoff}:
                raise ValueError('Segnali non invarianti sul prefisso: '+alias)
        fp=fingerprint(plan,orders,cfg.get('rebalance_band',0))
        result[alias]=dict(fp,matching_calendars=prior[fp['calendar']].copy(),prefixes=list(cuts))
        prior[fp['calendar']].append(alias)
    return result


if __name__=='__main__':
    baseline()
