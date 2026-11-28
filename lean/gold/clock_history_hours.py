"""Riscontro esplorativo dei tre lag H1 nei mesi gennaio/luglio dal 2010 al 2025."""
import argparse
from collections import Counter
from datetime import UTC, datetime
from calendar import monthrange
from pathlib import Path

import numpy as np

from .clock_transitions import DAY, HOUR, LAGS, digest, hourly, metrics, read, save
from .funding_check import ROOT


def read_reference(cache, key, hashes):
    sides=[]
    for s in ('bid','ask'):
        path=cache/'xauusd'/s/'m1'/f'xauusd_{s}_m1_{key}.csv'
        if digest(path)!=hashes[s]['sha256']:
            raise ValueError('CSV diverso dalla prima acquisizione')
        sides.append(np.loadtxt(path,delimiter=',',skiprows=1))
    bid,ask=sides
    times,b,a=np.intersect1d(bid[:,0],ask[:,0],return_indices=True)
    bid,ask=bid[b,1:],ask[a,1:]
    if len(bid)==0 or not np.all(times%60000==0):
        raise ValueError('Timestamp M1 non validi')
    flat=(np.ptp(bid,axis=1)==0) & (np.ptp(ask,axis=1)==0)
    carries=np.r_[True,(np.diff(bid[:,3])==0)&(np.diff(ask[:,3])==0)]
    keep=~(flat&carries)
    return hourly(zip(times[keep]/1000,(bid[keep,0]+ask[keep,0])/2,(bid[keep,3]+ask[keep,3])/2,strict=True),60)


def classify_day(history, ref, times):
    row=metrics([history[t] for t in times],[[ref[t+h*HOUR] for t in times] for h in LAGS])
    lag=row['lag']
    if row['hours']<8 or lag is None:
        return dict(hours=row['hours'],lag=None)
    corr=sorted([v['corr_log_body'] for v in row['metrics'].values()],reverse=True)
    return dict(hours=row['hours'],lag=lag if corr[0]>=.80 and corr[0]-corr[1]>=.25 else None,
                top_corr=corr[0],margin_corr=corr[0]-corr[1])


def main(out,gold):
    archive=read(out/'estensione.json')['observations']
    history_file=gold/'data/XAUUSD.npz'
    with np.load(history_file) as m:
        history=hourly(zip(m['time'],(m['bid_open']+m['ask_open'])/2,(m['bid_close']+m['ask_close'])/2,strict=True),HOUR)
    results={}
    daily={}
    for k,item in archive.items():
        dt=datetime.fromisoformat(k)
        y,m=dt.year,dt.month
        key=dt.strftime('%Y_%m')
        if not item['mirror_side_hashes']:
            results[key]=dict(available=False)
            continue
        ref=read_reference(gold/'archives/dukascopy-clock/source',key,item['mirror_side_hashes'])
        start=int(datetime(y,m,1,tzinfo=UTC).timestamp())
        end=start+DAY*monthrange(y,m)[1]
        votes=Counter()
        total=0
        for d in range(start,end,DAY):
            times=[t for t in range(d,d+DAY,HOUR) if t in history and all(t+h*HOUR in ref for h in LAGS)]
            row=classify_day(history,ref,times);total+=len(times)
            daily[datetime.fromtimestamp(d,UTC).date().isoformat()]=row
            if row['lag'] is not None:
                votes[row['lag']]+=1
        n=votes.total()
        top=votes.most_common(1)
        lag=top[0][0] if n>=10 and top and top[0][1]/n>=.9 else None
        results[key]=dict(available=True,common_hours=total,classified_days=n,votes=votes,lag=lag)
    save(out/'estensione-ore-giorni.json.gz',daily)
    save(out/'estensione-ore.json',dict(protocol_sha256=digest(out/'prereg-estensione-oraria.json'),
        implementation_sha256=digest(Path(__file__)),histdata_h1_sha256=digest(history_file),
        m1_evidence_sha256=digest(out/'estensione.json'),days_sha256=digest(out/'estensione-ore-giorni.json.gz'),months=results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--gold',type=Path,default=ROOT.parent)
    a=p.parse_args()
    main(a.out,a.gold)
