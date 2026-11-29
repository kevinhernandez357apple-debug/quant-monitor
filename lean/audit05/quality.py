"""Measure observed time-slot coverage and feed-dependent opening-range availability."""
from collections import Counter
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import csv,gzip,json
import numpy as np
from .venues import PUBLIC,STORE,DAY,FOUR
from .scalp import sessions,MS

def slot_stats(symbol):
    folder=STORE/('multiasset/eth-kraken-02' if symbol=='ETH' else 'tradingview-revision/rev2/market')
    csvpath=folder/(('ETH' if symbol=='ETH' else 'XBT')+'USD_60.csv')
    days={};hours={}
    with csvpath.open() as f:
        for row in csv.reader(f):
            if int(row[6])==0 or float(row[5])==0:continue
            t=int(row[0])
            for step,items in ((DAY,days),(FOUR,hours)):
                clock=t-t%step
                items.setdefault(clock,[]).append(t)
    scopes={}
    wallets=STORE/'audit05/wallets'
    for tf,items,step in [('D1',days,DAY),('H4',hours,FOUR)]:
        dates={k:v for k,v in items.items() if 1483228800<=k<=1790812799} # through 2026-09-30 UTC
        counts=Counter((v[0]-k)//3600 for k,v in dates.items())
        affected={}
        for rule in ('PAC','BREAK40x20','EMA16C2STRENGTH'):
            p=wallets/(f'Kraken-{symbol}-{tf}-long_common-base-0-{rule}.json.gz')
            fills=json.loads(gzip.decompress(p.read_bytes()))
            offsets=[(items[r[0]][0]-r[0])//3600 for r in fills if r[0] in items]
            affected[rule]={'orders':len(fills),'checked_with_H1':len(offsets),'first_quoted_hour_later_than_slot':sum(n>0 for n in offsets),'max_hours':max(offsets,default=0)}
        scopes[tf]={'hours_after_nominal_open':counts,'partial_H1_coverage':sum(len(v)<step//3600 for v in dates.values()),'slots_with_any_trade':len(dates),'candidate_fills':affected}
    return scopes

def study(venue,symbol):
    out={};ny=ZoneInfo('America/New_York')
    for day,q in sessions(venue,symbol):
        if (day+3)%7>=5:continue
        t=q['t'];openms=day*MS+14*3600000;idx=np.searchsorted(t,[openms,openms+300000,openms+3600000])
        sample=q[idx[0]:idx[2]]
        if len(sample)==0:continue
        valid=len(np.unique((t[idx[0]:idx[1]]-openms)//60000))==5
        spread=(sample['ask']-sample['bid'])*1e4/((sample['ask']+sample['bid'])*.5)
        clock=datetime.fromtimestamp(openms/1000,timezone.utc).astimezone(ny)
        out[day]=(valid,float(np.median(spread)),(int(np.diff(sample['t']).max()) if len(sample)>1 else None),clock.hour)
    return out


def main():
    data={}
    for symbol in ('EURUSD','XAUUSD'):
        a,b=(study(v,symbol) for v in ('HistData','Exness'))
        common=sorted(a.keys()&b.keys())
        instruments={}
        for venue,x in [('HistData',a),('Exness',b)]:
            g={}
            for hr in (9,10):
                group=[v for v in x.values() if v[3]==hr]
                g[str(hr)]=dict(observed=len(group),complete_range=sum(v[0] for v in group),median_daily_spread_bps=float(np.median([v[1] for v in group])),p95_largest_session_gap_s=float(np.percentile([v[2]/1000 for v in group if v[2] is not None],95)))
            instruments[venue]=g
        data[symbol]=dict(sessions_per_feed={k:len(v) for k,v in [('HistData',a),('Exness',b)]},utc_days_with_both=len(common),complete_first_five_minutes_on_both=sum(a[d][0] and b[d][0] for d in common),new_york_local_hour_for_14_utc=instruments)
    out=dict(crypto={s:slot_stats(s) for s in ('BTC','ETH')},intraday=data,method='Kraken OHLCVT timestamps denote slots. Opening trade time cannot be recovered within the first H1. A late first H1 provides a lower bound on the delay. HistData is fixed UTC-5 throughout the year. Exness source timestamps are UTC. The same 14:00 UTC window is 09:00 or 10:00 in New York as daylight saving changes.')
    (PUBLIC/'cronologia.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
