"""Prospective 4h/24h portfolios with observable quote and room-specific watermarks."""

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from urllib.error import URLError
from zipfile import BadZipFile

import numpy as np

from lean.annaly.quotes import DT
from lean.astra_revision.prospective import collection
from lean.tradex_audit.account import run as finance
from lean.tradex_audit.history import ROOT
from lean.tradex_audit.paths import GAP, path
from lean.tradex_audit.versions import assemble, STOP_REPLY_V4_MS
from lean.tradex03.accounts import FACTOR, Market, ROOMS, intraposition
from lean.tradex03.paths import HOUR, save


def milliseconds(instant):
    return int(instant.timestamp() * 1000)


def load_day(file, day):
    if not file.is_file() or file.stat().st_size == 0:
        return None
    quotes = np.memmap(file, DT, "r")
    start = milliseconds(datetime(day.year, day.month, day.day, tzinfo=timezone.utc))
    if (
        not (start <= quotes["ms"][0] <= quotes["ms"][-1] < start + 24 * HOUR)
        or np.any(np.diff(quotes["ms"]) < 0)
        or not np.isfinite(quotes["ask"]).all()
        or not np.isfinite(quotes["bid"]).all()
        or np.any(quotes["bid"] <= 0)
        or np.any(quotes["ask"] < quotes["bid"])
    ):
        raise ValueError("Invalid daily bid/ask archive")
    return quotes


class ForwardMarket(Market):
    """Keep partial snapshots refreshable without mutating the earlier service's cache."""

    def __init__(self, directory, seeds, asof, fetch=collection):
        self.directory = directory
        self.seeds = seeds
        self.asof = asof
        self.fetch = fetch
        self.sets = defaultdict(list)
        self.loaded = {}
        self.attempted = set()
        self.quarantined = set()
        self.failures = {}

    def prepare(self, symbol, start, end):
        end = min(end, self.asof)
        if end < start:
            return
        day = datetime.fromtimestamp(start / 1000, timezone.utc).date()
        last = datetime.fromtimestamp(end / 1000, timezone.utc).date()
        while day <= last:
            day_end = milliseconds(
                datetime.combine(
                    day + timedelta(days=1), datetime.min.time(), timezone.utc
                )
            )
            self._day(symbol, day, min(end, day_end - 1))
            day += timedelta(days=1)

    def _day(self, symbol, day, needed):
        key = (symbol, day)
        folder = self.directory / symbol
        target = folder / (day.isoformat() + ".ticks")
        conflict = target.with_suffix(".conflict")
        if key not in self.loaded:
            if conflict.exists():
                self.quarantined.add(key)
            try:
                self.loaded[key] = load_day(
                    target if target.is_file() else self.seeds / symbol / target.name,
                    day,
                )
            except (OSError, ValueError):
                self.loaded[key] = None
                self.failures[key] = "invalid_local_archive"
        previous = self.loaded[key]
        if (
            previous is None or previous["ms"][-1] < needed or key in self.quarantined
        ) and key not in self.attempted:
            self.attempted.add(key)
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            try:
                with TemporaryDirectory(dir=folder) as tmpname:
                    temp = Path(tmpname)
                    for existing in (folder / "reader", self.seeds / symbol / "reader"):
                        if existing.is_file():
                            shutil.copy2(existing, temp / "reader")
                            break
                    fetched = self.fetch(day, temp, symbol)
                    current = load_day(fetched, day) if fetched is not None else None
                    if current is None:
                        self.failures[key] = "unavailable_or_empty_archive"
                    elif previous is not None and not np.array_equal(
                        previous[: len(current)], current[: len(previous)]
                    ):
                        # Keep the prior observations, and block this day until a compatible
                        # refreshed snapshot arrives or the revision is independently reviewed.
                        self.quarantined.add(key)
                        conflict.touch()
                        self.failures[key] = "conflicting_archive_prefix"
                    elif previous is not None and len(current) < len(previous):
                        self.failures[key] = "shorter_published_prefix"
                    else:
                        # A truncated archive can grow later. Publish only a verified extension.
                        fetched.replace(target)
                        receipt = fetched.with_suffix(".receipt.json")
                        if receipt.is_file():
                            receipt.replace(target.with_suffix(".receipt.json"))
                        if (temp / "reader").is_file() and not (
                            folder / "reader"
                        ).is_file():
                            (temp / "reader").replace(folder / "reader")
                        self.loaded[key] = current
                        self.quarantined.discard(key)
                        conflict.unlink(missing_ok=True)
                        self.failures.pop(key, None)
            except (
                OSError,
                URLError,
                HTTPException,
                EOFError,
                ValueError,
                subprocess.SubprocessError,
                BadZipFile,
            ) as exc:
                self.failures[key] = type(exc).__name__
        # Mutating an already mapped snapshot by atomic replace leaves its old mapping valid.
        series = []
        for (s, date), array in sorted(self.loaded.items()):
            if s == symbol and array is not None and (s, date) not in self.quarantined:
                upto = array["ms"].searchsorted(self.asof, side="right")
                if upto:
                    series.append(array[:upto])
        self.sets["exness", symbol] = series

    def coverage(self):
        out = []
        for (sym, day), q in sorted(self.loaded.items()):
            cut = (
                int(q["ms"].searchsorted(self.asof, side="right"))
                if q is not None
                else 0
            )
            n = 0 if (sym, day) in self.quarantined else cut
            out.append(
                dict(
                    symbol=sym,
                    day=day.isoformat(),
                    usable_ticks=n,
                    first_ms=int(q[0]["ms"]) if n else None,
                    last_ms=int(q[n - 1]["ms"]) if n else None,
                    later_ticks_withheld=(len(q) - cut if q is not None else 0),
                    quarantined=(sym, day) in self.quarantined,
                    acquisition=self.failures.get((sym, day)),
                )
            )
        return out


