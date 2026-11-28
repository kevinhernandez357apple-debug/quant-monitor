"""Independent chronological audit of a TP1 position under subsequently known instructions."""

from dataclasses import dataclass
from datetime import datetime
from math import floor
import re
import unicodedata

import numpy as np

from .independent import NUM, PAIR


@dataclass(frozen=True)
class Action:
    key: tuple
    known: int
    kind: str
    value: float | None = None
    relation: str = "direct"


def instructions(text):
    s = unicodedata.normalize("NFKC", text or "").upper()
    s = " ".join(s.replace("’", "'").split())
    if re.search(
        r"\b(?:HAD CLOSED|WAS CLOSED|PARZIALI CHIUS[EI]|PARTIALS CLOSED|ALREADY CLOSED)\b",
        s,
    ):
        # Past fills are reports; a later, separately stated stop instruction remains actionable.
        s = re.sub(
            r"\b(?:HAD CLOSED|WAS CLOSED|PARZIALI CHIUS[EI]|PARTIALS CLOSED|ALREADY CLOSED)\b",
            " ",
            s,
        )
    found = []
    if re.search(r"\b(?:CANCEL(?:LA(?:RE)?)?|ANNULLA(?:RE)?|DELETE)\b", s):
        found.append(("cancel", None))
    if re.search(r"\b(?:CLOSE|CHIUD(?:I|ERE|IAMO))\b", s) and not re.search(
        r"\b(?:READY TO|LOOK TO|MAY|CAN|POTETE|IF|SE|CLOSED)\b", s
    ):
        if re.search(r"\b(?:PARTIALS?|PARZIAL[EI])\b", s):
            # Unquantified partials and optional full exits use the separate half-size variant.
            match = re.search(r"(\d+(?:[.,]\d+)?)\s*%", s)
            found.append(
                (
                    "choice"
                    if " OR " in s and re.search(r"\b(?:OVERALL|FULL|ALL)\b", s)
                    else "partial",
                    float(match.group(1).replace(",", ".")) / 100 if match else 0.5,
                )
            )
        elif (
            re.search(r"\b(?:ALL|FULL|OVERALL|NOW|TRADE|POSITION|TUTTO|TUTTE?)\b", s)
            and "FIRST ENTRIES" not in s
        ):
            found.append(("optional_close" if " OR " in s else "close", None))
    stop = re.search(
        r"\b(?:MOVE|SPOST(?:A|IAMO|ARE)|CHANGE|UPDATE|SET|NEW|NUOVO|ADJUST|MODIFICA)[^.!?\n]{0,36}?\b(?:SL|STOP(?:\s*LOSS)?)\b\s*(?:TO|A|AT|ORA)?\s*[:=]?\s*("
        + NUM
        + ")",
        s,
    )
    if stop is None:
        stop = re.search(
            r"\b(?:FINAL|NEW)\s+SL(?:\s+HERE)?(?:\s+WILL\s+BE|\s+IS|\s+AT)?\s*[:=]?\s*("
            + NUM
            + ")",
            s,
        )
    if stop:
        found.append(("stop", float(stop.group(1).replace(",", "."))))
    elif re.search(
        r"\b(?:SET|MOVE|SPOSTA|SL TO|STOP TO|PLACE|PUT|METT(?:I|ETE|O)|MAKE YOUR TRADE|GO|PORTA)[^.!?]{0,40}?\b(?:BE|B/E|BREAKEVEN|BREAK EVEN|PAREGGIO|RISK FREE)\b",
        s,
    ):
        found.append(("be", None))
    elif re.search(r"\b(?:SL|STOP)[ /]*(?:ENTRY|BREAKEVEN|BE)\b", s):
        found.append(("be", None))
    # A partial exit and a proposed stop change connected by OR are mutually exclusive.
    # The half-size branch explicitly chooses the partial. An alternative based only
    # on an unspecified layer or price cannot set a unique protective stop.
    if re.search(
        r"\b(?:PARTIALS?|PARZIAL[EI])\b(?:\s+PROFIT)?\s+OR\s+(?:GO|MOVE|BRING|PUT|SET)\b",
        s,
    ):
        found = [a for a in found if a[0] not in ("be", "stop")]
    if re.search(
        r"\b(?:SL|STOP)\b.{0,30}\b(?:ABOVE|BELOW)\b.{0,25}\bOR\b", s
    ) and not re.search(r"\b(?:MOVE|SET)\s+(?:SL\s+TO\s+)?BE\b", s):
        found = [a for a in found if a[0] != "be"]
    if re.search(r"\b(?:TAKEN OUT|WAS STOPPED|GOT STOPPED)\b", s) and not re.search(
        r"\b(?:SET|MOVE|PUT|NEW STOP)\b", s
    ):
        return []
    return found


