"""Read the original exchange responses and build native bars without primary data loaders."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

REPO = Path(__file__).resolve().parents[2]
PUBLIC = REPO / "risultati/AUDIT-05"
STORE = Path.home() / ".local/share/quant-monitor"
CACHE = STORE / "audit05" / "bitstamp"
FOUR = 14400
DAY = 86400
END = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
START = {"BTC": 1312156800, "ETH": 1501545600}


def iso(stamp):
    return datetime.fromtimestamp(int(stamp), timezone.utc).isoformat()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bar(t, values, v):
    o, h, l, c = map(float, values)
    if min(o, c) < l or max(o, c) > h or l <= 0 or v <= 0 or not all(map(math.isfinite,(o,h,l,c,v))):
        raise ValueError(f"Invalid OHLCV at {t}")
    return (int(t), o, h, l, c, v)


def download(url):
    for attempt in range(4):
        try:
            with urlopen(url, timeout=18) as response:
                return response.read()
        except OSError as exc:
            if attempt == 3 or isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(2 ** attempt)


def bitstamp(asset, acquire=False):
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = []
    files = []
    zero = 0
    for left in range(START[asset], END, 1000 * FOUR):
        right = min(left + 999 * FOUR, END - FOUR)
        limit = (right - left) // FOUR + 1
        url = f"https://www.bitstamp.net/api/v2/ohlc/{asset.lower()}usd/?step={FOUR}&limit={limit}&start={left}&end={right}"
        path = CACHE / f"{asset}-{left}.json.gz"
        if not path.exists():
            if not acquire:
                raise FileNotFoundError(path)
            raw = download(url)
            json.loads(raw)["data"]["ohlc"]
            temp = path.with_suffix(".tmp")
            temp.write_bytes(gzip.compress(raw, mtime=0))
            temp.replace(path)
        raw = gzip.decompress(path.read_bytes())
        reply = json.loads(raw)["data"]
        if reply['pair'].lower().replace('/','') != asset.lower()+'usd':
            raise ValueError(reply['pair'])
        for entry in reply["ohlc"]:
            stamp, v = int(entry["timestamp"]), float(entry["volume"])
            if not (left <= stamp <= right) or stamp % FOUR:
                raise ValueError((asset, stamp, left, right))
            if v == 0:
                zero += 1
                continue
            data.append(bar(stamp,(entry[k] for k in ('open','high','low','close')),v))
        files.append(dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),rows=len(reply['ohlc'])))
    return data,dict(files=files,zero_volume_rows=zero)


def aggregate(rows, step):
    result = []
    for t, o, h, l, c, v in rows:
        slot = t - t % step
        if result and slot==result[-1][0]:
            z=result[-1]
            z[2],z[3],z[4],z[5]=max(z[2],h),min(z[3],l),c,z[5]+v
        else:
            result.append([slot,o,h,l,c,v])
    return [tuple(r) for r in result]


def kraken(asset):
    directory = STORE / ("tradingview-revision/rev2/market" if asset=="BTC" else "multiasset/eth-kraken-02")
    pair = "XBTUSD" if asset=="BTC" else "ETHUSD"
    archive = directory/(pair+"_60.csv")
    daily = directory/(pair+"_1440.csv")
    recent = directory/("XBTUSD_1440_recent.json" if asset=="BTC" else "recent.json")
    buckets = []
    for path,step in ((archive,3600),(daily,DAY)):
        sorted_rows = []
        with path.open() as f:
            for r in csv.reader(f):
                stamp, v = int(r[0]),float(r[5])
                if stamp%step:raise ValueError('Kraken slot')
                if stamp>=END or v==0 or int(r[6])==0:continue
                sorted_rows.append(bar(stamp,r[1:5],v))
        buckets.append(sorted_rows)
    h, d = buckets
    max_stamp=d[-1][0]
    recent_data=json.loads(recent.read_text())['result']
    pair_key=next(k for k in recent_data if k!='last')
    live={int(r[0]):bar(r[0],r[1:5],float(r[6])) for r in recent_data[pair_key]
          if max_stamp<int(r[0])<END and int(r[7])>0 and float(r[6])>0}
    return ({'H4':aggregate(h,FOUR),'D1':d+list(live.values())},
            dict(archive_sha256={p.name:sha(p) for p in (archive,daily,recent)},positive_hours=len(h)))


def profile(rows, step):
    times=[r[0] for r in rows]
    if times!=sorted(set(times)):raise ValueError("Duplicate or out of order")
    holes=[(b-a)//step-1 for a,b in zip(times,times[1:]) if b-a>step]
    return dict(rows=len(rows),first=iso(times[0]),last=iso(times[-1]),gap_count=len(holes),absent_slots=sum(holes),max_absent_slots=max(holes,default=0))


def run():
    receipt={}
    for asset in ('BTC','ETH'):
        b,binfo=bitstamp(asset,True)
        k,kinfo=kraken(asset)
        bk={'D1':aggregate(b,DAY),'H4':b}
        comp={}
        for tf,step in [('D1',DAY),('H4',FOUR)]:
            other={r[0]:r for r in bk[tf]}
            pairs=[(r,other[r[0]]) for r in k[tf] if r[0] in other]
            diffs=sorted(abs(a[4]/c[4]-1) for a,c in pairs)
            comp[tf]=dict(overlap=len(diffs),first=iso(pairs[0][0][0]),last=iso(pairs[-1][0][0]),first_venue=profile(k[tf],step),second_venue=profile(bk[tf],step),median_abs_close_difference_bps=1e4*diffs[len(diffs)//2],p99_abs_close_difference_bps=1e4*diffs[int(.99*len(diffs))])
        receipt[asset]=dict(kraken=kinfo,bitstamp=binfo,checks=comp)
    (PUBLIC/'fonti.json').write_text(json.dumps(dict(acquired=datetime.now(timezone.utc).isoformat(),venues=receipt),indent=2)+'\n')

if __name__=='__main__':run()
