"""One-factor interpretations of native instructions, with version-dated attribution."""

import copy
from collections import Counter
import re

from lean.tradex_audit.parser import clean, known, ms

PRICE = r"(\d+(?:[.,]\d+)?)"
STOP = re.compile(
    r"(?:ADJUST (?:MY )?SL(?: TO)?|SL (?:CORRETTO|AGGIORNATO)(?: A)?|ALLARGO LO STOPLOSS A) "
    + PRICE
    + r"(?: PER LA NEWS)?[.!]?"
)
FIRST = re.compile(r"^CLOSE (?:THE )?FIRST (?:ENTRIES|ENTIRES)\b")
CONDITIONAL = re.compile(
    r"\b(?:IF|WHEN|WILL|CAN|COULD|SHOULD|MAY|LOOK TO|POSSIBLE|OPTION|OR|READY)\b"
)


def actions(text):
    lines = [
        " ".join(line.split()) for line in clean(text).splitlines() if line.strip()
    ]
    if not lines or any(CONDITIONAL.search(line) for line in lines):
        return None
    if len(lines) == 1:
        stop = STOP.fullmatch(lines[0])
        if stop:
            return "stop", float(stop[1].replace(",", "."))
    if any(FIRST.match(line) for line in lines):
        return "first", None
    return None


def root_id(row, lookup, roots):
    key = row["reply"]
    seen = {row["id"]}
    while key in lookup and key not in seen:
        current = lookup[key]
        if not current["post"] or current["cross_reply"] or current["forward"]:
            return None
        if key in roots:
            return key
        seen.add(key)
        key = current["reply"]
    return None


def changes(case, rows, roots, base):
    counts = Counter()
    evidence = []
    updates = copy.deepcopy(base)
    if case == "R1":
        for k, instructions in updates.items():
            removed = [
                u for u in instructions if u.get("link") == "context" and u["ops"]
            ]
            counts["altered_messages"] += len(removed)
            if removed:
                evidence.extend((k, u["id"], "omit_context") for u in removed)
            updates[k] = [u for u in instructions if u not in removed]
        return updates, evidence, counts
    lookup = {r["id"]: r for r in rows}
    for row in rows:
        if (
            not row["post"]
            or row["cross_reply"]
            or row["forward"]
            or row["id"] in roots
        ):
            continue
        act = actions(row["text"])
        if not act or (act[0] == "first") != (case == "L1"):
            continue
        counts["candidate_messages"] += 1
        k = root_id(row, lookup, roots)
        link = "reply"
        at = known(row)
        if k is None and case == "S2" and not row["reply"]:
            candidates = [
                key
                for key, s in roots.items()
                if key < row["id"]
                and 0 <= ms(row["date"]) - s["published"] < 14400000
                and s["known"] <= at
            ]
            if len(candidates) == 1:
                k, link = candidates[0], "context"
        if k is None or at < roots[k]["known"]:
            counts["no_available_link"] += 1
            continue
        if (
            act[0] == "stop"
            and roots[k]["symbol"] in {"BTCUSD", "XAUUSD"}
            and act[1] < 100
        ):
            counts["shorthand"] += 1
            continue
        old = next((u for u in updates[k] if u["id"] == row["id"]), None)
        new_ops = [("stop", act[1])] if act[0] == "stop" else [("close", None)]
        if old and old["ops"] == new_ops:
            continue
        if old is None:
            old = dict(
                id=row["id"], at=at, link=link, root=k, edited=bool(row["edit"]), ops=[]
            )
            updates[k].append(old)
        if act[0] == "stop":
            old["ops"] = list(old["ops"]) + new_ops
        else:
            old["ops"] = new_ops
        evidence.append((k, row["id"], link))
        counts["altered_messages"] += 1
        counts["altered_" + link] += 1
    return updates, evidence, counts