def correlated(ticket, rows, tickets):
    by_id = {r["id"]: r for r in rows}
    ts = {t.msg: t for t in tickets}
    found = []
    for row in rows:
        if row["forward"] or row.get("cross_reply") or not row.get("post"):
            continue
        actions = instructions(row["text"])
        if not actions:
            continue
        known = (
            int(datetime.fromisoformat(row["edit"] or row["date"]).timestamp()) * 1000
            + 1000
        )
        if not ticket.known_ms() <= known <= ticket.known_ms() + 14400000:
            continue
        ancestor = row.get("reply")
        visited = set()
        while ancestor is not None and ancestor not in ts and ancestor not in visited:
            visited.add(ancestor)
            ancestor = by_id.get(ancestor, {}).get("reply")
        if ancestor is not None:
            if ancestor != ticket.msg:
                continue
            relation = "direct"
        elif row.get("reply"):
            continue
        else:
            symbols = {
                (m.group(1) or "XAUUSD").replace(" ", "").replace("/", "")
                for m in PAIR.finditer((row.get("text") or "").upper())
            }
            neighbors = [
                t.msg
                for t in tickets
                if t.msg != row["id"]
                and t.known_ms() <= known < t.known_ms() + 14400000
                and (not symbols or t.symbol in symbols)
            ]
            if neighbors != [ticket.msg]:
                continue
            relation = "unique_prior"
        found.extend(
            Action((row["id"], n), known, k, v, relation)
            for n, (k, v) in enumerate(actions)
        )
    return sorted(set(found), key=lambda v: (v.known, v.key))


