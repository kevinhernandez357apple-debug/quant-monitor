"""Controllo mirato di tutte le contraddizioni Exness su fonti distinte. I dati rimangono locali."""
from collections import Counter, defaultdict
from csv import DictReader
from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo
from zipfile import ZipFile

import numpy as np

from .qa_replay import DEFAULT, DTYPE, HOUR, epoch, converted_rows
from .replay import COST, consolidate, path, claim_evidence

REV='9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7'
MINUTE = 60_000
UTC = timezone.utc


def hour_dt(h):
    return datetime.fromtimestamp(h*3600, UTC)


def minute_ohlc(q):
    if not len(q): return {}
    groups = np.r_[0,np.flatnonzero(np.diff(q['ms']//MINUTE)!=0)+1]
    ends = np.r_[groups[1:]-1,len(q)-1]
    bs=[]
    for name in ('bid','ask'):
        v=q[name]
        bs.extend([v[groups], np.maximum.reduceat(v,groups), np.minimum.reduceat(v,groups),v[ends]])
    return {int(row[0]):tuple(int(round(x*1000)) for x in row[1:]) for row in zip(q['ms'][groups]//MINUTE,*bs)}


def clock_check(q, hist, h):
    hbars = minute_ohlc(hist)
    ebars = minute_ohlc(q)
    corr = {}
    for shift in (-60,0,60):
        # same set of one-minute differences for all lag candidates
        slots=[m for m in hbars if m-1 in hbars and all(m+k in ebars and m+k-1 in ebars for k in (-60,0,60))]
        def returns(table,k):
            return [(sum(table[m+k][i] for i in (3,7))-sum(table[m+k-1][i] for i in (3,7))) for m in slots]
        if len(slots)<30: return False
        corr[shift]=float(np.corrcoef(returns(hbars,0),returns(ebars,shift))[0,1])
    return bool(corr[0]>.70 and corr[0] - max(corr[-60],corr[60])>.20)


def histdata(hours, root):
    months=defaultdict(dict)
    for h in hours:
        dt=hour_dt(h)
        off=5-int(bool(dt.astimezone(ZoneInfo('Europe/London')).dst()))
        raw=hour_dt(h-off)
        months[raw.strftime('%Y%m')][raw.strftime('%Y%m%d %H').encode()]=h
    rows=defaultdict(list);digests={};inversions=Counter();bad_minutes=set()
    for m,mapping in months.items():
        name=f'DAT_ASCII_XAUUSD_T_{m}'
        files=[sub/(name+'.zip') for sub in (root.parent/'gold/archives',root.parent/'market-downloads')]
        file=next(p for p in files if p.exists())
        with file.open('rb') as f: digests[m]=hashlib.file_digest(f,'sha256').hexdigest()
        with ZipFile(file) as z,z.open(name+'.csv') as f:
            for line in f:
                h=mapping.get(line[:11])
                if h is None: continue
                dt,bid,ask,_=line.split(b','); bid,ask=float(bid),float(ask)
                t=h*HOUR+int(dt[11:13])*MINUTE+int(dt[13:15])*1000+int(dt[15:18])
                if bid<=0 or bid>ask or (rows[h] and rows[h][-1][0]>t):
                    inversions[h]+=1
                previous=rows[h][-1][0] if rows[h] else t
                if (bid<=0 or bid>ask or t < previous-1_000 or (t<previous and t//MINUTE!=previous//MINUTE)):
                    bad_minutes.update(range(min(t,previous)//MINUTE,max(t,previous)//MINUTE+1) if t<previous else [t//MINUTE])
                rows[h].append((t,bid,ask))
    return {h:np.array(sorted(rows[h],key=lambda x:x[0]),DTYPE) for h in hours},inversions,digests,bad_minutes


def mirror_minutes(hours,root):
    tree_path=root.parent/'gold/archives/dukascopy-clock'/('tree-'+REV+'.json')
    tree={r['path']:r['sha'] for r in json.loads(tree_path.read_text())['tree']}
    dst=root/'market'/'dukascopy-minute'
    dst.mkdir(exist_ok=True)
    months={hour_dt(h).strftime('%Y_%m') for h in hours}
    bars=defaultdict(dict);checksums={}
    for m in sorted(months):
        for name in ('bid','ask'):
            key=f'xauusd/{name}/m1/xauusd_{name}_m1_{m}.csv'
            if key not in tree:continue
            file=dst/Path(key).name
            if file.exists():raw=file.read_bytes()
            else:
                with urlopen('https://raw.githubusercontent.com/kevingtlin/Market-Data-Lab/'+REV+'/'+key,timeout=30) as r: raw=r.read()
            if hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()!=tree[key]:raise ValueError('Hash del mirror errato')
            if not file.exists():file.write_bytes(raw)
            checksums[m+'_'+name]=hashlib.sha256(raw).hexdigest()
            with file.open() as f:
                for row in DictReader(f):
                    t=int(row['timestamp'])
                    if t//HOUR not in hours: continue
                    if t%MINUTE: raise ValueError('Barra non allineata')
                    b=bars[t//MINUTE]
                    if name in b:raise ValueError('Barra duplicata')
                    b[name]=tuple(int(round(float(row[k])*1000)) for k in ('open','high','low','close'))
    return bars,checksums


class Window:
    def __init__(self,data):self.data=data
    def interval(self,a,b):
        return self.data[np.searchsorted(self.data['ms'],a):np.searchsorted(self.data['ms'],b)]


def main(private,public):
    study=private/'TELEGRAM-ANNALY-01'; marketplace=private/'market'
    signals=consolidate(json.loads((study/'signals.json').read_text()),json.loads((study/'duplicate-map.json').read_text()))
    lookup={s['id']:s for s in signals}
    labels=[c for c in json.loads((study/'price-claims.json').read_text()) if c['verdict']=='contradicted']
    claims=[];hours=set()
    for c in labels:
        s=lookup[c['parent_id']]; u=next(u for u in s['updates'] if u['id']==c['id'])
        hs=list(range(epoch(s['available'])//HOUR,epoch(u['published'])//HOUR+1))
        hours.update(hs);claims.append((s,u,hs))
    data,invalid,hhash,bad_minutes=histdata(hours,private)
    clock={h:clock_check(converted_rows(marketplace,(h-1)*HOUR,(h+2)*HOUR-1),data[h],h) for h in hours}
    bars,mhash=mirror_minutes(hours,private)
    concordant=matched=0
    hist_bars = {}
    for h,rows in data.items():
        for m,histbar in minute_ohlc(rows).items():
            hist_bars[m]=dict(bid=histbar[:4],ask=histbar[4:])
            mirror=bars.get(m,{})
            if 'ask' in mirror and 'bid' in mirror:
                matched+=1;concordant+=int(histbar==mirror['bid']+mirror['ask'])
    hv=Counter();mv=Counter();hb=Counter();matched_verdicts=Counter();eligible_ticks=0;confirmed_any=0
    for signal,u,hs in claims:
        if not all(clock[h] and h not in invalid for h in hs):
            hist='unverifiable_clock_or_nonmonotone'
        else:
            all_rows=np.concatenate([data[h] for h in hs]);start,until=epoch(signal['available']),epoch(u['published'])
            q=all_rows[(all_rows['ms']>=start)&(all_rows['ms']<=until)]
            eligible_ticks+=len(q)
            feed=Window(q);p=path(signal,feed,COST['base'])
            hist=claim_evidence(signal,p,u,feed,COST['base'])[0]
        hv[hist]+=1
        start=epoch(signal['available']);until=epoch(u['published'])
        target=.1*u['claim']['pips']
        zone=[(signal['low'],signal['high'])]
        zone.extend((o['low'],o['high']) for change in signal['updates'] if epoch(change['available'])<=until
                    for o in change['operations'] if o['kind']=='move_entry')
        span=range(start//MINUTE,until//MINUTE+1)
        def bound(table):
            window=[table.get(m,{}) for m in span]
            if not all('ask' in b and 'bid' in b for b in window):
                return 'missing_minutes'
            if signal['side']=='buy':
                max_pnl=max(b['bid'][1] for b in window)/1000-min(lo for lo,hi in zone)
            else:
                max_pnl=max(hi for lo,hi in zone)-min(b['ask'][2] for b in window)/1000
            return 'contradicted_by_optimistic_bound' if max_pnl+.001+1e-8<target else 'unresolved_at_one_minute'
        mver=bound(bars)
        hver=bound(hist_bars) if all(clock[h] for h in hs) and not bad_minutes.intersection(span) else 'clock_or_malformed'
        mv[mver]+=1
        hb[hver]+=1
        confirmed_any+=int(hist=='contradicted' or hver=='contradicted_by_optimistic_bound' or mver=='contradicted_by_optimistic_bound')
        matched_verdicts[hist+' / '+mver+' / '+hver]+=1
    result=dict(conditional_selection='All contradicted numerical assertions from the primary Exness replay only. No inference about rate of agreement for other assertions.',
         selected=len(claims),unique_hours=len(hours),clock_accepted_hours=sum(clock.values()),
         histdata_raw_order_or_crossing_affected_hours=len(invalid),histdata_ticks_counted_per_eligible_claim_window=eligible_ticks,
         histdata_verdicts=hv,histdata_optimistic_minute_bound=hb,dukascopy_mirror_minute_bound=mv,
         corroborated_on_any_secondary_check=confirmed_any,intersection=matched_verdicts,
         histdata_sha256=hhash,dukascopy_mirror_sha256=mhash,mirror_revision=REV,
         minute_parity=dict(common_minutes=matched,all_8_bid_ask_prices_equal=concordant),
         official_direct=dict(status='HTTP 429 on first relevant hourly BI5 via HTTPS and HTTP on datafeed.dukascopy.com. No new official hourly BI5 obtained. Remaining hourly downloads not requested after the rate-limit response.',official_tick_hours_obtained=0),
         method='Alternative tick replay from HistData with UK seasonal adjustment, explicit clock and malformed-data gates. Minute bars come from independent download of a non-official Dukascopy mirror. Bounds use complete rounded minutes and the best entry-zone edge. Same underlying quotes may appear in HistData and the mirror, so the latter are not two further independences.')
    (public/'audit'/'venue-check.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('intersection','histdata_sha256','dukascopy_mirror_sha256')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('public',type=Path);p.add_argument('--private',type=Path,default=DEFAULT)
    opt=p.parse_args();main(opt.private,opt.public)
