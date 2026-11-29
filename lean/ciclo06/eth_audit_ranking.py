"""Compare identical calendars, market, fees, contribution schedules and trade constraints."""
import gzip
import json
from collections import defaultdict
from .eth_audit_data import PUBLIC
from .eth_audit_ledger import put


def run():
    def read(name):
        with gzip.open(PUBLIC/name,'rt') as f:return json.load(f)
    a=read('esecuzioni-frazionate.json.gz');parents=read('genitori.json.gz')
    reference={(r['rule'],*r['period'],r['deposit'],r['cost']):r['book'] for r in parents}
    groups=defaultdict(list)
    for r in a:
        key=tuple(r[k] for k in ('venue','resolution_s','start','end','cost','deposit','cap','adverse_price'))
        b=r['book']
        old=reference.get((r['rule'],r['start'],r['end'],r['deposit'],r['cost'])) if r['venue']=='Kraken' else None
        groups[key].append(dict(rule=r['rule'],cagr=b['cagr'],own_cagr=r['own_cagr'],vt_cagr=r['vt_cagr'],
                      excess_pp=r['excess_pp'],dd=b['daily_dd'],intrabar_upper=b['intrabar_upper'],
                      final=b['final'],won=r['won_full_years'],lost=r['lost_full_years'],full_years=r['complete_years'],
                      max_own_annual_shortfall_pp=r['worst_annual_excess_pp'],
                      excess_over_old_daily_cagr_pp=100*(b['cagr']-old['cagr']) if old else None,
                      cost_usd=b['exchange_fee']+b['combined_spread_impact'],closing_reserve=b['final_reserve']))
    records=[]
    for key,entries in groups.items():
        placement=sorted(entries,key=lambda z:-z['cagr'])
        records.append(dict(zip(('venue','resolution_s','start','end','cost','deposit','cap','adverse_price'),key),
                       ranking=placement,risk_ceiling35=[e['rule'] for e in placement if e['dd']<=.35],size=len(placement)))
    put(PUBLIC/'classifiche.json.gz',records)


if __name__=='__main__':run()
