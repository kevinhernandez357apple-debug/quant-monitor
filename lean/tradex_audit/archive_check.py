"""Recover earlier observed economic versions from the retained member research extract."""

from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone
import json, sys
from .history import ROOT
from .parser import collect, ms
from .paths import Prices, path, HORIZON
from .account import run
from quant_monitor.sources import ROOMS

OUT = Path("risultati/TRADEX-02")


def execute(arc):
    protocol = OUT / "archivi-protocollo.json"
    if not protocol.exists():
        protocol.write_text(
            json.dumps(
                dict(
                    utc=datetime.now(timezone.utc).isoformat(),
                    version_rule="Only fields explicitly present in dated 27 November extraction can be known at earlier last-edit. Update on same root, compare Saturday-last-only versus earlier verified economic version. Both now and zone, managed TP1 and static.",
                    sizing="Sensitivity for minimum lots: 10000 USD initial rather than 1000 USD, otherwise identical percentage risk, position step and execution.",
                ),
                indent=2,
            )
            + "\n"
        )
    counts = {}
    details = []
    large = {}
    prices = Prices()
    comparisons = {}
    for n in ROOMS:
        old = json.loads((arc / (n + ".json")).read_text())
        rows, signals, updates, _, _ = collect(n)
        ct = Counter()
        u = defaultdict(list)
        for a in updates:
            if a["root"] is not None:
                u[a["root"]].append(a)
        changed = {}
        for o in old["signals"]:
            k = o["id"]
            if k not in signals:
                ct["not_current_candidate"] += 1
                continue
            s = signals[k]
            ct["matched_by_native_id"] += 1
            t = ms(o["ed"] or o["t"]) // 1000 * 1000 + 1000
            early = {
                **s,
                "known": t,
                "lo": o["lo"],
                "hi": o["hi"],
                "sl": o["sl"],
                "targets": o["targets"] or [o["tp1"]],
                "edited": o["ed"] is not None,
            }
            if t == s["known"]:
                ct["same_last_edit_time"] += 1
                continue
            if not t <= ms(old["cutoff"]) < s["known"]:
                ct["inconsistent_timestamps"] += 1
                continue
            dif = [key for key in ("lo", "hi", "sl", "targets") if early[key] != s[key]]
            ct["earlier_complete_retained"] += 1
            label = "economic_fields_unchanged" if not dif else "economic_revisions"
            ct[label] += 1
            changed[k] = (early, s, dif)
        counts[n] = ct
        large[n] = {}
        for ent in ("zone", "instruction"):
            for mode in ("static", "managed"):
                package = json.loads(
                    (ROOT / "ledger" / f"{n}-exness_all_{ent}-{mode}.json").read_text()
                )
                paths = package["paths"]
                old_summary = package["account"]["summary"]
                for j, p in enumerate(paths):
                    k = p["id"]
                    if k not in changed:
                        continue
                    early, later, diff = changed[k]
                    q = prices.interval(
                        "exness",
                        early["symbol"],
                        early["known"],
                        early["known"] + HORIZON + 60001,
                    )
                    additional = (
                        [dict(id=k, at=later["known"], ops=[("levels", later)])]
                        if diff
                        else []
                    )
                    paths[j] = path(early, q, u[k] + additional, mode, ent)
                    details.append(
                        dict(
                            room=n,
                            id=k,
                            entrymode=ent,
                            mode=mode,
                            prior_available=early["known"],
                            later_edit=later["known"],
                            before_status=p["status"],
                            after_status=paths[j]["status"],
                            earlier_capture=old["cutoff"],
                            field_changes=diff,
                        )
                    )
                fixed = run(paths, prices, "exness")
                if changed:
                    comparisons[n + "_" + ent + "_" + mode] = dict(
                        late_snapshot=old_summary,
                        earlier_proven_snapshot=fixed["summary"],
                    )
                if ent == "zone" and mode == "managed":
                    larger = run(paths, prices, "exness", initial=10000.0)
                    large[n] = dict(
                        usd1000=fixed["summary"], usd10000=larger["summary"]
                    )
                    (ROOT / "ledger" / f"{n}-asof-managed.json").write_text(
                        json.dumps(
                            dict(paths=paths, account=fixed, large_account=larger)
                        )
                    )
    (ROOT / "ledger/previous-versions.json").write_text(json.dumps(details))
    (OUT / "archivi-e-capitale.json").write_text(
        json.dumps(
            dict(counts=counts, earlier_version_effect=comparisons, capital=large),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    execute(Path(sys.argv[1]))
