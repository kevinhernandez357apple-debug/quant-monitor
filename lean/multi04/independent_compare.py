"""Post hoc comparison; primary outputs never enter the independent wallet."""

from array import array
import gzip, hashlib, json
from .independent_inputs import OUT, ROOT, normalized
from .independent_run import write
from .independent_wallet import signals


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def main():
    comparison = []
    signals_audit = []
    for a in ("BTC", "ETH", "NASDAQ100"):
        dataset = normalized(a)[0]
        previous = {
            r["rule"]: r
            for r in read(ROOT / "risultati/MULTI-04/mercati" / (a + ".json.gz"))
        }
        rows = read(OUT / (a + ".json.gz"))
        rules = {r["rule"] for r in rows}
        for rule in sorted(rules):
            native = {"PAC75": "PAC:cap75", "PACvol12": "PAC:vol12"}.get(rule, rule)
            ref = previous[native]
            w, r, first = signals(dataset, rule, crypto=a != "NASDAQ100")
            sigsha = hashlib.sha256(array("d", w).tobytes()).hexdigest()
            signals_audit.append(
                dict(
                    asset=a,
                    rule=rule,
                    observations=len(w),
                    warmup_matches=ref["first_trade"] == str(first),
                    target_hash=sigsha,
                    all_native_targets_match=sigsha == ref["weights_sha256"],
                )
            )
        for r in rows:
            if r["source"] != "PRIMARY" or r["book"]["start"] != "2016-08-09":
                continue
            rule = {"PAC75": "PAC:cap75", "PACvol12": "PAC:vol12"}.get(
                r["rule"], r["rule"]
            )
            ref = previous[rule]
            case = next(
                v
                for v in ref["common_cases"]
                if (v["deposit"], v["tariff"]) == (r["deposit"], r["tariff"])
            )
            b = r["book"]
            native = case["strategy"]
            summary = {
                key: abs(b[key] - native[key])
                for key in [
                    "final",
                    "orders",
                    "fees",
                    "cagr",
                    "twr",
                    "dd",
                    "turnover",
                    "exposure",
                ]
            }
            summary["max_year_return"] = max(
                abs(b["years"][y] - v) for y, v in native["years"].items()
            )
            summary["max_regime_return"] = max(
                abs(v["linked_return"] - case["regimes"]["strategy"][k]["cumulative"])
                for k, v in b["regimes"].items()
            )
            summary["max_days_regime"] = max(
                abs(v["days"] - case["regimes"]["strategy"][k]["days"])
                for k, v in b["regimes"].items()
            )
            comparison.append(
                dict(
                    asset=a,
                    rule=rule,
                    tariff=r["tariff"],
                    deposit=r["deposit"],
                    absolute_errors=summary,
                )
            )
    names = comparison[0]["absolute_errors"].keys()
    write(
        OUT / "replica-primaria.json",
        dict(
            comparisons=comparison,
            summary={
                k: max(r["absolute_errors"][k] for r in comparison) for k in names
            },
            native_signals=signals_audit,
        ),
    )
    if any(
        r["absolute_errors"]["final"] >= 0.01 or r["absolute_errors"]["orders"]
        for r in comparison
    ):
        raise ValueError("Primary ledger mismatch")
    print(
        "Compared",
        len(comparison),
        "books. Native hashes",
        sum(x["all_native_targets_match"] for x in signals_audit),
        "/",
        len(signals_audit),
    )


if __name__ == "__main__":
    main()
