"""Esportazione locale segnali, metriche LEAN e selezione walk-forward cronologica."""
import argparse
import asyncio
import hashlib
from datetime import date, datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ROOMS = ("APEX", "AURUM", "NINJA", "SNIPER", "TITAN")
MEDIE = ROOT / "lean/strategies/medie_20_100/main.py"
RUNNER = ROOT / "ops/lean-local"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8", delete=False) as f:
        try:
            json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            os.unlink(f.name)
            raise
    os.replace(f.name, path)


def utc(value):
    stamp = datetime.fromisoformat(value) if isinstance(value, str) else value
    if stamp.tzinfo is None:
        raise ValueError("Orario privo di fuso")
    return stamp.astimezone(timezone.utc)


def opening(room, identifier, stamp, side, low, high, stop, target, edited):
    low, high, stop, target = (float(x) for x in (low, high, stop, target))
    if not (room in ROOMS and all(math.isfinite(x) for x in (low, high, stop, target))
            and ((side == "BUY" and 0 < stop < low <= high < target)
                 or (side == "SELL" and 0 < target < low <= high < stop))):
        raise ValueError("Livelli di apertura inconsistenti")
    return dict(room=room, id=int(identifier), known_at=stamp.isoformat(), side=side,
                entry_low=low, entry_high=high, sl=stop, tp1=target, edited=edited)


def archive_rows(folder):
    inputs = {}
    rows = []
    excluded = 0
    for room in ROOMS:
        raw = (folder / (room + ".json")).read_bytes()
        inputs[room] = hashlib.sha256(raw).hexdigest()
        obj = json.loads(raw)
        if obj["name"] != room:
            raise ValueError(f"Archivio sala errato ({room})")
        cutoff = utc(obj["cutoff"])
        for signal in obj["signals"]:
            if signal["sym"] != "XAUUSD":
                excluded += 1
                continue
            published = utc(signal["t"])
            edited = utc(signal["ed"]) if signal["ed"] else None
            known = max(published, edited) if edited else published
            if known > cutoff:
                raise ValueError("Segnale successivo alla rilevazione")
            rows.append(opening(room, signal["id"], known, signal["side"], signal["lo"],
                                signal["hi"], signal["sl"], signal["tp1"], edited is not None))
    return rows, {"mode": "archivio numerico retrospettivo", "sha256": inputs,
                  "symbol_exclusions": excluded,
                  "timing": "Edit e pubblicazione modellati; la ricezione originale non è disponibile."}


async def database_rows():
    # Existing live collector is never opened as a Telegram client.
    sys.path.insert(0, str(ROOT))
    from quant_monitor.common import pool
    from quant_monitor.history_study import parse_opening
    query = """
        SELECT r.peer, r.msg, r.id, s.strategy, m.published, r.event_at, r.received, r.is_edit, r.body
        FROM signals s JOIN revisions r ON r.id=s.revision
        JOIN messages m ON (m.peer,m.msg)=(r.peer,r.msg)
        WHERE s.strategy=ANY($1::text[])
        ORDER BY greatest(m.published, r.event_at, r.received), r.id
    """
    selected = {}
    db = await pool()
    async with db:
        async with db.acquire() as conn, conn.transaction(readonly=True):
            async for row in conn.cursor(query, list(ROOMS)):
                key = row["peer"], row["msg"]
                if key in selected:
                    continue
                reason, fields = parse_opening(row["body"])
                if reason != "complete" or fields["symbol"] != "XAUUSD":
                    continue
                known = max(utc(row[k]) for k in ("published", "event_at", "received"))
                selected[key] = opening(row["strategy"], row["id"], known, fields["side"],
                                        fields["entry_low"], fields["entry_high"], fields["stop"],
                                        fields["target"], row["is_edit"])
    return list(selected.values()), {"mode": "revisioni database ricevute", "timing":
            "Prima revisione operativa per post, disponibile dopo pubblicazione, versione e acquisizione."}


def export(args):
    rows, origin = archive_rows(args.archive) if args.archive else asyncio.run(database_rows())
    rows.sort(key=lambda r: (r["known_at"], r["room"], r["id"]))
    if len({(r["room"], r["id"]) for r in rows}) != len(rows):
        raise ValueError("Identificatori sala/segnale duplicati")
    filename = "signals.json" if args.archive else "observed.json"
    destination = args.data / "custom" / "quant-monitor" / filename
    save(destination, dict(schema=1, origin=origin, signals=rows))
    print(destination, {r: sum(i["room"] == r for i in rows) for r in ROOMS})


def metrics(path):
    obj = json.loads(path.read_text())
    state = {key.lower(): value for key, value in obj["state"].items()}
    if str(state.get("status", "")).lower() != "completed" or state.get("runtimeerror"):
        raise ValueError("Backtest LEAN non completato")
    performance = obj["totalPerformance"]
    trades, portfolio = performance["tradeStatistics"], performance["portfolioStatistics"]
    count = int(trades["totalNumberOfTrades"])
    net = float(portfolio["totalNetProfit"])
    drawdown = float(portfolio["drawdown"])
    sharpe = float(portfolio["sharpeRatio"])
    gross_loss = float(trades["totalLoss"])
    total_fees = str(obj["statistics"]["Total Fees"]).replace("$", "").replace(",", "")
    if not all(math.isfinite(x) for x in [net, drawdown, sharpe, gross_loss, float(total_fees)]):
        raise ValueError("Statistiche LEAN non finite")
    return dict(trades=count, net_return=net, win_rate=float(trades["winRate"]) if count else None,
                profit_factor=float(trades["profitFactor"]) if gross_loss else None,
                sharpe=sharpe if float(portfolio["annualStandardDeviation"]) else None,
                drawdown=drawdown, fees_usd=float(total_fees))


