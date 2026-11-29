"""Prospective ETF total-return marks and date-stamped conditional month-start targets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
from zoneinfo import ZoneInfo

from lean.ciclo05.relative import construct, market
from lean.multi03.core import DATA, file_for, save, sha
from lean.multiasset.data import equity, raw_cache

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / 'risultati/CICLO-05/etf-osservazione'
STORE = DATA.parent / 'campagna05/etf-forward-v1'
SYMBOLS = {'QQQ': 'NASDAQ100', 'SPY': 'SP500', 'VT': 'GLOBAL'}
NY = ZoneInfo('America/New_York')
UTC = timezone.utc


def targets(qqq, spy, dates):
    """Compare 252 common intervals ending at the most recent supplied close."""
    if len(dates) < 253:
        raise ValueError('Incomplete warm-up')
    first, last = dates[-253], dates[-1]
    own, other = qqq[last] / qqq[first], spy[last] / spy[first]
    return {'REL': int(own > other), 'ABS': int(own > 1), 'QQQ/PAC': 1, 'VT/PAC': 1}


def local_checks():
    primary, _ = construct('NASDAQ100', 'PRIMARY')
    q = dict(zip(primary.dates, primary.series.prices))
    peer = market('SP500', 'PRIMARY')
    s = dict(zip(peer.dates, peer.series.prices))
    dates = sorted(q.keys() & s.keys())
    matches = []
    for i in range(253, len(dates)):
        d = dates[i]
        if d.year >= 2024 and d.month != dates[i-1].month:
            target = targets(q, s, dates[:i])
            for rule in ('REL', 'ABS'):
                assert primary.weights[rule][(d-primary.first).days] == target[rule]
            matches.append(str(d))
    events = json.loads((ROOT / 'risultati/MULTI-03/fonti-etf.json').read_bytes())
    return {'months_matched': len(matches), 'first': matches[0], 'last': matches[-1],
            'matched_binary_targets': 2*len(matches),
            'historical_source_corporate_actions': {sym: events[key]['corporate_action_counts']
                                                   for sym,key in SYMBOLS.items()}}


def fetch(query):
    name, symbol, url = query
    try:
        raw = subprocess.run(['curl', '-fsSL', '--connect-timeout', '4', '--max-time', '10',
                              '-A', 'QuantMonitor/1.0 (personal noncommercial research)', url],
                             check=True, capture_output=True, timeout=12).stdout
        stamp = datetime.now(UTC)
        body = json.loads(raw)
        digest = raw_cache(STORE/'raw', raw)
        if name == 'series':
            marks = equity(raw, symbol)
            if 'split' not in body['closeBasis'].lower() or 'ex-date' not in body['triBasis'].lower():
                raise ValueError('Corporate-action basis changed')
            meta = {'last_bar': str(max(marks)), 'split_basis': body['closeBasis'],
                    'tri_basis':body['triBasis']}
        else:
            data = body['data']
            if data['symbol'] != symbol:
                raise ValueError('Ticker mismatch')
            p = data['primaryData']
            meta = {'exchange_status': data['marketStatus'], 'trade_stamp': p['lastTradeTimestamp'],
                    'labeled_realtime':p['isRealTime'],
                    'two_sided_and_sized':all(p.get(k) not in (None,'','N/A','--','0') for k in
                                              ('bidSize','askSize','bidPrice','askPrice'))}
            marks = {}
        return (symbol, name, {**meta, 'received_utc': stamp.isoformat(), 'sha256': digest}, marks)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        return symbol, name, {'received_utc': datetime.now(UTC).isoformat(), 'error': type(exc).__name__}, {}


def projection(db, stamps, series, design, receipt):
    dates = sorted(set.intersection(*(set(series[s]) for s in SYMBOLS)))
    freeze = datetime.fromisoformat(design['freeze_utc'])
    dates = [d for d in dates if datetime.combine(d,time(16),NY) <= receipt]
    if len(dates)<253:
        raise ValueError('Incomplete common history')
    current = dates[-1]
    # A missing SPY/QQQ session must not silently change the 252-observation window.
    for symbol in SYMBOLS:
        comparable = sorted(d for d in series[symbol] if dates[-253] <= d <= current)
        if comparable != dates[-253:]:
            return {'suspended_calendar_mismatch': symbol, 'latest_common_close': str(current)}
    weights = targets(series['QQQ'], series['SPY'], dates)
    db.execute('insert or ignore into intentions values(?,?,?,?)',
               (str(current),receipt.isoformat(),json.dumps(weights),json.dumps(stamps)))
    state = db.execute('select day,content from books order by day desc limit 1').fetchone()
    portfolio = json.loads(state[1]) if state else {}
    previous_day = date.fromisoformat(state[0]) if state else None
    status = {'latest_common_close': str(current), 'latest_conditional_anchor': str(current),
              'conditional_if_next_session_begins_month': weights, 'missed_marks': 0}
    # No retrospective filling. After inception an unresolved missing mark stops this version.
    for i, d in enumerate(dates[253:], 253):
        if str(d)[:7] < design['first_eligible_month'] or d<=freeze.astimezone(NY).date() or (previous_day and d<=previous_day):
            continue
        prev = dates[i-1]
        first_month = (d.year,d.month) != (prev.year,prev.month)
        if not portfolio and not first_month:
            continue
        cutoff = datetime.combine(d,time(16),NY)
        intent = db.execute('select registered,weights from intentions where anchor=?',(str(prev),)).fetchone()
        valid = receipt.timestamp()-cutoff.timestamp() <= 36*3600
        if first_month:
            valid = valid and bool(intent) and datetime.fromisoformat(intent[0])<datetime.combine(d,time(9,30),NY)
        if not valid or (portfolio and prev!=previous_day):
            status['missed_marks']+=1
            if portfolio:
                status['suspended_from']=str(d)
                break
            continue
        if first_month:
            locked = json.loads(intent[1])
        for rule in ('REL','ABS','QQQ/PAC','VT/PAC'):
            symbol='VT' if rule=='VT/PAC' else 'QQQ'
            px=float(series[symbol][d])
            for tariff, by_asset in design['tariffs'].items():
                bp, flat=by_asset[SYMBOLS[symbol]]
                fee=bp/10000
                for contribution in (0,500):
                    key='|'.join((rule,tariff,str(contribution)))
                    old=portfolio.get(key)
                    book=old or {'cash':10000.,'index_units':0.,'paid':10000.,'fund_units':10000.,
                                 'marked_nav':10000.,'weight':None,'rebalances':0}
                    if first_month:
                        flow=contribution if old else 0
                        book['fund_units'] *= 1+flow/book['marked_nav']
                        book['cash']+=flow
                        book['paid']+=flow
                        weight=locked[rule]
                        if weight and book['cash']>flat:
                            book['index_units']+=(book['cash']-flat)/(px*(1+fee))
                            book['cash']=0.; book['rebalances']+=1
                        elif not weight and book['index_units']*px>flat:
                            book['cash']+=book['index_units']*px*(1-fee)-flat
                            book['index_units']=0.; book['rebalances']+=1
                        book['weight']=weight
                    book['marked_nav']=book['cash']+max(0.,book['index_units']*px*(1-fee)-flat)
                    book['unit_nav']=book['marked_nav']/book['fund_units']
                    portfolio[key]=book
        db.execute('insert into books values(?,?,?)',(str(d),json.dumps(portfolio),json.dumps(stamps)))
        previous_day=d
    return dict(**status, accounts=portfolio, executable_fills=0,
                last_prospective_mark=str(previous_day) if previous_day else None)


def run(publish=False):
    (STORE/'raw').mkdir(mode=0o700,parents=True,exist_ok=True)
    spec=PUBLIC/'protocollo.json'
    design=json.loads(spec.read_bytes())
    if sha(ROOT/'lean/ciclo05/relative.py')!=design['historical_code_sha256']:
        raise ValueError('Frozen parent changed')
    for asset,digest in design['warmup_sha256'].items():
        if sha(file_for(asset))!=digest: raise ValueError('Frozen history changed')
    checks=local_checks()
    queries=[(kind,s,design['sources'][name].format(ticker=s.lower() if kind=='series' else s))
             for s in SYMBOLS for kind,name in [('series','series'),('quote','exchange_quote')]]
    with ThreadPoolExecutor(3) as workers:
        results=list(workers.map(fetch,queries))
    seen=datetime.now(UTC)
    sources={s:{} for s in SYMBOLS}
    series={}
    for sym,kind,meta,marks in results:
        sources[sym][kind]=meta
        if marks: series[sym]=marks
    summary={'protocol_sha256':sha(spec),'received_utc':seen.isoformat(),'sources':sources,
             'causal_sample':checks,'execution':'pending timestamped executable quotes',
             'first_eligible_month':design['first_eligible_month']}
    with sqlite3.connect(STORE/'observations.sqlite3',timeout=4) as db:
        db.executescript('''
          create table if not exists intentions(anchor text primary key,registered text,weights text,inputs text);
          create table if not exists books(day text primary key,content text,inputs text);
          create table if not exists observations(received text primary key,payload text);
          create table if not exists accepted(session text,symbol text,tri text,primary key(session,symbol));
          create table if not exists protocol(digest text primary key);
        ''')
        db.execute('begin immediate')
        db.execute('insert or ignore into protocol values(?)',(sha(spec),))
        if db.execute('select count(*) from protocol').fetchone()[0]!=1: raise ValueError('Protocol changed')
        if len(series)==3:
            revised=[]
            # Detect revisions to every post-freeze signal endpoint and its lookback.
            for day,symbol,value in db.execute('select session,symbol,tri from accepted'):
                if str(series[symbol].get(date.fromisoformat(day)))!=value: revised.append((day,symbol))
            freeze=datetime.fromisoformat(design['freeze_utc']).astimezone(NY).date()
            common=sorted(set.intersection(*(set(s) for s in series.values())))
            warm=[d for d in common if d<=freeze][-253:]
            closed=[d for d in common if d>freeze and datetime.combine(d,time(16),NY)<=seen]
            if not revised:
                summary.update(projection(db,{s:sources[s]['series']['sha256'] for s in SYMBOLS},series,design,seen))
                db.executemany('insert or ignore into accepted values(?,?,?)',
                               ((str(d),s,str(series[s][d])) for d in warm+closed for s in SYMBOLS))
            else: summary['suspended_revisions']=revised
        else: summary['missing_sources']=sorted(set(SYMBOLS)-set(series))
        summary['registered_intentions']=db.execute('select count(*) from intentions').fetchone()[0]
        summary['observed_postfreeze_mark_dates']=db.execute('select count(*) from books').fetchone()[0]
        summary['executable_fills']=0
        db.execute('insert into observations values(?,?)',(seen.isoformat(),json.dumps(summary)))
        db.commit()
    save(STORE/'status.json',summary)
    if publish: save(PUBLIC/'stato.json',summary)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--publish',action='store_true')
    run(cli.parse_args().publish)
