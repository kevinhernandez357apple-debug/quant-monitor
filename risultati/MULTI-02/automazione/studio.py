"""Run from study directory. Print result JSON to stdout."""
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

start = now()
spec = json.loads(Path('prereg.json').read_text())
assert digest(Path('proposal.json')) == spec['proposal_sha256']
def prices(asset):
    path = Path(spec['dati']) / (asset + '.csv')
    assert digest(path) == spec['hashes'][asset]
    values = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            if row['date'] > '2022-12-31':
                break
            if row['date'] >= '2019-01-01':
                values[date.fromisoformat(row['date'])] = float(row['close'])
    return values

def account(marks, rule, flow, stress):
    rate, fixed = (0.0006, 2) if stress else (0.0003, 1)
    cash = prev = total = 10000
    units = fees = dd = 0
    index = peak = annual = 1
    years = {}
    day = date(2019, 1, 1)
    mark = 0
    while day.year <= 2022:
        if day.day == 1:
            ordinal = 0
        deposit = flow if day.day == 1 and day > date(2019,1,1) else 0
        cash += deposit
        total += deposit
        if day in marks:
            ordinal += 1
            mark = marks[day]
            entry = {'inizio':1, 'placebo':11}.get(rule)
            if (entry is None or ordinal == entry) and cash > fixed:
                gross = (cash-fixed)/(1+rate)
                units += gross/mark
                fees += cash-gross
                cash = 0
            if entry is not None and ordinal == entry+2:
                fee = units*mark*rate + fixed
                cash += units*mark-fee
                units = 0
                fees += fee
        nav = cash + (units*mark*(1-rate)-fixed if units else 0)
        factor = nav/(prev+deposit)
        index *= factor
        annual *= factor
        peak = max(peak,index)
        dd = max(dd,1-index/peak)
        if day.month == 12 and day.day == 31:
            years[day.year] = dict(nav_usd=nav,twr=annual-1)
            annual = 1
        prev = nav
        day += timedelta(days=1)
    return dict(nav_usd=nav,conferito_usd=total,commissioni_pagate_usd=fees,dd=dd,annual=years)

data = {a:prices(a) for a in spec['hashes']}
results = []
for stress in [False, True]:
    for flow in spec['monthly']:
        accounts = {r:account(data['GLOBAL' if r=='VT' else 'NASDAQ100'],r,flow,stress)
                    for r in ['inizio','placebo','Nasdaq','VT']}
        test = accounts['inizio']
        passed = test['dd'] <= .35 and all(test['nav_usd'] > accounts[r]['nav_usd'] for r in ['placebo','Nasdaq','VT']) and all(test['annual'][y]['twr'] > accounts[r]['annual'][y]['twr'] for y in test['annual'] for r in ['Nasdaq','VT'])
        results.append(dict(tariffa='stress' if stress else 'base',apporto=flow,conti=accounts,superato=passed))
print(json.dumps(dict(inizio_utc=start,fine_utc=now(),classe=spec['classe'],prereg_sha256=digest(Path('prereg.json')),codice_sha256=digest(Path(__file__)),riproduzione='Nella cartella dello studio: python3 studio.py (stdout JSON, UTC variabili)',scenari=results,verdetto='proseguire' if all(s['superato'] for s in results) else 'archiviare la regola'),indent=2))
