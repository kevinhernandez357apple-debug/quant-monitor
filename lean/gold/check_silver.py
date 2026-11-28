"""Verifica l'allineamento giornaliero dell'indicatore XAU/XAG e ricostruisce prezzi XAG dai tick."""
import argparse
from collections import Counter
import csv
from datetime import date
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path

from lean.gold.check_data import SIDES, terminal_variants


def read_snapshot(path):
    observed = {}
    with gzip.open(path, "rt") as stream:
        for row in csv.DictReader(stream):
            at = row["time"]
            day = date.fromisoformat(at[:10])
            if at[11:13]=="15" and day.weekday()<5 and row["last_tick_utc"][14:16]=="59":
                observed[day] = row
    return observed


def verify(root):
    gold = read_snapshot(root/"data/XAUUSD.csv.gz")
    silver = read_snapshot(root/"external/xagusd/XAGUSD.csv.gz")
    common = sorted(gold.keys() & silver.keys())
    gap = max(((b-a).days, str(a), str(b)) for a,b in zip(common,common[1:]))
    samples = []
    for year,month in ((2009,6),(2015,6),(2023,3),(2026,10)):
        day = next(d for d in common if (d.year,d.month)==(year,month) and silver[d]["minutes_rejected"]=="0")
        row=silver[day]
        expected = tuple(Decimal(row[k]) for k in SIDES)
        actual,_ = terminal_variants(root/"data",row["time"],"XAGUSD")
        if expected!=actual:
            raise ValueError(f"Prezzi XAG non riconciliati per {day}")
        samples.append(row["time"])
    return dict(sources={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (root/"data/manifest.json",root/"external/xagusd/manifest.json")},
                feed_checks="Due H1 di apertura UTC 15:00 con ultimo tick nel rispettivo minuto 15:59. Solo feriali. La contemporaneità verificata ha risoluzione di un minuto.",
                matched_days=len(common),first=str(common[0]),last=str(common[-1]),
                max_calendar_gap_days=gap[0],gap_from=gap[1],gap_to=gap[2],
                matched_days_by_month=dict(sorted(Counter(d.strftime("%Y-%m") for d in common).items())),
                matched_days_by_year=dict(sorted(Counter(d.year for d in common).items())),
                independent_raw_check="Confronto Decimal sull'intero tick stream di ciascuna ora campionata con zero minuti esclusi, per tutti gli otto prezzi OHLC dei due lati.",
                independent_checked_hours_utc=samples,checked_price_fields=8*len(samples))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/".local/share/quant-monitor/gold")
    args=p.parse_args()
    print(json.dumps(verify(args.root),indent=2))
