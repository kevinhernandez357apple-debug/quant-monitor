"""Compare only accounts sharing currency, contribution schedule and dates."""
from datetime import date
from pathlib import Path
import gzip
import json

from lean.multi03.core import save

ROOT = Path(__file__).resolve().parents[2] / 'risultati'
OUT = ROOT / 'CICLO-05'
ENDS = '2026-09-30'
STARTS = ('2017-01-01','2020-01-01')
LABELS = {'BTC':'BTC','ETH':'ETH','GLOBAL':'VT','SP500':'SPY','NASDAQ100':'QQQ'}


def read(name):
    with gzip.open(ROOT / name,'rt') as stream:
        return json.load(stream)


def annual(b):
    raw = b.get('annual', b.get('years', {}))
    return {y:(r.get('net_twr') if isinstance(r,dict) else r) for y,r in raw.items()}


def score(record, own, vt, parent):
    start, end = record['period']
    b = record['annual']
    years = [y for y in b if start <= y+'-01-01' and end >= y+'-12-31']
    excess = [100*(b[y]-own[y]) for y in years if b[y] is not None and own.get(y) is not None]
    def counts(pred):
        return sum(pred(x) for x in excess)
    record.update(annual_own=own, annual_vt=vt, annual_parent=parent,
                  annual_comparable=len(excess), annual_expected=len(years),
                  wins=counts(lambda x:x>1e-8),losses=counts(lambda x:x< -1e-8),
                  ties=counts(lambda x:abs(x)<=1e-8),worst_excess_pp=min(excess,default=None),
                  every_year=bool(excess) and len(years)==len(excess) and min(excess)>1e-8,
                  worst_year=min((b[y] for y in years if b[y] is not None),default=None))
    return record


def common(row, lane, market, rule, product, b, period, own, vt, parent=None):
    days=(date.fromisoformat(period[1])-date.fromisoformat(period[0])).days+1
    completed = b.get('round_trips',b.get('complete',0))
    return dict(lane=lane,market=market,rule=rule,product=product,period=period,
                tariff=row['cost'],monthly=row['deposit'],net=b['cagr'],twr=b['twr'],xirr=b['xirr'],
                final=b['final'],capital=b.get('contributed',b.get('deposited')),
                dd=b.get('dd',b.get('dd_daily')),within_bar_dd=b.get('dd_intra_lower',b.get('intraday_dd_lower',b.get('hourly_mark_dd_lower'))),
                within_bar_dd_upper=b.get('dd_intra_upper',b.get('intraday_dd_upper',b.get('hourly_mark_dd_upper'))),
                recovery_days=b.get('recovery_days',b.get('dd_recovery_days')),unrecovered=b.get('unrecovered',b.get('dd_unrecovered')),
                exposure=b.get('exposure',b.get('mean_gross_exposure')),orders=b['orders'],trades=completed,
                per_year=completed*365.25/days,mean_days=b.get('mean_days') if 'mean_minutes' not in b else (b['mean_minutes']/1440 if b['mean_minutes'] is not None else None),
                costs=b.get('costs',b.get('fees')),closing_reserve=b.get('reserve',b.get('closing_reserve',b.get('final_reserves_usd'))),
                annual=annual(b),own=own['cagr'],vt=vt['cagr'],parent=parent['cagr'] if parent else None)


def build():
    rows=[]
    valid=lambda p: p[0] in STARTS and p[1]==ENDS
    srows=read('SWING-05/conti.json.gz')+read('SWING-05/lotto-b/conti.json.gz')
    lookup={(r['asset'],r['timeframe'],r['rule'],r['period'],r['cost'],r['deposit']):r for r in srows if r['delay']==2}
    relative=read('CICLO-05/relativa/conti.json.gz')
    vt={}
    for r in relative:
        if not valid(r['period']) or r['venue']!='PRIMARY':continue
        term=tuple(r['period'])
        vt[term,r['cost'],r['deposit']]=r['vt']
        for name,b in r['books'].items():
            own=r['books']['PAC']
            parent=r['books']['ABS'] if name=='REL' else None
            market=LABELS[r['asset']]
            kind='Spot · riferimento giornaliero' if market in ('ETH','BTC') else 'ETF · total return'
            line=common(r,'Relativa',market,name,kind,b,term,own,r['vt'],parent)
            rows.append(score(line,annual(own),annual(r['vt']),annual(parent or {})))
    for (term,tariff,cash),b in vt.items():
        row={'cost':tariff,'deposit':cash}
        line=common(row,'Passivo','VT','PAC','ETF · total return',b,term,b,b)
        rows.append(score(line,annual(b),annual(b),{}))
    for key,r in lookup.items():
        term=(r['start'],r['end'])
        if not valid(term) or r['period'] not in ('common','perpetual-common'):continue
        asset,tf,rule,mode,cost,flow=key
        def find(name):
            hit=lookup.get((asset,tf,name,mode,cost,flow))
            return hit['metrics'] if hit else {}
        b=r['metrics']; own=find('PAC'); bench=vt[term,cost,flow]
        line=common(r,'Swing',asset,tf+' '+rule,'Spot Kraken',b,term,r['own'],r['vt'],r.get('parent'))
        line=score(line,annual(own),annual(bench),annual(find(r.get('parent_id'))))
        assert line['wins']==r['own']['annual_win']
        rows.append(line)
    scalp=read('SCALP-05/conti.json.gz')
    controls=set()
    for r in scalp:
        term=tuple(r['period'])
        if not valid(term):continue
        market=r['asset']; b=r['book']; own=r['own']; bench=r['vt']
        parent_name={'BO30':'BO5','MR30':'MR5','BO5T':'BO5','QI5':'BO5'}.get(r['rule'])
        parent=next((p['book'] for p in scalp if p['rule']==parent_name and all(p[k]==r[k] for k in ('asset','cost','mode','deposit'))),None)
        line=common(r,'Scalping',market,r['rule'],'CFD USD · tick',b,term,own,bench,parent)
        rows.append(score(line,annual(own),annual(bench),annual(parent or {})))
        marker=(term,r['cost'],r['deposit'],market)
        if marker not in controls:
            controls.add(marker)
            line=common(r,'Scalping',market,'PAC','Stesso CFD USD',own,term,own,bench)
            rows.append(score(line,annual(own),annual(bench),{}))
    perps=read('CICLO-05/perpetual/conti.json.gz')
    clearance=json.loads((OUT/'perpetual/clearance.json').read_bytes())
    for r in perps:
        term=tuple(r['period'])
        if not valid(term) or 'delay' in r['rule']:continue
        group={p['rule']:p['book'] for p in perps if all(r[k]==p[k] for k in ('period','asset','cost','deposit'))}
        parent=group['L'] if r['rule']=='LS' else None
        b=r['book']; own=group['PAC']; bench=r['vt']
        book={**b,'complete':r['complete'],'mean_days':r['mean_days'],
              'costs':b['fees_usd']+b['execution_impact_usd']+b['conversion_costs_paid_usd']-b['funding_net_usd']
                      +clearance.get(r['key'],{}).get('charged_from_collateral_usd',0.)}
        line=common(r,'Perpetual',r['asset'],r['rule'],'USD-M Binance',book,term,own,bench,parent)
        rows.append(score(line,annual(own),annual(bench),annual(parent or {})))
    ids=[(r['lane'],r['market'],r['rule'],tuple(r['period']),r['tariff'],r['monthly']) for r in rows]
    if len(ids)!=len(set(ids)):
        raise ValueError('Duplicate account in rankings')
    return rows


