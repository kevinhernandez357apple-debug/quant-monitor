"""Public spot book acquisition, receipts and private source cache. No account API calls."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta,timezone
from hashlib import file_digest,sha256
from pathlib import Path
from urllib.request import urlopen
import gzip
import json
import os
import shutil
import sys
from threading import Lock
import time
import zipfile

ROOT=Path(__file__).resolve().parents[2]
PUBLIC=ROOT/'risultati/CICLO-08/CRYPTO'
PRIVATE=Path.home()/'.local/share/quant-monitor/ciclo08/crypto'
SPEC=json.loads((PUBLIC/'protocollo.json').read_bytes())
ASSETS=('BTC','ETH')
DAY=86400
COMPRESSED_BUDGET=15*(1<<30)
BUDGET_LOCK=Lock()
RESERVED={}


def reserve(path, expected):
    # Account for both simultaneous transfers before writing large external files.
    with BUDGET_LOCK:
        on_disk=sum(p.stat().st_size for p in PRIVATE.iterdir()
                    if p.is_file() and p.name.endswith(('.zip','.csv.gz')))
        promised=sum(v for name,v in RESERVED.items() if name!=str(path))
        if on_disk+promised+expected>COMPRESSED_BUDGET:
            raise ValueError('Private compressed cache budget reached')
        RESERVED[str(path)]=expected



def digest(p):
    with p.open('rb') as source:return file_digest(source,'sha256').hexdigest()


def store(path,data):
    blob=(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n').encode()
    if path.suffix=='.gz':blob=gzip.compress(blob,mtime=0)
    temp=path.with_name(path.name+'.partial');temp.write_bytes(blob);temp.replace(path)


def windows():
    return [(date.fromisoformat(a),date.fromisoformat(b)) for a,b in SPEC['windows']]


def work():
    out=[]
    for start,end in windows():
        for offset in range(-1,(end-start).days+2):
            d=start+timedelta(days=offset)
            for a in ASSETS:out.append(('Bybit',a,d))
    for y,m in [(2025,m) for m in range(1,13)]+[(2026,2)]:
        for a in ASSETS:out.append(('Kraken',a,date(y,m,1)))
    return out


def acquire(item):
    venue,asset,d=item
    if venue=='Bybit':
        symbol=asset+'USDT';name=f'{d}_{symbol}_ob200.data.zip'
        url=f'https://quote-saver.bycsi.com/orderbook/spot/{symbol}/{name}'
    else:
        symbol=('XBT' if asset=='BTC' else asset)+'-USD';name=f'{d}_{symbol}.csv.gz'
        url=f'https://datasets.tardis.dev/v1/kraken/quotes/{d:%Y/%m/%d}/{symbol}.csv.gz'
    dest=PRIVATE/name;proof=dest.with_name(name+'.json')
    if proof.exists() and dest.exists():return json.loads(proof.read_bytes())
    temp=dest.with_name(name+'.partial')
    for attempt in range(3):
        try:
            with urlopen(url,timeout=55) as response,temp.open('wb') as out:
                if response.status!=200:raise ValueError(f'Incomplete response {response.status}')
                size=response.headers.get('Content-Length')
                estimate=int(size) if size else 1024*1024
                reserve(dest,estimate)
                while chunk:=response.read(1024*1024):
                    if out.tell()+len(chunk)>estimate:
                        estimate=max(2*estimate,out.tell()+len(chunk))
                        reserve(dest,estimate)
                    out.write(chunk)
            if size and temp.stat().st_size!=int(size):raise ValueError('Truncation')
            if venue=='Bybit':
                with zipfile.ZipFile(temp) as z:
                    if z.namelist()!=[name[:-4]]:raise ValueError('Unexpected zip member')
            else:
                with gzip.open(temp) as z:
                    if b'ask_amount' not in z.readline():raise ValueError('Unexpected quote schema')
            with BUDGET_LOCK:
                temp.replace(dest)
                RESERVED.pop(str(dest),None)
            break
        except (OSError,ValueError,zipfile.BadZipFile) as exc:
            temp.unlink(missing_ok=True)
            with BUDGET_LOCK:RESERVED.pop(str(dest),None)
            if attempt==2:return dict(venue=venue,asset=asset,date=str(d),url=url,error=str(exc))
            time.sleep(1+attempt)
    rec=dict(venue=venue,asset=asset,date=str(d),url=url,name=name,bytes=dest.stat().st_size,sha256=digest(dest))
    store(proof,rec);print(venue,asset,d,rec['bytes'],flush=True);return rec


def main():
    PRIVATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    # Two transfers, no look at strategy or results.
    with ThreadPoolExecutor(2) as pool:
        rows=list(pool.map(acquire,work()))
    if sum(x.get('bytes',0) for x in rows)>15*(1<<30):raise ValueError('Acquisition exceeded private compressed budget')
    manifest=PUBLIC/'fonti.json'
    if manifest.exists():
        prior=json.loads(manifest.read_bytes())
        if prior!=rows:raise ValueError('Inputs differ from frozen public receipts')
    else:store(manifest,rows)


if __name__=='__main__':
    main()
