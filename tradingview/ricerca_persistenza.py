"""Confronto XAU/USD su stagionalità, persistenza del prezzo e sessione asiatica."""
import argparse
import json
from collections import deque
from datetime import date, datetime, timezone
from pathlib import Path

from segnali_xau import LONDON
from studio_xau import Account, run_accounts, utc
from verifica import load_rows


RULES = ("GEN", "GENAGO", "AUT", "VOTO", "UNANIME", "MISTO", "ASIA")
MONTHLY = RULES[:-1]


def month_targets(history, month):
    january = month == 1
    summer = month in (1, 8)
    vote = unanimous = mixed = 0
    if len(history) == 253:
        now = history[-1]
        positives = sum(now > history[-n - 1] for n in (63, 126, 252))
        negatives = sum(now < history[-n - 1] for n in (63, 126, 252))
        vote = int(positives >= 2)
        unanimous = int(positives == 3) - int(negatives == 3)
        mixed = int(summer or vote)
    return dict(zip(MONTHLY, (int(january), int(summer), int(month in (9, 10, 11)),
                              vote, unanimous, mixed), strict=True))


def signals(bars, start, end, models, delayed=None):
    history = deque(maxlen=253)
    previous_day = month_decided = asian_entry = deferred = None
    passive_started = False
    for row in bars:
        t = row[0]
        if t >= end:
            break
        live = t >= start
        day = datetime.fromtimestamp(t, timezone.utc).date()
        if (day.month, day.day) in ((1, 1), (12, 25)):
            continue
        local = datetime.fromtimestamp(t, LONDON)
        is_snapshot = local.weekday() < 5 and (local.hour, local.minute) == (15, 45)
        if is_snapshot:
            today = local.date()
            if previous_day and (today - previous_day).days > 10:
                history.clear()
            history.append(row[4])
            previous_day = today
        if not live:
            continue
        targets = {}
        minute = (t % 86400) // 60
        if asian_entry is not None and (day > asian_entry or minute >= 465):
            targets["ASIA"] = (0, None)
            asian_entry = None
        elif minute == 0 and day.weekday() < 5 and asian_entry is None:
            targets["ASIA"] = (1, None)
            asian_entry = day
        if is_snapshot:
            month = (local.year, local.month)
            if month != month_decided:
                targets.update({key: (value, None) for key, value in month_targets(history, local.month).items()})
                month_decided = month
        if not passive_started and local.weekday() < 5:
            targets["PASSIVO"] = (1, None)
            passive_started = True
        emitted = {key: targets.get(key) for key in models}
        if delayed:
            eligible = delayed == "ASIA" or is_snapshot
            emitted[delayed + "_ritardo"] = deferred if eligible else None
            if eligible:
                deferred = targets.get(delayed)
        yield row, emitted


def rank(training):
    def criterion(name):
        costs = [part["models"][name] for part in training]
        eligible = all(record["final"] > 10000 for case in costs for record in case.values())
        return (eligible, min(case["stress"]["cagr"] for case in costs),
                min(y for case in costs for y in case["base"]["annual"].values()),
                -max(case["base"]["dd"] for case in costs))

    ranking = sorted(RULES, key=criterion, reverse=True)
    return {"scelta": ranking[0] if criterion(ranking[0])[0] else None,
            "classifica": {k: criterion(k) for k in ranking}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="task", required=True)
    choose = tasks.add_parser("scelta")
    choose.add_argument("output", type=Path)
    choose.add_argument("risultati", type=Path, nargs=2)
    test = tasks.add_parser("test")
    test.add_argument("output", type=Path)
    test.add_argument("prices", type=Path, nargs="+")
    test.add_argument("--start", required=True, type=date.fromisoformat)
    test.add_argument("--end", required=True, type=date.fromisoformat)
    test.add_argument("--scelta", type=Path, help="Aggiunge lo stress con esecuzione ritardata sulla regola selezionata")
    test.add_argument("--solo-scelta", action="store_true", help="Valuta la regola selezionata e il riferimento passivo")
    args = parser.parse_args()
    if args.task == "scelta":
        args.output.write_text(json.dumps(rank([json.loads(f.read_bytes()) for f in args.risultati]), indent=2) + "\n")
        return
    selected = json.loads(args.scelta.read_bytes())["scelta"] if args.scelta else None
    if args.solo_scelta and not selected:
        parser.error("Nessuna regola selezionata.")
    models = ((selected,) if args.solo_scelta else RULES) + ("PASSIVO",)
    start, end = utc(args.start), utc(args.end)
    bars = [r for f in args.prices for r in load_rows(f) if r[0] < end]
    if any(b[0] <= a[0] for a, b in zip(bars, bars[1:])):
        parser.error("Quotazioni sovrapposte o fuori ordine")
    accounts = {key: {"base": Account(.05, .03), "stress": Account(.15, .06)} for key in models}
    if selected:
        accounts[selected + "_ritardo"] = {"stress": Account(.15, .06)}
    run_accounts(args.output, args.start, args.end, signals(bars, start, end, models, selected), accounts)


if __name__ == "__main__":
    main()
