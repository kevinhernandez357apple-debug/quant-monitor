"""Extract executable fields independently of result claims and label inferred links."""

from collections import Counter
from datetime import datetime
import json
import re
from quant_monitor.history_study import (
    parse_opening,
    normalize,
    join_label_values,
    INDEXED_TARGET,
    GENERIC_TARGET,
)
from .history import ROOT


def ms(t):
    return int(datetime.fromisoformat(t).timestamp() * 1000)


def known(row):
    return ms(row["edit"] or row["date"]) // 1000 * 1000 + 1000


def clean(t):
    return normalize(t).replace("**", "").replace("~~", "").replace("__", "")


def fields(row):
    t = clean(row["text"])
    btc = bool(re.search(r"\bBTC\s*/?\s*USD\b", t))
    pending = re.search(r"\b(?:BUY|SELL)\s+(LIMIT|STOP)\b", t)
    style = (
        pending[1].lower() if pending else "now" if re.search(r"\bNOW\b", t) else "zone"
    )
    if pending:
        t = t[: pending.start(1)] + t[pending.end(1) :]
    if btc:
        t = re.sub(r"(?<![\d,.])(\d{2}),([0-9]{3})(?![\d,.])", r"\1\2", t)
        t = re.sub(r"\bBTC\s*/?\s*USD\b", "XAUUSD", t)
    if "XAU" in t or "GOLD" in t or "ORO" in t:

        def expand(m):
            a = int(m[1])
            opts = [a // 100 * 100 + b + int(m[2]) for b in (-100, 0, 100)]
            valid = [b for b in opts if abs(b - a) <= 15]
            return f"{a} - {valid[0]}" if len(valid) == 1 else m[0]

        t = re.sub(r"(?<![\d.,])(\d{4})\s*[-–]\s*(\d{2})(?![\d.,])", expand, t)
    if re.search(r"\bRECAP\b|\bWEEKLY SUMMARY\b", t):
        return None
    reason, c = parse_opening(t)
    if not c:
        return None
    ts = join_label_values(t)
    seq = [
        (int(m[1]), float(m[2].replace(",", "."))) for m in INDEXED_TARGET.finditer(ts)
    ]
    if (
        seq
        and len(dict(seq)) == len(seq)
        and sorted(dict(seq)) == list(range(1, len(seq) + 1))
    ):
        targets = [v for _, v in sorted(seq)]
    else:
        targets = [float(m[1].replace(",", ".")) for m in GENERIC_TARGET.finditer(ts)]
    sign = 1 if c["side"] == "BUY" else -1
    if (
        not targets
        or targets[0] != float(c["target"])
        or any(sign * (b - a) <= 0 for a, b in zip(targets, targets[1:]))
    ):
        targets = [float(c["target"])]
    return dict(
        id=row["id"],
        published=ms(row["date"]),
        known=known(row),
        edited=row["edit"] is not None,
        symbol="BTCUSD" if btc else c["symbol"],
        side=sign,
        lo=float(c["entry_low"]),
        hi=float(c["entry_high"]),
        sl=float(c["stop"]),
        targets=targets,
        style=style,
    )


def instructions(text):
    t = " ".join(clean(text).split())
    ops = []
    if not t:
        return ops
    if re.search(
        r"RECAP|SUMMARY|REPORT SETTIMANALE|YESTERDAY|IERI |WEEKLY|ALREADY CLOSED", t
    ):
        return ops
    if re.search(r"\b(?:CANCEL(?:LA|LO|LED)?|ANNULL\w*)\b", t):
        ops.append(("cancel", None))
    if re.search(
        r"\b(?:READY TO|WHEN POSSIBLE|SE DOVESSE|IF YOU ENTERED|LOOK TO EXIT|FOR THOSE|FOR EXPERIENCED|IF PRICE|SE IL PREZZO)\b",
        t,
    ):
        return ops
    sl = re.search(
        r"\b(?:MOVE|MOVED|SPOST\w*|ALZO|ABBASSO|MODIFICO|PORT\w*|SET|METTO)\s+(?:MY |LO |IL |THE )?(?:SL|STOP\s*LOSS|STOP)\s*(?:TO |AT |A |A QUOTA )?([0-9]+(?:[.,][0-9]+)?)",
        t,
    )
    if sl:
        ops.append(("stop", float(sl[1].replace(",", "."))))
    explicit_final = re.search(
        r"\b(?:FINAL|NEW) SL(?: HERE)?(?: IS| WILL BE| AT)? (\d+(?:[.,]\d+)?)", t
    )
    if explicit_final and not sl:
        ops.append(("stop", float(explicit_final[1].replace(",", "."))))
    be = re.search(
        r"\b(?:(?:SET|BRING|MOVE|SPOST\w*|METTO|PORT\w*)\s+(?:(?:MY |YOUR |THE |LO |IL )?(?:SL|STOPS?|STOP\s*LOSS)\s+)?|(?:SL|STOP\s*LOSS)\s+)(?:(?:AT|TO|A|AL|IN|ON)\s+)?(?:THE |YOUR )?(?:BE|BREAKEVEN|BREAK[ -]EVEN|ENTRY(?: PRICE)?|PREZZO DI INGRESSO|PAREGGIO)\b",
        t,
    )
    scoped = bool(
        be
        and re.match(
            r"\s+(?:ON|FOR|AT|OF) (?:THE |YOUR )?(?:TOP|FIRST|BOTTOM|BEST|LOWEST) ENTR",
            t[be.end() :],
        )
    )
    if be and not scoped and not re.search(r"\bOR (?:SET|MOVE|BRING)\b", t):
        ops.append(("be", None))
    full_alternative = re.search(
        r"\bCLOSE (?:OVERALL(?: PROFIT)?|ALL|FULL(?:Y)?)\s+OR\b", t
    )
    if full_alternative:
        if re.search(r"\bOR (?:CLOSE )?PARTIAL", t):
            return [op for op in ops if op[0] != "be"] + [
                ("option_be" if be else "option", 0.5)
            ]
        # Full close is explicit; the other branch only acts on a precise stop instruction.
        return [op for op in ops if op[0] != "be"] + [("full_or_risk", None)]
    target = re.search(r"^CLOSE TP\s*([1-9]) AT (\d+(?:[.,]\d+)?)", t)
    if target:
        ops.append(("target", (int(target[1]), float(target[2].replace(",", ".")))))
    size = re.search(r"(?:CHIUDO|CLOSE)\s+(?:UN |IL )?(\d{1,3})\s*%", t)
    if size and 0 < int(size[1]) < 100:
        ops.append(("partial", int(size[1]) / 100))
    elif re.search(
        r"\b(?:CLOSE|TAKE|BOOK|CHIUD\w*)\s+(?:SOME |A |UN )?(?:PARTIALS?|PARZIAL\w*|MET[ÀA]|HALF)\b",
        t,
    ) and not re.search(r"FROM (?:TOP|BOTTOM|FIRST|LAYERS)", t):
        ops.append(
            (
                "option"
                if re.search(r"\bOR (?:CLOSE )?(?:OVERALL|FULL|ALL|FULLY)\b", t)
                else "partial",
                0.5,
            )
        )
    elif re.search(r"CLOSE OVERALL OR PARTIAL|CLOSE OVERALL OR FULL", t):
        ops.append(("option", 0.5))
    elif re.search(
        r"^(?:CLOSE (?:IT|OVERALL|ALL|THE TRADE|NOW)|CHIUDO (?:ORA|TUTTO|QUI)|CHIUDIAMO (?:ORA|QUI|TUTTO))\b",
        t,
    ):
        ops.append(("close", None))
    return ops


def collect(room, transform=None):
    rows = sorted(
        [json.loads(l) for l in (ROOT / "storico" / (room + ".jsonl")).open()],
        key=lambda r: r["id"],
    )
    if transform:
        rows = [dict(r, text=transform(r["text"])) for r in rows]
    byid = {r["id"]: r for r in rows}
    signals = {}
    counts = Counter()
    updates = []
    claims = []
    exclusions = Counter()
    for r in rows:
        if not r["post"] or r["forward"] or r["cross_reply"]:
            continue
        if not r["reply"]:
            s = fields(r)
            if s:
                s["strict"] = parse_opening(r["text"])[1] is not None
                signals[r["id"]] = s
            else:
                exclusions[parse_opening(r["text"])[0]] += 1
    for r in rows:
        if not r["post"] or r["forward"] or r["cross_reply"] or r["id"] in signals:
            continue
        t = clean(r["text"])
        ops = instructions(t)
        claim = re.search(
            r"\bTP\s*([1-9])\b.{0,12}(?:✅|🎯|HIT|REACHED|PRESO|💰|TAPPED)|^HIT TP\s*([1-9])",
            t,
        )
        pips = re.findall(r"(?<![\d.])([+-]\s*\d+(?:[.,]\d+)?)\s*PIPS?\b", t)
        mentions = bool(
            re.search(
                r"LAYER|STRAT[IO]|RE-?ENTR|RIENTR|TRAIL|PENDENT|HALF SIZE|METÀ SIZE", t
            )
        )
        if not (ops or claim or pips or mentions):
            continue
        root = r["reply"]
        seen = set()
        while root in byid and root not in signals and root not in seen:
            seen.add(root)
            parent = byid[root]
            root = (
                None if parent["cross_reply"] or parent["forward"] else parent["reply"]
            )
        link = "reply"
        if root not in signals:
            root = None
            link = "unlinked"
            if not r["reply"]:
                candidates = [
                    k
                    for k, s in signals.items()
                    if k < r["id"] and 0 <= ms(r["date"]) - s["published"] < 14400000
                ]
                if len(candidates) == 1:
                    root = candidates[0]
                    link = "context"
        at = known(r)
        if claim or pips:
            claims.append(
                dict(
                    id=r["id"],
                    root=root,
                    link=link,
                    tp=int(claim[1] or claim[2]) if claim else None,
                    pips=[float(v.replace(" ", "").replace(",", ".")) for v in pips],
                    at=at,
                )
            )
        if ops or mentions:
            updates.append(
                dict(
                    id=r["id"],
                    root=root,
                    at=at,
                    link=link,
                    ops=ops,
                    mentions=mentions,
                    edited=bool(r["edit"]),
                )
            )
        for op, _ in ops:
            counts[op + "_" + link] += 1
    return rows, signals, updates, claims, exclusions
