"""Daily forward signals from frozen SWING-01 rules and observed public Kraken quotes."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic
from urllib.parse import urlencode
from urllib.request import urlopen
import gzip
import json
import math
import os
import sqlite3
import sys

import numpy as np

from lean.ciclo07.swing_data import bars_from_minute, minute
from lean.ciclo07.swing_rules import signals
from lean.multi03.core import save, sha

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "risultati/CICLO-07/PROSPETTICO"
PRIVATE = Path.home() / ".local/share/quant-monitor/ciclo07/forward-crypto"
DAY = 86400
FEE = .004
IMPACT = .001
NAMES = {"BTC": ("XBTUSD", "XXBTZUSD", .001), "ETH": ("ETHUSD", "XETHZUSD", .01)}
SCHEMA = """
create table if not exists protocol(hash text primary key);
create table if not exists bars(asset text, stamp integer, body text, primary key(asset,stamp));
create table if not exists seen(asset text, slot integer, body text, primary key(asset,slot));
create table if not exists attempts(asset text, utc text, status text, body text, primary key(asset,utc));
"""


def utc():
    return datetime.now(timezone.utc)


def fetch(kind, symbol, params):
    request = "https://api.kraken.com/0/public/" + kind + "?" + urlencode({"pair": symbol, **params})
    started = utc()
    clock = monotonic()
    with urlopen(request, timeout=10) as response:
        raw = response.read()
    received = utc()
    elapsed = monotonic() - clock
    digest = sha256(raw).hexdigest()
    path = PRIVATE / "raw" / (digest + ".gz")
    if not path.exists():
        path.write_bytes(gzip.compress(raw, mtime=0))
    j = json.loads(raw)
    if j["error"] or elapsed > 15:
        raise ValueError("exchange error or timeout")
    return j["result"], dict(sha256=digest, requested=started.isoformat(),
                              received=received.isoformat(), seconds=round(elapsed, 6))


def seed(asset, spec):
    """Build D1 from exactly the archived minute source used in the original run."""
    path = PRIVATE / (asset + "-seed.npy")
    stamp = path.with_suffix(".json")
    wanted = spec["warm_seed"][NAMES[asset][0] + "_1.csv"]
    if not path.exists() or not stamp.exists():
        tape = minute(asset)
        bars, _ = bars_from_minute(tape, DAY)
        if int(tape[-1, 0]) % DAY != DAY - 60:
            bars = bars[:-1]
        np.save(path, bars)
        save(stamp, {"archive": wanted, "seed": sha(path)})
    expected = json.loads(stamp.read_bytes())
    if expected != {"archive": wanted, "seed": sha(path)}:
        raise ValueError("seed fingerprint mismatch")
    return np.load(path)


def history(db, asset, archived, source, received):
    slot = int(received.timestamp()) // DAY * DAY
    if not source or int(source[-1][0]) != slot:
        raise ValueError("incomplete or stale REST clock")
    final = [v for v in source[:-1] if int(v[7]) > 0]
    rows = np.array([[int(row[0]), *map(float, row[1:5]), float(row[6])] for row in final])
    if len(rows) < 2 or rows[-1, 0] != slot-DAY or np.any(np.diff(rows[:, 0]) != DAY):
        raise ValueError("incomplete D1 data")
    if (not np.isfinite(rows).all() or np.any(rows[:, 0] % DAY) or np.any(rows[:, 1:] <= 0)
            or np.any(rows[:, 3] > np.minimum(rows[:, 1], rows[:, 4]))
            or np.any(rows[:, 2] < np.maximum(rows[:, 1], rows[:, 4]))):
        raise ValueError("invalid D1 data")
    end = int(archived[-1, 0])
    overlap = rows[rows[:, 0] <= end]
    ix = np.searchsorted(archived[:, 0], overlap[:, 0])
    same_day = archived[ix, 0] == overlap[:, 0]
    same_price = np.all(np.isclose(archived[ix, 1:5], overlap[:, 1:5], atol=1e-8, rtol=0), axis=1)
    revisions = []
    previous = {ts: json.loads(s) for ts, s in db.execute("select stamp,body from bars where asset=?", (asset,))}
    for row in rows[rows[:, 0] > end]:
        ts = int(row[0])
        if ts in previous:
            if not np.allclose(row[1:5], previous[ts][1:5], atol=1e-8, rtol=0):
                revisions.append(ts)
        else:
            previous[ts] = row.tolist()
            db.execute("insert into bars values(?,?,?)", (asset, ts, json.dumps(previous[ts])))
    appended = sorted([row for t, row in previous.items() if t < slot])
    if appended and np.any(np.diff([end, *[r[0] for r in appended]]) != DAY):
        raise ValueError("missing date after native archive")
    bars = np.vstack([archived, appended]) if appended else archived
    if bars[-1, 0] != slot-DAY:
        raise ValueError("no completed D1 close")
    return bars, dict(archive_end=int(end), archive_days=len(archived), rest_updated_days=len(appended),
                      discarded_open_bar=slot, native_overlap=len(overlap),
                      native_ohlc_match=int((same_price & same_day).sum()),
                      previously_locked_revised_ohlc=revisions)


def orderbook(depth, observed):
    sides = []
    for side in ("bids", "asks"):
        a = np.array(depth[side], dtype=float)
        differences = np.diff(a[:, 0])
        if (not len(a) or not np.isfinite(a).all() or np.any(a <= 0)
                or np.any(differences * (1 if side == "asks" else -1) <= 0)):
            raise ValueError("invalid level data")
        age = observed.timestamp() - a[0, 2]
        if not 0 <= age <= 120:
            raise ValueError("stale or future top of book")
        sides.append(a)
    if sides[0][0, 0] >= sides[1][0, 0]:
        raise ValueError("crossed book")
    return sides


def paper(prior, target, levels, minimum):
    bids, asks = levels
    bid, ask = bids[0, 0], asks[0, 0]
    mid = (bid+ask)/2
    book = dict(prior) if prior else dict(cash=10000., qty=0., previous_target=None,
                                           fees=0., impact=0., orders=0, partial=False)
    if target != book["previous_target"] or book["partial"]:
        desired = (book["cash"] + book["qty"]*mid)*target/mid - book["qty"]
        side = 1 if desired > 0 else -1
        need = abs(desired)
        # A fully funded buy may be marginally smaller because of ask, fees and impact.
        cash = book["cash"]
        proposed = []
        for quoted, displayed, _ in asks if side > 0 else bids:
            price = quoted * (1+side*IMPACT)
            amount = min(need, .25*displayed)
            if side > 0:
                amount = min(amount, cash/(price*(1+FEE)))
            amount = math.floor(max(0., amount)*1e8)/1e8
            if amount > 0:
                proposed.append((amount, quoted, price))
                need -= amount
                if side > 0:
                    cash -= amount*price*(1+FEE)
            if need < 1e-8:
                break
        filled = sum(a for a, _, _ in proposed)
        if filled >= minimum:
            gross = sum(a*p for a, _, p in proposed)
            fee = gross*FEE
            book["cash"] -= side*gross+fee
            book["qty"] += side*filled
            book["fees"] += fee
            book["impact"] += sum(a*abs(p-q) for a, q, p in proposed)
            book["orders"] += 1
        book["partial"] = bool(need >= minimum and
                               (side < 0 or cash >= minimum*ask*(1+IMPACT)*(1+FEE)))
    if book["cash"] < -1e-7 or book["qty"] < -1e-7:
        raise ValueError("negative spot balance")
    book.update(previous_target=target, model_nav=book["cash"]+book["qty"]*bid*(1-IMPACT)*(1-FEE))
    return book


def capture(db, asset, spec):
    symbol, key, minimum = NAMES[asset]
    hist, ohlc_receipt = fetch("OHLC", symbol, {"interval": 1440})
    received = datetime.fromisoformat(ohlc_receipt["received"])
    bars, quality = history(db, asset, seed(asset, spec), hist[key], received)
    rule = spec["rules"][asset]
    weights = signals(bars, "D1", asset)
    locked = utc()
    depth, depth_receipt = fetch("Depth", symbol, {"count": 25})
    observed = datetime.fromisoformat(depth_receipt["received"])
    slot = int(received.timestamp()) // DAY * DAY
    if observed.timestamp() >= slot+DAY:
        raise ValueError("capture crossed daily boundary")
    levels = orderbook(depth[key], observed)
    bid, ask = [float(x[0, 0]) for x in levels]
    decision = float(weights[rule][-1])
    parents = {"EMA16": float(weights["EMA16"][-1]), "BR40": float(weights["BR40"][-1])} if asset=="ETH" else {}
    mark = dict(slot_utc=datetime.fromtimestamp(slot,timezone.utc).isoformat(),
                bar_open_utc=datetime.fromtimestamp(int(bars[-1, 0]),timezone.utc).isoformat(),
                decision_locked_utc=locked.isoformat(), rule=rule, target=decision, parents=parents,
                bid=bid, ask=ask, spread_bp=(ask-bid)/((ask+bid)/2)*10000,
                bid_size=float(levels[0][0,1]), ask_size=float(levels[1][0,1]),
                bid_last_change_unix=int(levels[0][0,2]),ask_last_change_unix=int(levels[1][0,2]),
                ohlc=ohlc_receipt, depth=depth_receipt, quality=quality,
                close_to_quote_seconds=observed.timestamp()-slot)
    previous = db.execute("select slot,body from seen where asset=? order by slot desc limit 1",
                          (asset,)).fetchone()
    if previous and previous[0] >= slot:
        original = json.loads(previous[1])
        return dict(mark, state="already_sampled", new_observation=False,
                    first_daily_status=original["state"],
                    first_daily_quote_utc=original["depth"]["received"],
                    books=original["books"], broker_fills=0,
                    simulated_nav_timestamp=original["simulated_nav_timestamp"],
                    cumulative_missing_days=original["cumulative_missing_days"])
    past = json.loads(previous[1]) if previous else {}
    missed = int((slot-previous[0])//DAY-1) if previous else 0
    books = past.get("books", {})
    freeze = datetime.fromisoformat(spec["frozen_at"]).timestamp()
    if not previous or slot <= freeze:
        status = "bootstrap_no_performance"
    elif observed.timestamp()-slot > 2*3600:
        status = "late_quote_no_paper_action"
    else:
        status = "paper_quoted" if books else "first_post_freeze_quoted_wallets"
        books = {r:paper(books.get(r), w, levels, minimum) for r, w in [(rule, decision), ("PAC", 1.)]}
    mark.update(state=status, new_observation=True, missed_daily_slots=missed,
                cumulative_missing_days=int(past.get("cumulative_missing_days",0))+missed,
                books=books, broker_fills=0, simulated_nav_timestamp=(
                    observed.isoformat() if status in ("paper_quoted","first_post_freeze_quoted_wallets")
                    else past.get("simulated_nav_timestamp")))
    db.execute("insert into seen values(?,?,?)",(asset,slot,json.dumps(mark,allow_nan=False)))
    return mark


def run():
    os.umask(0o077)
    (PRIVATE/"raw").mkdir(mode=0o700, parents=True, exist_ok=True)
    specpath = PUBLIC/"protocollo.json"
    spec = json.loads(specpath.read_bytes())
    checks = {**spec["dependencies"], "lean/ciclo07/swing_rules.py":spec["rules_sha256"]}
    for path, expected in checks.items():
        if sha(ROOT/path)!=expected:
            raise ValueError("frozen rule dependency changed: "+path)
    status = {}
    failed = False
    with sqlite3.connect(PRIVATE/"observations.sqlite3",timeout=5) as db:
        db.executescript(SCHEMA)
        db.execute("begin immediate")
        db.execute("insert or ignore into protocol values(?)",(sha(specpath),))
        if db.execute("select count(*) from protocol").fetchone()[0]!=1:
            raise ValueError("protocol changed")
        for asset in NAMES:
            stamp = utc().isoformat()
            db.execute("savepoint asset_capture")
            try:
                mark = capture(db, asset, spec)
                db.execute("release asset_capture")
            except (OSError, ValueError, KeyError, IndexError) as exc:
                db.execute("rollback to asset_capture")
                db.execute("release asset_capture")
                mark = dict(state="capture_failed", error=str(exc)[:200], received_utc=utc().isoformat())
                failed = True
            db.execute("insert into attempts values(?,?,?,?)",(asset,stamp,mark["state"],json.dumps(mark)))
            status[asset] = mark
    snapshot = dict(protocol_sha256=sha(specpath), last_attempt_utc=utc().isoformat(), assets=status,
                    journal="private sqlite observations, attempts, immutable historical days and raw body hashes")
    save(PRIVATE/"latest.json",snapshot)
    print(json.dumps({key:mark["state"] for key,mark in status.items()}))
    return 1 if failed else 0


if __name__=="__main__":
    sys.exit(run())