def write_tables(rows):
    def number(v,digits=2):
        return '—' if v is None else f'{v:,.{digits}f}'.replace(',','~').replace('.',',').replace('~','.')
    def pct(v):
        return '—' if v is None else number(100*v,3 if 0<abs(v)<.0001 else 2)+'%'
    def title(r):
        return r['market']+' · '+r['rule']
    def line(r):
        duration=r['mean_days']
        span='—' if duration is None else number(duration*1440,1)+' min' if duration<.1 else number(duration,1)+' g'
        return '| '+' | '.join([title(r),r['product'],pct(r['net']),pct(r['own']),pct(r['vt']),pct(r['dd']),
            number(r['per_year']),span,number(r['costs']),f"{r['wins']}/{r['losses']}/{r['ties']}",number(r['final'],0)])+' |'
    text=['# Classifiche a parità di date','',
        'Saldo in USD; rendimento annuo composto netto su patrimonio per quota, drawdown giornaliero. Le imposte personali sono escluse. Le righe di controllo includono i passivi. [Metodi, dati ed esecuzioni](README.md) · [Dashboard con filtri](dashboard.html)','',
        '| Dal | Costi | USD/mese | Prima per rendimento | TWR ann. | DD | Prima entro DD 35% | TWR ann. | DD |',
        '|---|---|---:|---|---:|---:|---|---:|---:|']
    for start in STARTS:
        for t in ('base','stress'):
            for flow in (0,500):
                matches=[r for r in rows if r['period'][0]==start and r['tariff']==t and r['monthly']==flow]
                high=max(matches,key=lambda r:r['net'])
                risk=max((r for r in matches if r['dd']<=.35),key=lambda r:r['net'])
                text.append('| '+' | '.join([start,t,str(flow),title(high),pct(high['net']),pct(high['dd']),title(risk),pct(risk['net']),pct(risk['dd'])])+' |')
    for start in STARTS:
        section=sorted((r for r in rows if r['period'][0]==start and r['tariff']=='base' and not r['monthly']),key=lambda r:-r['net'])
        text.extend(['',f'## {start} — {ENDS}','',
            f'{len(section)} alternative ordinate per TWR annuo, base senza apporti. Gli anni confrontati sono quelli civili completi. Il 2026 è parziale.','',
            '| Strumento · regola | Prodotto | Netto ann. | PAC | VT | DD | Chiuse/anno | Durata | Costi USD | Anni +/−/= | Saldo USD |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
        text.extend(line(r) for r in section)
    (OUT/'classifiche.md').write_text('\n'.join(text)+'\n')

def main():
    rows=build()
    rows.sort(key=lambda x:(x['period'],x['tariff'],x['monthly'],-x['net']))
    save(OUT/'classifiche.json.gz',rows)
    later=OUT/'trimestrale/confronto.json.gz'
    if later.is_file():
        extra=[r for r in read('CICLO-05/trimestrale/confronto.json.gz')
               if r['venue']=='PRIMARY' and r['period'][0] in STARTS and r['period'][1]==ENDS]
        rows=sorted(rows+extra,key=lambda r:(tuple(r['period']),r['tariff'],r['monthly'],-r['net']))
        save(OUT/'classifiche-con-prosecuzione.json.gz',rows)
    write_tables(rows)
    compact=[]
    detail = ('market','lane','rule','product','period','tariff','monthly','net','own','vt','dd','within_bar_dd','per_year','mean_days','costs','wins','losses','ties','every_year','worst_excess_pp','final','capital','xirr','recovery_days','unrecovered','parent')
    for r in rows:compact.append({k:r[k] for k in detail})
    html=Path(__file__).with_name('dashboard.html.in').read_text().replace('/*DATA*/[]',json.dumps(compact,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    (OUT/'dashboard.html').write_text(html)
    print(len(rows),'accounts')


if __name__=='__main__':main()
