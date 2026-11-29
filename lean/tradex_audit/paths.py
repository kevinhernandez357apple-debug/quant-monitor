"""A quote-level counterfactual with pending & open states, resting exits and version-dated instructions."""

from collections import defaultdict
import numpy as np
from lean.annaly.quotes import DT
from .history import ROOT

HORIZON = 4 * 3600000
GAP = 60000


class Prices:
    def __init__(self):
        self.sets = defaultdict(list)
        files = ROOT / "markets"
        for f in sorted(files.glob("*.ticks")):
            if not f.stat().st_size:
                continue
            if f.name.startswith("hist-"):
                _, symbol, _ = f.stem.split("-")
                feed = "histdata"
            else:
                _, symbol, *_ = f.stem.split("_")
                feed = "exness"
            self.sets[feed, symbol].append(np.memmap(f, DT, "r"))
        for f in sorted((ROOT.parent / "annaly/market").glob("2026-*.ticks")):
            self.sets["exness", "XAUUSD"].append(np.memmap(f, DT, "r"))

    def interval(self, feed, symbol, start, end):
        parts = []
        for q in self.sets.get((feed, symbol), ()):
            if q["ms"][0] >= end or q["ms"][-1] < start:
                continue
            a, b = np.searchsorted(q["ms"], [start, end])
            if b > a:
                parts.append(q[a:b])
        if not parts:
            return np.empty(0, DT)
        return parts[0] if len(parts) == 1 else np.concatenate(parts)

    def mark(self, feed, symbol, t):
        q = self.interval(feed, symbol, t - GAP, t + 1)
        return q[-1] if len(q) else None


