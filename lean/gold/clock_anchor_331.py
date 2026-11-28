"""Confronta gli orologi H1 e i quattro campioni tick preregistrati per GOLD-331."""
import argparse
import gzip
import hashlib
import json
import lzma
import struct
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

HOUR = 3600
QUARTER = 900


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def hourly(mid_bars, resolution):
    """Aggrega barre ordinate con open/close mid e conserva i buchi."""
    result = {}
    prev = None
    for timestamp, opening, closing in mid_bars:
        t = int(timestamp)
        if t != timestamp or t % resolution or (prev is not None and t <= prev):
            raise ValueError('Timestamp fuori griglia o non crescente')
        if not np.isfinite(opening + closing) or min(opening, closing) <= 0:
            raise ValueError('Prezzo non valido')
        h = t - t % HOUR
        if h not in result:
            result[h] = [opening, closing]
        else:
            result[h][1] = closing
        prev = t
    return result


def compare(start, end, feeds, reference, shifts):
    hours = [t for t in range(start, end, HOUR) if all(t in f for f in feeds.values())
             and all(start <= t + h*HOUR < end and t + h*HOUR in reference for h in shifts)]
    if len(hours) < 3:
        raise ValueError('Ore comuni insufficienti')
    result = {}
    for name, data in feeds.items():
        primary = np.array([data[t] for t in hours])
        diff = []
        for h in shifts:
            anchor = np.array([reference[t+h*HOUR] for t in hours])
            returns = np.log(primary[:,1] / primary[:,0])
            reference_returns = np.log(anchor[:,1] / anchor[:,0])
            corr = float(np.corrcoef(returns, reference_returns)[0,1])
            diff.append({'h':h, 'median_abs_open_usd':float(np.median(np.abs(primary[:,0]-anchor[:,0]))),
                         'corr_log_close_open':corr})
        result[name] = diff
    return {'common_hours':len(hours), 'aligned_timestamp_sha256':hashlib.sha256(
        np.array(hours,dtype='>i8').tobytes()).hexdigest(), 'feeds':result}


def verify_ticks(path, hour, bars):
    body = lzma.decompress(path.read_bytes())
    quarters = {}
    last = -1
    ticks = 0
    for ms, ask, bid, _, _ in struct.iter_unpack('>IIIff', body):
        if not last <= ms < 3600000 or not 0 < bid <= ask:
            raise ValueError('Tick fuori ordine, incrociato o estraneo all’ora')
        q = hour + ms // (1000 * QUARTER) * QUARTER
        side = (bid/1000, ask/1000)
        if q not in quarters:
            quarters[q] = [side, side]
        else:
            quarters[q][1] = side
        last = ms
        ticks += 1
    mid_errors, side_errors = [], []
    for q in range(hour,hour+HOUR,QUARTER):
        m = bars[q]
        for actual, expected in zip(quarters[q], [(m[1],m[5]),(m[4],m[8])], strict=True):
            mid_errors.append(abs(sum(actual)-sum(expected))/2)
            side_errors.extend(abs(a-e) for a,e in zip(actual,expected,strict=True))
    return {'sha256':digest(path), 'ticks':ticks, 'midpoints_compared':len(mid_errors),
            'midpoints_equal_at_0_001_usd':sum(d < 0.000500001 for d in mid_errors),
            'median_abs_mid_usd':float(np.median(mid_errors)), 'max_abs_mid_usd':max(mid_errors),
            'side_prices_compared':len(side_errors),
            'side_prices_equal_at_0_001_usd':sum(d < 0.0005 for d in side_errors),
            'max_abs_side_usd':max(side_errors)}


def run(protocol, official_protocol, hist, ex_dir, ex_manifest, mirror, mirror_meta, tick_dir):
    hours = json.loads(official_protocol.read_text())['hours']
    spec = json.loads(protocol.read_text())
    with gzip.open(mirror,'rt') as src:
        mirror_bars = json.load(src)
    anchor = hourly(((r[0],(r[1]+r[5])/2,(r[4]+r[8])/2) for r in mirror_bars), QUARTER)
    indexed_quarters = {r[0]:r for r in mirror_bars}
    with np.load(hist) as a:
        h_bars = hourly(zip(a['time'],(a['bid_open']+a['ask_open'])/2,
                            (a['bid_close']+a['ask_close'])/2, strict=True), HOUR)
    ex_expected = {r['month']:r['hourly_sha256'] for r in json.loads(ex_manifest.read_text())['archives']}
    manifest = json.loads(mirror_meta.read_text())
    monthly_meta = {m['month']:m for m in manifest['meta']}
    inputs = {'hist_sha256':digest(hist),'mirror_m15_gz_sha256':digest(mirror),
              'mirror_source':manifest['csv_mirror'],'months':{}}
    months = {}
    for month in spec['months']:
        year, m = map(int,month.split('-'))
        start = int(datetime(year,m,1,tzinfo=UTC).timestamp())
        end = int(datetime(year + (m==12),m%12+1,1,tzinfo=UTC).timestamp())
        matches = [p for p in ex_dir.glob(month+'-*.csv') if digest(p)==ex_expected[month]]
        if len(matches) != 1:
            raise ValueError('File Exness non identificabile '+month)
        a = np.loadtxt(matches[0], delimiter=',')
        ex = hourly(zip(a[:,0], (a[:,4]+a[:,8])/2, (a[:,7]+a[:,11])/2,strict=True),HOUR)
        inputs['months'][month] = {**monthly_meta[month],'exness_h1_sha256':ex_expected[month]}
        months[month] = compare(start,end,{'HistData':h_bars,'Exness':ex},anchor,spec['shifts_hours'])
    direct = {}
    for iso in hours:
        t = datetime.fromisoformat(iso)
        tick_file = tick_dir/(t.strftime('%Y-%m-%dT%H')+'.bi5')
        url = f'https://datafeed.dukascopy.com/datafeed/XAUUSD/{t:%Y}/{t.month-1:02}/{t:%d/%H}h_ticks.bi5'
        direct[iso] = {'url':url}
        if tick_file.is_file():
            recorded_url = tick_file.with_suffix('.url')
            if recorded_url.is_file():
                direct[iso]['effective_url'] = recorded_url.read_text().strip()
            direct[iso].update(verify_ticks(tick_file,int(t.timestamp()),indexed_quarters))
        else:
            direct[iso]['status'] = 'archivio non disponibile'
    return {'prereg_sha256':digest(protocol),'prereg_issuer_sha256':digest(official_protocol),
            'inputs':inputs,'months':months,'issuer_samples':direct}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol','official-protocol','hist','ex-dir','ex-manifest','mirror','mirror-meta','tick-dir','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = vars(parser.parse_args())
    out = args.pop('out')
    out.write_text(json.dumps(run(**args),ensure_ascii=False,allow_nan=False,indent=2)+'\n')
