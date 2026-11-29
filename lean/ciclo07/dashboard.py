"""Build the self-contained C07 report from reconciled accounts and native NAV series."""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import math
from pathlib import Path

from lean.ciclo07.etf import account

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'risultati/CICLO-07'
ASSETS = Path(__file__).parent
FIELDS = """global_id lane asset rule timeframe product venue start end initial monthly cost cap final
deposited cagr dd own_final own_cagr vt_final vt_cagr profit_usd excess_pp xirr_uniform_basis
orders closed exposure fees spread slippage financing spread_slippage peak_margin realized_net
unrealized_net turnover mean_hold_days mean_holding_minutes avg_hold_minutes recovery_days
within_dd_upper intraday_dd_upper replica is_passive highest_tier effective_bp max_prior30d
fixed_final dd_recovery_days dd_peak_to_recovery_days years_won years_lost worst_annual_gap_pp
years_beating_own years_below_own worst_annual_own_pp stress_excess_pp mixed_passive_final
parent_final reserve ending_reserve terminal_reserve_usd longest_underwater_days
unrecovered_at_end unrecovered dd_unrecovered mean_duration_minutes fee_model combined_spread_impact
fx_cost charges_usd charges_per_fill_usd reserve_usd dd_intratrade_upper excluded_minimum skipped_under_minimum
strict_excess_pp excess_usd vt_excess_usd vt_excess_pp parent_cagr excess_parent_pp""".split()
DAILY = """days positive negative zero positive_pct mean_day_usd mean_calendar_day_usd mean_week_usd
mean_month_usd avg_win_usd avg_loss_usd worst_day_usd worst_day worst_week_usd worst_week
worst_month_usd worst_month mean_closed_trade_usd max_losing_days max_losing_trades""".split()
EXTRA = ['daily','annual','regimes','flows','won','lost','worst','perfect','holding_minutes']
REGIONS = {'bull','bear','sideways','side','unknown','change_5d','recovery_20d','first_20_bull_sessions',
           'transition5','bear_to_bull5','recovery5','transition','early_recovery','pre_session'}


def open_json(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == '.gz' else raw)


