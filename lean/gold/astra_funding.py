"""Campagna GOLD-FUNDING-01. Tariffe osservate, conti separati per contratto e intervallo."""
import argparse
from bisect import bisect_left, bisect_right

import csv
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from functools import partial
import gzip
import hashlib
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from . import engine
from .attribution import DEFAULT, write_atomic
from .funding_check import ROOT, checked_package, digest
from .run_job import json_bytes

CAMPAIGN = 'GOLD-FUNDING-01'
STOP = date(2026, 11, 13)
SOURCES = {
    'bvi': {'entity': 'OANDA Global Markets Ltd', 'contract': 'XAU/USD, public division 13 group 1',
            'tariff': 'signed USD per 10 troy ounces, includes posted settlement days',
            'minimum_oz_current': .1, 'oz_per_mt_lot': 100, 'official_minimum_lots_mt5': .001,
            'calendar': 'https://www.oanda.com/bvi-en/cfds/financing-costs/',
            'lot_source': 'https://www.oanda.com/bvi-en/cfds/hours-of-operation/',
            'minimum_source': 'https://help.oanda.com/bvi/en/faqs/minimum-trade-size.htm'},
    'jp': {'entity': 'OANDA Securities Japan', 'contract': 'XAUUSD, commodities MT calendar',
           'tariff': 'signed annual percent ACT/360 on the NY cutoff mark, before JPY conversion',
           'minimum_oz_current': 1, 'oz_per_mt_lot': 100, 'official_minimum_lots_mt': .01,
           'calendar': 'https://www.oanda.jp/commodity/financing',
           'lot_source': 'https://www.oanda.jp/commodity/lineup/',
           'minimum_source': 'https://help.oanda.jp/oanda/faq/show/1608?site_domain=default'}
}


def ny_cutoff(day):
    return int(datetime.combine(day, time(17), engine.NY).timestamp())


@dataclass(frozen=True)
class Rollover:
    cutoff: int
    days: int
    entity_code: str
    long: float
    short: float
    source_id: str

    def cashflow(self, ounces, usd_per_oz):
        side = self.long if ounces >= 0 else self.short
        if self.entity_code == 'bvi':
            return abs(ounces) * side / 10
        return abs(ounces) * usd_per_oz * (side / 100) * self.days / 360


def calendar(source, entity):
    path = source / f'oanda-{entity}-xauusd.csv'
    if entity == 'bvi':
        manifest = json.loads((source / 'oanda-bvi-manifest.json').read_text())
        if digest(path) != manifest['csv_sha256'] or (int(manifest['division_id']), int(manifest['trading_group_id'])) != (13, 1):
            raise ValueError('Identità o hash BVI divergente')
    else:
        manifest = json.loads((source / 'oanda-jp-calendar.json').read_text())
        if manifest['instrument'] != 'XAUUSD' or manifest['platform'] != 'MT':
            raise ValueError('Contratto giapponese diverso')
        jp = {}
        for month in manifest['months']:
            for item in month['data']:
                day = month['month'] + '-' + item['date'].split('月')[1].replace('日', '').zfill(2)
                if day in jp:
                    raise ValueError('Duplicato nella risposta mensile JP')
                jp[day] = item, month['sha256']
    history = {}
    with path.open(newline='') as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row['date'])
            t = ny_cutoff(day)
            days = int(row['days'])
            if days < 0:
                raise ValueError('Giorni di regolamento negativi')
            if entity == 'bvi':
                if datetime.fromisoformat(row['official_time_utc']).timestamp() != t or float(row['units_oz']) != 10:
                    raise ValueError('Timestamp/unità BVI diversi dal contratto')
                long, short = (float(row[k]) for k in ('long_daily_usd_10oz', 'short_daily_usd_10oz'))
                source_id = row['response_sha256']
            else:
                if row['observed'] != 'True' or row['currency'] != 'USD':
                    raise ValueError('Tariffa JP assente o valuta inattesa')
                long, short = (float(row[k]) for k in ('long_rate_percent', 'short_rate_percent'))
                original, source_id = jp[row['date']]
                if (long, short, days, 'USD') != (float(original['buy']), float(original['sell']),
                                                  original['days'], original['currency']):
                    raise ValueError('CSV JP diverso dalla pubblicazione congelata')
            if not all(math.isfinite(x) for x in (long, short)) or t in history:
                raise ValueError('Tariffa non finita o duplicata')
            if day.weekday() > 4 and days:
                raise ValueError('Il calendario GOLD non prevede questo evento weekend')
            if entity == 'bvi' and days == 0 and (long or short):
                raise ValueError('Importo inerente a giorno senza regolamento')
            history[t] = Rollover(t, days, entity, long, short, source_id)
    return history