def evaluate(data, destination, first, last, parameters):
    subprocess.run([sys.executable, str(RUNNER), "--algorithm", str(MEDIE), "--data", str(data),
                    "--output", str(destination), "--param", "start=" + first.isoformat(),
                    "--param", "end=" + last.isoformat(), "--param", f"fast={parameters[0]}",
                    "--param", f"slow={parameters[1]}"], check=True)
    result = metrics(destination / "QuantMonitor-summary.json")
    return dict(start=first.isoformat(), end=last.isoformat(), fast=parameters[0], slow=parameters[1],
                metrics=result, summary=str(destination / "QuantMonitor-summary.json"))


def walk(args):
    grid = [tuple(int(x) for x in s.split("/")) for s in args.candidates.split(",")]
    if (not grid or any(len(x) != 2 or not (1 <= x[0] < x[1]) for x in grid)
            or len(set(grid)) != len(grid)):
        raise ValueError("Griglia non valida (esempio 20/100,30/100)")
    if args.train_days < 1 or args.test_days < 1 or args.embargo < 1 or args.min_trades < 1:
        raise ValueError("Durate e numero di trade minimi devono essere positivi")
    if args.start + timedelta(days=args.train_days + args.embargo + args.test_days - 1) > args.end:
        raise ValueError("Intervallo insufficiente per una finestra intera di addestramento e test")
    quote_dir = args.data / "cfd/oanda/minute/xauusd"
    data_manifest = quote_dir / "quant-monitor-manifest.json"
    source_digest = hashlib.sha256(data_manifest.read_bytes()).hexdigest() if data_manifest.exists() else None
    dates = sorted(datetime.strptime(z.name[:8], "%Y%m%d").date()
                   for z in quote_dir.glob("[0-9]" * 8 + "_quote.zip"))
    if not dates or not (dates[0] <= args.start <= args.end <= dates[-1]):
        raise ValueError("Il data root non copre le date richieste")
    if sum(day.weekday() < 5 and day < args.start for day in dates) < max(s for f, s in grid):
        raise ValueError("Giorni di quotazioni precedenti insufficienti per il warm-up della griglia")
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("La cartella di output deve essere vuota")
    args.output.mkdir(parents=True, exist_ok=True)
    folds = []
    spec = dict(engine="LEAN", data=str(args.data.resolve()), data_manifest_sha256=source_digest,
                algorithm_sha256=hashlib.sha256(MEDIE.read_bytes()).hexdigest(),
                candidates=grid, train_days=args.train_days, test_days=args.test_days,
                embargo_days=args.embargo, min_closed_trades=args.min_trades,
                ranking="Sharpe LEAN del solo training, spareggio in ordine dichiarato; "
                        "prima coppia fissa quando nessun candidato è qualificato.",
                book="1 oncia, conti riavviati a inizio finestra, esposizione aperta al termine valorizzata a mercato.",
                start=args.start.isoformat(), end=args.end.isoformat(), folds=folds)
    output = args.output / "walk-forward.json"
    spec["status"] = "in_progress"
    save(output, spec)
    train_start = args.start
    while True:
        train_end = train_start + timedelta(days=args.train_days - 1)
        test_start = train_end + timedelta(days=args.embargo + 1)
        test_end = test_start + timedelta(days=args.test_days - 1)
        if test_end > args.end:
            break
        fold = args.output / f"fold-{len(folds) + 1:02d}"
        fold.mkdir()
        trials = [evaluate(args.data, fold / f"train-{f}-{s}", train_start, train_end, (f, s)) for f, s in grid]
        eligible = [t for t in trials if t["metrics"]["trades"] >= args.min_trades
                    and t["metrics"]["sharpe"] is not None]
        chosen = max(eligible, key=lambda t: t["metrics"]["sharpe"]) if eligible else trials[0]
        # OOS is invoked exactly once, only after all candidate training results are known.
        test = evaluate(args.data, fold / "test", test_start, test_end, (chosen["fast"], chosen["slow"]))
        folds.append(dict(train=trials, reason="training_sharpe" if eligible else "default_insufficient_training",
                          test=test))
        save(output, spec)
        train_start += timedelta(days=args.test_days)
    spec["status"] = "completed"
    save(output, spec)
    print(output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(required=True)
    e = cmd.add_parser("export-signals")
    src = e.add_mutually_exclusive_group(required=True)
    src.add_argument("--archive", type=Path, help="Cartella dei cinque JSON di aperture numeriche")
    src.add_argument("--database", action="store_true", help="Legge le revisioni già acquisite da PostgreSQL")
    e.add_argument("--data", type=Path, required=True)
    e.set_defaults(execute=export)
    w = cmd.add_parser("walk-forward")
    w.add_argument("--start", type=date.fromisoformat, required=True)
    w.add_argument("--end", type=date.fromisoformat, required=True)
    w.add_argument("--train-days", type=int, default=120)
    w.add_argument("--test-days", type=int, default=30)
    w.add_argument("--embargo", type=int, default=1)
    w.add_argument("--min-trades", type=int, default=2)
    w.add_argument("--candidates", default="20/100,30/100")
    w.add_argument("--output", type=Path, required=True)
    w.add_argument("--data", type=Path, required=True)
    w.set_defaults(execute=walk)
    m = cmd.add_parser("metrics")
    m.add_argument("summary", type=Path)
    m.set_defaults(execute=lambda a: print(json.dumps(metrics(a.summary), indent=2, allow_nan=False)))
    args = p.parse_args()
    args.execute(args)


if __name__ == "__main__":
    main()
