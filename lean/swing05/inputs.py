"""Build UTC spot trading bars from frozen public exchange data."""
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
import csv
import hashlib
import json

import numpy as np

from lean.multi04.independent_inputs import kraken

STORE = Path.home() / ".local/share/quant-monitor"
OUT = Path(__file__).resolve().parents[2] / "risultati/SWING-05"
DAY = 86400
EPOCH = date(1970,1,1)

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def utc_day(timestamp):
    return datetime.fromtimestamp(int(timestamp),timezone.utc).date()

def hourly_file(asset):
    if asset == "BTC":
        return STORE / "tradingview-revision/rev2/market/XBTUSD_60.csv"
    return STORE / "multiasset/eth-kraken-02/ETHUSD_60.csv"

def load_market(asset, timeframe):
    if timeframe == "D1":
        daily, _, evidence = kraken(asset)
        data = [[(d-EPOCH).days*DAY, *values] for d, values in daily.items()]
        return np.asarray(data), evidence["inputs"]
    source = hourly_file(asset)
    groups = {}
    last = -1
    with source.open() as f:
        for line in csv.reader(f):
            timestamp = int(line[0])
            if float(line[5]) <= 0 or int(line[6]) <= 0:
                continue
            if timestamp <= last or timestamp % 3600:
                raise ValueError("Non-monotone hourly archive")
            last = timestamp
            opening, high, low, close, volume = map(float,line[1:6])
            if not (0 < low <= min(opening,close) <= max(opening,close) <= high):
                raise ValueError("OHLC inconsistency")
            key = timestamp // 14400 * 14400
            if key not in groups:
                groups[key] = [key,opening,high,low,close,volume]
            else:
                g = groups[key]
                g[2],g[3],g[4],g[5] = max(g[2],high),min(g[3],low),close,g[5]+volume
    return np.asarray(list(groups.values())), {source.name:digest(source)}
