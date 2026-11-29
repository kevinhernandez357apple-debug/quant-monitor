"""Locate first crossing on mark-minute bars under two liquidating thresholds."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import csv
import io
import json
import zipfile
from urllib.request import urlopen
from .reconcile import get
from .venues import REPO, STORE, PUBLIC, sha

FEES={'base':.0002,'stress':.001}
DOC='https://www.binance.com/en/support/faq/detail/360033525271'


def minute_bars(symbol,day):
    cache=STORE/'audit05/perpetual'
    cache.mkdir(exist_ok=True)
    name=f'{symbol}USDT-1m-{day}.zip'
    url=f'https://data.binance.vision/data/futures/um/daily/markPriceKlines/{symbol}USDT/1m/{name}'
    path=cache/name
    if not path.exists():
        with urlopen(url,timeout=20) as response:path.with_suffix('.tmp').write_bytes(response.read())
        path.with_suffix('.tmp').replace(path)
    checksum=urlopen(url+'.CHECKSUM',timeout=20).read().decode().split()[0]
    if sha(path)!=checksum:raise ValueError('Minute archive checksum mismatch')
    with zipfile.ZipFile(path) as archive:
        entry,=archive.namelist()
        with archive.open(entry) as f:
            parsed=[(int(r[0]),float(r[1]),float(r[3])) for r in csv.reader(io.TextIOWrapper(f)) if r[0].isdigit()]
    if len(parsed)!=1440:raise ValueError('Incomplete mark-day')
    return parsed,dict(url=url,sha256=checksum)


def run():
    inputs=STORE/'multi04/short'
    fx=json.loads((inputs/'conversion.json').read_text())
    meta=json.loads((REPO/'risultati/MULTI-04/short/sources.json').read_text())['products']
    accounts=get(REPO/'risultati/CICLO-05/perpetual/eseguiti.json.gz')
    summaries=[];archives={}
    for row in accounts:
        symbol,rule,start,end,tariff,dep=row['key'].split('|')
        b=row['ledger']
        if not b['liquidation'] or end!='2026-11-27':continue
        purchase,=b['fills'];t0,q,delta,price,fee=purchase
        if abs(q-delta)>1e-11 or dep!='0' or rule!='PAC':raise ValueError('Expected static passive case')
        terms=meta[symbol+'USDT']; tier=terms['tiers']['riskBrackets'][0]
        clear=float(terms['contract']['liquidationFee'])
        base_mm=float(tier['bracketMaintenanceMarginRate'])
        expected_day=datetime.fromtimestamp(b['liquidation'][0]/1000,timezone.utc).date()
        date_before=(datetime.fromisoformat(start)-timedelta(days=1)).date()
        collateral=10000/((1+FEES[tariff])*fx[str(date_before)])-fee
        # Intercept plus q * mark equals equity for a static long net of historical funding.
        intercept=collateral-q*price
        first={};margins={'frozen_with_fee_reserve':max(base_mm,.10 if tariff=='stress' else 0)+clear,
                         'maintenance_only':max(base_mm,.10 if tariff=='stress' else 0)}
        with (inputs/f'{symbol}USDT.csv').open() as source:
            for h in csv.DictReader(source):
                stamp=int(h['hour'])
                if stamp<t0:continue
                day=datetime.fromtimestamp(stamp/1000,timezone.utc).date()
                if day>expected_day+timedelta(days=10) or len(first)==len(margins):break
                if h['rate'] and stamp>t0:
                    intercept-=q*float(h['rate'])*float(h['settlement_mark'] or h['mark_open'])
                low=float(h['mark_low'])
                if q*low>float(tier['bracketNotionalCap']) and any((intercept+q*low)<m*q*low for m in margins.values()):
                    raise ValueError('Multi-tier sensitivity required')
                for policy,margin in margins.items():
                    if policy in first or intercept+q*low>q*low*margin:continue
                    key=(symbol,str(day))
                    if key not in archives:archives[key]=minute_bars(*key)
                    minutes,_=archives[key]
                    threshold=-intercept/(q*(1-margin))
                    match=next((v for v in minutes if stamp<=v[0]<stamp+3600000 and v[2]<=threshold),None)
                    if match is None:raise ValueError('H1/minute archive discrepancy')
                    ts,opening,bottom=match
                    best=min(opening,threshold)
                    if bottom>best:raise ArithmeticError('Threshold missed')
                    def cash(mark):return max(0.,intercept+q*mark*(1.-clear))
                    first[policy]=dict(first_crossing_minute_utc=datetime.fromtimestamp(ts/1000,timezone.utc).isoformat(),
                                      threshold_usdt_per_coin=threshold,minute_low=bottom,minute_open=opening,
                                      position_units=q,fee_rate=clear,hypothetical_residual_usdt_range=[cash(bottom),cash(best)],
                                      historic_term_quality='uses the same frozen margin snapshot as the published study')
        summaries.append(dict(symbol=symbol,tariff=tariff,source_final_nav_usd=b['final'],published_extreme_mark=b['liquidation'][2],
                              published_mark_hour_utc=datetime.fromtimestamp(b['liquidation'][0]/1000,timezone.utc).isoformat(),scenarios=first))
    out=dict(scenarios=summaries,archives=[v[1] for v in archives.values()],faq=DOC,scope='Only the four distinct funded passive liquidations. Minute mark prices bracket the trigger. The range applies the frozen clearance fee at the first crossing-minute mark, bounded between minute low and threshold/open. Actual clearance requires market executions, historical fee tables and broker liquidation notices. The stress 10% maintenance floor remains hypothetical.')
    (PUBLIC/'liquidazioni-perpetual.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    run()
