"""Confronto su quotazioni M15 XAU/USD, con regole di entrata e uscita prefissate."""
import argparse
import gzip
import hashlib
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

from verifica import load_rows, oracle_momentum, point_features
from verifica_conferma import conferme
from verifica_ricerca import CAPITAL, Setup, replay


MODELS = ("I", "Z", "T", "IZ", "ZI", "TI", "ATT")


def side(value):
    return int(value > 0) - int(value < 0)


def signals(model, features, momentum):
    if model == "ATT":
        yield from conferme(features, 1)
        return
    anchor = model[0]
    for i, feature in enumerate(features):
        if i < 959:
            yield None
            continue
        _, trend, turn, stop = feature
        oracle = side(momentum[i])
        if anchor == "I":
            exit_direction = trend
            event = trend if trend != features[i - 1][1] else 0
            if model == "IZ" and oracle != event:
                event = 0
        elif anchor == "Z":
            exit_direction = oracle
            event = oracle if oracle != side(momentum[i - 1]) else 0
            if model == "ZI" and trend != event:
                event = 0
        else:
            exit_direction = turn
            event = turn if model == "T" or turn == trend else 0
        yield Setup(event, exit_direction < 0, exit_direction > 0, stop)


def timestamp(value):
    return int(datetime.combine(value, datetime.min.time(), tzinfo=timezone.utc).timestamp())


def summarize(bars, stream, start, end, stress):
    stats, fills, _ = replay(bars, stream, start, end, stress)
    normalized = [[t, u, n, round(en, 6), round(ex, 6), reason] for t, u, n, en, ex, reason in fills]
    raw = json.dumps(normalized, separators=(",", ":")).encode()
    stats["ledger_sha256"] = hashlib.sha256(raw).hexdigest()
    stats["long"] = sum(n > 0 for _, _, n, *_ in fills)
    stats["short"] = len(fills) - stats["long"]
    stats["last_exit_utc"] = datetime.fromtimestamp(fills[-1][1], timezone.utc).isoformat() if fills else None
    if not stress:
        pnls = [round(n * (ex - en) - abs(n) * 0.10, 8) for _, _, n, en, ex, _ in fills]
        gross_wins = math.fsum(p for p in pnls if p > 0)
        gross_losses = -math.fsum(p for p in pnls if p < 0)
        if not math.isclose(CAPITAL + gross_wins - gross_losses, stats["end_equity"], abs_tol=1e-5):
            raise ValueError("Registro delle operazioni incoerente con il saldo finale")
        stats.update(wins=sum(p > 0 for p in pnls), losses=sum(p < 0 for p in pnls),
                     flat=pnls.count(0), profit_factor=gross_wins / gross_losses if gross_losses else None)
    return stats, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("prices", nargs="+", type=Path)
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="Data esclusa")
    parser.add_argument("--ledgers", type=Path, help="Scrive registri compressi nella directory indicata")
    args = parser.parse_args()
    start, end = timestamp(args.start), timestamp(args.end)
    bars = [r for file in args.prices for r in load_rows(file) if r[0] < end]
    if not bars or any(b[0] <= a[0] for a, b in zip(bars, bars[1:])):
        parser.error("Controllare intervallo, ordinamento e sovrapposizione dei file")
    if sum(r[0] < start for r in bars) < 960 or bars[-1][0] < start:
        parser.error("Servono 960 barre anteriori all'inizio e almeno una nel periodo")
    observed_end = bars[-1][0] + 900
    if args.ledgers:
        args.ledgers.mkdir(parents=True, exist_ok=True)
    momentum = oracle_momentum([row[4] for row in bars])
    features = point_features(bars, momentum=momentum)
    results = {"start_utc": str(args.start), "requested_end_exclusive": str(args.end),
               "last_bar_end_utc": datetime.fromtimestamp(observed_end, timezone.utc).isoformat(), "models": {}}
    for model in MODELS:
        setup = list(signals(model, features, momentum))
        results["models"][model] = {}
        for label in ("base", "stress"):
            stats, ledger = summarize(bars, setup, start, end, label == "stress")
            if observed_end - start > 365 * 86400:
                years = (observed_end - start) / (365.2425 * 86400)
                stats["cagr_pct"] = 100 * ((stats["end_equity"] / CAPITAL) ** (1 / years) - 1)
            results["models"][model][label] = stats
            if args.ledgers:
                target = args.ledgers / f"{args.output.stem}-{model}-{label}.json.gz"
                target.write_bytes(gzip.compress(ledger, mtime=0))
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
