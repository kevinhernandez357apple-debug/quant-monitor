"""Prepara localmente i quattro mesi M15 da una copia dei CSV a revisione fissa."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path


def side(path, checksum):
    with path.open('rb') as raw:
        if hashlib.file_digest(raw,'sha256').hexdigest() != checksum:
            raise ValueError(f'Impronta CSV diversa da quella pubblicata per {path.name}')
    with path.open(newline='') as raw:
        return [(int(b['timestamp'])//1000, *[float(b[key]) for key in ('open','high','low','close')])
                for b in csv.DictReader(raw)]


def month_bars(bid, ask):
    bars = {}
    previous = None
    for b, a in zip(bid,ask,strict=True):
        if a[0] != b[0] or a[0]%60:
            raise ValueError('Lati con timestamp incompatibili')
        t = a[0]//900*900
        prices = (b[4],a[4])
        flat = min(b[1:])==max(b[1:]) and min(a[1:])==max(a[1:])
        if not (flat and (previous is None or prices==previous)):
            if t in bars:
                row = bars[t]
                row[2],row[3],row[4] = max(row[2], b[2]),min(row[3],b[3]),b[4]
                row[6],row[7],row[8] = max(row[6], a[2]),min(row[7],a[3]),a[4]
            else:
                bars[t] = [t,*b[1:],*a[1:]]
        previous = prices
    return list(bars.values())


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset',type=Path,help='Directory con xauusd/{bid,ask}/m1/')
    parser.add_argument('destination',type=Path,help='Directory privata dove scrivere i derivati')
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name('misure.json').read_text())['inputs']
    all_bars, summary = [], []
    for month,meta in manifest['months'].items():
        sides = [side(args.dataset/'xauusd'/s/'m1'/f'xauusd_{s}_m1_{month.replace("-","_")}.csv',
                      meta['sha_'+s]) for s in ('bid','ask')]
        bars = month_bars(*sides)
        if len(bars)!=meta['bars']:
            raise ValueError(f'Numero di barre diverso dal campione congelato {month}')
        all_bars.extend(bars)
        summary.append({k:meta[k] for k in ('month','sha_bid','sha_ask','flat_carried_minutes_excluded','bars')})
    args.destination.mkdir(parents=True,exist_ok=True)
    with gzip.open(args.destination/'mirror.json.gz','wt') as output:
        json.dump(all_bars,output,separators=(',',':'))
    (args.destination/'mirror-meta.json').write_text(json.dumps({'meta':summary,'csv_mirror':manifest['mirror_source']}))