def resolve(signal, updates, market, mode):
    start = signal["known"]
    if start > market.asof:
        return None, "signal_after_observation"
    wait_end = start + 4 * HOUR
    upper = min(start + 28 * HOUR + GAP, market.asof)
    market.prepare(signal["symbol"], start - GAP, upper)
    q = market.interval("exness", signal["symbol"], start, upper + 1)
    if not len(q) or q["ms"][0] - start > GAP:
        return None, "no_fresh_initial_quote"
    if q["ms"][0] > start:
        prior = market.before(signal["symbol"], start)
        if prior is None or q["ms"][0] - prior["ms"] > GAP:
            return None, "signal_not_bracketed_by_observed_quotes"

    def simulate(expiry):
        selected = q[: q["ms"].searchsorted(expiry + GAP, side="right")]
        return path(signal, selected, updates, mode, horizon_ms=expiry - start)

    p = simulate(wait_end)
    expiry = wait_end
    if "entered" in p and p["status"] in {"time", "gap_open"}:
        expiry = p["entered"] + 24 * HOUR
        p = simulate(expiry)
    if p["status"] in {
        "tp1",
        "sl",
        "manual",
        "time",
        "cancel_before_entry",
        "market_outside_bracket",
    }:
        return p, None
    if p["status"] == "no_entry":
        # A recent last quote before expiry can also be the end of a partial archive.
        i = q["ms"].searchsorted(expiry)
        if i < len(q) and i > 0 and q["ms"][i] - q["ms"][i - 1] <= GAP:
            return p, None
    if np.any(np.diff(q["ms"][q["ms"] <= expiry]) > GAP):
        return None, "quote_gap_before_resolution"
    if p["status"] in {
        "ambiguous_revision",
        "invalid_target_update",
        "ambiguous_same_ms",
    }:
        return None, p["status"]
    return None, "awaiting_executable_coverage"


