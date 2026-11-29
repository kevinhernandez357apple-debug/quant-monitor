"""Replay all frozen candidates, including capacity failures, with deterministic receipts."""

import argparse
import gzip
import hashlib
import json
import os
from datetime import date
from pathlib import Path

from .independent_inputs import (
    OUT,
    STOP,
    STORE,
    bitstamp,
    check_normalized,
    kraken,
    normalized,
    sha,
)
from .independent_wallet import CHILDREN, PARENTS, account, signals

PRIVATE = STORE / "multi04/independent"
COMMON = date(2016, 8, 9)


def write(path, payload, zipped=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (
        json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode()
    if zipped:
        raw = gzip.compress(raw, compresslevel=3, mtime=0)
    temp = path.with_name("." + path.name + "-" + str(os.getpid()))
    temp.write_bytes(raw)
    temp.replace(path)
    return hashlib.sha256(raw).hexdigest()


def build(asset):
    inputs = {"PRIMARY": normalized(asset)}
    if asset != "NASDAQ100":
        inputs.update(BITSTAMP=bitstamp(asset), KRAKEN=kraken(asset))
        labels = [
            "PAC",
            *[
                p + ((":" + v) if v else "")
                for p in PARENTS[asset]
                for v in ("", *CHILDREN)
            ],
        ]
    else:
        inputs.update(
            YAHOO_TR=normalized(asset, "YAHOO_TR"),
            INVESCO_NAV=normalized(asset, "INVESCO_NAV"),
        )
        labels = ["PAC", "PAC75", "PACvol12", "MOM12", "MOM12:gate"]
    summary = []
    receipts = {}
    for venue, (bars, _, meta) in inputs.items():
        if venue in ("BITSTAMP", "KRAKEN"):
            meta["max_input_difference_vs_normalized"] = check_normalized(
                asset, venue, bars
            )
        receipts[venue] = meta
    all_warm = max(
        COMMON,
        *(
            signals(bars, label, crypto=asset != "NASDAQ100")[2]
            for bars, _, _ in inputs.values()
            for label in labels
        ),
    )
    accounts_index = []
    for label in labels:
        sigs = {
            v: signals(b, label, crypto=asset != "NASDAQ100")
            for v, (b, h, m) in inputs.items()
        }
        shared_start = max(COMMON, *(s[2] for s in sigs.values()))
        shared_end = min(max(b) for b, h, m in inputs.values())
        for venue, (bars, hours, meta) in inputs.items():
            weights, regimes, first = sigs[venue]
            dates = {
                (max(COMMON, first), min(STOP, max(bars))): [
                    "primary_common_or_native_warmup"
                ]
            }
            for start, end, tag in (
                (first, max(bars), "maximum_warmed"),
                (shared_start, shared_end, "common_all_sources"),
                (all_warm, shared_end, "common_all_rules_sources"),
            ):
                dates.setdefault((start, end), []).append(tag)
            if asset == "BTC" and first <= date(2012, 11, 28):
                dates.setdefault((date(2012, 11, 28), date(2016, 7, 8)), []).append(
                    "early_halving_2012_2016"
                )
            for (start, end), windows in dates.items():
                for fee_label in ("base", "stress"):
                    if asset == "NASDAQ100":
                        fee, flat = (
                            (0.0003, 1.0) if fee_label == "base" else (0.0006, 2.0)
                        )
                    else:
                        fee, flat = (
                            (0.0085, 0.0) if fee_label == "base" else (0.0125, 0.0)
                        )
                    for dep in (0, 500):
                        for cap in (
                            (None, 0.01) if venue in ("BITSTAMP", "KRAKEN") else (None,)
                        ):
                            # Hour-level bounds are calculated for the matched benchmark and all candidates, base/no flow.
                            high_res = (
                                hours
                                if hours
                                and fee_label == "base"
                                and dep == 0
                                and "common_all_sources" in windows
                                else None
                            )
                            res, fills = account(
                                bars,
                                weights,
                                regimes,
                                start,
                                end,
                                fee=fee,
                                flat=flat,
                                deposit=dep,
                                cap=cap,
                                hourly=high_res,
                                capture=True,
                                first_weight=1.0
                                if label == "PAC"
                                else (0.75 if label == "PAC75" else 0.0),
                            )
                            slug = "_".join(
                                [
                                    venue,
                                    label.replace(":", "-"),
                                    str(start),
                                    str(end),
                                    fee_label,
                                    str(dep),
                                    "full" if cap is None else "cap1",
                                ]
                            )
                            path = PRIVATE / asset / (slug + ".json.gz")
                            fillhash = write(path, fills, True)
                            row = dict(
                                asset=asset,
                                rule=label,
                                source=venue,
                                windows=windows,
                                tariff=fee_label,
                                deposit=dep,
                                cap=cap,
                                book=res,
                                fill_receipt=fillhash,
                            )
                            summary.append(row)
                            accounts_index.append([slug, fillhash, len(fills)])
    write(OUT / (asset + ".json.gz"), summary, True)
    write(
        OUT / (asset + "-fonti.json"),
        dict(
            inputs=receipts,
            accounts=len(summary),
            private_execution_columns=[
                "execution_date",
                "last_signal_date",
                "target",
                "side",
                "requested_base",
                "filled_base",
                "fill_price",
                "cumulative_fees_usd",
                "cash",
                "units",
                "retry",
                "limited",
            ],
            hashes=dict(
                protocol=sha(OUT / "protocollo.json"),
                rules=sha(OUT / "regole.json"),
                **{
                    f.name: sha(f)
                    for f in Path(__file__).parent.glob("independent_*.py")
                },
            ),
            fill_manifest_sha256=write(
                PRIVATE / asset / "manifest.json", accounts_index
            ),
        ),
    )
    print(asset, len(summary), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("assets", nargs="*", default=["ETH", "BTC", "NASDAQ100"])
    for a in cli.parse_args().assets:
        build(a)
