"""Value already reconciled private, fixed-unit Kraken fills. Never export the order ledger."""

from pathlib import Path
from datetime import date
import csv, sys
import numpy as np
from .design import ROOT, DATA, freeze, save
from lean.multiasset.engine import Series, simulate
from lean.multi02.portfolio import END, public_account, metrics, Market
from lean.multi02.run import Run, read, compare


def main(out):
    tv = ROOT / "tradingview-revision"
    freeze(
        tv / "eth-comparison.json",
        dict(
            rules="Original native fills on matched periods, one ETH per trade. Historical original commission 10bps both sides. Separate comparative cost profiles use frozen ETH 85/125bps both plus original two ticks in fill prices. Cash unremunerated, no financing, 0/500 monthly, no leverage. PAC ETH buys fractional spot and VT is frozen global PAC with its own fee schedule.",
            validation="Use source-independent trade-date/price sample only; additional historical periods already inspected. Disclose mismatch before 2022.",
        ),
    )
    report = read(tv / "eth-parity-private.json")
    trades = report["local"]
    runs = []
    raw = ROOT / "multiasset/eth-kraken-02/ETHUSD_1440.csv"
    from datetime import datetime, timezone

    with raw.open() as f:
        rates = {
            datetime.fromtimestamp(int(row[0]), timezone.utc).date(): float(row[4])
            for row in csv.reader(f)
        }
    dates = sorted(rates)
    s = Series(dates, np.array([rates[d] for d in dates]))
    runner = Run(read(out.parent / "MULTI-02/core/prereg.json")["protocol"], DATA)
    for yr in (2022, 2023):
        start = date(yr, 1, 1)
        days = Market.days(start, END)
        orders = {
            date.fromisoformat(d): (side, px)
            for en, ep, ex, xp in trades
            for d, px, side in [(en, ep, "buy"), (ex, xp, "sell")]
        }
        for t in ("base", "stress", "native"):
            tariff = runner.protocol["fees"].get(t, {}).get("ETH", [10, 0])
            fee = tariff[0] / 10000
            for dep in (0, 500):
                cash = 10000.0
                qty = 0
                cost = exposure = 0.0
                n = 0
                flow = []
                vals = []
                for d in days:
                    add = dep if d > start and d.day == 1 else 0.0
                    cash += add
                    flow.append(add)
                    if d in orders:
                        side, px = orders[d]
                        if side == "buy" and not qty and cash >= px * (1 + fee):
                            qty = 1
                            cash -= px * (1 + fee)
                            cost += px * fee
                            n += 1
                        elif side == "sell" and qty:
                            qty = 0
                            cash += px * (1 - fee)
                            cost += px * fee
                            n += 1
                    mark = rates[d] * qty
                    vals.append(cash + mark * (1 - fee))
                    exposure += mark / (cash + mark)
                acc = public_account(
                    metrics(days, vals, flow, n, cost, 0, exposure), start, END, dep
                )
                own = public_account(
                    simulate(s, np.ones(len(s.dates)), start, END, tariff, 10000, dep),
                    start,
                    END,
                    dep,
                )
                glob = runner.market.passive(
                    ("GLOBAL",), (1,), start, END, "base" if t == "native" else t, dep
                )
                runs.append(
                    dict(year=yr, monthly=dep, cost=t, **compare(acc, own, glob, None))
                )
    sample = {}
    for native_key, i in [("Entrata", 0), ("Uscita", 2)]:
        observed = {
            d: px
            for d, px in report["native_ocr_dates"][native_key].items()
            if "2023-01-01" <= d <= "2025-12-31"
        }
        model = {
            trade[i]: trade[i + 1]
            for trade in trades
            if "2023-01-01" <= trade[i] <= "2025-12-31"
        }
        matching = observed.keys() & model.keys()
        sample[native_key] = dict(
            native=len(observed),
            local=len(model),
            date_matches=len(matching),
            within_two_cents=sum(
                abs(observed[d] - model[d]) <= 0.020001 for d in matching
            ),
            maximum_price_difference=max(abs(observed[d] - model[d]) for d in matching),
        )
    save(
        out / "eth-parita.json",
        dict(parity=report["matches"], common=sample, cases=runs),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