def covered_dates(history, first, last):
    for delta in range((last-first).days+1):
        d = first+timedelta(days=delta)
        if ny_cutoff(d) not in history:
            raise ValueError(f'Rollover mancante nel calendario: {d}')


def age_by_reset(bars, history, first, last):
    ticks = bars['last_tick_utc']
    ages = {}
    for t, row in history.items():
        day = datetime.fromtimestamp(t, engine.NY).date()
        if first <= day <= last and ticks[0] < t <= ticks[-1] and row.days:
            i = int(np.searchsorted(ticks, t, side='left'))-1
            ages[day] = float(t-ticks[i])
    return ages


def longest_fresh(first, last, ages):
    bad = sorted(d for d, age in ages.items() if age > 600.)
    runs = []
    start = first
    for cut in bad+[last+timedelta(days=1)]:
        if start < cut:
            runs.append((start, cut-timedelta(days=1)))
        start = cut+timedelta(days=1)
    if not runs:
        raise ValueError('Nessun tratto di date interamente fresco')
    return max(runs, key=lambda x: ((x[1]-x[0]).days, -x[0].toordinal()))


class CalendarAccount(engine.Account):
    def __init__(self, costs, *, rates, step_oz):
        super().__init__(costs)
        self.rates = rates
        self.step_oz = step_oz

    def finance(self, t, model_days, mark):
        rate = self.rates[t]
        if self.qty:
            amount = rate.cashflow(self.qty*self.step_oz, mark/self.step_oz)
            self.cash += amount
            self.cost['funding'] -= amount
            self.episode_pnl += amount
            self.funding.append([t, self.qty, mark, rate.days, amount])


def close_enough(a, b):
    if not math.isclose(a, b, abs_tol=2e-6, rel_tol=1e-11):
        raise ArithmeticError(f'Riconciliazione fallita: {a} / {b}')


def fixed_path(account, adjustments):
    """Revalue every date and contribution of the constant account, preserving all fills."""
    times = []
    amounts = []
    cumulative = 0.
    for t, diff in adjustments:
        cumulative += diff
        times.append(t)
        amounts.append(cumulative)

    def before(t):
        idx = bisect_right(times, t)-1
        return amounts[idx] if idx >= 0 else 0.

    units = engine.INITIAL
    high = 1.
    worst = 0.
    deposits = iter(account['flows'])
    flow = next(deposits, None)
    curve = []
    for day, nav, contribution, _ in account['curve']:
        end = (engine.day_number(day)+1)*engine.DAY
        while flow and flow[0] < end:
            t, usd, original_nav = flow
            adjusted = original_nav + before(t)
            if adjusted <= 0:
                raise ValueError('NAV non positivo nel controfattuale a quantità fisse')
            units += usd/(adjusted/units)
            flow = next(deposits, None)
        value = nav+before(math.nextafter(end,-math.inf))
        unit = value / units
        high = max(high, unit)
        worst = max(worst, 1-unit/high)
        curve.append([day, value, contribution, unit])
    if flow is not None:
        raise ArithmeticError('Flusso successivo al termine della curva')
    return {'final': curve[-1][1], 'twr': curve[-1][3]-1, 'drawdown': worst, 'curve': curve}


def audit_and_fixed(account, plan, rates, step, costs, *, constant):
    """Separate cash/position replay from trade tickets; independently reprice each reset."""
    trades = account['trades']
    times = [tr['fill_time'] for tr in trades]
    signed_qty = 0
    cash = engine.INITIAL+sum(f[1] for f in account['flows'])
    for trade in trades:
        dq = trade['qty']
        fill = trade['ask'] if dq > 0 else trade['bid']
        close_enough(trade['fill'], fill)
        signed_qty += dq
        if signed_qty != trade['position']:
            raise ArithmeticError('Posizione divergente')
        cash -= dq*fill + abs(dq)*(costs.commission+costs.slippage)
    events = [ev for ev in plan.events if ev[1] == 0]
    adjustments = []
    signed_original = signed_calendar = 0.
    ticks = plan.bars['last_tick_utc']
    rows = {}
    for line in account['funding']:
        if line[0] in rows:
            raise ArithmeticError('Rollover duplicato')
        rows[line[0]] = line
    for t, _, model_days, _ in events:
        j = bisect_left(times, t)-1
        qty = trades[j]['position'] if j >= 0 else 0
        idx = int(np.searchsorted(ticks, t, side='left'))-1
        mark = (plan.bars['bid_close'][idx]+plan.bars['ask_close'][idx])/2
        rate = rates[t]
        posted = rate.cashflow(qty*step, mark/step)
        simple_rate = costs.long_rate if qty >= 0 else costs.short_rate
        old = -abs(qty)*mark*simple_rate*model_days/365 if constant else posted
        if qty:
            actual = rows.pop(t)
            close_enough(actual[1], qty)
            close_enough(actual[2], mark)
            close_enough(actual[-1], -old if constant else posted)
        signed_original += old
        signed_calendar += posted
        adjustments.append((t, posted-old))
    if rows:
        raise ArithmeticError('Rollover inatteso nei registri')
    close_enough(-signed_original, account['summary']['costs']['funding'])
    cash += signed_original
    close_enough(cash, account['summary']['residual_cash'])
    bid, ask = account['last_quote']
    end = cash+signed_qty*(bid if signed_qty >= 0 else ask)-abs(signed_qty)*(costs.commission+costs.slippage)
    close_enough(end, account['summary']['final'])
    fixed = fixed_path(account, adjustments)
    close_enough(fixed['final'], end+signed_calendar-signed_original)
    fixed['funding_cost_usd'] = -signed_calendar
    return fixed, {'fills_checked': len(trades), 'scheduled_resets_checked': len(events),
                   'final_cash_residual_usd': float(cash-account['summary']['residual_cash'])}


