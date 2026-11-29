from datetime import date,timedelta,datetime,timezone
import gzip
import json
import sys
import time
import numpy as np
from .crypto_data import ROOT,PUBLIC,PRIVATE,ASSETS,windows,digest,store
from .crypto_engine import decisions,phases,wallet,fx_grid,load_grid,RULES


def params(asset,venue):
    if venue=='Bybit':
        source=PRIVATE/(asset+'USDT-spec.json')
        data=json.loads(source.read_bytes())['result']['list'][0]
        size=data['lotSizeFilter']
        return dict(lot=float(size['basePrecision']),min_qty=float(size['minOrderQty']),min_notional=float(size['minOrderAmt']),
                    price_tick=float(data['priceFilter']['tickSize']),rates=[.001],thresholds=[0],instrument=data['symbol'],source_sha=digest(source))
    base=ROOT/'risultati/CICLO-07/PROSPETTICO/protocollo-fasce.json'
    data=json.loads(base.read_bytes())['spot_taker_tiers']
    spec=PRIVATE.parent.parent/'ciclo07/swing/assetpairs.json'
    key='XXBTZUSD' if asset=='BTC' else 'XETHZUSD'
    ins=json.loads(spec.read_bytes())['result'][key]
    return dict(lot=10**(-ins['lot_decimals']),min_qty=float(ins['ordermin']),min_notional=float(ins['costmin']),
                price_tick=float(ins['tick_size']),rates=[i[1] for i in data],thresholds=[i[0] for i in data],instrument=ins['altname'],source_sha=digest(spec))


def cases():
    for asset in ASSETS:
        for left,right in windows():
            yield ('Bybit',asset,left,right,'continuous')
            yield ('Bybit',asset,left,left,'paired')
        for y,m in [(2025,m) for m in range(1,13)]+[(2026,2)]:
            d=date(y,m,1);yield ('Kraken',asset,d,d,'paired' if (y,m) in ((2025,8),(2026,2)) else 'isolated')


def src_records(venue,asset,left,right):
    wanted=set()
    if venue=='Kraken':wanted={str(left)}
    else:
        d=left-timedelta(days=1)
        while d<=right+timedelta(days=1):wanted.add(str(d));d+=timedelta(days=1)
    code=digest(ROOT/'lean/ciclo08/crypto_decode.cpp')[:10]
    files=PRIVATE.glob(f'*.{code}.qa.json')
    records=[]
    for f in files:
        if not any(f.name.startswith(d+'_') for d in wanted):continue
        s=json.loads(f.read_bytes())
        if s['venue']==venue and s['asset']==asset:records.append(s)
    if {r['date'] for r in records}!=wanted:return None
    return records


def run_window(case,records):
    venue,asset,left,right,sample=case
    grid=load_grid(records,left,right)
    phase=phases(grid,left,venue,asset)
    if sample=='paired' and venue=='Bybit':
        # Match the absence of earlier free observations on the paired Kraken day.
        grid[:1440,1:]=0.
    fx=fx_grid(grid,venue)
    spec=params(asset,venue)
    sig={k:decisions(grid,k) for k in RULES}
    n=len(grid)-1440
    if (grid[1440:,1]>0).sum()<n*.8:
        covered=int((grid[1440:,1]>0).sum())
        return {'case':list(map(str,case)), 'reason':'below 80 percent native one-minute coverage',
                'observed_minutes':covered,'expected_minutes':n}
    accounts=[];paths={};logs={}
    for initial in (100,1000,10000):
        for cost in ('base','stress'):
            own=None;own_nav=None
            for rule in RULES:
                a,curve,ledger=wallet(grid,sig[rule],asset,venue,rule,left,right,initial,cost,spec,fx,phase)
                ident='CBBO08|'+('|'.join(map(str,(venue,asset,rule,left,right,initial,cost,sample))))
                if rule=='PAC':own=a['final'];own_nav=curve['nav']
                a.update(id=ident,own_final=own,own_advantage_usd=a['final']-own,period=sample,
                    sample_dates=len(curve['nav']),min_notional=spec['min_notional'],base_qty_step=spec['lot'],venue_minimum_qty=spec['min_qty'],
                    share_at_or_above_50_usd=sum(i>=50 for i in np.diff([initial]+curve['nav']))/len(curve['nav']))
                curve.update(own_nav=own_nav,eligible=[True]*len(own_nav))
                accounts.append(a);paths[ident]=curve;logs[ident]=ledger
    label='-'.join(map(str,case));folder=PRIVATE/'runs';folder.mkdir(exist_ok=True)
    for name,data in [('accounts',accounts),('curves',paths),('ledgers',logs)]:
        store(folder/(label+'-'+name+'.json.gz'),data)
    store(folder/(label+'.json'),dict(case=list(map(str,case)),accounts=len(accounts),params=spec,
        source=[r['sha256'] for r in sorted(records,key=lambda x:x['date'])],
        tape_sha=[r['decoded_sha256'] for r in sorted(records,key=lambda x:x['date'])],
        quote_minutes=int((grid[1440:,1]>0).sum()),expected_minutes=n,
        first_us=int(grid[1440:,2][grid[1440:,1]>0][0]),last_us=int(grid[-1,3]),
        missing_windows=0,computed_at=datetime.now(timezone.utc).isoformat()))
    print(label,len(accounts),flush=True)


def parse(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def main():
    folder=PRIVATE/'runs';folder.mkdir(exist_ok=True)
    pending=list(cases());blocked=[]
    while pending:
        for case in pending[:]:
            label='-'.join(map(str,case))
            if (folder/(label+'.json')).exists():
                pending.remove(case);continue
            records=src_records(*case[:4])
            if records is None:
                if (PUBLIC/'qualita.json').exists():blocked.append(label);pending.remove(case)
                continue
            quality_failure=run_window(case,records)
            if quality_failure:blocked.append(quality_failure)
            pending.remove(case)
        if pending:time.sleep(.5)
    accounts=[];curves={};proof=[]
    for case in cases():
        label='-'.join(map(str,case))
        receipt=folder/(label+'.json')
        if not receipt.exists():continue
        proof.append(json.loads(receipt.read_bytes()))
        accounts+=parse(folder/(label+'-accounts.json.gz'));curves.update(parse(folder/(label+'-curves.json.gz')))
    if len(accounts)!=len(curves):raise ValueError('Duplicate portfolio')
    store(PUBLIC/'accounts.json.gz',accounts);store(PUBLIC/'curves.json.gz',curves)
    store(PUBLIC/'ricevute.json',dict(blocked=blocked,runs=proof,
        fx_file_sha256=digest(PRIVATE/'usdt-usd-h1.csv'),
        previous_negative_references=['risultati/CICLO-07/SCALP-01','risultati/CICLO-07/INTRADAY-01'],
        private_order_logs='one gzip archive of timestamps, signed sides, actual rounded native amounts, model prices, fees, fx, cash and inventory per window.'))
    print('done',len(accounts),len(curves),'blocked',blocked,flush=True)


if __name__=='__main__':main()
