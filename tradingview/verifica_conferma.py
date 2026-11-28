"""Ricerca a regole prefissate su Impulse Marker e The Oracle, XAU/USD M15."""
import argparse
import gzip
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from verifica import epoch, load_rows, point_features
from verifica_ricerca import CAPITAL, Setup, replay


def conferme(features, minimum):
    previous = streak = 0
    used = False
    for i, feature in enumerate(features):
        if i < 959 or feature is None:
            yield None
            continue
        sides, trend, _, distance = feature
        if trend != previous:
            streak = 0
            used = False
        # sides[0] è il segno del trend quando concorda col momentum, altrimenti zero.
        streak = streak + 1 if sides[0] else 0
        entry = trend if not used and streak >= minimum else 0
        if entry:
            used = True
        yield Setup(entry, trend == -1, trend == 1, distance)
        previous = trend


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def compare(bars):
    features = point_features(bars)
    scores = {}
    results = {}
    for count in (1, 4, 16):
        signals = list(conferme(features, count))
        stats, _, _ = replay(bars, signals, epoch(2014), epoch(2018))
        years = [v["return_pct"] for v in stats["annual"].values()]
        if stats["trades"] >= 20:
            scores[count] = (sum(y >= 15 for y in years), min(years), stats["end_equity"], -count)
        results[count] = stats
    if not scores:
        raise ValueError("Nessuna durata di conferma raggiunge 20 operazioni in selezione.")
    return {"conferme": max(scores, key=scores.get), "varianti": results}


def verify(bars, count, first_year, end_year, output):
    signals = list(conferme(point_features(bars), count))
    active_rows = [row for row in bars if epoch(first_year) <= row[0] < epoch(end_year)]
    if not active_rows:
        raise ValueError("Il periodo richiesto non contiene quotazioni.")
    start = epoch(first_year)
    end = active_rows[-1][0] + 900
    duration_years = (end - start) / (365.2425 * 86400)
    results = {"conferme": count, "inizio_utc": first_year,
               "fine_utc": datetime.fromtimestamp(end, timezone.utc).isoformat()}
    for stress in (False, True):
        stats, fills, _ = replay(bars, signals, start, end, stress)
        stats["cagr_pct"] = 100 * ((stats["end_equity"] / CAPITAL) ** (1 / duration_years) - 1)
        if not stress:
            # Nel caso base il solo addebito oltre al bid/ask è 0,05 USD per lato.
            pnls = [qty * (exit_price - entry_price) - abs(qty) * 0.10
                    for _, _, qty, entry_price, exit_price, _ in fills]
            assert abs(sum(pnls) + CAPITAL - stats["end_equity"]) < 0.0001
            stats["win_loss_flat"] = dict(Counter(
                "pari" if abs(pnl) < 1e-8 else "utile" if pnl > 0 else "perdita" for pnl in pnls))
        label = "stress" if stress else "base"
        results[label] = stats
        save(output.with_suffix("." + label + ".ordini.json"), fills)
    with gzip.open(output.with_suffix(".segnali.json.gz"), "wt", encoding="utf-8") as f:
        rows = [[r[0], s.entry, int(s.exit_short) - int(s.exit_long), s.stop] if s
                else [r[0], 0, 0, 0] for r, s in zip(bars, signals)]
        json.dump({"columns": ["timestamp", "entry", "trend", "stop"], "rows": rows}, f, separators=(",", ":"))
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fase", choices=("selezione", "verifica"))
    p.add_argument("output", type=Path)
    p.add_argument("prezzi", type=Path, nargs="+")
    p.add_argument("--scelta", type=Path)
    p.add_argument("--anni", type=int, nargs=2, metavar=("INIZIO", "FINE_ESCLUSA"))
    args = p.parse_args()
    bars = [r for path in args.prezzi for r in load_rows(path)]
    if any(left[0] >= right[0] for left, right in zip(bars, bars[1:])):
        p.error("Le serie prezzi devono essere consecutive, senza duplicati.")
    if args.fase == "selezione":
        results = compare([r for r in bars if r[0] < epoch(2018)])
    else:
        if not args.scelta or not args.anni:
            p.error("La verifica richiede --scelta e --anni.")
        count = json.loads(args.scelta.read_text())["conferme"]
        results = verify(bars, count, *args.anni, args.output)
    save(args.output, results)


if __name__ == "__main__":
    main()
