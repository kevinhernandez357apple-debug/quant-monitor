"""Fetch a fresh isolated Exness UTC snapshot while preserving any longer validated cached prefix."""

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from lean.tradex04.forward import ForwardMarket
from lean.tradex_audit.history import ROOT
from lean.tradex_audit.parser import ms


def snapshot(out, start, end, symbols=("XAUUSD",)):
    (out / "public").mkdir(mode=0o700, parents=True, exist_ok=True)
    qdir = out / "private" / "quotes"
    seed = ROOT.parent / "tradex-04/forward/quotes"
    first = datetime.fromisoformat(start).date()
    last = datetime.fromisoformat(end).date()
    for symbol in symbols:
        dest = qdir / symbol
        dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        for i in range((last - first).days + 1):
            d = first + timedelta(days=i)
            f = seed / symbol / f"{d}.ticks"
            if not f.exists():
                f = ROOT / "forward-quotes" / symbol / f"{d}.ticks"
            if f.exists() and not (dest / f.name).exists():
                for p in (f, f.with_suffix(".receipt.json")):
                    if p.is_file():
                        shutil.copyfile(p, dest / p.name)
    market = ForwardMarket(qdir, seed, ms(end))
    for symbol in symbols:
        market.prepare(symbol, ms(start), ms(end))
    cov = market.coverage()
    for item in cov:
        p = qdir / item["symbol"] / (item["day"] + ".ticks")
        if p.exists():
            item["binary_sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
            receipt = p.with_suffix(".receipt.json")
            if receipt.exists():
                item["provider_receipt"] = json.loads(receipt.read_text())
    (out / "public" / "coverage.json").write_text(json.dumps(cov, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("start")
    p.add_argument("end")
    p.add_argument("--symbols", nargs="+", default=["XAUUSD"])
    a = p.parse_args()
    snapshot(a.out, a.start, a.end, a.symbols)
