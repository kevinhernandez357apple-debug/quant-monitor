"""Pair every delayed/depth variant with its own primary event and separate clipped entries."""
import gzip,json
from collections import Counter
from statistics import mean
from .prospect_plan import OUT,sha
from lean.multi03.core import save


def run():
    path=OUT/'eventi.json.gz'
    rows=json.loads(gzip.decompress(path.read_bytes()))
    by_key={(r['asset'],r['size'],r['scenario'],r['signal']):r for r in rows}
    if len(by_key)!=len(rows):raise ValueError('Duplicate prospective event and size')
    result=[]
    for asset in ('BTC','ETH'):
        for size in (100,1000,10000):
            for variant in ('base','lag30','lag90','depth3'):
                affected=[r for r in rows if (r['asset'],r['size'],r['scenario'])==(asset,size,variant)]
                groups={'full_on_both':[],'partial_on_either':[]}
                failures=Counter()
                for case in affected:
                    primary=by_key[asset,size,'base',case['signal']]
                    if case['status']!='priced' or primary['status']!='priced':
                        failures[primary['status']+' / '+case['status']]+=1
                        continue
                    partial=case['clipped'] or primary['clipped']
                    groups['partial_on_either' if partial else 'full_on_both'].append((case,primary))
                comparison={}
                for name,pairs in groups.items():
                    comparison[name]={'events':len(pairs),'utc_signal_minutes':[v['signal'] for v,_ in pairs]}
                    if not pairs:continue
                    for field in ('net','net_bp','cost_bp','fraction_used'):
                        comparison[name][field]=dict(primary_mean=mean(v[field] for _,v in pairs),stress_mean=mean(v[field] for v,_ in pairs),
                            matched_delta_mean=mean(v[field]-p[field] for v,p in pairs))
                result.append(dict(asset=asset,size=size,variant=variant,paired=comparison,unavailable=dict(failures)))
    save(OUT/'confronti-appaiati.json',dict(source=sha(path),code=sha(__file__),rows=result,
        definition='Matched within asset, size and signal time; full_on_both requires both positions to deploy all executable minimum increments. Partial/depth failures and cutoff-pending remain explicit. USD differences include changes in notional deployment; net_bp uses position at entry midpoint.'))
if __name__=='__main__':run()
