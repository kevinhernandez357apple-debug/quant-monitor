"""Determine the common admissible start using pre-registered quote-quality criteria only."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile

from .fxdata import HOUR, PAIRS, iso, months, regular_hour, sha


def rates(totals):
    rates = {}
    pairs = [
        ("coverage_regular", "regular_observed", "regular_expected"),
        ("positive_spread_regular", "positive_opens_regular","regular_observed"),
    ]
    for key, numer, denom in pairs:
        rates[key] = totals[numer] / totals[denom] if totals[denom] else 0
    rates["valid_ticks"] = (1-totals["invalid_prices"]/totals["ticks"]) if totals["ticks"] else 0
    return rates


def metrics(snapshot, manifest, pair, stamps, stop):
    table = {k: Counter() for k in stamps}
    last_hour = datetime.fromisoformat(manifest["pairs"][pair]["last_start_utc"])
    for key in stamps:
        first = datetime.strptime(key, "%Y%m").replace(tzinfo=UTC)
        next_month = (first+timedelta(days=32)).replace(day=1)
        # Count a complete calendar month in the start criterion; quality of
        # the current partial file is reported, never extrapolated.
        table[key]["regular_expected"] = sum(regular_hour(first + i*HOUR)
            for i in range(int((min(stop, next_month)-first)/HOUR)))
    for source in manifest["pairs"][pair]["sources"]:
        bucket = table[source["month"]]
        for field in ["ticks","invalid_prices","late_over_1s","excluded_minutes"]:
            bucket[field] += source[field]
    with gzip.open(snapshot/(pair+".csv.gz"),"rt") as stream:
        for row in csv.DictReader(stream):
            at = datetime.fromisoformat(row["time"])
            key = at.strftime("%Y%m")
            if key not in table: continue  # EST month can spill into next UTC month by five hours
            totals = table[key]
            totals["observed_all"] += 1
            totals["hours_with_rejected_minutes"] += int(row["minutes_rejected"])>0
            spread = float(row["ask_open"])-float(row["bid_open"])
            totals["zero_spread_all"] += spread==0
            if regular_hour(at):
                totals["regular_observed"] += 1
                totals["positive_opens_regular"] += spread>0
    return table


def quality(snapshot):
    src = snapshot/"fx-manifest.json"
    manifest = json.loads(src.read_text())
    start = datetime.fromisoformat(manifest["first_requested_month"]).date()
    last = datetime.fromisoformat(manifest["last_requested_month"]).date()
    cutoff = datetime.fromisoformat(manifest["as_of_utc"])
    stamps = [m.strftime("%Y%m") for m in months(start, last)]
    grouped = {pair:metrics(snapshot,manifest,pair,stamps,cutoff) for pair in PAIRS}
    counts = {}
    for key in stamps:
        const = {}
        for p in PAIRS:
            totals = grouped[p][key]
            scores = rates(totals)
            const[p] = dict(**totals,**scores,
                passes=(scores["coverage_regular"]>=0.90 and scores["positive_spread_regular"]>=0.90
                        and scores["valid_ticks"]>=0.99))
        counts[key] = const
    good = [all(results[p]["passes"] for p in PAIRS) for results in counts.values()]
    first = next((stamps[i] for i in range(len(stamps)-5) if all(good[i:i+6])), None)
    sums = {}
    for year,members in groupby(stamps,key=lambda m:m[:4]):
        entries = list(members)
        sums[year] = {}
        for p in PAIRS:
            total = Counter()
            for key in entries: total.update(grouped[p][key])
            sums[year][p] = dict(**total,**rates(total))
    return dict(fx_manifest_sha256=sha(src),methodology_sha256=sha(Path(__file__)),
                criterion="First in six consecutive months satisfying all: observed regular H1 >=90% of nominal Sunday 17-Fri 17 America/New_York hours; positive opening spread in >=90% of observed regular hours; source valid price ticks >=99%. All three pairs pass independently. Keep all subsequent data and gaps.",
                conventions="Only finished hours. UTC calendar month for H1 counts; official archive month fixed UTC-05 for input counts of crossed/nonpositive/nonfinite ticks. Late replay ticks are reported separately. Christmas, New Year and early closing hours may count as nominal gaps. Quality of the latest incomplete month is measured until the frozen cutoff, including unpublished hours.",
                first_reliable_common_utc=iso(datetime.strptime(first,"%Y%m").replace(tzinfo=UTC)) if first else None,
                subsequent_months_failing_full_rule=[s for s,b in zip(stamps,good) if first and s>=first and not b],
                year=sums,month=counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    args = parser.parse_args()
    result=quality(args.snapshot)
    dest=args.snapshot/"quality-monthly.json"
    data=json.dumps(result,indent=2)+"\n"
    if dest.exists() and dest.read_text()!=data:
        raise FileExistsError(f"Would change saved quality result: {dest}")
    if not dest.exists():
        with NamedTemporaryFile("w",dir=dest.parent,delete=False) as f:
            f.write(data)
        Path(f.name).replace(dest)
    print(result["first_reliable_common_utc"], dest)
