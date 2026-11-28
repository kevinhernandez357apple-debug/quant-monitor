"""Independent reconciliation against existing LEAN XAU/USD H1 generated via Decimal M1."""
import argparse
import csv
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
import gzip
import io
import json
from pathlib import Path
from zipfile import ZipFile

SIDES=[side+"_"+col for side in ("bid","ask") for col in ("open","high","low","close")]


def terminal_variants(snapshot, moment, symbol="XAUUSD"):
    # Earlier LEAN export always dropped the last source minute in a still-unfinished month.
    est=timezone(timedelta(hours=-5))
    at=datetime.fromisoformat(moment).replace(tzinfo=UTC).astimezone(est)
    folder=snapshot.parent
    name=f"DAT_ASCII_{symbol}_T_{at:%Y%m}"
    candidates=[p for d in [folder/"archives",folder.parent/"market-downloads"] for p in d.glob(name+"*.zip")]
    if not candidates: raise FileNotFoundError(name)
    hour=at.strftime("%Y%m%d %H").encode()
    rows=[]
    with ZipFile(candidates[0]) as archive,archive.open(name+".csv") as f:
        for line in f:
            if line.startswith(hour):
                ts,b,a,_=line.split(b",")
                bid,ask=Decimal(b.decode()),Decimal(a.decode())
                if not 0<bid<=ask: raise ValueError("Invalid terminal tick")
                rows.append((ts,bid,ask))
    rows.sort(key=lambda r:r[0])
    def ohlc(q):
        return tuple(value for col in [1,2] for value in
                     [q[0][col],max(r[col] for r in q),min(r[col] for r in q),q[-1][col]])
    return ohlc(rows),ohlc([r for r in rows if r[0][:13]!=rows[-1][0][:13]])


def verify(snapshot, original):
    with gzip.open(snapshot/"XAUUSD.csv.gz","rt") as f:
        rows={r["time"][:16]:tuple(map(Decimal,[r[c] for c in SIDES])) for r in csv.DictReader(f)}
    checks=[]
    terminal=max(rows)
    for path in original:
        selected=0
        boundary=[]
        beyond=[]
        with ZipFile(path) as archive,archive.open("xauusd.csv") as data:
            for fields in csv.reader(io.TextIOWrapper(data,encoding="ascii")):
                t=datetime.strptime(fields[0],"%Y%m%d %H:%M").replace(tzinfo=UTC).isoformat()[:16]
                if t not in rows:
                    beyond.append(t)
                    continue
                expected=tuple(map(Decimal,fields[1:5]+fields[6:10]))
                if rows[t]!=expected:
                    if t!=terminal:
                        raise ValueError(f"Mismatched Decimal price at {t} ({path.name})")
                    actual,truncated=terminal_variants(snapshot,t)
                    if rows[t]!=actual or expected!=truncated:
                        raise ValueError("Difference in final H1 unaccounted for")
                    boundary.append(t)
                    continue
                selected+=1
        if not selected: raise ValueError(f"No matching bars with {path}")
        checks.append(dict(lean_source=str(path),matched_hours=selected,matched_price_fields=8*selected,
                           terminal_hours_reconciled_through_raw_ticks=boundary,hours_not_in_frozen_grid=beyond))
    return checks


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("lean_h1_zips",type=Path,nargs="+")
    a=p.parse_args()
    print(json.dumps(verify(a.snapshot,a.lean_h1_zips),indent=2))