def path(
    s,
    q,
    updates,
    mode,
    entry_model="zone",
    delay=0,
    *,
    horizon_ms=HORIZON,
    allow_widen=True,
    gap_ms=GAP,
):
    start = s["known"] + delay
    end = start + horizon_ms
    d = s["side"]
    out = dict(
        id=s["id"],
        symbol=s["symbol"],
        side=d,
        known=start,
        edited=s["edited"],
        sl=s["sl"],
        mode=mode,
        events=[],
        status="no_quotes",
        tp1_touched=False,
    )
    post_expiry = q[int(q["ms"].searchsorted(end)) :] if len(q) else q
    q = q[: int(q["ms"].searchsorted(end))] if len(q) else q
    if not len(q):
        return out
    times = q["ms"]
    bid = q["bid"]
    ask = q["ask"]
    ep = ask if d == 1 else bid
    xp = bid if d == 1 else ask
    gaps = np.flatnonzero(np.diff(times.astype("int64"), prepend=start) > gap_ms)
    first_gap = int(gaps[0]) if len(gaps) else len(q)
    if times[0] > start + gap_ms:
        return out
    updates = (
        [u for u in updates if u["ops"] and start <= u["at"] + delay < end]
        if mode != "static"
        else []
    )
    actions = defaultdict(list)
    for u in sorted(updates, key=lambda x: (x["at"], x["id"])):
        ix = int(times.searchsorted(u["at"] + delay))
        actions[ix].extend((u["id"], op, v) for op, v in u["ops"])
    stop = s["sl"]
    full_targets = list(s["targets"])
    low = s["lo"]
    high = s["hi"]

    order_style = s["style"]

    def entry_mask(values):
        if entry_model == "instruction" and order_style == "now":
            return np.ones(len(values), bool)
        if entry_model == "instruction" and order_style == "limit":
            return values <= high if d == 1 else values >= low
        if entry_model == "instruction" and order_style == "stop":
            return values >= high if d == 1 else values <= low
        return (values >= low) & (values <= high)

    idx = first_gap
    left = 0
    for at, pending in sorted(actions.items()) + [(first_gap, [])]:
        right = min(at, first_gap)
        hit = np.flatnonzero(entry_mask(ep[left:right]))
        if len(hit):
            idx = left + int(hit[0])
            break
        if at >= first_gap:
            break
        for key, op, v in pending:
            if op in ("close", "cancel"):
                out["status"] = "cancel_before_entry"
                return out
            if op == "stop":
                stop = float(v)
            if op == "target" and 0 < v[0] <= len(full_targets):
                full_targets[v[0] - 1] = v[1]
            if op == "levels":
                if v["side"] != d or v["symbol"] != s["symbol"]:
                    out["status"] = "ambiguous_revision"
                    return out
                order_style = v["style"]
                low, high, stop, full_targets = (
                    v["lo"],
                    v["hi"],
                    v["sl"],
                    list(v["targets"]),
                )
        left = right
    if idx >= first_gap:
        out["status"] = (
            "gap_before_entry"
            if first_gap < len(q) or end - int(times[-1]) > gap_ms
            else "no_entry"
        )
        return out
    # Unknown ordering of different executable prices within a millisecond.
    a, b = (
        times.searchsorted(times[idx], "left"),
        times.searchsorted(times[idx], "right"),
    )
    eligible = ep[a:b][entry_mask(ep[a:b])]
    entry = float(max(eligible) if d == 1 else min(eligible))
    out["sl"] = stop
    targets = full_targets[:2] if mode == "ladder" else full_targets[:1]
    if d * (entry - stop) <= 0 or d * (targets[0] - entry) <= 0:
        out["status"] = "market_outside_bracket"
        return out
    out.update(
        entry=entry,
        entered=int(times[idx]),
        entry_interval=[float(min(eligible)), float(max(eligible))],
        status="open",
    )
    tpi = 0
    cursor = idx

    def execution(ix, reason, px, fraction=1.0, **extra):
        out["events"].append(
            dict(
                at=int(times[ix]),
                price=float(px),
                kind=reason,
                fraction=fraction,
                **extra,
            )
        )

    def active_through(last):
        nonlocal cursor, tpi
        while cursor < last:
            pp = xp[cursor:last]
            trigger = (d * (pp - stop) <= 0) | (d * (pp - targets[tpi]) >= 0)
            hit = np.flatnonzero(trigger)
            if not len(hit):
                cursor = last
                return False
            k = cursor + int(hit[0])
            a = max(idx, int(times.searchsorted(times[k], "left")))
            b = int(times.searchsorted(times[k], "right"))
            group = xp[a:b]
            loss = group[d * (group - stop) <= 0]
            tp = group[d * (group - targets[tpi]) >= 0]
            if (len(loss) and len(tp)) or (
                times[k] == times[idx]
                and b - a > 1
                and len(set(zip(bid[a:b], ask[a:b]))) > 1
            ):
                out.update(status="ambiguous_same_ms", uncertain_at=int(times[k]))
                return True
            if len(loss):
                execution(k, "sl", min(loss) if d == 1 else max(loss))
                out["status"] = "sl"
                return True
            out["tp1_touched"] = True
            final = tpi == len(targets) - 1
            execution(k, "tp" + str(tpi + 1), targets[tpi], 1.0 if final else 0.5)
            if final:
                out["status"] = "tp" + str(tpi + 1)
                return True
            tpi += 1
            cursor = k
        return False

    for ix, ops in sorted(actions.items()):
        if ix < idx or ix >= first_gap:
            continue
        # Resting orders take priority at the first tradable millisecond after the instruction.
        after_group = min(first_gap, int(times.searchsorted(times[ix], "right")))
        if active_through(after_group):
            return out
        group = xp[ix:after_group]
        mark = float(min(group) if d == 1 else max(group))
        for key, op, v in ops:
            if op == "cancel":
                continue
            if op == "full_or_risk":
                if mode != "option_full":
                    continue
                op = "close"
            if op == "option_be":
                if mode == "option_full":
                    op = "close"
                else:
                    if allow_widen or d * (entry - stop) >= 0:
                        stop = entry
                    out["events"].append(
                        dict(at=int(times[ix]), kind="set_stop", price=stop, source=key)
                    )
                    if d * (mark - stop) <= 0:
                        execution(ix, "sl", mark)
                        out["status"] = "sl"
                        return out
                    op = "partial"
            if op == "levels":
                if v["side"] != d or v["symbol"] != s["symbol"]:
                    out.update(status="ambiguous_revision", uncertain_at=int(times[ix]))
                    return out
                # An edit of the original changes active protection on the existing position.
                targets[:] = v["targets"][: len(targets)]
                op, v = "stop", v["sl"]
            if op == "be" or op == "stop":
                proposed_stop = entry if op == "be" else float(v)
                if not allow_widen and d * (proposed_stop - stop) < 0:
                    continue
                stop = proposed_stop
                out["events"].append(
                    dict(at=int(times[ix]), kind="set_stop", price=stop, source=key)
                )
                if d * (mark - stop) <= 0:
                    execution(ix, "sl", mark)
                    out["status"] = "sl"
                    return out
            elif op == "target" and 0 < v[0] <= len(targets) and v[0] - 1 >= tpi:
                if d * (v[1] - entry) <= 0:
                    out.update(
                        status="invalid_target_update", uncertain_at=int(times[ix])
                    )
                    return out
                targets[v[0] - 1] = v[1]
                if d * (mark - targets[tpi]) >= 0:
                    # Newly amended marketable limit executes at its limit (conservative).
                    last_leg = tpi == len(targets) - 1
                    execution(
                        ix, "tp" + str(tpi + 1), targets[tpi], 1.0 if last_leg else 0.5
                    )
                    out["tp1_touched"] = True
                    if last_leg:
                        out["status"] = "tp" + str(tpi + 1)
                        return out
                    tpi += 1
            elif op in ("partial", "option", "close"):
                frac = (
                    1.0
                    if op == "close" or (op == "option" and mode == "option_full")
                    else v
                )
                execution(
                    ix, "manual" if frac == 1.0 else "partial", mark, frac, source=key
                )
                if frac == 1.0:
                    out["status"] = "manual"
                    return out
    if active_through(first_gap):
        return out
    if first_gap < len(q) or end - int(times[-1]) > gap_ms:
        out["status"] = "gap_open"
        return out
    if not len(post_expiry) or int(post_expiry["ms"][0]) - int(times[-1]) > gap_ms:
        out.update(status="gap_open", uncertain_at=end)
        return out
    at = int(post_expiry["ms"][0])
    group = post_expiry[: post_expiry["ms"].searchsorted(at, side="right")]
    px = min(group["bid"]) if d == 1 else max(group["ask"])
    out["events"].append(dict(at=at, price=float(px), kind="time", fraction=1.0))
    out["status"] = "time"
    return out
