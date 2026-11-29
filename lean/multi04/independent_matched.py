"""Re-estimate each pre-registered risk match, before comparing with the primary schedule."""

from bisect import bisect_left
from math import floor
from statistics import stdev
import json
from .independent_inputs import OUT, ROOT, STOP, normalized, sha
from .independent_qqq import book, instruments
from .independent_run import COMMON, PRIVATE, write
from .independent_wallet import DAY, account, date, signals


def schedule(market):
    days = list(market)
    weights = [0.0] * len(days)
    native = {label: signals(market, label, False) for label in ("PAC", "MOM12:gate")}
    result = {}
    for year in range(days[0].year, days[-1].year + 1):
        from_day = date(year - 3, 1, 1)
        to_day = date(year, 1, 1) - DAY
        if from_day < native["MOM12:gate"][2]:
            continue
        begin = bisect_left(days, date(year, 1, 1))
        end = bisect_left(days, date(year + 1, 1, 1))
        if end <= begin + 1:
            continue
        risk = {}
        for label, (goals, regimes, _) in native.items():
            logs = []
            account(
                market,
                goals,
                regimes,
                from_day,
                to_day,
                fee=0.0003,
                flat=1.0,
                log_returns=logs,
                first_weight=1.0 if label == "PAC" else 0.0,
            )
            risk[label] = stdev(logs)
        target = floor(20 * min(1.0, risk["MOM12:gate"] / risk["PAC"])) / 20
        weights[begin:end] = [target] * (end - begin)
        result[str(year)] = dict(
            weight=target,
            risk=risk,
            training=[str(from_day), str(to_day)],
            decision=str(days[begin]),
            first_possible_fill=str(days[begin + 1]),
        )
    return weights, result


def main():
    data = normalized("NASDAQ100")[0]
    weights, years = schedule(data)
    primary = json.loads(
        (ROOT / "risultati/MULTI-04/lotto-b/pesi-qqq.json").read_bytes()
    )
    if set(primary) != set(years):
        raise ValueError("different schedule coverage")
    diff = {}
    for year, entry in years.items():
        cmp = primary[year]
        diff[year] = dict(
            weight_delta=entry["weight"] - cmp["weight"],
            max_daily_stdev_delta=max(
                abs(entry["risk"][key] - v) for key, v in cmp["risk"].items()
            ),
            dates_match=all(
                cmp[k] == entry[k]
                for k in ("training", "decision", "first_possible_fill")
            ),
        )
    bars, events, info = instruments()
    books = []
    for tariff in ["base", "stress"]:
        for dep in [0, 500]:
            for fill_at in ["open", "close"]:
                for int_shares in [False, True]:
                    summary, ledger = book(
                        bars,
                        events,
                        list(data),
                        weights,
                        COMMON,
                        STOP,
                        tariff,
                        dep,
                        fill_at,
                        int_shares,
                    )
                    key = "_".join(map(str, [tariff, dep, fill_at, int_shares]))
                    fp = write(PRIVATE / "matched" / (key + ".json.gz"), ledger, True)
                    books.append(
                        dict(
                            tariff=tariff,
                            deposit=dep,
                            fill=fill_at,
                            integer=int_shares,
                            book=summary,
                            fill_receipt=fp,
                        )
                    )
    write(
        OUT / "QQQ-rischio-abbinato.json",
        dict(
            parent_protocol_sha256=sha(
                ROOT / "risultati/MULTI-04/lotto-b/protocollo.json"
            ),
            schedule=years,
            verification=diff,
            execution=books,
            method="Independent primary-series signals, fees, daily training returns and annual weights. Issuer dividends and Yahoo market prints for execution.",
        ),
    )
    print(
        "Matched",
        len(years),
        len(books),
        max(x["max_daily_stdev_delta"] for x in diff.values()),
    )


if __name__ == "__main__":
    main()
