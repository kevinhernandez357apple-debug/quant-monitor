"""Confronto a quantità fisse degli addebiti simulati e delle condizioni BVI pubblicate."""
import argparse
from bisect import bisect_left
from collections import defaultdict
import csv
from datetime import date, datetime
import gzip
import json
from pathlib import Path

import numpy as np

from .attribution import DEFAULT, write_atomic
from .funding_check import ROOT, digest


def compare(root, source, aliases):
    manifest = json.loads((source / "oanda-bvi-manifest.json").read_text())
    table = source / "oanda-bvi-xauusd.csv"
    if digest(table) != manifest["csv_sha256"]:
        raise ValueError("Il calendario non coincide con il manifest")
    with table.open(newline="") as f:
        calendar = list(csv.DictReader(f))
    days = [date.fromisoformat(r["date"]).toordinal() for r in calendar]
    if not days or days != list(range(days[0],days[-1]+1)):
        raise ValueError("Calendario ufficiale incompleto")
    analysis = []
    all_specs = {}
    for path in (root/"specs").glob("*.json"):
        spec = json.loads(path.read_text())
        if spec["config"]["id"] in aliases:
            if spec["config"]["id"] in all_specs:
                raise ValueError("Alias con diverse release: selezionare il job esplicitamente")
            all_specs[spec["config"]["id"]] = spec
    for alias in aliases:
        spec = all_specs[alias]
        freeze = spec["freeze"]
        bars = Path(freeze["grid"])
        if digest(bars) != freeze["inputs"][str(bars)]:
            raise ValueError("Il feed non coincide con la versione archiviata")
        with np.load(bars) as a:
            last = float(a["last_tick_utc"][-1])
        job = root / "jobs" / spec["id"] / "base-500.json.gz"
        with gzip.open(job,"rt") as f:
            accounts = json.load(f)
        result = {"config":alias,"job":spec["id"],"ledger_sha256":digest(job)}
        for role in ("strategy","pac"):
            a = accounts[role]
            positions = [trade["position"] for trade in a["trades"]]
            t = [trade["fill_time"] for trade in a["trades"]]
            modeled = {row[0]:row[-1] for row in a["funding"]}
            accepted = []
            years = defaultdict(lambda:{"official_cashflow":0., "modeled_cashflow":0., "calendar_days":0,
                                         "days_position_held":0, "dates_with_financing":0})
            for row in calendar:
                close = datetime.fromisoformat(row["official_time_utc"]).timestamp()
                if row["date"] < freeze["start"] or row["date"] > freeze["end"] or close > last:
                    continue
                i = bisect_left(t,close)-1
                held = positions[i] if i>=0 else 0
                field = "long_daily_usd_10oz" if held>=0 else "short_daily_usd_10oz"
                scale = abs(held)/float(row["units_oz"])
                stats = years[row["date"][:4]]
                stats["calendar_days"] += 1
                stats["days_position_held"] += int(held!=0)
                stats["dates_with_financing"] += int(int(row["days"])>0)
                stats["official_cashflow"] += scale*float(row[field])
                stats["modeled_cashflow"] -= modeled.get(close,0.)
                accepted.append((row["date"],close))
            if not accepted:
                raise ValueError("Nessuna sovrapposizione tra storico e calendario ufficiale")
            stamps = {tstamp for _,tstamp in accepted}
            if set(tstamp for tstamp in modeled if accepted[0][1]<=tstamp<=accepted[-1][1]) - stamps:
                raise ValueError("Rollover del motore assente nel calendario ufficiale comune")
            result[role] = dict(first=accepted[0][0], last=accepted[-1][0], by_year=dict(years))
        analysis.append(result)
    doc = dict(source=manifest["source"],source_sha256=manifest["csv_sha256"],
               methodology="Sulle stesse posizioni archiviate nello scenario base con versamenti, si applicano gli importi definitivi OANDA BVI per 10 once al rollover. Segno positivo = credito. Le cifre pubblicate incorporano i giorni di regolamento e l’arrotondamento del widget. Il confronto conta solo i rollover osservabili prima dell’ultimo tick e misura l’effetto diretto sulle quantità congelate, senza risimulare margine o riallocazioni.",
               results=analysis)
    write_atomic(source / "confronto-quantita-fisse-bvi.json",lambda f:json.dump(doc,f,ensure_ascii=False,indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("aliases",nargs="*",default=list(DEFAULT))
    cli.add_argument("--root",type=Path,default=ROOT)
    args=cli.parse_args()
    compare(args.root,args.source,args.aliases)
