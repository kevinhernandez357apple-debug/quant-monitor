"""All available matched-date unit NAVs, including prior alternatives and passives."""

from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
import numpy as np

from lean.ciclo05 import inference
from lean.multi03.core import save


def metrics(nav, year_ends):
    ends = nav[year_ends]
    starts = np.r_[1., ends[:-1]]
    year_returns = [
        float(last / first - 1) if first > 0 else None
        for first, last in zip(starts, ends)
    ]
    peaks = np.maximum.accumulate(np.r_[1., nav])[1:]
    return {
        "cagr": float(nav[-1] ** (365.25 / len(nav)) - 1),
        "twr": float(nav[-1] - 1),
        "final_usd": float(10_000 * nav[-1]),
        "dd_daily": float(np.max(1 - nav / peaks)),
        "annual_calendar": year_returns,
    }


def matched_period(year):
    sample = inference.PortfolioSet(date(year, 1, 1))
    inference.swing(sample)
    inference.scalp(sample)
    inference.relatives(sample)
    inference.previous(sample)
    if year == 2020:
        inference.derivatives(sample)

    dates = sample.dates
    year_ends = [i for i in range(len(dates) - 1) if dates[i][:4] != dates[i + 1][:4]]
    year_ends.append(len(dates) - 1)
    annual_labels = [dates[i][:4] for i in year_ends]
    stats = {k: metrics(v, year_ends) for k, v in sample.curves.items()}
    refs = defaultdict(dict)
    for (name, benchmark), role in sample.pairs.items():
        refs[name][role] = benchmark
    aliases = defaultdict(list)
    for name, values in sorted(sample.curves.items()):
        curve_hash = sha256(np.round(np.log1p(values), 12).astype('<f8').tobytes()).hexdigest()
        aliases[curve_hash].append(name)
    group = {name: names for names in aliases.values() for name in names}
    # The joint test stores just one contrast when the specified parent is the PAC.
    # Restore the second role explicitly for a row-level audit of the original rules.
    rules = json.loads((inference.RESULT/'SWING-05/protocollo.json').read_text())['rules']
    swing_pac_parents = {k for k,spec in rules.items() if spec['parent']=='PAC'} | {'PACCAP40'}
    archived = inference.compressed('MULTI-04/classifiche.json.gz')['rows']
    for item in archived:
        if item.get('parent')=='PAC':
            name = '/'.join(['Previous', item['asset'], item['rule']])
            refs[name]['direct parent'] = 'Previous/'+item['asset']+'/PAC'
    vt = 'Previous/GLOBAL/PAC'
    rows = []
    for name in sorted(stats):
        own = refs[name].get('own-product PAC', name)
        if own == name and not name.endswith('/PAC'):
            raise ValueError(('own benchmark unavailable', name))
        # A global passive comparator exists only as a separate product account.
        parent = refs[name].get('direct parent')
        if name.startswith('Swing/') and name.rsplit('/',1)[1] in swing_pac_parents:
            parent = own
        value = stats[name]
        own_years = stats[own]['annual_calendar']
        gaps = [a-b for a,b in zip(value['annual_calendar'][:-1], own_years[:-1])
                if a is not None and b is not None]
        rows.append({
            'id':name, **value,
            'same_product_pac':own, 'own_cagr':stats[own]['cagr'],
            'own_excess_pp':100*(value['cagr']-stats[own]['cagr']),
            'parent':parent, 'parent_cagr':stats[parent]['cagr'] if parent else None,
            'vt':vt, 'vt_cagr':stats[vt]['cagr'], 'vt_excess_pp':100*(value['cagr']-stats[vt]['cagr']),
            'full_years_won_vs_own':sum(v>1e-10 for v in gaps),
            'full_years_lost_vs_own':sum(v< -1e-10 for v in gaps),
            'full_years_equal_vs_own':sum(abs(v)<=1e-10 for v in gaps),
            'full_years_defined_vs_own':len(gaps),
            'worst_full_year_gap_pp':100*min(gaps) if gaps else None,
            'aliases':[alt for alt in group[name] if alt!=name],
        })
    rows.sort(key=lambda r: (-r['cagr'], r['id']))
    limited = [r['id'] for r in rows if r['dd_daily']<=.35]
    main = rows[0]
    best_limited = next(r for r in rows if r['id']==limited[0])
    for label, best in [('all',main), ('dd35',best_limited)]:
        print(year, label, best['id'], 'cagr', best['cagr'], 'DD', best['dd_daily'],
              'PAC', best['own_cagr'], 'VT', best['vt_cagr'],flush=True)
    return {'start':dates[0],'end':dates[-1],'days':len(dates),'annual_labels':annual_labels,
            'inputs':len(rows),'distinct_nav':len(aliases),'eligible_dd35':len(limited),
            'ranking_dd35':limited, 'ranking_all':rows}


def main():
    periods = [matched_period(2017), matched_period(2020)]
    save(inference.RESULT/'CICLO-05/classifica-archivio.json.gz',{
        'capital_usd':10000,'monthly_flow_usd':0,'tariff':'base',
        'scope':'Reachable fixed-calendar primary portfolios from the selection audit including 97 MULTI-04 alternatives. Derivatives added in 2020. Same UTC days inside each table. Comparator accounts retain their product-specific execution, fees and valuation conventions.',
        'method':'Annualized net unit TWR = ending unit NAV ** (365.25 / calendar days) - 1. Close-to-close daily drawdown includes initial unit NAV 1. Exact terminal losses remain in both rankings. Missing post-ruin annual returns are null. Listed aliases match rounded daily log1p(unit NAV) to 12 decimals. Different paths of an economically similar rule stay separate. Last civil year is partial. Equal annual returns use absolute tolerance 1e-10.',
        'limits':'Historical selection across observed data. This cross-family descriptive table supplements the product-level rankings. Intraday risk can exceed daily drawdown. Source, capacity, financing and investability limits remain product-specific. Raw-quote or alternate execution checks of the same hypothesis are sensitivity scenarios, not competing candidates.',
        'periods':periods,
    })


if __name__ == '__main__':
    main()