def load_frozen(root, alias):
    specs = []
    for path in (root/'specs').glob('*.json'):
        spec = json.loads(path.read_text())
        if spec['config']['id'] == alias:
            specs.append((spec, path))
    if len(specs) != 1:
        raise ValueError(f'Alias non univoco {alias}')
    spec, path = specs[0]
    freeze = spec['freeze']
    release = root/'versions'/freeze['version']
    archived = json.loads((root/'jobs'/spec['id']/'result.json').read_text())
    if json.loads((release/'freeze.json').read_text()) != freeze:
        raise ValueError('Congelamento non autentico')
    for filename, expected in freeze['inputs'].items():
        if digest(Path(filename)) != expected:
            raise ValueError('Input congelato modificato')
    driver, _ = checked_package(release, freeze)
    with np.load(freeze['grid'], allow_pickle=False) as archive:
        mask = archive['time'] >= freeze['warmup_epoch']
        bars = {k:archive[k][mask] for k in archive.files}
    orders = driver.build_orders(bars, spec['config'])
    raw = driver.json_bytes(sorted((int(k),v) for k,v in orders.items()))
    sha = hashlib.sha256(raw).hexdigest()
    if (archived['signal_digest'], archived['config'], archived['source_release']) != (sha,alias,freeze['version']):
        raise ValueError('La replica non corrisponde ai segnali congelati')
    return bars, orders, dict(alias=alias, job=spec['id'], release=freeze['version'], signal_sha256=sha,
                              grid_sha256=freeze['inputs'][freeze['grid']], spec_sha256=digest(path))


def minimal(account):
    summary = account['summary']
    return {k:summary[k] for k in ('final','twr','drawdown','executions','turnover','margin_closeouts',
                                    'peak_entry_exposure','contributed','costs','exposure')}


def fills(account):
    return {(row['fill_time'],row['reason']):row['qty'] for row in account['trades']}


def run_account(plan, orders, monthly, rates, step, is_pac):
    costs = replace(engine.SCENARIOS['base'], commission=.05*step, slippage=.05*step)
    basic = engine._account(plan, orders, monthly, costs, is_pac)
    variable = engine._account(plan, orders, monthly, costs, is_pac,
                               account_factory=partial(CalendarAccount, rates=rates, step_oz=step))
    fixed, check_base = audit_and_fixed(basic, plan, rates, step, costs, constant=True)
    _, check_variable = audit_and_fixed(variable, plan, rates, step, costs, constant=False)
    if [f[:2] for f in basic['flows']] != [f[:2] for f in variable['flows']]:
        raise ArithmeticError('Flussi non allineati')
    a, b = fills(basic), fills(variable)
    different = sum(a.get(k) != b.get(k) for k in a.keys() | b.keys())
    ledger = {'constant': basic, 'posted': variable, 'fixed_curve': fixed.pop('curve')}
    short = dict(constant=minimal(basic), fixed=fixed, posted=minimal(variable),
                 changed_fill_events=different, fixed_to_posted_usd=variable['summary']['final']-fixed['final'],
                 checks={'constant':check_base,'posted':check_variable})
    return short, ledger


def ledger_write(file, records):
    with file.open('wb') as stream, gzip.GzipFile(fileobj=stream,mode='wb',mtime=0) as z:
        z.write(json_bytes(records))
    return digest(file)


