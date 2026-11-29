"""After independent portfolio completion, compare both sealed sets of accounts by native ID."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
from lean.tradex_audit.independent import digest
from .independent_quotes import WORK
from .independent_run import reader, dump

ROOMS = ("APEX", "AURUM", "NINJA", "SNIPER", "TITAN")
EPS = 1e-7


def identity(v):
    n, msg = divmod(int(v), 10**9)
    return f"{ROOMS[n]}-{msg}"


def check_book(primary, independent, primary_risk):
    a, b = primary, independent
    submitted = {
        identity(e["id"]): e["qty"] for e in a["events"] if e["kind"] == "entry"
    }
    decided = {k: v for k, v in b["decisions"].items() if isinstance(v, (float, int))}
    funded = set(submitted) | set(decided)
    ndis = sum(
        k not in submitted or k not in decided or abs(submitted[k] - decided[k]) > 1e-8
        for k in funded
    )
    cls = {identity(k): v["net"] for k, v in a["closed"].items()}
    closed = set(cls) | set(b["closed"])
    net_diffs = [
        abs(cls[k] - b["closed"][k]) for k in closed if k in cls and k in b["closed"]
    ]
    # Preserve order: same-instant old exits, admissions, then same-instant new exits.
    events = [
        (identity(e["id"]), e["at"], e["kind"], e["qty"], e["price"], e["delta"])
        for e in a["events"]
    ]
    fills_ok = len(events) == len(b["fills"]) and all(
        tuple(r[:3]) == x[:3]
        and max(abs(i - j) for i, j in zip(r[3:], x[3:], strict=True)) <= EPS
        for x, r in zip(events, b["fills"])
    )
    rows = {n[0]: n for n in a["nav"]}
    rows2 = {n[0]: n for n in b["nav"]}
    common = set(rows) & set(rows2)
    marks_diff = [
        max((abs(rows[k][col] - rows2[k][col]) for k in common), default=0)
        for col in (1, 2, 3, 4)
    ]
    out = dict(
        decisions_total=len(b["decisions"]),
        admitted_reference=len(submitted),
        admitted_independent=len(decided),
        different_admissions_or_qty=ndis,
        closed_reference=len(cls),
        different_ticket_sets=len(set(cls) ^ set(b["closed"])),
        max_abs_trade_net_error=max(net_diffs, default=0.0),
        fill_count=len(events),
        all_fills_match=fills_ok,
        nav_rows=len(rows),
        unpaired_nav_rows=len(set(rows) ^ set(rows2)),
        max_abs_cash_nav_margin_risk_errors=marks_diff,
        stale_flags_different=sum(rows[k][5] != rows2[k][5] for k in common),
        exclusions_match=Counter(b["summary"]["exclusions"])
        == Counter(a["summary"]["exclusions"]),
        carry_error=abs(a["summary"]["carry_usd"] - b["summary"]["carry"]),
        final_error=abs(a["summary"]["final_equity_usd"] - b["summary"]["final"]),
        primary_tick_dd=primary_risk["max_tick_drawdown"],
        independent_fresh_tick_dd=b["summary"]["tick_dd"],
    )
    out["account_match"] = (
        not ndis
        and not out["different_ticket_sets"]
        and out["max_abs_trade_net_error"] <= EPS
        and fills_ok
        and not out["unpaired_nav_rows"]
        and max(marks_diff) <= EPS
        and not out["stale_flags_different"]
        and out["exclusions_match"]
        and out["carry_error"] <= EPS
        and out["final_error"] <= EPS
    )
    return out


def reconciliation(work, pub, dest):
    seal = json.loads((work / "outcomes.json").read_text())
    contract = work / "outcomes-contract.json"
    contract_utc = None
    if contract.exists():
        c = json.loads(contract.read_text())
        seal["outcomes"].update(c["outcomes"])
        contract_utc = c["frozen_utc"]
    profiles = {}
    for tag, entry in sorted(seal["outcomes"].items()):
        mine = work / (tag + ".json.gz")
        assert digest(mine) == entry["own_sha"]
        independent = reader(mine)
        info = json.loads((pub / (tag + ".json")).read_text())
        profiles[tag] = {}
        for room in independent:
            path = work.parent / "accounts" / (tag + "-" + room + ".json.gz")
            assert digest(path) == info[room]["ledger_sha256"]
            x = check_book(reader(path), independent[room], info[room]["tick_risk"])
            profiles[tag][room] = dict(x, primary_hash=digest(path))
    totals = [v for x in profiles.values() for v in x.values()]
    public = dict(
        contracts_frozen_utc=contract_utc,
        independent_frozen_utc=seal["frozen_utc"],
        compared_utc=datetime.now(timezone.utc).isoformat(),
        raw_quote_index_sha256=seal["raw_index_sha256"],
        instruments={
            k: {a: s[a] for a in ("ticks", "first_ms", "last_ms", "cache_sha256")}
            for k, s in json.loads((work / "source-index.json").read_text()).items()
        },
        independent_ledger_hashes={
            k: v["own_sha"] for k, v in seal["outcomes"].items()
        },
        accounts=len(totals),
        account_match=sum(v["account_match"] for v in totals),
        candidate_decisions=sum(x["decisions_total"] for x in totals),
        fills=sum(x["fill_count"] for x in totals),
        max_final_error=max(x["final_error"] for x in totals),
        profiles=profiles,
    )
    dump(dest, public)
    print(public["account_match"], public["accounts"], public["max_final_error"])
    return public


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--dest",
        type=Path,
        default=Path("risultati/TRADEX-03/indipendente-confronto.json"),
    )
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--public", type=Path, default=Path("risultati/TRADEX-03"))
    args = p.parse_args()
    reconciliation(args.work, args.public, args.dest)
