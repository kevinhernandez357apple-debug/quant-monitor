"""Direct H1→native quotes, USD-funded foreign balances, and a cash ETC sensitivity."""

from bisect import bisect_left
import csv
from datetime import datetime, timezone
import gzip
import json
from math import floor
from zoneinfo import ZoneInfo
from .independent_inputs import OUT, STOP, STORE, check, normalized, sha
from .independent_run import COMMON, PRIVATE, write
from .independent_wallet import DAY, Draw, date, signals


def fx_quotes(a):
    raw = "USDJPY" if a == "JPYUSD" else a
    folder = STORE / "forex/fx-h1"
    path = folder / (raw + ".csv.gz")
    check(
        path,
        json.loads((folder / "fx-manifest.json").read_bytes())["pairs"][raw][
            "csv_gz_sha256"
        ],
    )
    data = {}
    ber = ZoneInfo("Europe/Berlin")
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f):
            t = datetime.fromisoformat(r["time"])
            hour = t.astimezone(ber)
            d = hour.date()
            if hour.hour != 16 or d.weekday() > 4 or d > STOP or d < date(2009, 1, 1):
                continue
            lag = (datetime.fromisoformat(r["first_tick_utc"]) - t).total_seconds()
            if not 0 <= lag <= 60 or int(r["ticks"]) < 2 or int(r["minutes_rejected"]):
                continue
            bid, ask = float(r["bid_open"]), float(r["ask_open"])
            if not 0 < bid <= ask:
                raise ValueError("bad quote")
            data[d] = (1 / ask, 1 / bid) if a == "JPYUSD" else (bid, ask)
    normalized_path = STORE / "multi03/venues/HISTDATA" / (a + ".quotes.csv")
    with normalized_path.open() as f:
        old = {
            date.fromisoformat(r["date"]): (float(r["bid"]), float(r["ask"]))
            for r in csv.DictReader(f)
            if r["date"] >= "2009-01-01"
        }
    if data.keys() != old.keys():
        raise ValueError("date mismatch")
    delta = max(abs(x - y) for d in old for x, y in zip(old[d], data[d]))
    return data, dict(
        sha256=sha(path),
        rows=len(data),
        first=str(min(data)),
        last=str(max(data)),
        vs_prior_max_price_error=delta,
    )


def gold_quotes(fx):
    path = STORE / "multi03/source-blobs/gold-xetr-daily.raw"
    check(path, json.loads(path.with_suffix(".json").read_bytes())["sha256"])
    s = json.loads(path.read_bytes())["chart"]["result"][0]
    if (s["meta"]["symbol"], s["meta"]["currency"]) != ("4GLD.DE", "EUR"):
        raise ValueError("wrong market")
    q = s["indicators"]["quote"][0]
    out = {}
    inside = skipped = 0
    for idx, t in enumerate(s["timestamp"]):
        day = datetime.fromtimestamp(t, timezone.utc).date()
        c = q["close"][idx]
        if (
            c
            and min(fx) <= day <= max(fx)
            and q["volume"][idx]
            and q["volume"][idx] > 0
        ):
            inside += 1
            if day in fx:
                out[day] = tuple(c * rate for rate in fx[day])
            else:
                skipped += 1
    return out, dict(
        market_sha256=sha(path),
        positive_volume_dates_in_fx_coverage=inside,
        excluded_missing_same_day_fx=skipped,
        joint_days=len(out),
        start=str(min(out)),
        end=str(max(out)),
    )


