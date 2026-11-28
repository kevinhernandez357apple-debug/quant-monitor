"""Confronto di segnali macro, una regressione sequenziale e regole di calendario su XAU/USD."""
import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from fattori_xau import monthly_decisions
from segnali_xau import LONDON
from studio_xau import Account, run_accounts, utc
from verifica import load_rows


MACRO = ("FX", "TASSO", "ACCORDO", "RIDGE")
STANDARD = MACRO + ("CALENDARIO", "NOTTE", "MOM", "PASSIVO")
DELAY = {k: k + "_7g" for k in MACRO}


def signal_stream(bars, first, end, monthly, delayed):
    started = False
    overnight = None
    for row in bars:
        t = row[0]
        if t < first:
            continue
        if t >= end:
            break
        local = datetime.fromtimestamp(t, LONDON)
        targets = dict.fromkeys(STANDARD + tuple(DELAY.values()))
        if local.weekday() < 5:
            if not started:
                targets["PASSIVO"] = (1, None)
                started = True
            minute = 60 * local.hour + local.minute
            if minute == 945:
                targets["CALENDARIO"] = (int(local.day <= 4 or local.day >= 25), None)
            if overnight and local.date() > overnight and (minute >= 465 or local.date() > overnight + timedelta(days=1)):
                targets["NOTTE"] = (0, None)
                overnight = None
            elif minute == 945 and local.weekday() < 4 and overnight is None:
                targets["NOTTE"] = (1, None)
                overnight = local.date()
            if t in monthly:
                for key in MACRO + ("MOM",):
                    targets[key] = (monthly[t][key], None)
                for key, delayed_key in DELAY.items():
                    targets[delayed_key] = (delayed[t][key], None)
        yield row, targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("macro", type=Path)
    parser.add_argument("prices", type=Path, nargs="+", help="File di prezzi in ordine cronologico, incluso lo storico di inizializzazione.")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="Data esclusa")
    args = parser.parse_args()
    first, end = utc(args.start), utc(args.end)
    bars = [row for path in args.prices for row in load_rows(path) if row[0] < end]
    if any(b[0] <= a[0] for a, b in zip(bars, bars[1:])):
        parser.error("Serie sovrapposte o fuori ordine.")
    macro = json.loads(args.macro.read_bytes())
    months = monthly_decisions(bars, macro, lag_days=3)
    delayed = monthly_decisions(bars, macro, lag_days=7)
    accounts = {k: {"base": Account(.05, .03), "stress": Account(.15, .06)} for k in STANDARD}
    accounts.update({k: {"base": Account(.05, .03)} for k in DELAY.values()})
    stream = signal_stream(bars, first, end, months, delayed)
    run_accounts(args.output, args.start, args.end, stream, accounts)
    for lag, rows in [(3, months), (7, delayed)]:
        args.output.with_suffix(f".decisioni-{lag}g.json").write_text(
            json.dumps({t: v for t,v in rows.items() if t >= first}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
