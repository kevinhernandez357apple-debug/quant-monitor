"""Applica quattro regole macroeconomiche long/liquidità ai medesimi versamenti mensili."""
import argparse
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

from fattori_xau import monthly_decisions
from studio_pac import Market, SCENARIOS, WINDOWS, simulate, timestamp
from verifica import load_rows


RULES = ("FX", "TASSO", "ACCORDO", "RIDGE")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out', type=Path)
    cli.add_argument('macro', type=Path)
    cli.add_argument('prices', type=Path, nargs='+')
    cli.add_argument('--lag', choices=[3, 7], type=int, default=3)
    cli.add_argument('--windows', choices=WINDOWS, nargs='+', default=list(WINDOWS))
    args = cli.parse_args()
    data = [r for f in args.prices for r in load_rows(f)]
    if any(a[0] >= b[0] for a,b in zip(data, data[1:])):
        raise ValueError("Barre non ordinate")
    # Un solo filtro comune per osservazioni macro, simulazione e calendario del PAC.
    def eligible(r):
        d = datetime.fromtimestamp(r[0], timezone.utc)
        return (d.month, d.day) not in ((1,1),(12,25))
    bars = [r for r in data if eligible(r)]
    monthly = monthly_decisions(bars, json.loads(args.macro.read_bytes()), args.lag)
    def source(history, start, end):
        for row in history:
            if start <= row[0] < end:
                m = monthly.get(row[0])
                yield row, {k: float(m[k] > 0) for k in RULES} if m else {}
    args.out.mkdir(exist_ok=True, parents=True)
    for key in args.windows:
        start, end = map(timestamp, WINDOWS[key])
        market = Market(bars, start, end, RULES, source)
        book = {}
        trades = {}
        for k in ("PAC", *RULES):
            book[k] = {}
            for s in SCENARIOS:
                book[k][s], trades[k+'_'+s] = simulate(market, k, s)
        (args.out/(key+'.json')).write_text(json.dumps({'window':key,'lag':args.lag,'models':book}, separators=(',',':')))
        (args.out/(key+'-ordini.json.gz')).write_bytes(gzip.compress(json.dumps(trades,separators=(',',':')).encode(), mtime=0))


if __name__ == '__main__':
    main()
