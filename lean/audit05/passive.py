"""Independent passive CFD and VT controls on the main/common and secondary audit periods."""
from datetime import datetime,date,timedelta,timezone,time
from collections import defaultdict
from functools import lru_cache
from zoneinfo import ZoneInfo
import gzip,json,csv,zipfile
from math import floor
import numpy as np
from .venues import STORE,PUBLIC,REPO,sha
from .swing import Drawdown
from .reconcile import get

EPOCH=date(1970,1,1);DAY=timedelta(days=1)
FUND=dict(XAUUSD={'base':(.05,.05,0.,.05),'stress':(.20,.10,0.,.08)},
          EURUSD={'base':(.00001,0.,.000035,.04),'stress':(.00004,0.,.00007,.10)})

@lru_cache(maxsize=2)
def source(asset):
    out=defaultdict(list)
    if asset=='XAUUSD':
        with np.load(STORE/'gold/data/XAUUSD.npz') as q:
            all_rows=zip(*(q[k] for k in ('first_tick_utc','bid_open','ask_open','bid_close','ask_close','bid_low','bid_high')))
            for t,*v in all_rows:
                if t>=1230768000:out[EPOCH+timedelta(days=int(t//86400))].append(tuple(map(float,(t,*v))))
    else:
        with gzip.open(STORE/'forex/fx-h1/EURUSD.csv.gz','rt') as f:
            for r in csv.DictReader(f):
                if r['time']<'2009-01-01':continue
                t=datetime.fromisoformat(r['first_tick_utc']).timestamp()
                out[date.fromisoformat(r['time'][:10])].append((t,*[float(r[k]) for k in ('bid_open','ask_open','bid_close','ask_close','bid_low','bid_high')]))
    return out


def book(asset,left,right,tariff,dep,breaches=None):
    rows=source(asset)
    spread,fee,prop,rate=FUND[asset][tariff];lot=1 if asset=='XAUUSD' else 1000
    cash=nav=supply=10000.;q=0;rebalance=True;ret=Drawdown();gross=0.;orders=0;calls=0;lo_tests=0
    last_mark=last_bid=None;prev=0.
    sellpx=lambda v:(v-spread)*(1.-prop)-fee
    for offset in range((right-left).days+1):
        d=left+timedelta(days=offset)
        if offset and d.day==1 and dep:
            supply+=dep/(nav/supply);cash+=dep;rebalance=True
        cutoff=datetime.combine(d,time(17),ZoneInfo('America/New_York')).timestamp()
        n=3 if d.weekday()==2 else int(d.weekday()<5)
        # Stable ordering: settlement at the nominal cutoff precedes a quote with identical timestamp.
        timeline=[(t,1,(ob,oa,bc,ac,lo,hi)) for t,ob,oa,bc,ac,lo,hi in rows.get(d,[])]
        if n:timeline.append((cutoff,0,None))
        for t,kind,row in sorted(timeline):
            if kind==0:
                if last_mark is not None:
                    bill=q*rate*last_mark*n/365;gross+=bill;cash-=bill
                continue
            ob,oa,bc,ac,lo,hi=row
            if rebalance:
                buy=oa+spread;sz=max(0,floor(cash/((buy*(1+prop)+fee)*lot))*lot)
                if sz:
                    cash-=sz*buy+sz*(fee+prop*buy);q+=sz;orders+=1
                rebalance=False
            if q and cash+q*sellpx(ob)<=.025*q*ob:
                cash+=q*sellpx(ob);q=0;orders+=1;calls+=1
            if q and cash+q*sellpx(lo)<=.025*q*lo:
                lo_tests+=1
                if breaches is not None:
                    breaches.append((int(t),cash,q))
            last_mark=(bc+ac)/2;last_bid=bc
        nav=cash+(q*sellpx(last_bid) if q else 0.);ret.observe(nav/supply)
    return dict(final=nav,twr=nav/supply-1,dd=ret.drop,carry=gross,orders=orders,margin_calls=calls,subhour_low_breaches_missed_by_open_checks=lo_tests)


@lru_cache(maxsize=1)
def vt_input():
    with (STORE/'multi03/data/GLOBAL.csv').open() as f:
        return {date.fromisoformat(r['date']):float(r['close']) for r in csv.DictReader(f)}


def vt(left,right,tariff,dep):
    source_data=vt_input();frac,flat=(.0003,1.) if tariff=='base' else (.0006,2.)
    cash=nav=supply=10000.;shares=0.;pending=True;ret=Drawdown()
    for i in range((right-left).days+1):
        day=left+timedelta(days=i)
        if i and day.day==1 and dep:
            supply+=dep/(nav/supply);cash+=dep;pending=True
        if day in source_data:
            px=source_data[day]
            if pending:
                value=max(0.,cash-flat)/(1+frac)
                if value>flat:shares+=value/px;cash=0.
                pending=False
        nav=cash+(max(0,shares*px*(1-frac)-flat) if shares else 0.)
        ret.observe(nav/supply)
    return dict(final=nav,twr=nav/supply-1,dd=ret.drop)


def first_stop_tick(asset, epoch, cash, quantity):
    """Check the actual first marketable quote inside the flagged hour."""
    slippage, fixed, prop, _ = FUND[asset]['stress']
    start = datetime.fromtimestamp(epoch, timezone.utc).replace(minute=0, second=0, microsecond=0)
    vendor_hour = start - timedelta(hours=5)
    ym = vendor_hour.strftime('%Y%m')
    prefix = vendor_hour.strftime('%Y%m%d %H').encode()
    path = STORE/'forex/archives'/f'DAT_ASCII_{asset}_T_{ym}.zip'
    with zipfile.ZipFile(path) as archive:
        name, = [n for n in archive.namelist() if n.lower().endswith('.csv')]
        with archive.open(name) as raw:
            for line in raw:
                if not line.startswith(prefix): continue
                stamp, original_bid, offer, *_ = line.split(b',')
                bid=float(original_bid)
                if bid<=0 or bid>float(offer):continue
                net=cash+quantity*((bid-slippage)*(1-prop)-fixed)
                if net<=.025*quantity*bid:
                    time_utc=datetime.strptime(stamp.decode(),'%Y%m%d %H%M%S%f').replace(tzinfo=timezone.utc)+timedelta(hours=5)
                    return dict(utc=time_utc.isoformat(),bid=bid,quantity=quantity,
                                net_liquidation_usd=net,source_archive_sha256=sha(path))
    raise ValueError('No liquidating quote in the flagged hour')

def main():
    out=[]
    for a in ('XAUUSD','EURUSD'):
        p=REPO/f'risultati/SCALP-05/books-{a}.json.gz'
        keys={}
        for r in get(p):
            if r['cost'] in ('base','stress'):
                keys[(*r['period'],r['cost'],r['deposit'])]=r
        for (l,h,c,m),r in keys.items():
            dates=tuple(map(date.fromisoformat,(l,h)));ab=book(a,*dates,c,m);gb=vt(*dates,c,m)
            out.append(dict(asset=a,tariff=c,start=l,end=h,deposit=m,own=ab,global_pac=gb,
                        own_delta={k:ab[k]-r['own'][k] for k in ('final','twr','dd','orders','carry','margin_calls')},
                        vt_delta={k:gb[k]-r['vt'][k] for k in ('final','twr','dd')}))
    hits=[]
    case=book('EURUSD', date(2009,6,1), date(2026,11,13),'stress',0,breaches=hits)
    if hits:
        result=first_stop_tick('EURUSD',*hits[0])
        evidence=dict(case='EURUSD passive CFD 2009-06-01 through 2026-11-13, stress, no deposits',
                      hourly_open_final=case['final'],hourly_low_flags=len(hits),observed_first_crossing=result,
                      change_usd=result['net_liquidation_usd']-case['final'],
                      assumption='Immediate liquidation on the first admissible bid meeting the 2.5% maintenance threshold, with modelled commission and slippage. Cash remains idle after liquidation. Broker rules, latency and fill are unverified.')
        (PUBLIC/'liquidazione.json').write_text(json.dumps(evidence,indent=2)+'\n')
    (PUBLIC/'passivi.json').write_text(json.dumps(out,indent=2)+'\n')
    print([(k,max(abs(v[k]['final']) for v in out)) for k in ('own_delta','vt_delta')],len(out))
if __name__=='__main__':main()
