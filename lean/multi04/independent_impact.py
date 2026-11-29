"""An explicit, uncalibrated execution-cost stress at fixed prior-volume participation."""

from .independent_inputs import OUT, bitstamp, kraken
from .independent_run import COMMON, PRIVATE, write
from .independent_wallet import CHILDREN, PARENTS, account, date, signals


def main():
    results = []
    for asset in ("ETH", "BTC"):
        feeds = {"BITSTAMP": bitstamp(asset)[0], "KRAKEN": kraken(asset)[0]}
        labels = (
            ["PAC", "EMA16", "EMA16:strength"]
            if asset == "BTC"
            else ["PAC", "EMA16-confirm2", "EMA16-confirm2:strength"]
        )
        keys = [
            p + ((":" + s) if s else "")
            for p in PARENTS[asset]
            for s in ("", *CHILDREN)
        ]
        common = max(
            COMMON,
            *(signals(data, rule)[2] for data in feeds.values() for rule in keys),
        )
        for venue, data in feeds.items():
            periods = [(common, max(data))]
            if asset == "BTC" and venue == "BITSTAMP":
                periods.append((date(2012, 11, 28), date(2016, 7, 8)))
            for rule in labels:
                target, regimes, warm = signals(data, rule)
                for start, end in periods:
                    if start < warm:
                        continue
                    for tariff, fee in [("base", 0.0085), ("stress", 0.0125)]:
                        for dep in [0, 500]:
                            book, orders = account(
                                data,
                                target,
                                regimes,
                                start,
                                end,
                                fee=fee,
                                deposit=dep,
                                cap=0.01,
                                impact_bps=20.0,
                                capture=True,
                            )
                            key = "_".join(
                                map(
                                    str,
                                    [
                                        venue,
                                        asset,
                                        rule.replace(":", "-"),
                                        start,
                                        end,
                                        tariff,
                                        dep,
                                    ],
                                )
                            )
                            receipt = write(
                                PRIVATE / "impact" / (key + ".json.gz"), orders, True
                            )
                            results.append(
                                dict(
                                    asset=asset,
                                    venue=venue,
                                    rule=rule,
                                    tariff=tariff,
                                    deposit=dep,
                                    book=book,
                                    fill_receipt=receipt,
                                )
                            )
    write(OUT / "impatto.json.gz", results, True)
    print("Impact accounts", len(results))


if __name__ == "__main__":
    main()
