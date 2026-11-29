"""Check final holdings, compounded returns and point-in-time diagnostic evidence."""

import gzip
import json
import math
from datetime import date
from pathlib import Path

from .margin_sources import LOCAL, OUT, save, sha


def main():
    doc = json.loads((OUT / "finanziamento-eurusd.json").read_bytes())
    for meta in doc["receipts"]:
        start = meta["url"].split("time=")[1][:10]
        if sha((LOCAL / "bvi" / (start + ".json")).read_bytes()) != meta["sha256"]:
            raise ValueError(start)
    rep = json.loads(gzip.decompress((OUT / "conti.json.gz").read_bytes()))
    if len(rep) != 20:
        raise ValueError("incomplete grid")
    models = ("gate", "parent", "pac", "vt")
    max_link_error = 0.0
    max_cash_gap = 0.0
    max_funding_gap = 0.0
    counts = {}
    for row in rep:
        n = (date.fromisoformat(row["end"]) - date.fromisoformat(row["start"])).days + 1
        for name in models:
            book = row[name]
            reg = book["regimes"]
            counts = {k: v["days"] for k, v in reg.items()}
            if (
                counts != {k: v["days"] for k, v in row["vt"]["regimes"].items()}
                or sum(counts.values()) != n
            ):
                raise ValueError(("nonaligned regimes", row["asset"], name))
            two = math.prod(1 + x["linked_return"] for x in reg.values()) - 1
            yearly = (
                math.prod(
                    1 + (a["twr"] if isinstance(a, dict) else a)
                    for a in book["annual"].values()
                )
                - 1
            )
            e = max(abs(two - book["twr"]), abs(yearly - book["twr"]))
            if e > 1e-9:
                raise ArithmeticError("return reconciliation")
            max_link_error = max(max_link_error, e)
            if name != "vt":
                max_cash_gap = max(
                    max_cash_gap,
                    book["hourly_bid_risk"]["quantity_cash_reconciliation_usd"],
                )
                max_funding_gap = max(max_funding_gap, book["funding_recheck_usd"])
            if (
                not row["monthly_usd"]
                and abs(10000 * (1 + book["twr"]) - book["final"]) > 1.0e-5
            ):
                raise ArithmeticError("balance reconciliation")
        if row["asset"] == "EURUSD" and row["parent"] != row["gate"]:
            raise ValueError("inactive EUR gate unexpectedly changed account")
    results = {
        "scenarios": len(rep),
        "cfd_and_fx_books": 3 * len(rep),
        "distinct_transfer_tests": 2,
        "checked_bvi_receipts": len(doc["receipts"]),
        "shared_daily_regime_counts_verified": True,
        "annual_regime_and_twr_max_absolute_error": max_link_error,
        "rollovers_verified_against_held_qty_max_error_usd": max_funding_gap,
        "independent_ticket_ending_cash_max_error_usd": max_cash_gap,
        "artifacts": {
            p.name: sha(p.read_bytes())
            for p in sorted(OUT.glob("*"))
            if p.name not in ("verifica.json", "README.md")
        },
        "code": {
            p.name: sha(p.read_bytes())
            for p in sorted(Path(__file__).parent.glob("margin*.py"))
        },
    }
    save(OUT / "verifica.json", results)
    print({k: v for k, v in results.items() if k not in ("code", "artifacts")})


if __name__ == "__main__":
    main()
