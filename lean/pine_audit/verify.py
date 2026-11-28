"""Verify aggregate arithmetic and, on the owner's Debian, private source receipts."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

def verify(folder, private=None):
    data=json.loads((folder/'pine-risultati.json').read_text())
    names=[name for group in data['families'].values() for name in group]
    assert len(set(names))==len(names)==32
    native=data['native']
    for row in native:
        assert row['winners']<=row['closed'] and row['reported_max_dd_pct']>=0 and len(row['image_sha256'])==64
    eth=data['eth_native_reasons']
    assert sum(eth['counts'].values())==eth['checked']==42
    htf=data['mtf']
    assert htf['regime_disagreements_by_ordinal'][-1]==0
    assert sum(htf['closed_hours_by_ordinal'])==4*htf['full_four_hour_blocks']
    for sample in data['local_funded']:
        accounts=[sample[role] for role in ('strategy','pac_asset','pac_vt')]
        assert len({a['contributed'] for a in accounts})==1
        for a in accounts:
            assert abs(math.prod(1+v for v in a['annual'].values())-1-a['twr'])<1e-9
            assert 0<=a['exposure']<=1.000001 and 0<=a['mdd']<=1
    fee=data['half_god_cost_sensitivity']
    fast=next(t for t in native if t['name']=='BTC HALF GOD BTC 1min')
    lower=2*fast['closed']*fee['minimum_observed_daily_low']
    assert abs(lower-fee['minimum_turnover_usd'])<.0001
    assert abs(1e4*fast['net_emulator_pnl']/lower-fee['break_even_upper_bound_bps_side'])<1e-8
    if private:
        for name,expected in data['private_drivers_sha256'].items():
            assert hashlib.sha256((private/name).read_bytes()).hexdigest()==expected
        for name,expected in data['markets']['files'].items():
            assert hashlib.sha256((private/'market'/name).read_bytes()).hexdigest()==expected
        dated=json.loads((private/'market/XBTUSD_1440_recent.json').read_text())['result']['XXBTZUSD']
        values=[float(bar[3]) for bar in dated if fast['start']<=datetime.fromtimestamp(bar[0],timezone.utc).date().isoformat()<=fast['end']]
        assert len(values)==6 and min(values)==fee['minimum_observed_daily_low']
        digests={hashlib.sha256(p.read_bytes()).hexdigest() for p in private.glob('*.png')}
        assert all(o['image_sha256'] in digests for o in native)
        assert set(eth['source_images_sha256'])<=digests
    return len(native),len(data['local_funded'])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--private',type=Path)
    args=parser.parse_args()
    print(verify(args.folder,args.private))