def allocation_oracle(
    ticket,
    quotes,
    events,
    units=1,
    fee_per_unit_side=0.0,
    entry_ms=None,
    fraction_at_tp1=1.0,
    target2=None,
    entry_kind="zone",
    variant="managed",
    fractional_book=False,
    ties="unresolved",
    next_quote_at_horizon=False,
):
    """Sizes are integral trade steps. A single modelled entry provides one weighted basis."""
    if not isinstance(units, int) or units < 1:
        raise ValueError("Intero positivo richiesto")
    if not 0 < fraction_at_tp1 <= 1:
        raise ValueError("Frazione TP1 non valida")
    begin = ticket.known_ms()
    end = begin + 14_400_000
    times = quotes["ms"]
    first, after = np.searchsorted(times, [begin, end])
    q = quotes[first:after]
    if not len(q):
        return {"status": "no_quotes"}
    ts = q["ms"]
    en = q["ask" if ticket.side == 1 else "bid"]
    ex = q["bid" if ticket.side == 1 else "ask"]
    e = sorted(set(events), key=lambda a: (a.known, a.key))
    # Register, deduplicate and order every event of interest without using reported outcomes.
    important = (
        set(int(i) for i in np.searchsorted(ts, [a.known for a in e])) if e else set()
    )
    if entry_kind == "market":
        eligible = np.ones(len(en), dtype=bool)
    elif entry_kind == "limit":
        eligible = (
            ticket.side * (en - (ticket.high if ticket.side == 1 else ticket.low)) <= 0
        )
    elif entry_kind == "stop":
        eligible = (
            ticket.side * (en - (ticket.low if ticket.side == 1 else ticket.high)) >= 0
        )
    else:
        eligible = (en >= ticket.low) & (en <= ticket.high)
    hit = np.flatnonzero(eligible)
    if entry_ms is not None:
        hit = hit[ts[hit] >= entry_ms]
    if len(hit):
        important.add(int(np.searchsorted(ts, ts[hit[0]])))
    important.update(map(int, np.flatnonzero(np.diff(np.r_[begin, ts]) > 60000)))
    important.add(len(q))
    future = {}
    for action in e:
        idx = int(np.searchsorted(ts, action.known))
        future.setdefault(idx, []).append(action)
    held = 0
    ep = None
    stop = ticket.stop
    realized = 0.0
    fees = 0.0
    fills = []
    seen = []
    entered = None

    def close(n, px, when, why):
        nonlocal held, realized, fees
        held -= n
        realized += ticket.side * (px - ep) * n
        fees += fee_per_unit_side * n
        fills.append((int(when), why, n, px))

    def result(status):
        return dict(
            status=status,
            entry_ms=entered,
            entry=ep,
            units=units,
            remaining=held,
            fills=fills,
            actions=seen,
            unit_gross=realized / units if not held and entered is not None else None,
            step_net=realized - fees if not held and entered is not None else None,
        )

    def tranche(qty):
        return qty if fractional_book else floor(qty)

    def choose(values, role):
        arr = np.unique(values)
        if len(arr) == 1:
            return float(arr[0])
        if ties == "unresolved":
            return None
        high = (ticket.side == 1) == (role == "entry")
        if ties == "favourable":
            high = not high
        return float(arr[-1] if high else arr[0])

    tp1_done = False
    target1 = ticket.target

    def barrier(a, b):
        nonlocal tp1_done
        if not held or a >= b:
            return None
        prices = ex[a:b]
        target = target2 if tp1_done else target1
        win = (
            np.zeros(len(prices), dtype=bool)
            if target is None
            else ticket.side * (prices - target) >= 0
        )
        lose = ticket.side * (prices - stop) <= 0
        touched = np.flatnonzero(win | lose)
        if not len(touched):
            return None
        idx = a + int(touched[0])
        t = int(ts[idx])
        lo, hi = np.searchsorted(ts, [t, t + 1])
        xs = ex[lo:hi]
        is_win = (
            np.zeros(len(xs), dtype=bool)
            if target is None
            else ticket.side * (xs - target) >= 0
        )
        is_sl = ticket.side * (xs - stop) <= 0
        if np.any(is_win) and np.any(is_sl):
            return "ambiguous_event_timestamp"
        if np.any(is_win):
            if t == entered:
                return "ambiguous_event_timestamp"
            if tp1_done:
                close(held, target, t, "tp2")
                return "tp2"
            tp1_done = True
            size = tranche(held * fraction_at_tp1)
            if size:
                close(size, target, t, "tp1_first")
            if not held:
                return "tp1_first"
            return barrier(hi, b)
        px = choose(xs[is_sl], "exit")
        if px is None:
            return "ambiguous_stop_price"
        close(held, px, t, "sl_first")
        return "sl_first"

    prev = 0
    entry_i = int(np.searchsorted(ts, ts[hit[0]])) if len(hit) else None
    for idx in sorted(important):
        state = barrier(prev, idx)
        if state:
            return result(state)
        if idx == len(q):
            break
        stamp = int(ts[idx])
        nxt = int(np.searchsorted(ts, stamp, side="right"))
        prev_stamp = begin if idx == 0 else int(ts[idx - 1])
        if stamp - prev_stamp > 60000:
            return result("gap_after_entry" if held else "gap_before_entry")
        just_open = False
        if idx == entry_i and not held:
            pending = future.get(idx, [])
            if any(a.kind == "cancel" for a in pending):
                return result(
                    "ambiguous_cancel_entry"
                    if any(a.known == stamp for a in pending)
                    else "cancelled"
                )
            valid = en[idx:nxt][eligible[idx:nxt]]
            if entry_kind != "zone":
                valid = valid[
                    (ticket.side * (valid - stop) > 0)
                    & (ticket.side * (target1 - valid) > 0)
                ]
                if not len(valid):
                    return result("invalid_entry_bracket")
            ep = choose(valid, "entry")
            if ep is None:
                return result("ambiguous_entry_price")
            entered = stamp
            held = units
            fees = units * fee_per_unit_side
            just_open = True
        state = barrier(idx, nxt)
        if state:
            if just_open:
                return {"status": "ambiguous_event_timestamp"}
            return result(state)
        for action in future.get(idx, []):
            if not held:
                if action.kind == "cancel":
                    return result("cancelled")
                if action.kind == "stop":
                    stop = action.value
                if action.kind == "target":
                    target1 = action.value
                continue
            seen.append((action.kind, action.key, stamp))
            if action.kind == "target":
                target1 = action.value
            if action.kind in ("be", "stop"):
                stop = ep if action.kind == "be" else action.value
                state = barrier(idx, nxt)
                if state:
                    return result(state)
            if action.kind == "optional_close" and variant != "option_full":
                continue
            if action.kind in ("close", "optional_close", "partial", "choice"):
                size = (
                    held
                    if action.kind in ("close", "optional_close")
                    or (action.kind == "choice" and variant == "option_full")
                    else tranche(held * action.value)
                )
                if not 0 < size <= held:
                    continue
                px = choose(ex[idx:nxt], "exit")
                if px is None:
                    return result("ambiguous_manual_price")
                close(size, px, stamp, action.kind)
                if not held:
                    return result("manual_close")
        prev = nxt
    if end - int(ts[-1]) > 60000:
        return result("gap_after_entry" if held else "gap_before_entry")
    if not held:
        return result("no_entry")
    exit_stamp = int(ts[-1])
    terminal_quotes = ex[int(np.searchsorted(ts, ts[-1])) :]
    if next_quote_at_horizon:
        if (
            after == len(times)
            or int(times[after]) - end > 60000
            or int(times[after]) - int(ts[-1]) > 60000
        ):
            return result("no_executable_horizon_quote")
        exit_stamp = int(times[after])
        hi = int(np.searchsorted(times, exit_stamp, side="right"))
        terminal_quotes = quotes["bid" if ticket.side == 1 else "ask"][after:hi]
    last = choose(terminal_quotes, "exit")
    if last is None:
        return result("ambiguous_terminal_price")
    close(held, last, exit_stamp, "time_exit")
    return result("time_exit")