def run_case(a, quotes, wdays, weights, start, end, tariff, dep):
    fx = a != "GOLD_ETC"
    fee = (
        (0.0 if tariff == "base" else 0.0001)
        if fx
        else (0.0008 if tariff == "base" else 0.0016)
    )
    flat = (
        (2.0 if tariff == "base" else 4.0) if fx else (4.0 if tariff == "base" else 8.0)
    )
    carry_rate = (0.0 if tariff == "base" else 0.02) if fx else 0.0036
    cash = 10000.0
    units = 0.0
    prev_nav = cash
    index = 1.0
    dd = Draw()
    reserved = fees = carry = 0.0
    prev_weight = None
    due = True
    orders = []
    flows = 10000.0
    last_bid = quotes[min(quotes)][0]
    day = start
    while day <= end:
        flow = dep if day > start and day.day == 1 else 0.0
        cash += flow
        flows += flow
        due = due or flow > 0
        charge = units * carry_rate / 365.25
        carry += charge * last_bid
        if fx:
            units -= charge
        else:
            reserved += charge * last_bid
        pay = min(reserved, cash)
        reserved -= pay
        cash -= pay
        if day in quotes:
            bid, ask = quotes[day]
            idx = bisect_left(wdays, day) - 1
            w = weights[idx]
            if idx < 0:
                raise ValueError("no prior signal")
            if due or w != prev_weight:
                held = units * bid
                delta = w * (cash + held - reserved - flat) - held
                price = ask * (1 + fee) if delta > 0 else bid * (1 - fee)
                qty = delta / (bid + w * (price - bid))
                qty = max(-units, min(qty, max(0.0, cash - flat) / price))
                if not fx:
                    qty = (1 if qty > 0 else -1) * floor(abs(qty))
                if abs(qty) * price > flat:
                    cash -= qty * price + flat
                    units += qty
                    fees += flat
                    if cash < -1e-6 or units < -1e-8:
                        raise ValueError("unfunded")
                    cash = max(0.0, cash)
                    units = max(0.0, units)
                    orders.append(
                        [
                            str(day),
                            str(wdays[idx]),
                            w,
                            qty,
                            price,
                            flat,
                            cash,
                            units,
                            reserved,
                        ]
                    )
                due = False
                prev_weight = w
            last_bid = bid
        nav = cash - reserved + max(0.0, units * last_bid * (1 - fee) - flat)
        index *= nav / (prev_nav + flow)
        prev_nav = nav
        dd.mark(index)
        day += DAY
    return dict(
        start=str(start),
        end=str(end),
        cagr=index ** (365.25 / ((end - start).days + 1)) - 1,
        dd=dd.max_dd,
        twr=index - 1,
        final=nav,
        fees_flat=fees,
        carry=carry,
        unpaid_custody=reserved,
        orders=len(orders),
        contributed=flows,
    ), orders


def main():
    sources = {}
    native = {}
    for a in ("EURUSD", "JPYUSD", "GBPUSD"):
        native[a], sources[a] = fx_quotes(a)
    native["GOLD_ETC"], sources["GOLD_ETC"] = gold_quotes(native["EURUSD"])
    results = []
    for asset, quotes in native.items():
        quoted = {d: ((b + s) / 2,) * 4 + (None,) for d, (b, s) in quotes.items()}
        for signal_name, bars in [
            ("prior_primary", normalized(asset)[0]),
            ("prior_quote_mid", quoted),
        ]:
            for rule in ["PAC", "MOM12", "MOM12:gate", "MOM12:strength"]:
                weights, _, warm = signals(bars, rule, False)
                for tariff in ["base", "stress"]:
                    for dep in (0, 500):
                        start, end = max(COMMON, warm), min(max(quotes), max(bars))
                        book, orders = run_case(
                            asset, quotes, list(bars), weights, start, end, tariff, dep
                        )
                        key = "_".join(
                            [
                                asset,
                                signal_name,
                                rule.replace(":", "-"),
                                tariff,
                                str(dep),
                            ]
                        )
                        fill_hash = write(
                            PRIVATE / "quotazioni" / (key + ".json.gz"), orders, True
                        )
                        results.append(
                            dict(
                                asset=asset,
                                signal=signal_name,
                                rule=rule,
                                tariff=tariff,
                                deposit=dep,
                                book=book,
                                fill_receipt=fill_hash,
                            )
                        )
    write(OUT / "FX-ETC.json.gz", results, True)
    write(
        OUT / "FX-ETC-fonti.json",
        dict(
            sources=sources,
            accounts=len(results),
            execution=[
                "day",
                "signal_day",
                "target",
                "units_change",
                "fill_price",
                "fixed_fee",
                "cash",
                "remaining_units",
                "unpaid_custody",
            ],
        ),
    )
    print("FX ETC", len(results), flush=True)


if __name__ == "__main__":
    main()
