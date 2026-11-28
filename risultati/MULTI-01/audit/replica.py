"""Replica indipendente di due regole binarie della prima tranche, incluse le due serie PAC."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quotes(path, last):
    values = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            d = date.fromisoformat(row["date"])
            if d > last:
                break
            values[d] = float(row["close"])
    return values


def replay(prices, window, strategy, costs):
    start, end = map(date.fromisoformat, window)
    stamps = sorted(prices)
    unit, cash = 0.0, 10000.0
    previous_value = cash
    unit_index = high = 1.0
    drawdown = fees = trades = 0
    variable, fixed = costs[0] * .0001, costs[1]
    cursor = next(i for i, d in enumerate(stamps) if d >= start)
    mark = prices[stamps[cursor - 1]]
    first = None
    pending_cash = True
    for elapsed in range((end - start).days + 1):
        d = start + timedelta(days=elapsed)
        payment = 500 if d.day == 1 and d > start else 0
        pending_cash = pending_cash or bool(payment)
        cash += payment
        if d in prices:
            mark = prices[d]
            past = [prices[k] for k in stamps[cursor - 200:cursor]]
            desired = True if not strategy else past[-1] > math.fsum(past) / 200
            if desired != first or pending_cash:
                if desired and (cash - fixed) / (1 + variable) > max(fixed, 1e-7):
                    traded = (cash - fixed) / (1 + variable)
                    unit += traded / mark
                    fees += cash - traded
                    cash = 0.0
                    trades += 1
                if not desired and unit * mark > max(fixed, 1e-7):
                    traded = unit * mark
                    paid = traded * variable + fixed
                    cash += traded - paid
                    fees += paid
                    unit = 0.0
                    trades += 1
            pending_cash, first = False, desired
            cursor += 1
        value = cash + (max(0, unit * mark * (1 - variable) - fixed) if unit else 0.0)
        unit_index *= value / (previous_value + payment)
        high = max(high, unit_index)
        drawdown = max(drawdown, 1 - unit_index / high)
        previous_value = value
    return {"end_nav": value, "twr": unit_index - 1, "max_dd": drawdown, "fees": fees, "orders": trades}


def run(data, design, batch, prereg):
    spec = json.loads(prereg.read_text())
    plan = json.loads(design.read_text())
    published = json.loads(batch.read_text())
    if published["design_sha256"] != plan["sha256"] or published["started_utc"] < spec["registered_utc"]:
        raise ValueError("Disegno o cronologia errati")
    protocol = plan["protocol"]
    records = {c["id"]: c for c in published["configs"]}
    assets = ["GLOBAL", "BTC", "SP500"]
    prices = {a: quotes(data / (a + ".csv"), date.fromisoformat(spec["max_price_file_read_date"])) for a in assets}
    report = []
    for alias in spec["ids"]:
        official = records[alias]
        a = official["asset"]
        for scenario, tariffs in protocol["fees"].items():
            for name, window in protocol["windows"].items():
                comparison = official["scenarios"][scenario][name]
                independent = {}
                for role, asset in (("strategy", a), ("own", a), ("global", "GLOBAL")):
                    independent[role] = replay(prices[asset], window, role == "strategy", tariffs[asset])
                errors = {k: max(abs(independent[r][k] - comparison[r][k]) for r in independent)
                          for k in independent["strategy"]}
                for field, role in (("delta_own", "own"), ("delta_global", "global")):
                    independent[field] = independent["strategy"]["end_nav"] - independent[role]["end_nav"]
                    errors[field] = abs(independent[field] - comparison[field])
                for k, v in errors.items():
                    tolerance = spec["numeric_tolerance_rate"] if k in ("max_dd", "twr") else spec["numeric_tolerance_usd"]
                    if v > tolerance or (k == "orders" and v != 0):
                        raise ValueError(f"{alias} {name} {scenario} {k}: {v}")
                report.append(dict(id=alias, scenario=scenario, window=name, independent=independent, max_errors=errors))
    return {"verified_utc": datetime.now(timezone.utc).isoformat(), "design_sha256": plan["sha256"],
            "batch_file_sha256": sha(batch), "batch_internal_sha256": published["sha256"],
            "prereg_sha256": sha(prereg), "data_sha256": {a: sha(data / (a + ".csv")) for a in assets},
            "comparisons": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.data, args.design, args.batch, Path(__file__).with_name("prereg.json"))
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print("confronti", len(result["comparisons"]))