def main(root, target):
    registration = json.loads((target/'prereg.json').read_text())
    sources = root/'verifiche/fonti-20261128'
    for name, sha in registration['inputs'].items():
        if digest(sources/name) != sha:
            raise ValueError(f'Impronta diversa rispetto alla preregistrazione: {name}')
    if registration['aliases'] != list(DEFAULT) or registration['monthly_usd'] != [500,0]:
        raise ValueError('Disegno sperimentale diverso')
    tables = {entity:calendar(sources, entity) for entity in ('bvi','jp')}
    profiles = [('BVI-1oz','bvi',1.), ('JP-1oz','jp',1.), ('BVI-0.1oz','bvi',.1), ('JP-fresh-1oz','jp',1.)]
    manifest = {}
    rows = []
    with tempfile.TemporaryDirectory(dir=target) as temp:
        stage = Path(temp)/'history'
        stage.mkdir()
        for alias in DEFAULT:
            bars, orders, provenance = load_frozen(root, alias)
            for case, entity, step in profiles:
                rates = tables[entity]
                first = datetime.fromtimestamp(min(rates), engine.NY).date()
                last = min(STOP,datetime.fromtimestamp(bars['last_tick_utc'][-1],timezone.utc).date())
                covered_dates(rates, first, last)
                ages = age_by_reset(bars,rates,first,last)
                if case == 'JP-fresh-1oz':
                    first, last = longest_fresh(first,last,ages)
                    ages = {d:v for d,v in ages.items() if first <= d <= last}
                # Le quantità sono interi di step once. Prezzare lo step in USD conserva
                # ogni formula di margine, attrito e P&L nel ledger COLLATERALIZZATO.
                scaled = {k:(v*step if k in ('bid_open','ask_open','bid_close','ask_close') else v) for k,v in bars.items()}
                plan = engine.prepare(scaled,first.isoformat(),last.isoformat())
                scaled_orders = {k:({**v,'stop_distance':v['stop_distance']*step}
                                    if v.get('stop_distance') is not None else v) for k,v in orders.items()}
                manifest[case] = dict(entity=entity, step_oz=step,start=first.isoformat(),end=last.isoformat(),
                    feed_first_epoch=float(plan.first_ticks[0]),feed_last_epoch=float(plan.bars['last_tick_utc'][-1]),
                    positive_settlement_dates=len(ages),max_mark_age_seconds=max(ages.values()),
                    positive_dates_with_mark_older_than_10min=sum(v>600 for v in ages.values()),
                    first_day_initial_position='flat',execution_fees_usd_per_oz_side=.05,slippage_usd_per_oz_side=.05)
                for monthly in registration['monthly_usd']:
                    role_results = {}
                    for role in ('strategy','pac'):
                        suffix = f'{case}-{alias if role=="strategy" else "PAC"}-{monthly}'
                        path = stage/(suffix+'.json.gz')
                        if role=='pac' and path.exists():
                            role_results[role] = next(r['pac'] for r in rows if r['case']==case and r['monthly']==monthly)
                            continue
                        result, ledger = run_account(plan, scaled_orders if role=='strategy' else {},monthly,rates,step,role=='pac')
                        result['ledger_sha256'] = ledger_write(path,ledger)
                        result['ledger'] = path.name
                        role_results[role] = result
                    gaps = {m:role_results['strategy'][m]['final']-role_results['pac'][m]['final'] for m in ('constant','fixed','posted')}
                    rows.append(dict(case=case, monthly=monthly, **provenance, **role_results,delta_usd=gaps))
        # I file giornalieri di tariffa e i registri completi restano nel deposito locale.
        for case, table in tables.items():
            ledger_write(stage/(case+'-tariffe.json.gz'),[asdict(r) for r in table.values()])
        report = dict(campaign=CAMPAIGN,registered_utc=registration['registered_utc'],methods=['constant','fixed','posted'],
                      source_inputs=registration['inputs'],source_terms=SOURCES,profiles=manifest,results=rows,
                      driver_sha256=digest(Path(__file__)),engine_sha256=digest(Path(engine.__file__)),
                      limitations=['USD denominated research instrument and HistData execution. JP native client JPY FX and broker cutoff fixes unavailable.',
                                   'JP full interval uses the latest observed mark before cutoff including holiday/stale marks. JP-fresh reports the longest continuous interval with all positive dates within ten minutes.',
                                   'BVI posted cash amounts are rounded per 10 oz. Costs, margin and execution remain research assumptions; current minimum sizes do not establish a historical terms series.',
                                   'All intervals are observed. New accounts are flat at inception and wait for the next scheduled strategy instruction. Results do not confirm any annual GOLD-01 candidate.'])
        (stage/'results.json').write_bytes(json_bytes(report))
        report['completed_utc'] = datetime.now(timezone.utc).isoformat()
        existing = target/'history'
        if existing.exists():
            if (existing/'results.json').read_bytes() != (stage/'results.json').read_bytes():
                raise ValueError('Risultato diverso dalla campagna esistente: usare una distinta directory/versione')
        else:
            stage.rename(existing)
        write_atomic(target/'report.json',lambda f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--target',type=Path,default=ROOT.parent/CAMPAIGN)
    args=parser.parse_args()
    output=main(args.root,args.target)
    print(f"{output['campaign']} · {len(output['results'])} confronti appaiati")
