"""Replay dei ticket per singola posizione. Le istruzioni entrano solo dopo la loro disponibilità."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import math
import statistics

import numpy as np
from .quotes import Quotes
from .preregister import DESIGN

ROOT = Path.home() / ".local/share/quant-monitor/annaly/TELEGRAM-ANNALY-01"
HOUR = 3600000
DAY = 24 * HOUR
GAP = 15 * 60000
START = int(datetime.fromisoformat("2026-09-03T15:12:16+00:00").timestamp() * 1000)
END = int(datetime.fromisoformat("2026-11-28T14:55:36+00:00").timestamp() * 1000)
COST = DESIGN["frictions"]


def ms(t):
    return int(datetime.fromisoformat(t).timestamp() * 1000)


def sides(q, cost):
    mid = (q["bid"] + q["ask"]) / 2
    half = (q["ask"] - q["bid"]) * cost["spread_multiplier"] / 2
    return mid - half, mid + half


def first(mask):
    return int(np.argmax(mask)) if np.any(mask) else None


def gaps(times, start, end):
    if start > end:
        return False
    return bool(np.any(np.diff(np.r_[start, times, end]) > GAP))


def path(
    signal, feed, cost, pip=0.1, tp1=50, closed_third=False, ignore_discretion=False,
    *, entry_hours=4, hold_hours=24, market_end=None
):
    cutoff = END if market_end is None else market_end
    sign = 1 if signal["side"] == "buy" else -1
    start = ms(signal["available"]) + cost["latency_s"] * 1000
    low, high, stop = signal["low"], signal["high"], signal["stop"]
    outcome = dict(
        id=signal["id"],
        side=sign,
        available=start,
        state="unknown",
        gap=False,
        uncertain_management=False,
        exits=[],
    )
    if not signal["valid_stop"] or not signal["target_template_valid"]:
        outcome["state"] = "invalid"
        return outcome
    expires = start + entry_hours * HOUR
    events = sorted(
        (ms(x["available"]) + cost["latency_s"] * 1000, x["id"], x["operations"])
        for x in signal["updates"]
        if x["operations"]
    )
    scan = start
    entry = None
    for until, _, ops in events + [(10**15, 0, [])]:
        if until < scan:
            continue
        right = min(expires + 1, until, cutoff + 1)
        seg = feed.interval(scan, right)
        b, a = sides(seg, cost)
        px = a if sign == 1 else b
        hit = first((px >= low) & (px <= high))
        if hit is not None:
            entry = int(seg["ms"][hit])
            ordinal = hit - int(seg["ms"].searchsorted(entry))
            entry_px = float(px[hit]) + sign * cost["slippage_per_oz_side"]
            outcome["gap"] |= gaps(seg["ms"][: hit + 1], scan, entry)
            break
        outcome["gap"] |= gaps(seg["ms"], scan, right)
        if until > expires or until > cutoff:
            break
        for op in ops:
            if op["kind"] in ("close", "cancel"):
                outcome["state"] = "cancelled"
                return outcome
            if op["kind"] == "move_entry":
                if op.get("side") not in (None, signal["side"]):
                    outcome["state"] = "unmodelled_update"
                    return outcome
                low, high = op["low"], op["high"]
                if op.get("stop") is not None:
                    stop = op["stop"]
                if (low - stop if sign == 1 else stop - high) <= 0:
                    outcome["state"] = "unmodelled_update"
                    return outcome
        scan = until
    if entry is None:
        outcome["state"] = (
            "never_entered"
            if not outcome["gap"] and expires <= cutoff
            else "unresolved_entry"
        )
        return outcome
    if (entry_px - stop) * sign <= 0:
        outcome["state"] = "unmodelled_update"
        return outcome
    outcome["gap"] |= gaps(feed.interval(start, entry + 1)["ms"], start, entry)
    outcome.update(
        entry_ordinal=ordinal,
        entry_gap=bool(outcome["gap"]),
        zone_low=low,
        zone_high=high,
        uncertainty_times=[],
    )
    expiry = entry + hold_hours * HOUR
    seg = feed.interval(entry, min(expiry + 4 * DAY, cutoff + 1))[ordinal:]
    b, a = sides(seg, cost)
    px = b if sign == 1 else a
    times = seg["ms"]
    thresholds = [
        entry_px + sign * pip * k if k is not None else None
        for k in (tp1, 200, 500 if closed_third else None)
    ]
    live = [True, True, True]
    outcome.update(
        entry=entry,
        entry_px=entry_px,
        initial_stop=stop,
        distance=abs(stop - entry_px),
        state="unresolved_exit",
        levels=thresholds.copy(),
    )
    end_i = int(times.searchsorted(expiry))
    last_i = min(len(seg), end_i)
    stop_px = stop
    conditional_close = None

    def order(i, action, **kwargs):
        outcome["exits"].append(
            dict(
                t=int(times[i]),
                px=float(px[i]) - sign * cost["slippage_per_oz_side"],
                ordinal=i
                - int(times.searchsorted(times[i]))
                + (ordinal if times[i] == entry else 0),
                action=action,
                **kwargs,
            )
        )

    def trades(i, j):
        nonlocal live
        while i < j and any(live):
            stop_i = first(sign * (px[i:j] - stop_px) <= 0)
            best = (stop_i, 0, "stop", None) if stop_i is not None else None
            for leg, level in enumerate(thresholds):
                if live[leg] and level is not None:
                    off = first(sign * (px[i:j] - level) >= 0)
                    if off is not None and (best is None or (off, leg + 1) < best[:2]):
                        best = (off, leg + 1, "target", leg)
            if conditional_close is not None:
                lvl, direction = conditional_close
                off = first(direction * (px[i:j] - lvl) >= 0)
                if off is not None and (best is None or (off, 0.5) < best[:2]):
                    best = (off, 0.5, "close", None)
            if best is None:
                break
            i += best[0]
            if best[2] in ("stop", "close"):
                order(i, best[2])
                live = [False] * 3
            else:
                leg = best[3]
                order(i, "target", leg=leg)
                live[leg] = False
        return i

    cursor = 0
    for t, _, ops in events:
        if t <= entry:
            continue
        if t >= expiry:
            break
        i = min(last_i, int(times.searchsorted(t)))
        trades(cursor, i)
        cursor = i
        if not any(live) or i >= last_i:
            break
        for op in ops:
            k = op["kind"]
            if (
                op.get("optional")
                or k
                in (
                    "partial_unspecified",
                    "breakeven_shorthand",
                    "close_specific_entry",
                    "close_at_breakeven",
                    "close_at_price",
                    "hold_remainder_to_target",
                )
                or (k == "move_target" and op.get("scope") != "all")
            ):
                outcome["uncertain_management"] = True
                outcome["uncertainty_times"].append(t)
            if k == "breakeven":
                stop_px = entry_px
            elif k == "move_stop":
                stop_px = op["price"]
            elif (
                k in ("close_at_breakeven", "close_at_price") and not ignore_discretion
            ):
                level = entry_px if k == "close_at_breakeven" else op["price"]
                last_quote = px[max(0, int(times.searchsorted(t)) - 1)]
                conditional_close = (level, 1 if level >= last_quote else -1)
            elif k == "hold_remainder_to_target" and not ignore_discretion:
                thresholds[-1] = op["price"]
            elif k == "close" and not ignore_discretion:
                order(i, "close")
                live = [False] * 3
                break
            elif k == "partial" and not ignore_discretion:
                order(i, "partial", fraction=op["fraction"])
            elif k == "partial_unspecified":
                outcome["uncertain_management"] = True
            elif k == "move_target" and not ignore_discretion:
                next_leg = next((n for n in range(3) if live[n]), None)
                if op.get("scope") == "all":
                    thresholds = [op["price"]] * 3
                elif next_leg is not None:
                    thresholds[next_leg] = op["price"]
            # Cancellation affects pending orders only. Moving an entry never re-enters after a fill.
    trades(cursor, last_i)
    if any(live) and end_i < len(times):
        order(end_i, "expiry")
        live = [False] * 3
    if not any(live):
        outcome["state"] = "resolved"
        end = outcome["exits"][-1]["t"]
    else:
        end = min(cutoff, expiry)
    outcome["gap"] |= gaps(times[: times.searchsorted(end, side="right")], entry, end)
    return outcome


def fractions(order, remaining):
    """Map a closing instruction to quantities in each still-open tranche."""
    if order["action"] == "target":
        i = order["leg"]
        return [x if j == i else 0 for j, x in enumerate(remaining)]
    if order["action"] != "partial":
        return list(remaining)
    quantity = math.floor(sum(remaining) * order["fraction"] + 1e-12)
    out = []
    for size in remaining:
        used = min(size, quantity)
        out.append(used)
        quantity -= used
    return out


def timelines(feed, start=START, end=END):
    ends = []
    for q in feed.parts(start, end + 1):
        t = q["ms"]
        pick = np.r_[np.flatnonzero(t[1:] // 60000 != t[:-1] // 60000), len(t) - 1]
        ends.extend(t[pick].tolist())
    return ends


def account(paths, feed, cost, deposit, minutes, *, early_residue=False, start=START, end=END):
    if end < start:
        raise ValueError("Fine del conto precedente all'inizio")
    schedule = defaultdict(list)
    for p in paths:
        if "entry" not in p:
            continue
        schedule[p["entry"]].append(("open", p, None))
        for ix, o in enumerate(p["exits"]):
            schedule[o["t"]].append(("exit", p, (ix, o)))
    initial = 10000.0
    cash = initial
    capital = initial
    fees = 0.0
    carry = 0.0
    positions = {}
    done = []
    skips = Counter()
    peak = 1.0
    last_nav = initial
    tw = 1.0
    mdd = 0.0
    max_open = 0
    max_gross = 0.0
    monthly = {}
    counts = Counter()
    roll = set(range((start // DAY + 1) * DAY, end + 1, DAY))
    flows = {t: deposit for t in roll if datetime.fromtimestamp(t/1000, timezone.utc).day == 1}
    times = sorted(set(minutes) | set(schedule) | set(flows) | roll | {start, end})
    if times[0] != start or times[-1] != end:
        raise ValueError("Evento estraneo alla finestra del conto")
    # Fetch all as-of marks per month in one search, preserving individual event timestamps.
    idx = np.asarray(times)
    bid = np.full(len(idx), np.nan)
    ask = np.full(len(idx), np.nan)
    for q in feed.arrays.values():
        use = np.flatnonzero((idx >= q["ms"][0]) & (idx < q["ms"][-1] + 8 * DAY))
        indices = np.maximum(0, q["ms"].searchsorted(idx[use], side="right") - 1)
        b, a = sides(q[indices], cost)
        bid[use] = b
        ask[use] = a
    if not np.isfinite(bid).all() or not np.isfinite(ask).all():
        raise ValueError("Valutazione priva di quotazione osservata")

    def values(b, a):
        qty = 0.0
        floating = 0.0
        gross = 0.0
        for pos in positions.values():
            units = sum(pos["qty"])
            s = pos["p"]["side"]
            mark = (b if s == 1 else a) - s * cost["slippage_per_oz_side"]
            floating += s * (mark - pos["p"]["entry_px"]) * units
            qty += units
            gross += mark * units
        return cash + floating - qty * cost["commission_per_oz_side"], gross

    for k, t in enumerate(times):
        b, a = bid[k], ask[k]
        flow = flows.get(t, 0)
        if t in roll:
            for pos in positions.values():
                fee = sum(pos["qty"]) * (b + a) / 2 * cost["funding_pa"] / 365.25
                cash -= fee
                carry += fee
                pos["pnl"] -= fee
        cash += flow
        capital += flow

        def event_key(ev):
            typ, p, payload = ev
            # Existing exits release risk first; same-tick exits on a just-opened position follow entry.
            return (
                0 if typ == "exit" and p["entry"] < t else 1 if typ == "open" else 2,
                p["id"],
                payload[0] if payload else -1,
            )

        for typ, p, payload in sorted(schedule.get(t, []), key=event_key):
            id_ = p["id"]
            s = p["side"]
            if typ == "open":
                eq, gross = values(b, a)
                at_risk = sum(
                    sum(v["qty"]) * v["p"]["distance"] for v in positions.values()
                )
                risk = min(eq * 0.005, max(0, eq * 0.02 - at_risk))
                n = math.floor(
                    max(0, min(risk / p["distance"], (3 * eq - gross) / p["entry_px"]))
                )
                if n < 1:
                    skips["risk_or_size"] += 1
                    continue
                fee = n * cost["commission_per_oz_side"]
                cash -= fee
                fees += fee
                qty = [n // 3, n // 3, n - 2 * (n // 3)]
                if early_residue:
                    q, rem = divmod(n, 3)
                    qty = [q + int(i < rem) for i in range(3)]
                positions[id_] = {
                    "entry_oz": n, "initial_legs": qty.copy(), "nav_before": eq,
                    "qty": qty,
                    "p": p,
                    "pnl": -fee,
                    "risk": n * p["distance"],
                }
                counts["opened"] += 1
                max_open = max(max_open, len(positions))
            elif id_ in positions:
                v = positions[id_]
                o = payload[1]
                sizes = fractions(o, v["qty"])
                n = sum(sizes)
                if not n:
                    continue
                amount = s * (o["px"] - p["entry_px"]) * n
                fee = n * cost["commission_per_oz_side"]
                cash += amount - fee
                fees += fee
                v["pnl"] += amount - fee
                v["qty"] = [x - y for x, y in zip(v["qty"], sizes)]
                if not sum(v["qty"]):
                    done.append(
                        {
                            "id": id_,
                            "entry": p["entry"],
                            "closed": t,
                            "entry_oz": v["entry_oz"], "initial_legs": v["initial_legs"],
                            "nav_before": v["nav_before"],
                            "pnl": v["pnl"],
                            "R": v["pnl"] / v["risk"],
                            "gap": p["gap"],
                            "management_uncertain": p["uncertain_management"],
                        }
                    )
                    del positions[id_]
        nav, gross = values(b, a)
        tw *= nav / (last_nav + flow)
        last_nav = nav
        peak = max(peak, tw)
        mdd = max(mdd, 1 - tw / peak)
        max_gross = max(max_gross, gross / nav if nav > 0 else 0.0)
        month = datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m")
        monthly[month] = nav
    wins = [x["pnl"] for x in done if x["pnl"] > 0]
    losses = [-x["pnl"] for x in done if x["pnl"] < 0]
    streak = longest = 0
    for x in done:
        streak = streak + 1 if x["pnl"] < 0 else 0
        longest = max(longest, streak)
    return dict(
        ending_usd=last_nav,
        contributed_usd=capital,
        net_usd=last_nav - capital,
        executed=counts["opened"],
        closed=len(done),
        open_positions=len(positions),
        risk_skips=skips["risk_or_size"],
        win_rate=len(wins) / len(done) if done else None,
        avg_win_over_avg_loss=statistics.mean(wins) / statistics.mean(losses)
        if wins and losses
        else None,
        avg_usd=statistics.mean(x["pnl"] for x in done) if done else None,
        profit_factor=sum(wins) / sum(losses) if losses else None,
        mean_R=statistics.mean(x["R"] for x in done) if done else None,
        drawdown_1m=mdd,
        TWR=tw - 1,
        worst_losing_streak=longest,
        max_simultaneous=max_open,
        peak_gross_to_NAV=max_gross,
        commission_usd=fees,
        funding_usd=carry,
        month_end_usd=monthly,
    ), done


def passive(feed, cost, deposit, minutes):
    cash = 10000.0
    units = 0
    charge = cost["commission_per_oz_side"]
    slip = cost["slippage_per_oz_side"]
    flows = {
        ms("2026-10-01T00:00:00+00:00"): deposit,
        ms("2026-11-01T00:00:00+00:00"): deposit,
    }
    fills = set()
    for t in [START, *(k for k, v in flows.items() if v > 0)]:
        q = feed.interval(t, t + 4 * DAY)
        if len(q):
            fills.add(int(q["ms"][0]))
    roll = set(range((START // DAY + 1) * DAY, END + 1, DAY))
    for t in sorted(fills | set(flows) | roll):
        q = feed.before(t)
        b, a = sides(q, cost)
        if t in roll and units:
            cash -= units * (a + b) / 2 * cost["funding_pa"] / 365.25
        cash += flows.get(t, 0)
        if t in fills:
            n = math.floor(max(0, cash) / (a + slip + charge))
            cash -= n * (a + slip + charge)
            units += n
    b, _ = sides(feed.before(END), cost)
    return float(cash + units * (b - slip - charge))


def claim_evidence(s, p, u, feed, cost):
    """Compatibility with quotes only. Explicit reasons stay in the private evidence ledger."""
    claim = u.get("claim")
    if not claim:
        return None, None
    start = ms(s["available"])
    until = ms(u.get("published", u["available"]))
    kind = claim["kind"]

    def unknown(reason):
        return "unverifiable", reason

    if s.get("visual_condition"):
        return unknown("visual_entry_confirmation_undefined")
    if u.get("edited"):
        return unknown("claim_original_unobserved")
    if start > until:
        return unknown("signal_version_later_than_claim")
    if kind not in ("pips", "stop_hit"):
        return unknown("no_unique_price_level")
    if "entry" not in p or until < p["entry"]:
        return unknown("no_model_fill_before_claim")
    if p.get("entry_gap"):
        return unknown("gap_before_fill")
    if any(t <= until for t in p.get("uncertainty_times", [])):
        return unknown("ambiguous_management_before_claim")
    if until > END or until - start > 7 * DAY:
        return unknown("outside_claim_window")
    closed = next(
        (o for o in p["exits"] if o["action"] in ("stop", "expiry", "close")), None
    )
    if closed is None and p.get("state") == "resolved" and p["exits"]:
        closed = p["exits"][-1]
    end = min(until, closed["t"] if closed else until)
    q = feed.interval(p["entry"], end + 1)[p.get("entry_ordinal", 0) :]
    if closed and end == closed["t"] and "ordinal" in closed:
        q = q[
            : int(q["ms"].searchsorted(end))
            + 1
            + closed["ordinal"]
            - (p.get("entry_ordinal", 0) if end == p["entry"] else 0)
        ]
    if not len(q) or gaps(q["ms"], p["entry"], end):
        return unknown("gap_before_verdict")
    b, a = sides(q, cost)
    sgn = p["side"]
    path_px = b if sgn == 1 else a
    if kind == "stop_hit":
        if closed and closed["action"] == "stop" and closed["t"] <= until:
            return "supported", "model_stop_observed_by_claim"
        return unknown("actual_stop_and_fill_unconfirmed")
    count = claim.get("pips")
    if not count or count <= 0:
        return unknown("no_positive_pip_threshold")
    if float(np.max(sgn * (path_px - p["entry_px"]))) + 1e-8 >= 0.1 * count:
        return "supported", "executable_side_reached_threshold_before_claim"
    # Even a best-case quote anywhere in the entire eligible zone is insufficient.
    # Allow both the initial and any effective revised zones before the assertion.
    zones = [(s["low"], s["high"])]
    for change in s.get("updates", []):
        if ms(change["available"]) <= until:
            zones.extend(
                (op["low"], op["high"])
                for op in change["operations"]
                if op["kind"] == "move_entry"
            )
    best_entry = min(z[0] for z in zones) if sgn == 1 else max(z[1] for z in zones)
    # Telegram timestamps resolve only to the second. Credit the entire final
    # second when seeking a contradiction, so an ambiguous edge never counts.
    optimistic_end = min(until + 999, END)
    extended = feed.interval(start, optimistic_end + 1)
    if not len(extended) or gaps(extended["ms"], start, optimistic_end):
        return unknown("gap_in_best_case_comparison")
    b, a = sides(extended, cost)
    best = float(np.max(sgn * ((b if sgn == 1 else a) - best_entry)))
    if best + 1e-8 < 0.1 * count:
        return "contradicted", "insufficient_even_from_best_zone_boundary"
    return unknown("depends_on_entry_or_management")


def classify_claim(s, p, u, feed, cost):
    return claim_evidence(s, p, u, feed, cost)[0]


def market_regimes(feed):
    """Descriptive split by trailing realized volatility, threshold fixed on August only."""
    last_ticks = []
    for q in feed.arrays.values():
        h = q["ms"] // HOUR
        end = np.r_[np.flatnonzero(h[1:] != h[:-1]), len(h) - 1]
        last_ticks.extend(
            zip(h[end].tolist(), ((q["bid"][end] + q["ask"][end]) / 2).tolist())
        )
    h, mid = np.array(last_ticks).T
    logret = np.diff(np.log(mid))
    vol = np.sqrt(np.convolve(logret**2, np.ones(24), "valid"))
    effective = (h[24:] + 1).astype(np.int64) * HOUR
    threshold = float(np.median(vol[effective < ms("2026-09-01T00:00:00+00:00")]))

    def label(item):
        i = int(effective.searchsorted(item["entry"], side="right")) - 1
        if i < 0:
            return "insufficient_history"
        return "higher" if vol[i] > threshold else "lower_or_equal"

    return threshold, label


def consolidate(signals, duplicates):
    """Group only confirmed contemporaneous exact reposts, preserving every linked instruction."""
    groups = defaultdict(list)
    for s in signals:
        groups[duplicates.get(str(s["id"]), s["id"])].append(s)
    merged = []
    for canonical, rows in groups.items():
        record = dict(min(rows, key=lambda r: (ms(r["available"]), r["id"])))
        record["id"] = canonical
        record["updates"] = sorted(
            {u["id"]: u for row in rows for u in row["updates"]}.values(),
            key=lambda u: (ms(u["available"]), u["id"]),
        )
        merged.append(record)
    return merged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    raw = json.loads((ROOT / "signals.json").read_text())
    annotations = json.loads((ROOT / "visual-conditions.json").read_text())
    for row in raw:
        row["visual_condition"] = annotations.get(str(row["id"]))
    signals = consolidate(raw, json.loads((ROOT / "duplicate-map.json").read_text()))
    feed = Quotes()
    minutes = timelines(feed)
    result = {}
    private = {}
    claims = []
    subgroups = {}
    threshold, regime = market_regimes(feed)
    direction = {s["id"]: s["side"] for s in signals}
    for name, tar, lag, pip, tp, end3, ignore in (
        ("base", "base", 5, 0.1, 50, False, False),
        ("adverse", "adverse", 60, 0.1, 50, False, False),
        ("lag60", "base", 60, 0.1, 50, False, False),
        ("lag300", "base", 300, 0.1, 50, False, False),
        ("small_pip", "base", 5, 0.01, 50, False, False),
        ("upper_TP1", "base", 5, 0.1, 100, False, False),
        ("fixed_TP3", "base", 5, 0.1, 50, True, False),
        ("base_per_post", "base", 5, 0.1, 50, False, False),
        ("strict_visual", "base", 5, 0.1, 50, False, False),
    ):
        cost = dict(COST[tar], latency_s=lag)
        paths = []
        for s in raw if name == "base_per_post" else signals:
            if name == "strict_visual" and s["visual_condition"]:
                p = dict(
                    id=s["id"],
                    state="unobservable_visual_trigger",
                    gap=False,
                    uncertain_management=True,
                    exits=[],
                )
            else:
                p = path(s, feed, cost, pip, tp, end3, ignore)
                if s["visual_condition"]:
                    p["uncertain_management"] = True
            paths.append(p)
        scenario = {
            "positional_states": dict(Counter(p["state"] for p in paths)),
            "uncertain_quote_path": sum(bool(p["gap"]) for p in paths),
            "discretionary_update": sum(p["uncertain_management"] for p in paths),
            "accounts": {},
        }
        private[name] = {"model_paths": paths}
        for dep in (0, 500):
            account_result, done = account(paths, feed, cost, dep, minutes)
            account_result["pac_gold_usd"] = passive(feed, cost, dep, minutes)
            scenario["accounts"][str(dep)] = account_result
            private[name]["fills_" + str(dep)] = done
            if name == "base" and dep == 0:
                for label, group in (
                    ("trailing_volatility", regime),
                    ("side", lambda x: direction[x["id"]]),
                    (
                        "entry_month",
                        lambda x: datetime.fromtimestamp(
                            x["entry"] / 1000, timezone.utc
                        ).strftime("%Y-%m"),
                    ),
                    (
                        "management_and_quotes",
                        lambda x: (
                            "conditional"
                            if x["gap"] or x["management_uncertain"]
                            else "no_detected_ambiguity"
                        ),
                    ),
                ):
                    sg = defaultdict(list)
                    for item in done:
                        sg[group(item)].append(item)
                    subgroups[label] = {
                        k: {
                            "positions": len(v),
                            "net_usd": sum(x["pnl"] for x in v),
                            "wins": sum(x["pnl"] > 0 for x in v),
                            "mean_R": statistics.mean(x["R"] for x in v),
                        }
                        for k, v in sg.items()
                    }
        if name == "base":
            for s, p in zip(signals, paths):
                for u in s["updates"]:
                    verdict, reason = claim_evidence(s, p, u, feed, cost)
                    if verdict:
                        claims.append(
                            dict(
                                id=u["id"],
                                parent_id=s["id"],
                                verdict=verdict,
                                reason=reason,
                                kind=u["claim"]["kind"],
                                published=u["published"],
                                edited=u.get("edited"),
                                first_observed=u.get("observed"),
                                broker_execution="unverified",
                                observed_before_claim=ms(s["observed"])
                                <= ms(u["published"]),
                            )
                        )
        result[name] = scenario
    linked_count = len(claims)
    judged = {x["id"] for x in claims}
    for u in json.loads((ROOT / "events.json").read_text()):
        if u["claim"] and u["id"] not in judged:
            claims.append(
                dict(
                    id=u["id"],
                    parent_id=None,
                    kind=u["claim"]["kind"],
                    verdict="unverifiable",
                    reason="no_unique_trade_link",
                    published=u["published"],
                    edited=u.get("edited"),
                    first_observed=u.get("observed"),
                    broker_execution="unverified",
                )
            )
    args.out.mkdir(parents=True, exist_ok=True)
    aggregates = {
        "signals": len(signals),
        "post_count": len(raw),
        "published_posts_edited": sum(bool(x["edited"]) for x in raw),
        "instrument": "XAUUSD",
        "edited": sum(bool(x["edited"]) for x in signals),
        "regime_threshold_august": threshold,
        "regime_definition": "Descriptive, 24 completed market-hour log returns, square root of summed squares. August median threshold.",
        "linked_claims": linked_count,
        "total_event_claims": len(claims),
        "claim_reasons": dict(Counter(x["reason"] for x in claims)),
        "scenarios": result,
        "groups": subgroups,
        "claims_by_kind": {
            k: dict(Counter(x["verdict"] for x in claims if x["kind"] == k))
            for k in sorted({x["kind"] for x in claims})
        },
    }
    for file, obj in [
        (ROOT / "replay-private.json", private),
        (ROOT / "price-claims.json", claims),
        (args.out / "replay.json", aggregates),
    ]:
        if file.parent == ROOT:
            file.touch(mode=0o600, exist_ok=True)
            file.chmod(0o600)
        temp = file.with_suffix(".part")
        temp.touch(mode=0o600 if file.parent == ROOT else 0o644)
        temp.write_text(
            json.dumps(
                obj,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
                default=lambda x: x.item(),
            )
            + "\n"
        )
        temp.replace(file)


if __name__ == "__main__":
    main()
