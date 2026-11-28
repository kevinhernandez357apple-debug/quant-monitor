"""Ricerca prospettica a finestre di 63 sedute comuni su sette regole congelate."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np

from . import design, engine

POLICY = {
    "version": "forward-floor-01", "common_sessions": 63, "minimum_invested_weight": 0.25,
    "exposure_gate": 0.85, "max_detection_delay_calendar_days": 4,
    "population": "The original seven candidates frozen in monitor/selection.json. One child per asset and UTC calendar quarter, maximum.",
    "evidence": "Non-overlapping 63 common trading dates strictly after the frozen selection date. Restart at first common date and value through the 63rd close. Check base own-PAC terminal excess below -1e-6 USD and mean native daily marked exposure strictly below 85 percent.",
    "timeliness": "Only act on the newest completed slab when no subsequent common close is available, within four UTC calendar days of its final date. A lost observation window is recorded permanently as missed. A rule registered after the 63rd date may use only subsequent new slabs.",
    "child": "The realized target is 25% plus 75% of the already-confirmed parent target. Parent policies for fractional units, rebalancing band, fixing, holding charges and transaction costs apply. Parent, child and two PAC have equal initial USD and flows.",
    "evaluation": "From the first common trading date strictly AFTER UTC registration date until the 63rd such common close, inclusive. Registration day and lag days before that initial fixing are excluded. Trading between endpoints occurs on native closes, including crypto weekends. No re-use of the gate returns in evaluation.",
    "criterion": "Report every child, parent, own and global PAC, both costs. Success requires terminal child NAV above parent and both PAC in both tariffs, and child max drawdown <=35% in both. No refitting.",
    "scope": "Only research on unleveraged model accounts, no live execution."
}


def load(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_once(path, fields, now):
    if path.exists():
        obj = load(path)
        if obj.get("sha256") != design.digest({k: v for k, v in obj.items() if k != "sha256"}):
            raise ValueError(f"Ricevuta prospettica alterata: {path.name}")
        return obj
    obj = {**fields, "registered_utc": now.isoformat()}
    obj["sha256"] = design.digest(obj)
    design.atomic_create(path, (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())
    return obj


def policy_for(root, now):
    selection = root / "monitor/selection.json"
    selected = load(selection)
    initial = design.read_design(root / "prereg/effective-96-v2.json")
    configs = {c["id"]: c for c in initial["configs"]}
    for path in sorted((root / "prereg").glob("after-*.json")):
        for c in design.read_design(path)["configs"]:
            if c["id"] in configs:
                raise ValueError("Alias duplicato nel registro")
            configs[c["id"]] = c
    chosen = {r["asset"]: configs[r["id"]] for r in selected["candidates"]}
    if set(chosen) != set(design.ASSETS) or any(c["asset"] != a for a, c in chosen.items()):
        raise ValueError("Origine delle sette regole incompleta")
    payload = {"policy": POLICY, "parent_specs": chosen, "selection_utc": selected["utc"],
               "selection_sha256": file_sha(selection), "base_design_sha256": initial["sha256"],
               "engine_sha256": file_sha(Path(engine.__file__)),
               "protocol": {k: initial["protocol"][k] for k in ("fees", "initial", "contribution",
                                                                  "fx_long_daily_drag_apr", "holding_cost_apr")}}
    if datetime.fromisoformat(selected["utc"]) > now:
        raise ValueError("Selezione nel futuro")
    obj = save_once(root / "forward-research/prereg.json", payload, now)
    if any(obj[k] != v for k, v in payload.items()):
        raise ValueError("Metodo o selezione diversi dal registro prospettico")
    return obj


def initialize(root):
    now = datetime.now(timezone.utc)
    return policy_for(Path(root), now)


def native_calendar(daily, cutoff):
    common = None
    for asset in design.ASSETS:
        with (daily / f"{asset}.csv").open(newline="") as stream:
            days = {date.fromisoformat(row["date"]) for row in csv.DictReader(stream)}
        eligible = {d for d in days if d < cutoff}
        common = eligible if common is None else common & eligible
    return sorted(common)


def quote_digest(s):
    h = hashlib.sha256()
    for d, price in zip(s.dates, s.prices, strict=True):
        h.update(f"{d.isoformat()}|{float(price).hex()}\n".encode())
    return h.hexdigest()


def compute(policy, daily, dates, assets, evaluate=False):
    protocol = policy["protocol"]
    market = {a: engine.load_series(daily / f"{a}.csv", cutoff=dates[-1]) for a in sorted(set(assets) | {"GLOBAL"})}
    weights = {a: engine.targets(market[a], policy["parent_specs"][a]) for a in assets}
    results, caches = {}, {}

    def simulate(asset, target, scenario, band=0.0):
        drag = protocol["holding_cost_apr"].get(asset, {}).get(scenario, 0)
        if asset == "EURUSD":
            drag += protocol["fx_long_daily_drag_apr"][scenario]
        return engine.simulate(market[asset], target, dates[0], dates[-1], protocol["fees"][scenario][asset],
                               protocol["initial"], protocol["contribution"], band, drag)

    def pac(asset, scenario):
        key = (asset, scenario)
        if key not in caches:
            caches[key] = simulate(asset, np.ones(len(market[asset].prices)), scenario)
        return caches[key]

    for asset in assets:
        parent = policy["parent_specs"][asset]
        band = parent.get("rebalance_band", 0.0)
        by_scenario = {}
        for scenario in ("base", "stress"):
            p = simulate(asset, weights[asset], scenario, band)
            own, glob = pac(asset, scenario), pac("GLOBAL", scenario)
            parent_delta = p["end_nav"] - own["end_nav"]
            if not evaluate:
                by_scenario[scenario] = {"parent_own_excess": parent_delta, "mean_exposure": p["mean_exposure"],
                                         "parent_nav": p["end_nav"], "own_nav": own["end_nav"], "global_nav": glob["end_nav"]}
                continue
            floor = policy["policy"]["minimum_invested_weight"]
            child = simulate(asset, floor + (1 - floor) * weights[asset], scenario, band)
            bench = engine.comparison(child, own, glob, dates[0], dates[-1])
            measures = ("end_nav", "deposited", "twr", "max_dd", "fees", "orders", "carry", "mean_exposure")
            out = {k: {m: v[m] for m in measures} for k, v in (("child", child), ("parent", p), ("own", own), ("global", glob))}
            out.update(delta_parent=child["end_nav"] - p["end_nav"], delta_own=bench["delta_own"],
                       delta_global=bench["delta_global"], passed=bool(bench["beats_both"] and
                       child["end_nav"] > p["end_nav"] + 1e-6 and child["max_dd"] <= .35))
            by_scenario[scenario] = out
        results[asset] = by_scenario
    return results, {a: quote_digest(s) for a, s in market.items()}


def verify_record(path, expected):
    saved = load(path)
    if design.digest({k: v for k, v in saved.items() if k != "sha256"}) != saved["sha256"]:
        raise ValueError(f"Impronta discordante: {path.name}")
    if any(saved.get(k) != v for k, v in expected.items()):
        raise ValueError(f"Calendario o provenienza discordanti: {path.name}")
    return saved


def assess(root, daily, now):
    policy = policy_for(root, now)
    repo = root / "forward-research"
    code = {"module_sha256": file_sha(Path(__file__)), "engine_sha256": policy["engine_sha256"],
            "policy_sha256": policy["sha256"]}
    implementation = save_once(repo / "implementation.json", code, now)
    if any(implementation[k] != v for k, v in code.items()):
        raise ValueError("La versione congelata del programma prospettico è cambiata")
    checked_prefixes = {}

    def verify_data(obj):
        for asset, expected_hash in obj.get("prefix_sha256", {}).items():
            k = (asset, obj["end"])
            if k not in checked_prefixes:
                close = date.fromisoformat(obj["end"])
                series = engine.load_series(daily / (asset + ".csv"), cutoff=close)
                checked_prefixes[k] = quote_digest(series)
            if checked_prefixes[k] != expected_hash:
                raise ValueError(f"Prezzi già utilizzati alterati: {asset} {obj['end']}")
    selection_day = datetime.fromisoformat(policy["selection_utc"]).date()
    prereg_day = max(datetime.fromisoformat(policy["registered_utc"]).date(),
                     datetime.fromisoformat(implementation["registered_utc"]).date())
    all_dates = [d for d in native_calendar(daily, now.date()) if d > selection_day]
    if (repo / "status.json").exists() and load(repo / "status.json")["observations"] > len(all_dates):
        raise ValueError("Il calendario prospettico si è accorciato")
    length = policy["policy"]["common_sessions"]
    used, plans, closed, missed = set(), [], [], []
    for i in range(len(all_dates) // length):
        dates = all_dates[i * length:(i + 1) * length]
        number = i + 1
        path = repo / "windows" / f"{number:04d}.json"
        span = {"window": number, "policy_sha256": policy["sha256"], "implementation_sha256": implementation["sha256"], "start": dates[0].isoformat(), "end": dates[-1].isoformat(),
                "common_sessions": len(dates), "calendar_sha256": design.digest([d.isoformat() for d in dates])}
        if path.exists():
            decision = verify_record(path, span)
            verify_data(decision)
        else:
            on_time = (dates[-1] == all_dates[-1] and prereg_day < dates[0] and
                       (now.date() - dates[-1]).days <= policy["policy"]["max_detection_delay_calendar_days"])
            fields = dict(span, status="missed", proposals=[], reason="Late observation, missing prior registration or newer common marks")
            if on_time:
                figures, hashes = compute(policy, daily, dates, design.ASSETS)
                quarter = f"{now.year}-Q{(now.month - 1) // 3 + 1}"
                proposed = []
                for a, tariffs in figures.items():
                    sample = tariffs["base"]
                    if (sample["parent_own_excess"] < -1e-6 and sample["mean_exposure"] < policy["policy"]["exposure_gate"]
                            and (a, quarter) not in used):
                        proposed.append({"id": f"F{number:04d}-{a}", "asset": a, "quarter": quarter,
                                         "parent": policy["parent_specs"][a]["id"], "floor": policy["policy"]["minimum_invested_weight"],
                                         "after_utc_date_exclusive": now.date().isoformat(), "evaluation_common_sessions": length})
                fields = dict(span, status="reviewed", evidence=figures, prefix_sha256=hashes, proposals=proposed)
            decision = save_once(path, fields, now)
        if decision["status"] == "missed":
            missed.append(number)
        for p in decision["proposals"]:
            k = (p["asset"], p["quarter"])
            if k in used:
                raise ValueError("Ipotesi ripetuta nel trimestre")
            used.add(k)
            plans.append((p, decision["sha256"]))
    for p, parent_event in plans:
        future = [d for d in all_dates if d > date.fromisoformat(p["after_utc_date_exclusive"])]
        if len(future) < length:
            continue
        window = future[:length]
        path = repo / "outcomes" / (p["id"] + ".json")
        base = {"id": p["id"], "asset": p["asset"], "parent": p["parent"], "preregistration_sha256": parent_event,
                "policy_sha256": policy["sha256"], "start": window[0].isoformat(), "end": window[-1].isoformat(),
                "common_sessions": length, "calendar_sha256": design.digest([d.isoformat() for d in window])}
        if path.exists():
            result = verify_record(path, base)
            verify_data(result)
        else:
            results, hashes = compute(policy, daily, window, [p["asset"]], evaluate=True)
            scenarios = results[p["asset"]]
            result = save_once(path, dict(base, prefix_sha256=hashes, scenarios=scenarios,
                                          passed=all(s["passed"] for s in scenarios.values())), now)
        closed.append({"id": p["id"], "sha256": result["sha256"], "passed": result["passed"]})
    status = {"policy_sha256": policy["sha256"], "implementation_sha256": implementation["sha256"], "selection_utc": policy["selection_utc"],
              "observations": len(all_dates), "as_of_market": all_dates[-1].isoformat() if all_dates else None,
              "sessions_until_next_review": length - (len(all_dates) % length), "reviewed_or_missed": len(all_dates) // length,
              "missed_windows": missed, "preregistered": len(plans), "tested": len(closed), "outcomes": closed,
              "pending": [p["id"] for p, _ in plans if p["id"] not in {r["id"] for r in closed}]}
    dst = repo / "status.json"
    if not dst.exists() or load(dst) != status:
        with tempfile.NamedTemporaryFile(dir=repo, delete=False) as f:
            f.write((json.dumps(status, indent=2, ensure_ascii=False) + "\n").encode())
        os.replace(f.name, dst)
    return status


def run(root, daily, *, now=None):
    root, daily = Path(root), Path(daily).resolve(strict=True)
    now = datetime.now(timezone.utc) if now is None else now.astimezone(timezone.utc)
    dest = root / "forward-research"
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / "research.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return assess(root, daily, now)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=design.OUT)
    parser.add_argument("--data", type=Path, required=True, help="Versione append-only passata dal coordinatore")
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.data), ensure_ascii=False))
