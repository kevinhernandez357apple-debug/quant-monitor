"""Recheck coverage for the final open BTC leg without overwriting the historical feed."""

from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
import os, shutil
import numpy as np
from lean.tradex_audit.independent import digest, read_market
from lean.tradex03.independent_run import dump
from lean.tradex03.independent_quotes import QuoteBook
from .replay import PRIVATE, PUB
from .evidence import stamp


def main():
    folder = PRIVATE / "extended-btc"
    folder.mkdir(mode=0o700, exist_ok=True)
    cutoff = datetime.now(timezone.utc)
    bound = int(cutoff.timestamp() * 1000)
    report = {}
    for date in ("2026-11-28", "2026-11-29"):
        name = "Exness_BTCUSD_" + date.replace("-", "_") + ".zip"
        url = (
            "https://ticks.ex2archive.com/ticks/BTCUSD/"
            + date.replace("-", "/")
            + "/"
            + name
        )
        dest = folder / name
        part = dest.with_suffix(".part")
        try:
            with urlopen(url, timeout=20) as src, part.open("wb") as f:
                shutil.copyfileobj(src, f)
            part.replace(dest)
            blob = digest(dest)
            stable = folder / "archive" / blob / name
            stable.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not stable.exists():
                os.link(dest, stable)
            report[date] = dict(url=url, file_sha256=blob, status=200)
        except HTTPError as e:
            report[date] = dict(url=url, status=e.code)
            part.unlink(missing_ok=True)
        except (URLError, TimeoutError) as e:
            report[date] = dict(url=url, status=type(e).__name__)
            part.unlink(missing_ok=True)
    fresh_dates = {date for date, r in report.items() if r["status"] == 200}
    current, _ = read_market("BTCUSD", fresh_dates, folder, "exness")
    current = current[current["ms"] <= bound]
    initial = QuoteBook().raw["BTCUSD"]
    last = int(initial["ms"][-1])
    bridge = current[current["ms"] > last]
    start = int(datetime.fromisoformat("2026-11-28T00:00:00+00:00").timestamp() * 1000)
    parent_rows = initial[initial["ms"] >= start]
    common = current[(current["ms"] >= start) & (current["ms"] <= last)]
    # Independent cache and original daily CSV preserve the stable order of tied quotes.
    prefix = bool(
        len(common) == len(parent_rows)
        and all(np.array_equal(common[c], parent_rows[c]) for c in ("ms", "bid", "ask"))
    )
    r = dict(
        as_of_utc=cutoff.isoformat(),
        raw_archive=report,
        prefix_identical=prefix,
        historical_end=stamp(last),
        new_end=stamp(int(current["ms"][-1])) if len(current) else None,
        ticks_after_original_end=len(bridge),
        first_gap_to_original_ms=int(bridge["ms"][0]) - last if len(bridge) else None,
        publications_checked_scenario="e4h24-managed, corrected 03 conditions",
    )
    if not len(bridge):
        r["status"] = "no_additional_quote_found"
    elif not prefix or int(bridge["ms"][0]) - last > 60000:
        r["status"] = "unable_to_link_continuously"
    else:
        r["status"] = "new_contiguous_quotes_need_full_resolution"
    dump(PUB / "cutoff.json", r)


if __name__ == "__main__":
    main()
