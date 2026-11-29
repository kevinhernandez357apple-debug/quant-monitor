"""Summarize observed UTC minutes and eligible execution quotes, preserving gaps."""
import json
import numpy as np
from .crypto_data import PRIVATE,PUBLIC,store


if __name__=='__main__':
    inputs=json.loads((PUBLIC/'qualita.json').read_bytes())
    checks=[]
    for s in inputs:
        if not s.get('minute_rows'):continue
        a=np.memmap(PRIVATE/s['path'],dtype='float64',mode='r').reshape(-1,24)
        gap=float(np.max((a[1:,2]-a[:-1,3])/1e6))
        checks.append(dict(venue=s['venue'],asset=s['asset'],date=s['date'],minutes=len(a),
                           largest_between_minute_prints_gap_seconds=gap,
                           largest_any_tick_gap_upper_seconds=max(60.,gap),
                           minute_closes_stale_over_10_seconds=int(np.sum(a[:,0]+60e6-a[:,3]>10e6)),
                           active_minutes_without_1s_fill=int(np.sum(a[:,12]==0)),
                           active_minutes_without_3s_fill=int(np.sum(a[:,18]==0))))
    store(PUBLIC/'copertura-minuti.json',checks)
