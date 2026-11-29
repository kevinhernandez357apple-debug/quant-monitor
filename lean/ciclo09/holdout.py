"""Unchanged ETH H1 book replay on the next two untouched 21-day windows."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
import shutil
from subprocess import run

import numpy as np
from lean.ciclo08.crypto_data import PRIVATE, ROOT, acquire, digest, store
from lean.ciclo08.crypto_engine import decisions, fx_grid, load_grid, phases, wallet
from lean.ciclo08.crypto_normalize import normalize
from lean.ciclo08.crypto_run import params
from lean.ciclo08.crypto_verify import raw_quote, audit
from .pullback_audit import prep
from .pullback_replay import pull_signals, run as replay_at_cost

OUT = ROOT / 'risultati/CICLO-09/CONTINUO'
SPEC = OUT / 'protocollo.json'
JOURNAL = PRIVATE.parent.parent / 'ciclo09/holdout'


def dates(lo, hi):
    return [lo+timedelta(days=i) for i in range((hi-lo).days+1)]


def path_stats(pnl):
    positive = sum(1 for x in pnl if x > 1e-8)
    negative = sum(1 for x in pnl if x < -1e-8)
    longest = streak = 0
    for x in pnl:
        streak = streak + 1 if x < -1e-8 else 0
        longest = max(longest, streak)
    return dict(positive=positive, negative=negative, zero=len(pnl)-positive-negative,
                worst_loss_streak=longest)


def run_test():
    spec = json.loads(SPEC.read_bytes())
    for f, h in spec['source_hash'].items():
        if digest(ROOT/f) != h:
            raise ValueError(f)
    periods = [(date.fromisoformat(a),date.fromisoformat(b)) for a,b in spec['periods']]
    days = dates(periods[0][0]-timedelta(days=1),periods[-1][1]+timedelta(days=1))
    if shutil.disk_usage(PRIVATE).free < 10*1024**3:
        raise OSError('Minimum free space')
    code = ROOT/'lean/ciclo08/crypto_decode.cpp'
    decoder = PRIVATE/('bin-'+digest(code)[:12])
    if not decoder.is_file():
        run(['c++','-std=c++17','-O3',str(code),'-o',str(decoder)],check=True)
    total = 0
    sources = {}
    with ThreadPoolExecutor(2) as pool:
        for i in range(0,len(days),2):
            for rec in pool.map(acquire,[('Bybit','ETH',d) for d in days[i:i+2]]):
                if 'error' in rec:
                    raise OSError((rec['date'],rec['error']))
                total += rec['bytes']
                if total > 6*1024**3:
                    raise OSError('Six GiB raw archive budget')
                meta = normalize(rec,decoder)
                if meta['update_gaps'] or meta['crossed_or_invalid'] or meta.get('backward'):
                    raise ValueError(('Unresolved original archive gap',rec['date'],meta))
                sources[date.fromisoformat(rec['date'])] = meta
    store(OUT/'archivi.json',list(sources.values()))
    JOURNAL.mkdir(mode=0o700,parents=True,exist_ok=True)
    result = []
    logs = {}
    validation = []
    cash_gaps = []
    economic = []
    daily_cash = {}
    for lo,hi in periods:
        selected = [sources[d] for d in dates(lo-timedelta(days=1),hi+timedelta(days=1))]
        grid = load_grid(selected,lo,hi)
        if np.any(grid[1440:,1] == 0):
            raise ValueError(('Incomplete tape',lo))
        fx = fx_grid(grid,'Bybit')
        states = phases(grid,lo,'Bybit','ETH')
        signals = {k:decisions(grid,k) for k in spec['rules']}
        terms = params('ETH','Bybit')
        independent_signals=pull_signals(grid)
        for initial in spec['capital']:
            for cost in spec['cost']:
                own = None
                for rule in spec['rules']:
                    r,curve,ledger = wallet(grid,signals[rule],'ETH','Bybit',rule,lo,hi,initial,cost,terms,fx,states)
                    if rule=='PAC':
                        own = r['final']
                    r.update(own_final=own,cash_final=initial,dates=curve['dates'],nav=curve['nav'])
                    r['calendar_day_stats'] = path_stats(np.diff(curve['nav'],prepend=initial))
                    r['iso_weeks_stats'] = path_stats(list(r['weeks_usd'].values()))
                    r['cycles_per_calendar_day'] = r['closed']/r['days']
                    key = '|'.join(map(str,(lo,hi,initial,cost,rule)))
                    r['id'] = key
                    cash_gaps.append(audit(r,ledger,grid,fx,terms))
                    logs[key] = ledger
                    result.append(r)
                    if rule=='PULL60':
                        replay=replay_at_cost(grid,fx,independent_signals,states,lo,initial,cost)
                        economic.append(prep(replay,r,str(lo),logs))
                        daily_cash[key]=replay['daily']
        validation.extend([raw_quote(sources[d]) for d in (lo,hi)])
    store(JOURNAL/'eseguiti.json.gz',logs)
    store(OUT/'conti.json.gz',result)
    store(OUT/'utili-chiusi.json.gz',economic)
    store(OUT/'giorni.json.gz',daily_cash)
    store(OUT/'ricevuta.json',dict(freeze=digest(SPEC),accounts=len(result),
        n_archives=len(sources),bytes_compressed=total,source_events=sum(x['events'] for x in sources.values()),
        checked_native_quotes=sum(validation),accounting_max_gap_usd=max(cash_gaps),
        checked_orders=sum(map(len,logs.values())),ledger_hash=digest(JOURNAL/'eseguiti.json.gz'),
        result_hash=digest(OUT/'conti.json.gz'),run_at=datetime.now(timezone.utc).isoformat()))


if __name__=='__main__':
    run_test()
