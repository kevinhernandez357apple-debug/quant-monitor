"""Isolate uncertain quote gaps and two independently linked message interpretations on the existing weekly tape."""

import argparse
import copy
import csv
import hashlib
import json
import re
from collections import Counter
from functools import partial
from pathlib import Path
from unittest.mock import patch

import numpy as np

from lean.tradex04 import forward
from lean.tradex_audit import account
from lean.tradex_audit.history import ROOT
from lean.tradex_audit.parser import ms
from lean.tradex_audit.paths import GAP, path

from . import stop_risk
from .week import ROOMS, account_detail, data, dumps, wall

HALF = re.compile(r"(?:met[àa]\s+size|dimezzate\s+la\s+size)", re.I)
ABBREV = re.compile(r"\bmove\s+(?:sl|stop)\s+to\s+(\d{2})\b", re.I)


def reading_events(roots, rows, links, fix="stop"):
    """Expand only explicitly linked native messages. Never use an exit announcement as an instruction."""
    destinations = {(v["room"], v["id"]): v["radice"] for v in links if v.get("radice")}
    extra, risk = {}, {}
    for row in rows:
        msg = json.loads(row["payload"])
        room = row["room"]
        k = (room, destinations.get((room, msg["id"])))
        if k not in roots or msg["forward"] or msg["cross_reply"] or not msg["post"]:
            continue
        t = ms(row["received"]) + 1000
        if room == "SNIPER" and HALF.search(msg["text"]):
            risk[k] = min(t, risk.get(k, t))
        if (
            room != "NINJA"
            or not msg["reply"]
            or t < roots[k]["known"]
            or roots[k]["symbol"] != "XAUUSD"
        ):
            continue
        ops = []
        text = msg["text"]
        naked = re.search(
            r"(?im)^[^\S\n]*[*_]*SL\s+(?:TO|AT)\s*[:=]?\s*(\d{4}(?:[.,]\d+)?|\d{2})[ *_]*$",
            text,
        )
        if (
            fix in {"full", "complete"}
            and naked
            and len(naked[1].split(".")[0].split(",")[0]) == 4
        ):
            ops.append(("stop", float(naked[1].replace(",", "."))))
        short_stop = ABBREV.search(text) if fix in {"stop", "all", "complete"} else None
        if fix == "complete" and naked and len(naked[1]) == 2:
            short_stop = naked
        if short_stop:
            # Infer only the closest matching two-digit suffix to an already known nearby full stop.
            prior = roots[k]["sl"]
            anchor = int(prior // 100) * 100 + int(short_stop.group(1))
            candidates = sorted(
                [anchor - 100, anchor, anchor + 100], key=lambda x: abs(x - prior)
            )
            if abs(candidates[0] - prior) <= 10:
                ops.append(("stop", float(candidates[0])))
        if (
            re.search(r"(?im)^\s*close\s*[❌✖x]*\s*$", msg["text"])
            and fix in {"all", "stop", "complete"}
            and "invalid" in msg["text"].lower()
        ):
            ops.append(("close", None))
        if ops:
            changes = extra.setdefault(k, [])
            if not changes or changes[-1]["ops"] != ops:
                changes.append(dict(id=row["seq"], at=t, ops=ops))
    return extra, risk


def gap_exit(s, updates, market, method, policy):
    """Continue only positions whose first entry and earlier protections are observable on a complete strict prefix."""
    start = s["known"]
    upper = min(market.asof, start + 28 * forward.HOUR + GAP)
    q = market.interval("exness", s["symbol"], start, upper + 1)
    first = path(s, q, updates, "managed", method, horizon_ms=4 * forward.HOUR)
    if "entered" not in first:
        return None
    t = first["entered"]
    end = t + 24 * forward.HOUR
    if end > market.asof:
        return None
    if policy == "observed":
        # Assumption: complete dated vendor archive; through the 24h horizon accept no
        # quote change for at most 10 minutes. Missing deeper intervals remain censored.
        p = path(
            s, q, updates, "managed", method, horizon_ms=end - start, gap_ms=600000
        )
        return (
            p
            if p.get("entered") == t and p["status"] in {"tp1", "sl", "time", "manual"}
            else None
        )
    p = path(s, q, updates, "managed", method, horizon_ms=end - start)
    if p.get("entered") != t or p["status"] != "gap_open":
        return None
    open_quotes = q[(q["ms"] >= t) & (q["ms"] <= end)]
    gap = np.flatnonzero(np.diff(open_quotes["ms"]) > GAP)
    if not len(gap):
        return None
    i = int(gap[0])
    fresh = open_quotes[i + 1]
    p["uncertain_at"] = int(open_quotes[i]["ms"]) + GAP
    p["account_exit"] = {
        "at": int(fresh["ms"]),
        "price": float(fresh["bid" if p["side"] == 1 else "ask"]),
    }
    return p


def run(source, output):
    for sub in ("private", "public"):
        (output / sub).mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = json.loads((source / "public/input-manifest.json").read_text())
    cutoff = ms(manifest["cutoff_utc"])
    quotes = source / "private/quotes"
    if not (output / "private/quotes").exists():
        (output / "private/quotes").symlink_to(
            quotes.resolve(), target_is_directory=True
        )
    market = forward.ForwardMarket(quotes, quotes, cutoff, fetch=lambda *a: None)
    inputs = json.loads((source / "private/paths.json").read_text())
    linkfile = source / "private/associazioni.json"
    if not linkfile.exists():
        linkfile = source.parent / "independent/associazioni.json"
    if (
        hashlib.sha256(linkfile.read_bytes()).hexdigest()
        != manifest["manual_links_private_sha256"]
    ):
        raise ValueError("Manual associations changed after primary run")
    links = json.loads(linkfile.read_text())
    rows = data(ROOT / "arrivi.sqlite3", cutoff)
    output_paths, books, ledgers, changes = {}, {}, {}, {}
    for name, parent, policy, fix in [
        ("zone_s1_gap_exit", "zone_S1", "exit", ""),
        ("zone_s1_observed", "zone_S1", "observed", ""),
        ("now_risk_gap_exit", "now_risk4h", "exit", ""),
        ("now_risk_observed", "now_risk4h", "observed", ""),
        ("now_risk_stop_gap_exit", "now_risk4h", "exit", "stop"),
        ("now_risk_size_gap_exit", "now_risk4h", "exit", "size"),
        ("now_risk_all_gap_exit", "now_risk4h", "exit", "all"),
        ("now_risk_all_observed", "now_risk4h", "observed", "all"),
        ("zone_s1_full_gap_exit", "zone_S1", "exit", "full"),
        ("now_risk_full_gap_exit", "now_risk4h", "exit", "full"),
        ("now_risk_complete_gap_exit", "now_risk4h", "exit", "complete"),
        ("now_risk_complete_observed", "now_risk4h", "observed", "complete"),
    ]:
        catalog = copy.deepcopy(inputs[parent])
        roots = {}
        encoded = {}
        for key, row in catalog.items():
            room, ident = key.split("-")
            k = (room, int(ident))
            roots[k] = row["root"]
            encoded[k] = row
        updates, hints = reading_events(roots, rows, links, fix)
        method = "zone" if name.startswith("zone") else "instruction"
        finance = account.run if method == "zone" else stop_risk.run
        counter = Counter()
        evaluated = {}
        for k, r in encoded.items():
            s = r["root"]
            ops = r["updates"]
            if fix in {"stop", "all", "full", "complete"} and k in updates:
                ops = sorted(ops + updates[k], key=lambda x: (x["at"], x["id"]))
                with patch.object(forward, "path", partial(path, entry_model=method)):
                    p, why = forward.resolve(s, ops, market, "managed")
                if (
                    p
                    and p.get("risk_share", 1) == 1
                    and (r["path"] or {}).get("risk_share")
                ):
                    p["risk_share"] = r["path"]["risk_share"]
                if p != r["path"]:
                    counter["updated_signal_path"] += 1
                r.update(path=p, unresolved=why, updates=ops)
            p, why = r["path"], r["unresolved"]
            if why == "quote_gap_before_resolution":
                market.prepare(
                    s["symbol"],
                    s["known"] - GAP,
                    min(cutoff, s["known"] + 28 * forward.HOUR + GAP),
                )
                candidate = gap_exit(s, ops, market, method, policy)
                if candidate is not None:
                    p, why = candidate, None
                    counter["gap_diagnostic_path"] += 1
            if (
                fix in {"size", "all", "complete"}
                and p
                and k in hints
                and hints[k] <= p.get("entered", 0)
                and p.get("risk_share", 1) > 0.5
            ):
                p["risk_share"] = 0.5
                counter["extra_half_size"] += 1
            evaluated[k] = p, why
            r.update(path=p, unresolved=why)
            market.prepare(
                s["symbol"],
                s["known"] - GAP,
                min(cutoff, s["known"] + 28 * forward.HOUR + GAP),
            )
        output_paths[name] = catalog
        books[name] = {}
        ledgers[name] = {}
        changes[name] = dict(counter)
        ordered = sorted(roots.items(), key=lambda i: (i[1]["known"], i[0]))
        for book in [*ROOMS, "shared1000", "shared5000"]:
            subset = [
                (k, s) for k, s in ordered if book.startswith("shared") or k[0] == book
            ]
            paths, progress = forward.prefix(subset, evaluated)
            initial = 5000 if book == "shared5000" else 1000
            summary, details, ledger = account_detail(paths, market, initial, finance)
            books[name][book] = dict(
                summary=summary, coverage=progress, full_week=not progress["pending"]
            )
            ledgers[name][book] = dict(details=details, ledger=ledger)
    dumps(output / "private/paths.json", output_paths)
    dumps(output / "private/ledger.json", ledgers)
    dumps(output / "public/conti.json", books)
    dumps(output / "public/changes.json", changes)
    dumps(
        output / "public/input-manifest.json",
        manifest
        | dict(
            source_paths_sha256=hashlib.sha256(
                (source / "private/paths.json").read_bytes()
            ).hexdigest()
        ),
    )


def report(source, output):
    strict = json.loads((source / "public/conti.json").read_text())
    reference = json.loads((source / "private/ledger.json").read_text())
    diagnostics = json.loads((output / "public/conti.json").read_text())
    manifest = json.loads((source / "public/input-manifest.json").read_text())
    rows = []
    for name in [*ROOMS, "shared1000", "shared5000"]:
        strict_book = strict["now_risk4h"][name]
        summary = strict_book["summary"]
        progress = strict_book["coverage"]
        nav = reference["now_risk4h"][name]["ledger"]["nav"]
        boundary = progress.get("pending_from_ms")
        reported = (
            wall(boundary - 1) if boundary is not None else manifest["cutoff_utc"]
        )
        values = {
            "conto": name,
            "cutoff_ricevute_UTC": manifest["cutoff_utc"],
            "prefisso_valido_fino_UTC": reported,
            "ultimo_mark_del_motore_UTC": wall(nav[-1][0]) if nav else None,
            "idee_in_attesa": progress["pending"],
            "posizioni_aperte_al_prefisso": summary["open_positions"],
            "chiuse_al_prefisso": summary["closed"],
            "cassa_al_prefisso_usd": round(summary["cash_usd"], 6),
            "pnl_aperto_al_prefisso_usd": round(summary["unrealized_usd"], 6),
            "nav_al_prefisso_usd": round(summary["final_equity_usd"], 6),
        }
        for scenario, label in [
            ("now_risk_complete_gap_exit", "chiusura_dopo_lacuna"),
            ("now_risk_complete_observed", "mantieni_sui_tick_disponibili"),
        ]:
            b = diagnostics[scenario][name]
            assert (
                not b["coverage"]["pending"] and not b["summary"]["open_positions"]
            ), name
            values[label + "_saldo_usd"] = round(b["summary"]["final_equity_usd"], 6)
            values[label + "_chiuse"] = b["summary"]["closed"]
        rows.append(values)
    with (output / "public/prefissi.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    checks = {}
    for folder, label in [(source, "congelati"), (output, "sensibilita")]:
        reconciled = json.loads(
            (folder / "public/independent-ledgers.json").read_text()
        )
        books = [x for c in reconciled["profiles"].values() for x in c.values()]
        assert all(b["account_match"] for b in books)
        checks[label] = dict(
            conti=len(books),
            scarto_massimo_cassa_usd=max(
                b["max_abs_cash_nav_margin_risk_errors"][0] for b in books
            ),
            scarto_massimo_nav_ai_mark_usd=max(
                b["max_abs_cash_nav_margin_risk_errors"][1] for b in books
            ),
            scarto_massimo_nav_finale_usd=max(b["final_error"] for b in books),
            scarto_massimo_margine_usd=max(
                b["max_abs_cash_nav_margin_risk_errors"][2] for b in books
            ),
            scarto_massimo_rischio_usd=max(
                b["max_abs_cash_nav_margin_risk_errors"][3] for b in books
            ),
            scarto_drawdown_massimo=max(
                abs(b["primary_tick_dd"] - b["independent_fresh_tick_dd"])
                for b in books
            ),
            ordini_e_quantita_concordanti=all(
                b["different_admissions_or_qty"] == 0 and b["all_fills_match"]
                for b in books
            ),
            input_comuni="Percorsi di ordini e revisioni interpretati, stessi tick Exness, stessi orari. Secondo motore indipendente per liquidità, margine, rischio, quantità, ordini, finanziamento e valutazioni.",
        )
    dumps(output / "public/verifiche-conti.json", checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Create the seven-book prefix and sensitivity table after checks",
    )
    args = parser.parse_args()
    (report if args.report_only else run)(args.source, args.output)
