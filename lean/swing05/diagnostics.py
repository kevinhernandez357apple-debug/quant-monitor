"""Validate inherited target vectors, archive coverage, and historical regime attribution."""
import csv
from datetime import date, datetime, timezone
import gzip
import json
import numpy as np

from lean.multi03.core import Market, save
from lean.multi04.longcash import configure
from .engine import create_signals
from .inputs import OUT, STORE, digest, hourly_file, load_market, utc_day
from .run import COMMON


def main():
    b,_=load_market('ETH','D1')
    x=create_signals(b)
    market_file=STORE/'multi03/venues/KRAKEN/ETH.csv'
    ref=configure(Market('ETH',market_file))
    mappings={'EMA16':'EMA16','EMA16C2':'EMA16-confirm2','EMA16C2STRENGTH':'EMA16-confirm2:strength'}
    comparisons={}
    for a,parent in mappings.items():
        n=int(np.count_nonzero(ref.raw[parent]!=x[a]))
        if n:raise ValueError((a,n))
        comparisons[a]=dict(MULTI04=parent,n=len(x[a]),differences=n)
    save(OUT/'genitori-congelati.json',dict(checked=datetime.now(timezone.utc).isoformat(),
         input_sha256=digest(market_file),series=comparisons,old_public_results='../MULTI-04/classifiche.json.gz',
         same_original_account=False,reason='Same signals on matching input; calendar, execution assumptions and fees in new spot accounts.'))
    base=json.loads(gzip.decompress((OUT/'daily-common.json.gz').read_bytes()))
    base['nav_unit'].update(json.loads(gzip.decompress((OUT/'lotto-b/daily-common.json.gz').read_bytes()))['nav_unit'])
    dates=[date.fromisoformat(y) for y in base['dates']]
    regimes_out={};gap_report={}
    for a in ('BTC','ETH'):
        b,_=load_market(a,'D1')
        native=np.array([utc_day(t).toordinal() for t in b[:,0]])
        ix=np.searchsorted(native,[x.toordinal() for x in dates])-1
        ratio=b[ix,4]/b[ix-126,4]
        regimes=np.where(ratio>1.10,'bull',np.where(ratio<.90,'bear','sideways'))
        for k,trace in base['nav_unit'].items():
            if k.startswith(a+'/'):
                logs=np.diff(np.log(np.r_[1.,trace]))
                regimes_out[k]={}
                for name in ('bull','sideways','bear'):
                    subset=logs[regimes==name]
                    regimes_out[k][name]=dict(days=len(subset),log_sum=float(subset.sum()),cumulative=float(np.expm1(subset.sum())))
        with hourly_file(a).open() as f:
            hours=np.array([int(r[0]) for r in csv.reader(f) if float(r[5])>0 and int(r[6])>0])
        subset=np.array([COMMON[0]<=utc_day(t)<=COMMON[1] for t in hours])
        for label,values in [('native',hours),('common',hours[subset])]:
            slots=np.unique(values//14400);first=np.searchsorted(values,slots*14400)
            gaps=np.diff(values)//3600
            gap_report[a+'/'+label]=dict(hourly_rows=len(values),H4_bars=len(slots),
                  H4_first_traded_hour_after_nominal=int(np.sum(values[first]>slots*14400)),
                  nominal_H4_slots_without_trades=int(slots[-1]-slots[0]+1-len(slots)),
                  max_consecutive_missing_H1=int(gaps.max()-1),missing_H1=int((gaps-1).sum()),
                  gap_episodes=int(np.sum(gaps>1)))
    save(OUT/'regimi.json',dict(definition='Trailing 126 D1 Kraken closes as of previous UTC day: >10% bull, below -10% bear, otherwise sideways. Products of discontinuous daily returns after costs.',rows=regimes_out))
    save(OUT/'copertura.json',dict(UTC=True,archive='Trade-print OHLCV. Missing native slots stay empty. Gaps cannot distinguish no trades from unrecorded exchange outages. Exact first trade time within an H1 and quantity at first price are absent. Holding times and exposure approximate UTC slot boundaries.',counts=gap_report))

if __name__=='__main__':main()