def packed(value):
    return base64.b64encode(gzip.compress(json.dumps(value, separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode(),compresslevel=6,mtime=0)).decode()


def clean(value):
    if isinstance(value, float):
        return round(value, 8) if math.isfinite(value) else None
    return value


def first(d, *keys):
    return next((d[k] for k in keys if d.get(k) is not None), None)


def panel_data(row, flow_idx, phase_costs):
    runs = []
    for name, bucket in row.get('regimes', {}).items():
        if name not in REGIONS or not isinstance(bucket,dict):
            continue
        rate = first(bucket,'compounded','return','return_on_selected_days')
        if rate is None and bucket.get('log_return') is not None:
            rate = math.expm1(bucket['log_return'])
        charges=phase_costs.get(name,{})
        source=charges or bucket
        debit=first(source,'charged_total','cash_cost','cost')
        if debit is None and all(field in source for field in ('fees','spread','slippage','financing')):
            debit=sum(source[field] for field in ('fees','spread','slippage','financing'))
        fills=first(source,'fills','orders')
        time_held=first(source,'fraction_of_regime_time_held')
        exposure=first(source,'exposure_eligible_average')
        if exposure is None:exposure=bucket.get('exposure')
        runs.append([name,first(bucket,'days','eligible_days'),clean(first(bucket,'usd','pnl_usd','net_usd','pnl')),clean(rate),
                     clean(debit),fills,clean(exposure),clean(time_held)])
    gaps = list((row.get('year_gaps') or {}).values())
    wins = first(row,'years_won','years_beating_own')
    losses = first(row,'years_lost','years_below_own')
    worst = first(row,'worst_annual_gap_pp','worst_annual_own_pp')
    if gaps:
        wins, losses = sum(x>1e-6 for x in gaps), sum(x< -1e-6 for x in gaps)
        worst = min(gaps)
    hold = first(row,'mean_holding_minutes','mean_hold_minutes','avg_hold_minutes','mean_duration_minutes')
    if hold is None and row.get('mean_hold_days') is not None:
        hold = row['mean_hold_days'] * 1440
    annual = {year: clean(ret) for year,ret in row.get('annual',{}).items()}
    return [clean(row.get(k)) for k in FIELDS]+[[clean(row.get('daily',{}).get(k)) for k in DAILY],
        annual,runs,flow_idx,wins,losses,clean(worst),len(gaps)==wins if gaps else None,clean(hold)]


def build(source=OUT, dest=None):
    source = Path(source)
    index = open_json(source/'indice.json')
    accounts = open_json(source/'conti.json.gz')
    lookup = {r['global_id']:r for r in accounts}
    lanes = index['campaigns']
    paths, dates, series, by_date, by_series, files = {},[],[],{},{},{}
    flow_lists=[];flow_ids={};phase_costs={}
    def register_dates(vals):
        tup=tuple(vals)
        if tup not in by_date:
            by_date[tup]=len(dates);dates.append(vals)
        return by_date[tup]
    def register_series(values):
        prev=0;delta=[]
        for v in values:
            n=round(v*100);delta.append(n-prev);prev=n
        fp=hashlib.sha256(json.dumps(delta,separators=(',',':')).encode()).digest()
        if fp not in by_series:
            by_series[fp]=len(series);series.append(delta)
        return by_series[fp]
    for lane in lanes:
        folder=source/lane
        supplemental=folder/'costi-regimi.json.gz'
        if supplemental.is_file():
            for item in open_json(supplemental).get('rows',[]):
                phase_costs[lane+'::'+item['id']]=item.get('phases',item.get('regimes',{}))
        files[lane]=[str(f.relative_to(source)) for f in sorted(folder.iterdir())
                     if f.suffix in {'.md','.json','.gz'} and f.name not in {'accounts.json.gz','curves.json.gz'}]
        for key, curve in open_json(folder/'curves.json.gz').items():
            gid=lane+'::'+key
            r=lookup[gid]; cd=[v[:10] for v in curve['dates']]
            vt=account('VT','PAC',r['start'],r['end'],r['initial'],r['monthly'],tuple(r['flow_dates']),r['cost'])
            vm=dict(zip(vt['dates'],vt['nav']))
            vnav=[vm[d] for d in cd]
            for values,total in [(curve['nav'],r['final']),(curve['own_nav'],r['own_final']),(vnav,r['vt_final'])]:
                if len(values)!=len(cd) or abs(values[-1]-total)>.03:
                    raise ValueError(('NAV mismatch',gid,total,values[-1]))
            paths[gid]=[register_dates(cd),register_series(curve['nav']),register_series(curve['own_nav']),register_series(vnav)]
    gold_parent=source/'GOLD-DIREZIONI'/'parent-regimes.json.gz'
    if gold_parent.is_file():
        for key,costs in open_json(gold_parent).items():
            phase_costs['GOLD-M15-RETEST-01::'+key]=costs
    rows=[]
    for row in accounts:
        flows=tuple(row['flow_dates'])
        if flows not in flow_ids:
            flow_ids[flows]=len(flow_lists);flow_lists.append(flows)
        rows.append(panel_data(row,flow_ids[flows],phase_costs.get(row['global_id'],{})))
    book=dict(fields=FIELDS+EXTRA, dailyFields=DAILY, rows=rows, flows=flow_lists, index=index, files=files,
              curveIds=list(paths))
    plots=dict(dates=dates,series=series,paths=paths)
    shell=(ASSETS/'dashboard_shell.html').read_text()
    for token,content in [('__CSS__',(ASSETS/'dashboard.css').read_text()),('__JS__',(ASSETS/'dashboard.js').read_text()),
                          ('__BOOK__',packed(book)),('__PLOTS__',packed(plots))]:
        shell=shell.replace(token,content)
    dest=Path(dest or source/'dashboard.html')
    temp=dest.with_suffix('.html.tmp');temp.write_text(shell);temp.replace(dest)
    return dict(accounts=len(rows),curves=len(paths),encoded_series=len(series),bytes=dest.stat().st_size)


if __name__=='__main__':
    print(json.dumps(build()))
