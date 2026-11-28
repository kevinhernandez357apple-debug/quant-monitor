"""Compare real H1 data with Quant Monitor's independent Decimal M1 tick reducer."""
import argparse
import csv
import gzip
import json
from datetime import UTC, datetime
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from quant_monitor.hist_ticks import read_archive
from .fxdata import PAIRS, PRICES, archive_for, month_arg, sha


def audit(snapshot, root, month, cutoff):
    result = {}
    for pair in PAIRS:
        archive = archive_for(root, pair, month, False)
        minutes, source_hash, tick_count, excluded = read_archive(archive, pair, month, as_of=cutoff)
        raw_hours = {}
        for hour, group in groupby(minutes, key=lambda r: r[1].replace(minute=0)):
            rows = list(group)
            raw_hours[hour] = [rows[0][2],max(r[3] for r in rows),min(r[4] for r in rows),rows[-1][5],
                               rows[0][6],max(r[7] for r in rows),min(r[8] for r in rows),rows[-1][9]]
        checked = 0
        with gzip.open(snapshot/(pair+".csv.gz"),"rt") as f:
            for row in csv.DictReader(f):
                at = datetime.fromisoformat(row["time"])
                expected = raw_hours.get(at)
                if expected is not None:
                    observed = [Decimal(row[k]) for k in PRICES]
                    if observed != expected:
                        raise ValueError(f"mismatch: {pair} {at} {observed} vs {expected}")
                    checked += 1
        if not checked or checked != len(raw_hours):
            raise ValueError(f"mismatch: {pair} {checked}/{len(raw_hours)} hours")
        result[pair] = {"source_zip_sha256":sha(archive),"source_csv_sha256":source_hash,
                        "ticks":tick_count,"minutes":len(minutes),"hours":checked,
                        "minute_rejections":excluded,"checked_price_fields":checked*8}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--month", type=month_arg, required=True)
    parser.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    args = parser.parse_args()
    if args.as_of.tzinfo is None:
        parser.error("--as-of requires explicit timezone")
    print(json.dumps(audit(args.snapshot, args.snapshot.parent, args.month, args.as_of.astimezone(UTC)),indent=2))
