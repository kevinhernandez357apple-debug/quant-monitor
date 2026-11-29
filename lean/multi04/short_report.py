"""Verify accounts and render the short-variant comparison for the research index."""

import gzip
import json
import math
from pathlib import Path

from .short_data import OUT, ROOT, SPOT, digest, dump


def pct(x):
    return f"{x * 100:.2f}%".replace(".", ",")


def num(x):
    return f"{x:,.0f}".replace(",", ".")


def main():
    rows = json.loads(gzip.decompress((OUT / "conti.json.gz").read_bytes()))
    if len(rows) != 32:
        raise ValueError("scenario count")
    source = json.loads((OUT / "sources.json").read_text())
    bbo = json.loads((OUT / "spread-verifica.json").read_text())
    for receipt in source["inputs"]:
        if (
            digest((ROOT / "raw" / (receipt["key"] + ".raw")).read_bytes())
            != receipt["sha256"]
        ):
            raise ValueError(receipt["key"])
    for s in bbo["observations"]:
        r = s["receipt"]
        if (
            digest(
                (
                    ROOT / "quote-depth" / (r["symbol"] + "-" + r["day"] + ".zip.part")
                ).read_bytes()
            )
            != r["sha256"]
        ):
            raise ValueError(r["day"])
    if any(
        v["missing_hourly_rate_8h_grid"] or v["off_grid"]
        for v in source["products"].values()
    ):
        raise ValueError("funding regime changed")
    maxgap = maxc = 0.0
    liqs = 0
    for r in rows:
        start = r["from_date"]
        end = r["to_date"]
        for t in ("derivatives_parent", "short_child"):
            x = r[t]
            maxgap = max(maxgap, x["max_hourly_entry_cost_ledger_gap_usdt"])
            for k in ("annual", "decision_regimes"):
                linked = math.prod(1 + v["net_twr"] for v in x[k].values()) - 1
                maxc = max(maxc, abs(linked - x["twr"]))
                if abs(linked - x["twr"]) > 1e-9:
                    raise ValueError((r["rule"], k))
            if (
                x["hourly_mark_dd_upper"] + 1e-10 < x["dd_daily"]
                or x["hourly_mark_dd_upper"] < x["hourly_mark_dd_lower"] - 1e-10
            ):
                raise ValueError(("risk", t, start, end))
            if t == "derivatives_parent" and x["short_fraction"] != 0:
                raise ValueError("matched long shorted")
            if start >= "2024" and x["settlements_with_hour_open"] > 0:
                raise ValueError("mark unexpectedly approximated")
            liqs += bool(x["liquidation"])
    info = {
        "sha256_of_public_artifacts": {
            p.name: digest(p.read_bytes())
            for p in sorted(OUT.iterdir())
            if p.suffix in (".gz", ".json") and p.name != "verifica.json"
        },
        "sha256_of_code": {
            p.name: digest(p.read_bytes())
            for p in sorted(Path(__file__).parent.glob("short*.py"))
        },
        "primary_usd_prices": {
            a: digest((SPOT / (a + ".csv")).read_bytes())
            for a in ("ETH", "BTC", "GLOBAL")
        },
        "source_files": len(source["inputs"]),
        "additional_book_prefixes": len(bbo["observations"]),
        "unique_hypotheses": 4,
        "scenarios": len(rows),
        "entry_cost_independent_ledger_checked_hourly_max_gap_usdt": maxgap,
        "max_annual_or_regime_reconciliation_error": maxc,
        "derivative_books": 2 * len(rows),
        "modeled_liquidations": liqs,
    }
    dump(OUT / "verifica.json", info)
    for label in ("extended", "published_settlement_marks"):
        print(label)
        for r in rows:
            if r["window"] == label and r["tariff"] == "base" and r["monthly_usd"] == 0:
                x = r["short_child"]
                p = r["derivatives_parent"]
                print(
                    "|",
                    " | ".join(
                        [
                            r["asset"] + " " + r["rule"],
                            pct(x["cagr"]),
                            pct(p["cagr"]),
                            pct(r["spot_parent"]["cagr"]),
                            pct(r["spot_pac"]["cagr"]),
                            pct(r["vt_pac"]["cagr"]),
                            pct(x["dd_daily"]),
                            pct(x["hourly_mark_dd_upper"]),
                        ]
                    ),
                    "|",
                )
    print(
        info["entry_cost_independent_ledger_checked_hourly_max_gap_usdt"],
        info["max_annual_or_regime_reconciliation_error"],
    )


if __name__ == "__main__":
    main()
