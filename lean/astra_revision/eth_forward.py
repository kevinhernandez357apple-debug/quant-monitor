"""Fixed post-save ETH observation period. Reuses privately reconciled orders and public market data."""

from datetime import date, datetime, timezone
from pathlib import Path
import csv, sys
import numpy as np
from lean.multiasset.engine import Series, simulate, load_series
from lean.multi02.portfolio import metrics, public_account, Market
from lean.multi02.run import read, compare
from .design import ROOT, DATA, sha, save, freeze


def register(out):
    kr = ROOT / "multiasset/eth-kraken-02"
    register_file = out / "protocollo-eth-post.json"
    freeze(
        register_file,
        dict(
            start="2026-01-01",
            end_inclusive="2026-11-27",
            native_revision="2025-12-27, rev 1",
            basis="Post-save historical check proposed after inspecting the native list. The three native 2026 trades are known; no independent blind validation claim, no parameter changes. Append only confirmed REST daily bars subsequent to exchange archive. Same size, costs and controls as ETH comparisons. Incomplete 2026.",
            kraken_rest=sha(kr / "recent.json"),
            kraken_archive=sha(kr / "ETHUSD_1440.csv"),
            vt=sha(DATA / "GLOBAL.csv"),
        ),
    )


def main(out):
    register(out)
    tv = ROOT / "tradingview-revision"
    file = tv / "eth-after-private.json"
    exp = read(file)
    kr = ROOT / "multiasset/eth-kraken-02"
    with (kr / "ETHUSD_1440.csv").open() as fp:
        marks = {
            datetime.fromtimestamp(int(row[0]), timezone.utc).date(): float(row[4])
            for row in csv.reader(fp)
        }
    last = max(marks)
    start = date(2026, 1, 1)
    end = date(2026, 11, 27)
    for row in read(kr / "recent.json")["result"]["XETHZUSD"]:
        d = datetime.fromtimestamp(row[0], timezone.utc).date()
        if last < d <= end:
            marks[d] = float(row[4])
    days = Market.days(start, end)
    dd = sorted(marks)
    eth = Series(dd, np.array([marks[d] for d in dd]))
    vt = load_series(DATA / "GLOBAL.csv", end)
    orders = {
        date.fromisoformat(d): (side, px)
        for en, ep, ex, xp in exp["trades"]
        for d, px, side in [(en, ep, "buy"), (ex, xp, "sell")]
    }
    protocol = read(out.parent / "MULTI-02/core/prereg.json")["protocol"]
    rows = []
    for case in ("native", "base", "stress"):
        tariff = protocol["fees"].get(case, {}).get("ETH", [10, 0])
        f = tariff[0] / 10000
        for dep in (0, 500):
            cash = 10000.0
            held = False
            fees = exposure = 0.0
            nav = []
            flows = []
            count = 0
            for d in days:
                flow = dep if d > start and d.day == 1 else 0
                flows.append(flow)
                cash += flow
                if d in orders:
                    side, px = orders[d]
                    if side == "buy":
                        assert not held and cash >= px * (1 + f)
                        held = True
                        cash -= px * (1 + f)
                    else:
                        assert held
                        held = False
                        cash += px * (1 - f)
                    fees += px * f
                    count += 1
                m = held * marks[d]
                nav.append(cash + m * (1 - f))
                exposure += m / (cash + m)

            def pac(s, trf):
                return public_account(
                    simulate(s, np.ones(len(s.dates)), start, end, trf, 10000, dep),
                    start,
                    end,
                    dep,
                )

            a = public_account(
                metrics(days, nav, flows, count, fees, 0.0, exposure), start, end, dep
            )
            rows.append(
                dict(
                    profile=case,
                    monthly=dep,
                    **compare(
                        a,
                        pac(eth, tariff),
                        pac(
                            vt,
                            protocol["fees"]["base" if case == "native" else case][
                                "GLOBAL"
                            ],
                        ),
                        None,
                    ),
                )
            )
    save(out / "eth-post-salvataggio.json", dict(sample=exp["sample"], cases=rows))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
