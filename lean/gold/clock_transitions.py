"""Audit degli orologi XAU/USD e replay GOLD-OROLOGI-02. Non modifica la griglia originale."""
import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import struct
import zipfile
from zoneinfo import ZoneInfo

import numpy as np

from .astra_controls import FrozenStudy
from .clock_anchor_331 import digest, hourly
from .feed_crosscheck import START, END, clipped, economics, epoch, signal_difference, initial_window
from .funding_check import ROOT
from .run_job import json_bytes

HOUR = 3600
DAY = 24 * HOUR
LAGS = (-1, 0, 1)
NY = ZoneInfo('America/New_York')
UK = ZoneInfo('Europe/London')
CLOCKS = ('fixed', 'US', 'EU')


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    body = (json.dumps(json.loads(json_bytes(obj)), ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode()
    if path.suffix == '.gz':
        body = gzip.compress(body, mtime=0)
    path.write_bytes(body)


def iso(t):
    return datetime.fromtimestamp(t, UTC).isoformat()


def corrected_hour(t, policy):
    """La barra in input rappresenta l'ora del file più cinque; verifica le conversioni inverse."""
    base = datetime.fromtimestamp(t, UTC)
    if policy == 'fixed':
        return int(t)
    if policy not in ('US', 'EU'):
        raise ValueError(policy)
    raw = (base - timedelta(hours=5)).replace(tzinfo=None)
    candidates = []
    for shift in (0, -1):
        at = base + timedelta(hours=shift)
        if policy == 'US':
            local = at.astimezone(NY).replace(tzinfo=None)
        else:
            local = (at - timedelta(hours=5) + at.astimezone(UK).dst()).replace(tzinfo=None)
        if local == raw:
            candidates.append(int(at.timestamp()))
    if len(candidates) != 1:
        raise ValueError('Ora testuale inesistente o ambigua: ' + raw.isoformat())
    return candidates[0]


def convert(bars, policy):
    hours = bars['time']
    mapped = np.array([corrected_hour(int(t), policy) for t in hours], dtype='i8')
    if np.any(np.diff(mapped) <= 0):
        raise ValueError('Due H1 si sovrappongono dopo la conversione')
    delta = mapped - hours
    out = dict(bars, time=mapped, first_tick_utc=bars['first_tick_utc']+delta, last_tick_utc=bars['last_tick_utc']+delta)
    if not np.all((mapped <= out['first_tick_utc']) & (out['first_tick_utc'] <= out['last_tick_utc'])
                  & (out['last_tick_utc'] < mapped + HOUR)):
        raise ValueError('Bordi non riconciliati')
    return out


def tick_sample(file, candidates):
    target = {d.strftime('%Y%m%d %H').encode(): [] for d in candidates}
    stamp = candidates[0].strftime('%Y%m')
    with zipfile.ZipFile(file) as archive, archive.open(f'DAT_ASCII_XAUUSD_T_{stamp}.csv') as rows:
        for line in rows:
            key = line[:11]
            if key in target:
                tm, bid, ask, _ = line.split(b',')
                values = [Decimal(p.decode()) * 1000 for p in (bid, ask)]
                if any(v != int(v) for v in values):
                    raise ValueError('Quotazione raw con precisione superiore al riferimento')
                ms = int(tm[11:13])*60000 + int(tm[13:15])*1000 + int(tm[15:18])
                target[key].append((ms, int(values[0]), int(values[1])))
    return [target[d.strftime('%Y%m%d %H').encode()] for d in candidates]


def raw_probe(prereg, gold, prior, bars):
    manifest = {m['month']:m for m in read(gold/'data/manifest.json')['sources']}
    anchors = {datetime.fromisoformat(k):v for k,v in read(prior/'orologi/misure.json')['issuer_samples'].items()}
    results = {}
    for hour in prereg['official_hours']:
        stamp = datetime.fromisoformat(hour)
        month = stamp.strftime('%Y%m')
        name = f'DAT_ASCII_XAUUSD_T_{month}.zip'
        alternatives = [p/name for p in (gold/'archives', gold.parent/'market-downloads')]
        z = next(p for p in alternatives if p.exists() and digest(p)==manifest[month]['zip_sha256'])
        bi5 = gold/'archives/dukascopy-clock'/(stamp.strftime('%Y-%m-%dT%H')+'.bi5')
        if digest(bi5) != anchors[stamp]['sha256']:
            raise ValueError('Campione Dukascopy divergente')
        counter = Counter((ms,bid,ask) for ms,ask,bid,_,_ in struct.iter_unpack('>IIIff',lzma.decompress(bi5.read_bytes())))
        textual = [stamp - timedelta(hours=off) for off in (5,4)]
        cases = {}
        for raw, ticks in zip(textual, tick_sample(z,textual), strict=True):
            ts = int((raw+timedelta(hours=5)).timestamp())
            n = int(np.searchsorted(bars['time'], ts))
            seen = len(ticks)
            grid_match = None
            if seen:
                if n==len(bars['time']) or bars['time'][n] != ts:
                    raise ValueError('Raw presente ma ora assente dalla griglia di riferimento')
                indices = np.argsort([x[0] for x in ticks], kind='stable')
                actual = [ticks[indices[0]],ticks[indices[-1]]]
                edges = [(round((bars[t][n]-ts)*1000),round(bars[b][n]*1000),round(bars[a][n]*1000))
                         for t,b,a in [('first_tick_utc','bid_open','ask_open'),('last_tick_utc','bid_close','ask_close')]]
                grid_match = (actual==edges and int(bars['ticks'][n])==seen)
            overlap = sum((counter & Counter(ticks)).values())
            cases[raw.strftime('%Y%m%d %H')]=dict(csv_rows=seen, matches_same_ms_bid_ask=overlap,
                frozen_H1_number_and_edges_exact=grid_match, original_grid_utc=iso(ts))
        results[hour]=dict(hist_zip=name,hist_zip_sha256=manifest[month]['zip_sha256'],bi5_sha256=digest(bi5),
                           duka_count=sum(counter.values()),textual_hours=cases)
    return results


def metrics(primary, reference):
    """Apertura assoluta e corpo H1 sugli stessi timestamp per tutti e tre i lag."""
    n = len(primary)
    if n<4:
        return {'hours':n, 'lag':None}
    a = np.array(primary)
    ret = np.log(a[:,1]/a[:,0])
    rows = {}
    for h, prices in zip(LAGS,reference,strict=True):
        other = np.array(prices)
        r = np.log(other[:,1]/other[:,0])
        corr = float(np.corrcoef(ret,r)[0,1]) if np.std(ret)>0 and np.std(r)>0 else None
        rows[str(h)] = dict(median_abs_open=float(np.median(np.abs(a[:,0]-other[:,0]))),corr_log_body=corr)
    err = [r['median_abs_open'] for r in rows.values()]
    corr = [r['corr_log_body'] for r in rows.values()]
    winner = None
    if None not in corr and err.count(min(err))==1 and corr.count(max(corr))==1 and err.index(min(err))==corr.index(max(corr)):
        winner = LAGS[err.index(min(err))]
    return {'hours':n, 'lag':winner, 'metrics':rows}


def clocks(prereg, hist, gold, prior):
    original = hourly(zip(hist['time'],(hist['bid_open']+hist['ask_open'])/2,
                          (hist['bid_close']+hist['ask_close'])/2,strict=True), HOUR)
    anchor_dir = gold/'archives/dukascopy-clock'
    mirror_path = anchor_dir/'duka-mirror-2022-2025.json.gz'
    if digest(mirror_path) != read(prior/'orologi/misure.json')['inputs']['mirror_m15_gz_sha256']:
        raise ValueError('Mirror diverso dal campione anteriore')
    with gzip.open(mirror_path,'rt') as f:
        arr=json.load(f)
    duka = hourly(((r[0],(r[1]+r[5])/2,(r[4]+r[8])/2) for r in arr),900)
    ex = {}
    ex_files = {}
    for r in read(prior/'feed/fonti.json')['archives']:
        m = r['month']
        p = next(p for p in (gold/'exness-xauusd/hourly').glob(m+'-*.csv') if digest(p)==r['hourly_sha256'])
        arr = np.loadtxt(p, delimiter=',')
        ex.update(hourly(zip(arr[:,0],(arr[:,4]+arr[:,8])/2,(arr[:,7]+arr[:,11])/2,strict=True),HOUR))
        ex_files[m] = r['hourly_sha256']
    refs = {'Dukascopy':duka,'Exness':ex}
    all_days = {}
    hourly_votes = {}
    for d in range(epoch(START),epoch('2025-01-01'),DAY):
        day = iso(d)[:10]
        times = [t for t in range(d,d+DAY,HOUR) if t in original and all(t+h*HOUR in ref for h in LAGS for ref in refs.values())]
        estim = {}
        for name,ref in refs.items():
            estim[name] = metrics([original[t] for t in times], [[ref[t+h*HOUR] for t in times] for h in LAGS])
        for t in times:
            votes = []
            for ref in refs.values():
                delta = [abs(original[t][0]-ref[t+h*HOUR][0]) for h in LAGS]
                votes.append(LAGS[delta.index(min(delta))] if delta.count(min(delta))==1 else None)
            if votes[0] is not None and votes[0]==votes[1]:
                hourly_votes[t] = votes[0]
        estim['candidate'] = {p:(corrected_hour(d+12*HOUR,p)-(d+12*HOUR))//HOUR for p in CLOCKS}
        all_days[day] = estim
    classified = {}
    for name in refs:
        eligible = {d:r[name]['lag'] for d,r in all_days.items() if r[name]['lag'] is not None}
        classified[name] = {'classified_days':len(eligible), 'indeterminate_days':len(all_days)-len(eligible),
            'classification_counts':dict(Counter(eligible.values())),
            'mismatches_by_model':{p:[d for d,h in eligible.items() if all_days[d]['candidate'][p]!=h] for p in CLOCKS}}
    windows = {}
    for region,dates in prereg['transitions_utc'].items():
        for day in dates:
            t=epoch(day)
            before=max((k for k in hourly_votes if t-7*DAY<=k<t),default=None)
            after=min((k for k in hourly_votes if t<=k<t+7*DAY),default=None)
            windows[day] = dict(calendar=region,days=[dict(day=iso(t+i*DAY)[:10],
                common_hours=all_days[iso(t+i*DAY)[:10]]['Exness']['hours'],
                **{n:all_days[iso(t+i*DAY)[:10]][n]['lag'] for n in refs}) for i in range(-7,8)],
                last_before=dict(old_utc=iso(before),lag=hourly_votes[before]) if before else None,
                first_after=dict(old_utc=iso(after),lag=hourly_votes[after]) if after else None)
    disagreement = [d for d,r in all_days.items() if r['Dukascopy']['lag'] is not None and r['Exness']['lag'] is not None and r['Dukascopy']['lag']!=r['Exness']['lag']]
    return (dict(coverage=[START,END],calendar_days=len(all_days),common_hours=sum(r['Exness']['hours'] for r in all_days.values()),
        models=classified,reference_disagreements=disagreement,windows=windows,mirror_sha256=digest(mirror_path),
        exness_hourly_sha256=ex_files),all_days)


def replay(prior, root):
    study=FrozenStudy(root)
    reference=read(prior/'feed/confronti.json')['results']
    old=read(prior/'feed/prereg.json')
    results = {}
    for item in old['aliases']:
        alias=item['alias']
        spec,_,driver,engine,_=study.load(item['job'])
        if spec['freeze']['version'] != item['release']:
            raise ValueError('Release divergente')
        mask=(study.bars['time']>=epoch('2022-12-01')) & (study.bars['time']<epoch('2025-01-01'))
        short={k:v[mask] for k,v in study.bars.items()}
        paths={}
        orders={}
        for policy in CLOCKS:
            bars=convert(short,policy)
            warm=initial_window(bars)
            orders[policy]=clipped(driver.build_orders(bars,spec['config']))
            plan=engine.prepare(bars,START,END)
            scenarios={}
            for tag in old['scenarios']:
                case,flow=tag.split('-')
                run=engine.evaluate(bars,orders[policy],START,END,[2023,2024],monthly=int(flow),scenario=case,plan=plan)
                summary=economics(run,driver)
                archive=reference[alias]['paths']['A_Hist_Hist'][tag]
                if policy=='fixed' and any(archive[k]!=v for k,v in summary.items()):
                    raise ArithmeticError('Replica del riferimento A fallita: '+alias+' '+tag)
                summary['change_final_excess_from_frozen_usd']=summary['final_excess_usd']-archive['final_excess_usd']
                scenarios[tag]=summary
            paths[policy]=dict(warmup=warm,shifted_hours=int(np.count_nonzero(bars['time']!=short['time'])),
                signals_vs_fixed=signal_difference(orders['fixed'],orders[policy]),scenarios=scenarios)
        results[alias]=dict(job=item['job'],release=item['release'],paths=paths)
    return results


def main(out, gold, prior):
    prereg=read(out/'prereg.json')
    if read(out/'prereg-replay.json')['prereg_sha256']!=digest(out/'prereg.json'):
        raise ValueError('Preregistrazione mutata')
    def evidence():
        return {'protocol_sha256':digest(out/'prereg.json'),'implementation_sha256':digest(Path(__file__))}
    with np.load(gold/'data/XAUUSD.npz') as f:
        bars={k:f[k] for k in f.files}
    if digest(gold/'data/XAUUSD.npz') != read(prior/'feed/prereg.json')['histdata_h1_sha256']:
        raise ValueError('Griglia HistData mutata')
    save(out/'raw.json',dict(**evidence(),samples=raw_probe(prereg,gold,prior,bars)))
    trans,days=clocks(prereg,bars,gold,prior)
    save(out/'giorni.json.gz',days)
    save(out/'transizioni.json',dict(**evidence(),days_sha256=digest(out/'giorni.json.gz'),**trans))
    save(out/'replay.json',dict(**evidence(),replay_prereg_sha256=digest(out/'prereg-replay.json'),
        account_start=START,account_end=END,results=replay(prior,gold/'GOLD-01')))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--gold',type=Path,default=ROOT.parent)
    p.add_argument('--prior',type=Path)
    a=p.parse_args()
    main(a.out,a.gold,a.prior or a.out.parent/'GOLD-331')
