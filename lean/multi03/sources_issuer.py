"""Issuer-side daily QQQ NAV and distributions, plus dated market-midpoint checks."""

import csv
import json
from datetime import date, datetime
from statistics import median

from .sources import CUT, PUBLIC, ROOT, close_rows, dump, payload, save_bars


def read_mark(path):
    with path.open() as f:
        return {
            date.fromisoformat(r["date"]): float(r["close"]) for r in csv.DictReader(f)
        }


def qqq():
    base = "https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46090E103/"
    urls = {
        k: base + tail
        for k, tail in {
            "nav": "navs?idType=cusip&productType=ETF",
            "distributions": "distribution?idType=cusip&productType=ETF",
            "premium": "navs?idType=cusip&productType=ETF&variationType=premiumDiscounts",
        }.items()
    }
    rec = {k: json.loads(payload("qqq-invesco-" + k, u)) for k, u in urls.items()}
    nav = rec["nav"]
    dist = rec["distributions"]
    if (
        nav["cusip"] != dist["cusip"]
        or nav["cusip"] != "46090E103"
        or nav["currency"] != dist["currencyCode"]
        or nav["currency"] != "USD"
    ):
        raise ValueError("QQQ identity")
    prices = read_mark(ROOT / "venues/YAHOO_QUOTES/NASDAQ100.csv")
    native_tr = read_mark(ROOT / "data/NASDAQ100.csv")
    series = next(r for r in nav["lineChartData"] if r["type"] == "NAV")["data"]
    marks = {}
    skipped = 0
    for row in series:
        d = datetime.strptime(row["date"], "%m/%d/%Y").date()  # noqa: DTZ007 (published civil date)
        if d not in prices or d > CUT:
            skipped += 1
            continue
        if d in marks or float(row["value"]) <= 0:
            raise ValueError(d)
        marks[d] = float(row["value"])
    distributions = {}
    for row in dist["distributions"]:
        d = date.fromisoformat(row["exDate"])
        c = float(row["distributionAmountPerUnit"])
        if min(marks) <= d <= max(marks):
            if d not in marks:
                raise ValueError(("unpaired cash distribution", d))
            distributions[d] = distributions.get(d, 0.0) + c
    # Validate that the full dividend history is available. A ten-year price
    # series and a shorter distribution table cannot form a ten-year TR index.
    yahoo = {
        date.fromisoformat(r["day"]): r["amount"]
        for r in json.loads(
            (ROOT / "venues/YAHOO_QUOTES/NASDAQ100.events.json").read_text()
        )
        if r["event"] == "dividends"
    }
    uncovered = [
        x for x in yahoo if min(marks) <= x <= max(marks) and x not in distributions
    ]
    if uncovered:
        anchor = min(d for d in marks if d > max(uncovered))
    else:
        anchor = min(marks)
    vals = {}
    last = None
    v = 100.0
    for d, px in sorted(marks.items()):
        if d < anchor:
            continue
        if last is not None:
            v *= (px + distributions.get(d, 0)) / last
        vals[d] = v
        last = px
    a = save_bars(ROOT / "venues/INVESCO_NAV/NASDAQ100.csv", close_rows(vals))
    b = save_bars(ROOT / "venues/INVESCO_NAV_QUOTES/NASDAQ100.csv", close_rows(marks))
    chart = rec["premium"]["premiumDiscounts"]
    bidmid = {}
    for period in chart.values():
        for row in period:
            d = date.fromisoformat(row["effectiveDate"])
            value = row.get("bidAskMidpointPremiumDiscountPercentage")
            if d in marks and value is not None:
                mid = marks[d] * (1 + float(value) / 100)
                if d in bidmid and bidmid[d] != mid:
                    raise ValueError(d)
                bidmid[d] = mid
    comparisons = {}
    for name, x, y in (
        ("issuer_nav_vs_market_close", marks, prices),
        ("issuer_quote_mid_vs_market_close", bidmid, prices),
    ):
        xx = sorted(set(x) & set(y))
        diff = sorted(abs(x[d] / y[d] - 1) * 10000 for d in xx)
        comparisons[name] = {
            "n": len(diff),
            "first": str(xx[0]),
            "last": str(xx[-1]),
            "median_bps": median(diff),
            "p95_bps": diff[int(0.95 * (len(diff) - 1))],
        }
    overl = sorted(set(native_tr) & set(vals))
    first, last = overl[0], overl[-1]
    comparisons["total_return_vs_ETFIQ"] = {
        "first": str(first),
        "last": str(last),
        "issuer_nav_return": vals[last] / vals[first] - 1,
        "composite_market_return": native_tr[last] / native_tr[first] - 1,
    }
    summary = {
        "issuer": "Invesco",
        "cusip": nav["cusip"],
        "source_urls": urls,
        "nav": a,
        "nominal_nav": b,
        "charts_nonmarket_rows_dropped": skipped,
        "ex_dates": len(distributions),
        "unmatched_yahoo_ex_dates": len(uncovered),
        "last_unmatched_ex_date": str(max(uncovered)) if uncovered else None,
        "independent_of_ETFIQ_Tiingo": "Issuer fund valuation and distribution schedule. Fund NAV can differ from market prints, and the issued midpoint is not a firm quote. The actual-price check uses Yahoo market bars, with unknown upstream-vendor overlap.",
        "comparisons": comparisons,
        "distributions_max_abs_difference_per_share": max(
            abs(x - yahoo[d]) for d, x in distributions.items() if d in yahoo
        ),
    }
    dump(PUBLIC / "fonti-qqq-emittente.json", summary)
    print(a, comparisons)


if __name__ == "__main__":
    qqq()