def prefix(ordered, evaluated):
    blocked = next(((k, s) for k, s in ordered if evaluated[k][0] is None), None)
    boundary = blocked[1]["known"] if blocked else None
    ready = [
        (k, evaluated[k][0])
        for k, s in ordered
        if boundary is None or s["known"] < boundary
    ]
    count = len(ready)
    progress = dict(
        roots_seen=len(ordered),
        contiguous_priced=count,
        pending=len(ordered) - count,
        pending_from_ms=boundary,
        pending_symbol=blocked[1]["symbol"] if blocked else None,
        first_pending_reason=evaluated[blocked[0]][1] if blocked else None,
        paths_open_at_barrier=0,
        entries_pending_at_barrier=0,
    )
    trimmed = []
    for k, p in ready:
        if boundary is not None and "entered" in p:
            if p["entered"] >= boundary:
                p = {**p, "status": "pending_entry_at_barrier", "events": []}
                del p["entered"]
                progress["entries_pending_at_barrier"] += 1
            elif p["events"] and p["events"][-1]["at"] >= boundary:
                p = {
                    **p,
                    "status": "open_at_barrier",
                    "events": [e for e in p["events"] if e["at"] < boundary],
                    "account_exit": None,
                    "observation_end": boundary - 1,
                }
                progress["paths_open_at_barrier"] += 1
        trimmed.append(dict(p, room=k[0], id=ROOMS.index(k[0]) * FACTOR + p["id"]))
    return trimmed, progress


def persist_book(market, paths, name, tag, folder):
    b = finance(paths, market, "exness", initial=5000 if name == "shared5000" else 1000)
    file = folder / "accounts" / (tag + "-" + name + ".json.gz")
    save(file, b)
    by_room = defaultdict(Counter)
    by_exit = defaultdict(Counter)
    for key, total in b["closed"].items():
        for stats in (by_room[ROOMS[key // FACTOR]], by_exit[total["reason"]]):
            stats["closed"] += 1
            stats["net_usd"] += total["net"]
    return dict(
        summary=b["summary"],
        tick_risk=intraposition(b, paths, market, {}),
        by_room=dict(by_room),
        by_exit=dict(by_exit),
        ledger_sha256=sha256(file.read_bytes()).hexdigest(),
    )


def assess(roots, updates, market, decoder, directory):
    ordered = sorted(roots.items(), key=lambda kv: (kv[1]["known"], kv[0]))
    # Resolve archive versions before evaluating any ticket in this snapshot.
    for _, signal in reversed(ordered):
        market.prepare(
            signal["symbol"], signal["known"] - GAP, signal["known"] + 28 * HOUR + GAP
        )
    model = dict(roots_seen=len(ordered), books={}, progress={})
    sizes = []
    for mode in ("static", "managed"):
        evaluated = {
            k: resolve(s, updates.get(k, []), market, mode) for k, s in ordered
        }
        pooled, state = prefix(ordered, evaluated)
        rooms = {}
        books = {}
        for room in ROOMS:
            own, progress = prefix(
                [(k, s) for k, s in ordered if k[0] == room], evaluated
            )
            rooms[room] = progress
            if own:
                books[room] = persist_book(
                    market, own, room, decoder + "-" + mode, directory
                )
        if pooled:
            for name in ("shared1000", "shared5000"):
                books[name] = persist_book(
                    market, pooled, name, decoder + "-" + mode, directory
                )
        if books:
            model["books"][mode] = books
        model["progress"][mode] = dict(shared=state, rooms=rooms)
        sizes.append(state["contiguous_priced"])
    model["contiguous_priced"] = min(sizes)
    model["pending"] = len(ordered) - min(sizes)
    return model


def run():
    directory = ROOT.parent / "tradex-04" / "forward"
    (directory / "accounts").mkdir(parents=True, mode=0o700, exist_ok=True)
    now = datetime.now(timezone.utc)
    with closing(
        sqlite3.connect((ROOT / "arrivi.sqlite3").as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        revisions = list(
            db.execute(
                "select * from revisions where received<=? order by seq",
                (now.isoformat(),),
            )
        )
    output = dict(
        observed_utc=now.isoformat(),
        activation_ms=STOP_REPLY_V4_MS,
        retained_rows=len(revisions),
        models={},
    )
    market = ForwardMarket(
        directory / "quotes", ROOT / "forward-quotes", milliseconds(now)
    )
    for decoder, with_s1 in (("frozen", False), ("S1", True)):
        roots, updates, counts = assemble(
            revisions, STOP_REPLY_V4_MS, apply_stop_v4=with_s1
        )
        output["models"][decoder] = dict(
            **assess(roots, updates, market, decoder, directory), counts=dict(counts)
        )
    output["quote_coverage"] = market.coverage()
    save(directory / "status.json", output)


if __name__ == "__main__":
    run()
