"""Audit campionario su CSV del provider. Richiede il ledger privato e gli archivi locali."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

UTC = timezone.utc
HOUR = 3_600_000
DAY = 24 * HOUR
GAP = HOUR // 4
CUT = int(datetime.fromisoformat('2026-11-28T14:55:36+00:00').timestamp() * 1000)
START = int(datetime.fromisoformat('2026-09-03T15:12:16+00:00').timestamp() * 1000)
DTYPE = np.dtype([('ms', '<i8'), ('bid', '<f8'), ('ask', '<f8')])
DEFAULT = Path.home() / '.local/share/quant-monitor/annaly'


def epoch(s):
    return int(datetime.fromisoformat(s).timestamp() * 1000)


def stamp(t):
    return datetime.fromtimestamp(t/1000, UTC).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3] + 'Z'


def select(signals):
    groups = defaultdict(list)
    for row in sorted(signals, key=lambda r: (epoch(r['published']), r['id'])):
        if row['valid_stop'] and row['target_template_valid']:
            groups[datetime.fromtimestamp(epoch(row['published'])/1000, UTC).strftime('%Y-%m')].append(row)
    return [r for rows in groups.values() for r in rows[:2]]


def source_rows(market, left, right):
    """Read CSV independently. Binary data are used only later to verify converter parity."""
    lo, hi = stamp(left).encode(), stamp(right).encode()
    first, last = lo[:7], hi[:7]
    all_rows = []
    for archive in sorted(market.glob('Exness_XAUUSD_*.zip')):
        parts = archive.stem.split('_')[2:]
        month = '-'.join(parts[:2]).encode()
        if month < first or month > last or ((month == b'2026-11') != (len(parts)==3)):
            continue
        if len(parts)==3 and not lo[:10] <= '-'.join(parts).encode() <= hi[:10]:
            continue
        with ZipFile(archive) as z, z.open(archive.stem + '.csv') as f:
            if f.readline().strip() != b'"Exness","Symbol","Timestamp","Bid","Ask"':
                raise ValueError('CSV inatteso')
            for line in f:
                t = line[19:43]
                if t < lo:
                    continue
                if t > hi:
                    break
                if not line.startswith(b'"exness","XAUUSD","') or line[43:45] != b'",':
                    raise ValueError('Schema delle quotazioni inatteso')
                bid, ask = line[45:].split(b',')
                utc = datetime.fromisoformat(t.decode()).timestamp()
                all_rows.append((round(utc*1000), float(bid), float(ask)))
    return np.array(all_rows, dtype=DTYPE)


def converted_rows(market, left, right):
    chunks = []
    for p in sorted(market.glob('*.ticks')):
        data = np.memmap(p, DTYPE, 'r')
        i = data['ms'].searchsorted(left)
        j = data['ms'].searchsorted(right, side='right')
        if j>i:
            chunks.append(data[i:j])
    return np.concatenate(chunks) if chunks else np.empty(0, DTYPE)


def asof(market, t):
    for p in sorted(market.glob('*.ticks'), reverse=True):
        q = np.memmap(p, DTYPE, 'r')
        i = q['ms'].searchsorted(t, side='right') - 1
        if i >= 0:
            return q[i]
    raise ValueError('Quotazione as-of assente')


def after(market, t):
    for p in sorted(market.glob('*.ticks')):
        q = np.memmap(p, DTYPE, 'r')
        i = q['ms'].searchsorted(t)
        if i < len(q):
            return q[i]
    raise ValueError('Prima quotazione futura assente')


def passive(market, deposit, multi, slip, fee, funding):
    # Eventi separati: il deposito accredita il conto anche a mercato chiuso.
    flows = {epoch('2026-10-01T00:00:00+00:00'): deposit, epoch('2026-11-01T00:00:00+00:00'): deposit}
    opens = {int(after(market, t)['ms']) for t in (START, *flows)}
    cash = 10_000.
    qty = 0
    midnight = set(range((START//DAY+1)*DAY,CUT+1,DAY))
    for time in sorted(set(flows) | opens | midnight):
        q = asof(market, time)
        mid = (q['ask'] + q['bid'])/2
        if time in midnight:
            cash -= qty * mid * funding / 365.25
        cash += flows.get(time, 0)
        if time in opens:
            ask = mid + multi*(q['ask']-q['bid'])/2
            size = int(max(0, cash)/(ask+slip+fee))
            qty += size
            cash -= size*(ask+slip+fee)
    q = asof(market, CUT)
    bid = (q['ask']+q['bid'])/2 - multi*(q['ask']-q['bid'])/2
    return cash + qty*(bid-slip-fee)


def independent(row, ticks, latency, widen, slip):
    # Every individual tick is processed once in the source sequence, including equal timestamps.
    start = epoch(row['available'])+latency*1000
    updates = sorted(
        (epoch(e['available'])+latency*1000, e['id'], e['operations'])
        for e in row['updates'] if e['operations'] and epoch(e['available'])+latency*1000 >= start
    )
    supported = {'cancel','close','move_entry','breakeven','move_stop','partial','partial_unspecified','move_target'}
    unseen = {o['kind'] for _,__,items in updates for o in items} - supported
    if unseen:
        raise ValueError(f'Sample contains unaudited update kinds: {sorted(unseen)}')
    sign = 1 if row['side']=='buy' else -1
    low, high, stop = row['low'], row['high'], row['stop']
    open_time = None
    entry_index = None
    close_index = None
    uncertainties = []
    uncertain = False
    entry_px = None
    exits = []
    legs = set(range(3))
    levels = [None, None, None]
    i = 0
    last = start
    gap = False
    state = None
    expiry = start + 4*HOUR

    def base_outcome():
        return dict(state=state, entry=open_time, entry_px=entry_px, exits=exits,
                    gap=gap, uncertain_management=uncertain, entry_index=entry_index, close_index=close_index,
                    uncertainties=uncertainties)

    for row_index, (t, raw_bid, raw_ask) in enumerate(ticks):
        t = int(t)
        if t < start:
            continue
        if t > CUT:
            break
        mid = (raw_ask+raw_bid)/2
        half = (raw_ask-raw_bid)*widen/2
        quote_in = mid + sign*half
        quote_out = mid - sign*half
        price_out = quote_out - sign*slip
        while i < len(updates) and updates[i][0] <= min(t, expiry):
            when, _, ops = updates[i]
            if open_time is not None and when >= expiry:
                break
            i += 1
            for op in ops:
                k = op['kind']
                if open_time is not None and (op.get('optional') or k=='partial_unspecified' or (k=='move_target' and op.get('scope')!='all')):
                    uncertain = True
                    uncertainties.append(when)
                if open_time is None:
                    if k in ('close','cancel'):
                        gap |= when-last > GAP
                        state = 'cancelled'
                        return base_outcome()
                    if k=='move_entry':
                        low, high = op['low'], op['high']
                        stop = op['stop'] if op.get('stop') is not None else stop
                elif k=='close':
                    exits.append((t, float(price_out), 'close', None, None))
                    legs.clear()
                    break
                elif k=='breakeven':
                    stop = entry_px
                elif k=='move_stop':
                    stop = op['price']
                elif k=='partial':
                    exits.append((t, float(price_out), 'partial', None, op['fraction']))
                elif k=='partial_unspecified':
                    uncertain = True
                elif k=='move_target' and legs:
                    for idx in (sorted(legs) if op.get('scope')=='all' else [min(legs)]):
                        levels[idx] = op['price']
            if not legs:
                break
        if open_time is None and t > expiry:
            gap |= expiry-last > GAP
            state = 'unresolved_entry' if gap else 'never_entered'
            break
        gap |= t-last>GAP
        last = t
        if open_time is None:
            if not low <= quote_in <= high:
                continue
            open_time = t
            entry_index = row_index
            entry_px = float(quote_in + sign*slip)
            expiry = open_time + DAY
            levels = [entry_px+sign*5., entry_px+sign*20., None]
        if legs:
            if t >= expiry:
                exits.append((t, float(price_out), 'expiry', None, None))
                legs.clear()
            elif sign*(quote_out-stop)<=0:
                exits.append((t, float(price_out), 'stop', None, None))
                legs.clear()
            else:
                for leg in sorted(legs):
                    if levels[leg] is not None and sign*(quote_out-levels[leg])>=0:
                        exits.append((t, float(price_out), 'target', leg, None))
                        legs.remove(leg)
        if not legs:
            close_index = row_index
            state='resolved'
            break
    if state is None:
        if open_time is None:
            gap |= min(expiry,CUT)-last>GAP
            state='never_entered' if expiry<=CUT and not gap else 'unresolved_entry'
        else:
            gap |= min(expiry,CUT)-last>GAP
            state='unresolved_exit'
    return base_outcome()


def claim_check(signal, p, claim, ticks, lag):
    """Prova prezzo dimostrabile sulla finestra osservabile, fermandosi sulla riga dello stop."""
    instr = epoch(signal['available'])
    deadline = epoch(claim['published'])
    kind = claim['claim']['kind']
    ix = p['entry_index']
    if (claim.get('edited') or instr>deadline or deadline>CUT or deadline-instr>7*DAY
            or ix is None or p['entry']>deadline or kind not in ('pips','stop_hit')):
        return 'unverifiable'
    last = int(np.searchsorted(ticks['ms'],deadline,side='right'))-1
    if any(t<=deadline for t in p['uncertainties']):
        return 'unverifiable'

    def continuous(a,b,rows):
        return all(float(t2)-float(t1)<=GAP for t1,t2 in zip(
            np.r_[a,rows['ms']],np.r_[rows['ms'],b]))

    data = ticks[np.searchsorted(ticks['ms'],instr+1000*lag):ix+1]
    if not continuous(instr+lag*1000,p['entry'],data):
        return 'unverifiable'
    closed = p['close_index'] is not None and p['close_index'] <= last
    path = ticks[ix:min(last,p['close_index'] if closed else last)+1]
    if not len(path) or not continuous(p['entry'],int(path[-1]['ms']) if closed else deadline,path):
        return 'unverifiable'
    if kind=='stop_hit':
        return 'supported' if closed and p['exits'][-1][2]=='stop' else 'unverifiable'
    count=claim['claim'].get('pips')
    if not count or count<=0:
        return 'unverifiable'
    side = signal['side']
    def best(quote_rows, price):
        return float(quote_rows['bid'].max()-price if side=='buy' else price-quote_rows['ask'].min())
    if best(path,p['entry_px'])+1e-8>=.1*count:
        return 'supported'
    bounds=[signal['low'] if side=='buy' else signal['high']]
    for update in signal['updates']:
        if epoch(update['available'])<=deadline:
            bounds.extend(o['low'] if side=='buy' else o['high'] for o in update['operations'] if o['kind']=='move_entry')
    absolute = ticks[np.searchsorted(ticks['ms'],instr):last+1]
    if not len(absolute) or not continuous(instr,deadline,absolute):
        return 'unverifiable'
    optimistic = best(absolute,min(bounds) if side=='buy' else max(bounds))
    return 'contradicted' if optimistic+1e-8 < .1*count else 'unverifiable'


MODELS = {'base':(5,1,.05,.035,.05),'adverse':(60,1.5,.20,.07,.08)}


def main(opts):
    root = opts.private/'TELEGRAM-ANNALY-01'
    market = opts.private/'market'
    items = select(json.loads((root/'signals.json').read_text()))
    private = json.loads((root/'replay-private.json').read_text())
    public = json.loads((opts.public/'replay.json').read_text())
    ref = {name:{row['id']:row for row in private[name]['model_paths']} for name in MODELS}
    claims = {c['id']:c['verdict'] for c in json.loads((root/'price-claims.json').read_text())}
    sample_verdicts = Counter()
    stats = defaultdict(Counter)
    coverage = Counter()
    for row in items:
        first_time = epoch(row['available'])
        last_time = min(CUT, first_time + 4*HOUR + 5*DAY + 60_000)
        q = source_rows(market, first_time, last_time)
        indexed = converted_rows(market, first_time, last_time)
        # Repeated quotes across overlapping windows deliberately count once per window.
        coverage['windows'] += 1
        coverage['rows_including_overlapping_windows'] += len(q)
        coverage['windows_identical_to_binary'] += int(np.array_equal(q, indexed))
        for name, (lag, multi, slip, _, __) in MODELS.items():
            result = independent(row, q, lag, multi, slip)
            target = ref[name][row['id']]
            if name=='base':
                for u in row['updates']:
                    if u.get('claim'):
                        verdict = claim_check(row,result,u,q,lag)
                        sample_verdicts[verdict]+=1
                        stats[name]['sample_claim_mismatches']+=int(verdict!=claims.get(u['id']))
                        stats[name]['sample_claims']+=1
            stats[name]['tickets']+=1
            stats[name]['entry_observed']+=int(result['entry'] is not None)
            stats[name]['exit_components']+=len(result['exits'])
            for field in ('state','gap','uncertain_management','entry'):
                stats[name][field+'_mismatches']+=int(result[field]!=target.get(field))
            px = result['entry_px']
            equivalent = px==target.get('entry_px') or (px is not None and target.get('entry_px') is not None and abs(px-target['entry_px'])<1e-8)
            stats[name]['entry_price_mismatches']+=int(not equivalent)
            target_exits = [(o['t'],o['px'],o['action'],o.get('leg'),o.get('fraction')) for o in target['exits']]
            matches = len(target_exits)==len(result['exits']) and all(
                a[0]==b[0] and abs(a[1]-b[1])<1e-8 and a[2:]==b[2:] for a,b in zip(result['exits'],target_exits))
            stats[name]['tickets_with_exit_mismatches']+=int(not matches)
    pac = {}
    for name, (_,multi,slip,fee,funding) in MODELS.items():
        pac[name] = {}
        for deposit in (0,500):
            value = passive(market,deposit,multi,slip,fee,funding)
            delta = value-public['scenarios'][name]['accounts'][str(deposit)]['pac_gold_usd']
            pac[name][str(deposit)] = dict(ending_usd=round(float(value),4),delta_to_engine_usd=round(float(delta),6))
    report = dict(dataset='Exness XAUUSD CSV: monthly September and October 2026, independently dated daily archives in November.',
                  selection='First two eligible tickets in each UTC publication month, selected by publication and internal sequence before observing path outcomes.',
                  sample_by_month=dict(Counter(x['published'][:7] for x in items)),coverage=dict(coverage),
                  comparison=dict(stats),sample_claims_verdicts=dict(sample_verdicts),passive_control=pac,
                  scope='Observed price-path transitions under assumed latency and costs. The selected sample tests software against Exness quotes. It does not establish trader fills or completeness.')
    path = opts.public/'audit'/'verification.json'
    path.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('public', type=Path, help='Risultati TELEGRAM-ANNALY-01 del replay')
    parser.add_argument('--private', type=Path, default=DEFAULT)
    main(parser.parse_args())
