"""Freeze independent books before loading any primary admitted quantities or NAVs."""

from pathlib import Path
import argparse
import gzip
import json
import hashlib
from datetime import datetime, timezone
from lean.tradex_audit.independent import digest
from .independent_account import Account, summary
from .independent_quotes import QuoteBook, WORK


def dump(path, payload):
    raw = (json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n").encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
    return hashlib.sha256(raw).hexdigest()


def reader(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def encode(key):
    room, mid = key
    return f"{room}-{mid}"


def serialize(book):
    return dict(
        summary=summary(book),
        decisions={encode(k): x for k, x in book.decisions.items()},
        closed={encode(k): x for k, x in book.closed.items()},
        fills=[[encode(k), *data] for k, *data in book.fills],
        nav=book.nav,
    )


def audit(work, directory, contract_only=False, quote_dir=None):
    quote_dir = quote_dir or work
    quotes = QuoteBook(quote_dir)
    result = {}
    groups = {p.name.split(".")[0]: p for p in directory.glob("*.json.gz")}
    required = {
        c + "-" + m
        for c in ("legacy4", "e4h4", "e4h24", "e1h24", "e24h24", "e4h_open")
        for m in ("managed", "static")
    }
    if not required.issubset(groups):
        raise RuntimeError("Missing frozen cohort")
    if contract_only:
        groups = {
            k: groups["e4h24-managed"] for k in ("e4h24-cap500", "e4h24-swap_zero")
        }
    else:
        groups = {
            k: v for k, v in groups.items() if k in required or k == "e4h24-no_widen"
        }
    for tag, file in groups.items():
        books = reader(file)
        combined = {(room, p["id"]): p for room, paths in books.items() for p in paths}
        variants = [
            (room, 1000, {k: p for k, p in combined.items() if k[0] == room})
            for room in sorted(books)
        ]
        variants.extend(
            [("shared1000", 1000, combined), ("shared5000", 5000, combined)]
        )
        private = {}
        for name, start, paths in variants:
            if any(
                k in p
                for p in paths.values()
                for k in ("qty", "admitted", "net", "account")
            ):
                raise ValueError("Capitalized data supplied")
            private[name] = serialize(
                Account(
                    start,
                    quotes,
                    True,
                    high_leverage=tag == "e4h24-cap500",
                    carry=(0.0 if tag == "e4h24-swap_zero" else 0.08),
                ).simulate(paths)
            )
        sha = dump(work / (tag + ".json.gz"), private)
        result[tag] = dict(
            paths_sha=digest(file),
            own_sha=sha,
            accounts={k: b["summary"] for k, b in private.items()},
        )
        print(tag, flush=True)
    dump(
        work / ("outcomes-contract.json" if contract_only else "outcomes.json"),
        dict(
            frozen_utc=datetime.now(timezone.utc).isoformat(),
            raw_index_sha256=digest(quote_dir / "source-index.json"),
            outcomes=result,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--paths", type=Path, default=WORK.parent / "paths")
    parser.add_argument("--contract-only", action="store_true")
    a = parser.parse_args()
    audit(a.work, a.paths, a.contract_only)
