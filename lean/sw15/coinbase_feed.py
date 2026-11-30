"""Acquire public candles into a local cache. Results contain derived statistics only."""
import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

CACHE = Path(os.environ.get('QM_SW15_CACHE', Path.home()/'.local/share/quant-monitor/sw15'))
SESSION = requests.Session()

def epoch(s):
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())

def candles(asset, step, first, end):
    rows = {}
    folder = CACHE / 'coinbase'
    folder.mkdir(parents=True, exist_ok=True)
    for start in range(first, end, 285*step):
        stop = min(end, start+285*step)
        path = folder/f'{asset}-{step}-{start}-{stop}.json'
        if not path.exists():
            url = f'https://api.exchange.coinbase.com/products/{asset}-USD/candles'
            for attempt in range(4):
                try:
                    response = SESSION.get(url, params={'granularity':step,'start':start,'end':stop},timeout=20)
                    response.raise_for_status()
                    payload=response.content
                    if not isinstance(json.loads(payload),list):
                        raise ValueError('Unexpected Coinbase response')
                    tmp=path.with_suffix('.tmp')
                    tmp.write_bytes(payload)
                    tmp.replace(path)
                    break
                except (requests.RequestException, ValueError):
                    if attempt==3:
                        raise
                    time.sleep(2**attempt)
            time.sleep(.13)
        for t, low, high, op, close, volume in json.loads(path.read_bytes()):
            if start<=t<stop:
                assert t%step==0 and 0<low<=min(op,close)<=max(op,close)<=high and volume>=0
                rows[t]=(t,op,high,low,close,volume)
    return rows

if __name__=='__main__':
    for asset, step in [('ETH',3600),('BTC',86400)]:
        rows=candles(asset,step,epoch('2018-12-01'),epoch('2026-01-01'))
        print(asset,len(rows),flush=True)
