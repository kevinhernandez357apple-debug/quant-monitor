"""Controlli di calendario, granularità e finanziamento per G114-04-LF."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
from copy import copy
import gzip
import json
from pathlib import Path
import sqlite3

from .astra_controls import FIELDS, FrozenStudy, archived_book, atomic_json, independent_schedule, object_pairs, same, sha
from .attribution import annual_prices, funding_basis, per_account
from .funding_check import ROOT, digest

JOB = '3ec022b0e5b6cef0657dbd93'
ARMS = ('original', 'always_long', 'risk_50', 'risk_75')
MAIN = ('base', 'adverse', 'neutral')
RATES = ('fund_0', 'fund_2', 'fund_5')
FRACTIONS = {'risk_50': .50, 'risk_75': .75}
QUEUE_ALIASES = {'risk_50': 'G131-01-LF', 'risk_75': 'G131-02-LF'}


def transform(orders, arm):
    """Only the target changes. All quality gates and expiry metadata survive."""
    if arm=='original':
        return orders
    if arm not in ('always_long', *FRACTIONS):
        raise ValueError(arm)
    return {t: dict(row, target=1. if arm=='always_long' else row['target']*FRACTIONS[arm])
            for t,row in orders.items()}


def tracker(base, initial):
    class Tracked(base):
        def __init__(self, costs):
            super().__init__(costs)
            self.cash=self.last_nav=self.contributed=self.units=initial
            self.years_held={}
            self.flow_stamp=None
            self.current_flow=0.
            self.same_open=[]
            self.daily_holding=[]

        def start_year(self, year):
            super().start_year(year)
            self.held=dict(seconds=0.,over_seconds=0.,oz_seconds=0.,cash_seconds=0.,
                           gross_seconds=0.,peak_observed_weight=0.,min_cash=None,max_cash=None,max_oz=0)
            self.years_held[str(year)]=self.held

        def accrue(self, stamp):
            if self.last_clock is not None:
                secs=stamp-self.last_clock
                nav=self.nav()
                if nav<=0:
                    raise ArithmeticError('NAV non positivo nello studio G114.')
                weight=self.qty*(self.last_mid or 0.)/nav
                block=self.held
                block['seconds']+=secs
                block['gross_seconds']+=secs*abs(weight)
                block['oz_seconds']+=secs*self.qty
                block['cash_seconds']+=secs*self.cash
                block['over_seconds']+=secs*(weight>1+1e-12)
                block['peak_observed_weight']=max(block['peak_observed_weight'],weight)
                block['max_oz']=max(block['max_oz'],self.qty)
                block['min_cash']=self.cash if block['min_cash'] is None else min(block['min_cash'], self.cash)
                block['max_cash']=self.cash if block['max_cash'] is None else max(block['max_cash'], self.cash)
            super().accrue(stamp)

        def deposit(self, amount, at):
            super().deposit(amount, at)
            self.flow_stamp,self.current_flow=at,amount

        def desired(self, weight, style, stop_distance):
            actual=super().desired(weight,style,stop_distance)
            if self.flow_stamp==self.last_clock:
                local=copy(self)
                local.cash-=self.current_flow
                without=base.desired(local,weight,style,stop_distance)
                buy_actual=max(0, actual-self.qty)
                marginal=buy_actual-max(0, without-self.qty)
                self.same_open.append([self.flow_stamp, self.current_flow, buy_actual, marginal])
            return actual

        def day_end(self,day):
            super().day_end(day)
            self.daily_holding.append((day.isoformat(),self.qty,self.cash))
    return Tracked


def grouped_buys(trades):
    return {r['fill_time']:r['qty'] for r in trades if r['qty']>0}


def flow_difference(with_flows, without_flows):
    plus=grouped_buys(with_flows)
    zero=grouped_buys(without_flows)
    differences=[plus.get(t,0)-zero.get(t,0) for t in plus.keys()|zero.keys()]
    return dict(gross_bought_with_oz=sum(plus.values()),gross_bought_without_oz=sum(zero.values()),
                extra_bought_oz_at_same_timestamps=sum(max(0,x) for x in differences),
                foregone_bought_oz_at_same_timestamps=sum(max(0,-x) for x in differences),
                net_delta_gross_buys_oz=sum(differences))


def bridge(a,b):
    """Signed contribution of account a less account b, including deferred exit cost."""
    market=a['gross_market_pnl']-b['gross_market_pnl']
    cashflows={name:b['costs'][name]-v for name,v in a['costs'].items()}
    reserve_key='liquidation_reserve_change' if 'liquidation_reserve_change' in a else 'liquidation_reserve'
    reserve=b[reserve_key]-a[reserve_key]
    pnl=a['profit']-b['profit']
    residual=pnl-market-sum(cashflows.values())-reserve
    same(residual,0)
    return dict(profit_difference=pnl,market=market,**cashflows,reserve=reserve,residual=residual)


def holding_data(blocks, rows):
    output={}
    for year,b in blocks.items():
        days=[d for d in rows if d[0].startswith(year)]
        seconds=b['seconds']
        output[year]=dict(elapsed_seconds=seconds,above_one_seconds=b['over_seconds'],
            above_one_fraction=b['over_seconds']/seconds,time_mean_oz=b['oz_seconds']/seconds,
            time_mean_cash=b['cash_seconds']/seconds,time_mean_weight=b['gross_seconds']/seconds,
            peak_observed_weight=b['peak_observed_weight'],min_cash=b['min_cash'],max_cash=b['max_cash'],
            max_oz=b['max_oz'],end_oz=days[-1][1],end_cash=days[-1][2])
    seconds=sum(v['seconds'] for v in blocks.values())
    return output,dict(above_one_fraction=sum(v['over_seconds'] for v in blocks.values())/seconds,
        above_one_days=sum(v['over_seconds'] for v in blocks.values())/86400,
        time_mean_oz=sum(v['oz_seconds'] for v in blocks.values())/seconds,
        time_mean_cash=sum(v['cash_seconds'] for v in blocks.values())/seconds,
        peak_observed_weight=max(v['peak_observed_weight'] for v in blocks.values()),
        min_cash=min(v['min_cash'] for v in blocks.values()),max_oz=max(v['max_oz'] for v in blocks.values()))


def account(engine, plan, orders, month, costs, scale, is_pac, prices, archive):
    cls=tracker(engine.Account,engine.INITIAL*scale)
    tracked=cls(costs)
    book=engine._account(plan,orders,monthly=month*scale,costs=costs,is_pac=is_pac,account_factory=lambda _:tracked)
    summary=book['summary']
    if summary['margin_closeouts'] or summary['invalid_nav']:
        raise ArithmeticError('Verificare intervento del margine o NAV.')
    years,metrics=holding_data(tracked.years_held,tracked.daily_holding)
    basis=funding_basis(plan,book['trades'])
    independent=per_account(book,prices,basis,costs.long_rate,costs.short_rate)
    for year,a in book['annual'].items():
        same(a['exposure'],years[year]['time_mean_weight'])
        years[year].update(funding_basis_usd_year=basis[int(year)][0],
                           market_check_residual=a['gross_market_pnl']-independent[int(year)]['starting_inventory_pnl']-independent[int(year)]['trades_at_midpoint_pnl'])
    same(summary['final'],summary['contributed']+summary['gross_market_pnl']-sum(summary['costs'].values())-summary['liquidation_reserve'])
    flow_oz=sum(m[3] for m in tracked.same_open)
    nonzero=sum(m[3]>0 for m in tracked.same_open)
    ledger={k:book[k] for k in FIELDS}
    signature=sha(ledger)
    if archive:
        for key in (*FIELDS,'summary','annual'):
            if archive[key]!=book[key]:
                raise ArithmeticError('Replay diverso dal principale: '+key)
    cash=engine.INITIAL*scale+sum(f[1] for f in book['flows'])-sum(f[-1] for f in book['funding'])
    for t in book['trades']:
        cash-=t['qty']*t['fill']+t['commission']+t['slippage']+t['spread_stress']
    same(cash, summary['residual_cash'])
    oz=sum(t['qty'] for t in book['trades'])
    same(oz,summary['position_oz'])
    bid,ask=book['last_quote']
    nav=cash+oz*(bid+ask)/2-abs(oz)*((ask-bid)/2*(1+costs.spread_markup)+costs.commission+costs.slippage)
    same(nav,summary['final'])
    return dict(summary=summary, annual=book['annual'], holdings=metrics, annual_holdings=years,
                cash_reconciliation_usd=cash-summary['residual_cash'],nav_reconciliation_usd=nav-summary['final'],
                same_open_flow=dict(deposits=len(book['flows']),reviewed_with_flow=len(tracked.same_open),
                    fills_with_incremental_buy=nonzero,incremental_bought_oz=flow_oz,
                    conditional_purchases=[v for v in tracked.same_open if v[3]>0]),
                ledger_sha256=signature,calendar_checked_against_archive=bool(archive)), book['trades']


def normalized_granularity(larger,standard):
    out={}
    for name in ('final','profit','position_oz','residual_cash','gross_market_pnl','liquidation_reserve','turnover'):
        out[name]=larger[name]/10-standard[name]
    out['costs']={k:v/10-standard['costs'][k] for k,v in larger['costs'].items()}
    out['drawdown_difference_pp']=100*(larger['drawdown']-standard['drawdown'])
    out['exposure_difference_pp']=100*(larger['exposure']-standard['exposure'])
    out['executions_difference']=larger['executions']-standard['executions']
    same(out['final'],out['gross_market_pnl']-sum(out['costs'].values())-out['liquidation_reserve'])
    return out


def rate_bridge(a,zero,rate):
    rows={}
    for year,record in a['annual'].items():
        ref=zero['annual'][year]
        fixed=zero['annual_holdings'][year]['funding_basis_usd_year']*rate
        b=bridge(record,ref)
        b['funding_direct_on_zero_rate_position']=-fixed
        b['funding_feedback_on_held_position']=fixed-record['costs']['funding']
        b['total_sizing_feedback']=b['market']+sum(b[k] for k in ('commission','spread','spread_stress','slippage','reserve','funding_feedback_on_held_position'))
        same(b['profit_difference'], b['funding_direct_on_zero_rate_position']+b['total_sizing_feedback'])
        rows[year]=b
    return dict(annual=rows,total={k:sum(v[k] for v in rows.values()) for k in next(iter(rows.values()))})


def matrix(comps, full_years):
    rows={}
    for lhs,rhs in (('original','pac'),('always_long','pac'),('original','always_long'),('risk_50','original'),
                    ('risk_75','original'),('risk_50','always_long'),('risk_75','always_long'),('risk_50','pac'),('risk_75','pac')):
        if lhs not in comps or rhs not in comps:
            continue
        a,b=comps[lhs],comps[rhs]
        years={}
        for yr, ar in a['annual'].items():
            br=b['annual'][yr]
            years[yr]=dict(required=int(yr) in full_years,twr_gap_pp=100*(ar['twr']-br['twr']),**bridge(ar,br))
        required=[r['twr_gap_pp'] for r in years.values() if r['required']]
        totals=bridge(a['summary'],b['summary'])
        same(totals['profit_difference'],sum(v['profit_difference'] for v in years.values()))
        yled=[int(y) for y,r in years.items() if r['required'] and r['twr_gap_pp']>1e-9]
        rows[lhs+'_minus_'+rhs]=dict(total=totals,years=years,won=yled,worst_twr_gap_pp=min(required),
                                    count_lost_or_tied=len(required)-len(yled))
    return rows


def build(root, dest):
    spec_path=dest/'prereg.json'
    pre=json.loads(spec_path.read_text())
    study=FrozenStudy(root)
    spec, original, _, engine, orig_orders=study.load(JOB)
    fr=spec['freeze']; plan=study.plan
    if (pre['source_job'],pre['release'],pre['grid_sha256'])!=(JOB,fr['version'],fr['inputs'][fr['grid']]):
        raise ValueError('Protocollo e fonte divergenti.')
    plans={arm:transform(orig_orders,arm) for arm in ARMS}
    sched={}
    for k,orders in plans.items():
        request,loss=independent_schedule(plan,orders)
        if (request,loss)!=engine._assign_orders(plan,orders):
            raise ArithmeticError('Calendario indipendente diverso')
        sched[k]=(list(request),loss)
    if len({sha(v) for v in sched.values()})!=1:
        raise ArithmeticError('Calendari fra bracci incomparabili')
    costs={s:engine.SCENARIOS[s] for s in MAIN}
    for label in RATES:
        costs[label]=replace(costs['base'],long_rate=int(label.split('_')[1])/100)
    prices=annual_prices(plan)
    cases={};grains={}; funding={}; flows={}; all_trades={}
    for scale,labels,arms in [(1,MAIN,(*ARMS,'pac')),(10,MAIN,('original','always_long','pac')),(1,RATES,('original','always_long','pac'))]:
        for label in labels:
            for month in (0,500):
                key=f'{scale}x-{label}-{month}'
                tag=f'{label}-{month}'
                archived=archived_book(root/'jobs'/JOB,tag,original) if scale==1 and label in MAIN else {}
                result={}; trades={}
                for k in arms:
                    role='pac' if k=='pac' else 'strategy'
                    archive=archived.get(role) if k in ('original','pac') else None
                    act,tr=account(engine,plan,plans.get(k,{}),month,costs[label],scale,k=='pac',prices,archive)
                    result[k]=act
                    trades[k]=tr
                    if scale==1 and k in FRACTIONS:
                        checks=engine.comparison(act,archived['pac'],fr['full_years'],{y:engine.coverage(plan,y) for y in fr['full_years']},monthly=month)
                        act['protocol_pass']=checks['passed']
                all_trades[key]=trades
                cases[key]=dict(cost=asdict(costs[label]),multiplier=scale,monthly_usd=month*scale,accounts=result,paired=matrix(result,fr['full_years']))
                if month:
                    base=all_trades[f'{scale}x-{label}-0']
                    flows[key]={k:flow_difference(trades[k],base[k]) for k in arms}
                if scale==10:
                    base=cases[f'1x-{tag}']['accounts']
                    grains[tag]={k:normalized_granularity(result[k]['summary'],base[k]['summary']) for k in arms}
                if label in RATES:
                    base=cases[f'1x-fund_0-{month}']['accounts']
                    funding[tag]={k:rate_bridge(v,base[k],costs[label].long_rate) for k,v in result.items()}
                    if label!='fund_2':
                        equivalent='base' if label=='fund_5' else 'neutral'
                        for k in arms:
                            if result[k]['ledger_sha256']!=cases[f'1x-{equivalent}-{month}']['accounts'][k]['ledger_sha256']:
                                raise ValueError('Casi coincidenti non replicati')
    metadata=dict(measured_utc=datetime.now(timezone.utc).isoformat(),source_job=JOB,release=fr['version'],
                  source_engine_sha256=fr['source_sha256']['engine.py'],grid_sha256=pre['grid_sha256'],
                  start=fr['start'],end=fr['end'],full_years=fr['full_years'],
                  prereg_sha256=digest(spec_path),algorithm_sha256=digest(Path(__file__)),
                  requested=len(orig_orders),assigned=len(sched['original'][0]),rejected=sched['original'][1],
                  calendar_digest=sha(sched['original']),signal_digests={k:sha(object_pairs(v)) for k,v in plans.items()},
                  original_job_result_sha256=digest(root/'jobs'/JOB/'result.json'),
                  distinct_design_rows=len(cases),physical_account_replays=sum(len(v['accounts']) for v in cases.values()))
    report=dict(metadata=metadata,cases=cases,granularity_delta_normalized=grains,
                funding_rate_attribution_vs_zero=funding,buy_comparison_500_vs_0=flows)
    atomic_json(dest/'dettaglio.json.gz',report,compressed=True)
    return report


def verify_queue(root,dest,report):
    out={}
    with sqlite3.connect((root/'queue.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        for arm,alias in QUEUE_ALIASES.items():
            rows=db.execute('SELECT id,artifact FROM jobs WHERE alias=? AND artifact IS NOT NULL',(alias,)).fetchall()
            if not rows:
                continue
            if len(rows)!=1:
                raise ValueError('Alias non univoco: '+alias)
            job=rows[0][0]
            result=json.loads((root/'jobs'/job/'result.json').read_text())
            if result['signal_digest']!=report['metadata']['signal_digests'][arm]:
                raise ValueError('Digest ordini non corrispondente a '+alias)
            for tag in result['scenarios']:
                for role in ('strategy','pac'):
                    a=report['cases']['1x-'+tag]['accounts'][arm if role=='strategy' else role]
                    archived=archived_book(root/'jobs'/job,tag,result)[role]
                    if a['ledger_sha256']!=sha({k:archived[k] for k in FIELDS}) or a['summary']!=archived['summary']:
                        raise ValueError('Esito divergente da '+alias+' '+tag)
            out[alias]=dict(job=job,release=result['source_release'],signal_digest=result['signal_digest'],
                            result_sha256=digest(root/'jobs'/job/'result.json'),matched_scenarios=list(result['scenarios']))
    atomic_json(dest/'confronto-coda.json',dict(utc=datetime.now(timezone.utc).isoformat(),results=out))
    return out


def render(dest,report):
    meta=report['metadata']
    cases=report['cases']
    labels=dict(original='G114',always_long='Sempre long',pac='PAC',risk_50='Target ×0,50',risk_75='Target ×0,75')
    def num(v):
        return f'{v:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
    def pct(v):
        return num(100*v)+'%'
    def fmt(values):
        return '| '+' | '.join(str(v) for v in values)+' |'
    def gap(c,pair):
        return c['paired'][pair]['total']['profit_difference']
    def table(header,numeric):
        return [fmt(header),fmt(['---']*(len(header)-numeric)+['---:']*numeric)]
    lines=['# G114-04-LF · effetto del taglio al 50% su un calendario comune','',
           'Astra Pro, dal 21 maggio 2010 al 13 novembre 2026, con 10.000 USD iniziali e 500 USD mensili nello scenario base, il vantaggio di G114 sul PAC è **28.070,20 USD**. Un conto sempre long che ribilancia alle medesime revisioni supera il PAC di **1.801,32 USD**. Il restante **26.268,87 USD** misura il contributo storico del taglio al 50% e dei suoi effetti sulle quantità successive. Il drawdown giornaliero è **50,01%** per G114, **55,84%** per il controllo e **56,09%** per il PAC.','',
           '[Preregistrazione](prereg.json) · [Tabelle in JSON](sintesi.json) · [Tutte le annualità, l’esposizione e le riconciliazioni, JSON gzip](dettaglio.json.gz) · [Verifica dei due figli sulla coda](confronto-coda.json) · [Codice riproducibile](../../../lean/gold/g114_diagnostics.py)','',
           '## Calendario e conto continuo','',
           'Le '+str(meta['requested'])+' richieste includono il warm-up. Entro il conto ci sono '+str(meta['assigned'])+' revisioni assegnate e '+str(meta['rejected'])+' richieste respinte. Il controllo e i due figli riutilizzano le richieste del genitore, comprese scadenze, target ripetuti, filtri intraday e revisioni saltate. Il PAC acquista con la liquidità disponibile alle consuete scadenze. Tutti e sei i ledger PAC e G114 sono stati riprodotti esattamente. I conti restano separati tra gli scenari con e senza versamenti.','',
           *table(['Scenario','G114 − PAC USD','Sempre long − PAC USD','G114 − sempre long USD','Anni G114 > PAC','Anni G114 > sempre long'],5)]
    compact={}
    for name in MAIN:
        for m in (500,0):
            key=f'{name}-{m}';c=cases['1x-'+key]
            a=c['accounts']
            compact[key]={}
            for arm,act in a.items():
                s=act['summary']
                compact[key][arm]=dict(final=s['final'],dd=s['drawdown'],cash=s['residual_cash'],oz=s['position_oz'],
                    mean_weight=s['exposure'],peak_entry_weight=s['peak_entry_exposure'],funding=s['costs']['funding'],
                    **act['holdings'])
            p=c['paired']
            lines.append(fmt([key,num(gap(c,'original_minus_pac')),num(gap(c,'always_long_minus_pac')),
                         num(gap(c,'original_minus_always_long')),f"{len(p['original_minus_pac']['won'])}/15",
                         f"{len(p['original_minus_always_long']['won'])}/15"]))
    lines+=['','Sul base con versamenti il P&L lordo di G114 supera il controllo ribilanciato di 29.581,65 USD. I costi aggiuntivi di finanziamento ammontano a 2.857,49 USD. Spread, commissioni e slippage aggiuntivi assorbono 450,14 USD e la differenza della riserva finale 5,14 USD. Rispetto al PAC, G114 paga **2.705,13 USD in più** di finanziamento.','',
            '## Once, liquidità e acquisti finanziati dagli apporti','',
            *table(['Scenario','Conto','Once finali','Cassa finale USD','Once medie','Cassa media USD','Esposizione media','Picco in detenzione','Tempo oltre 100%','Finanziamento USD','Once incrementali alla stessa apertura del versamento'],9)]
    for m in (500,0):
        for arm in ('original','always_long','pac'):
            a=cases[f'1x-base-{m}']['accounts'][arm]
            s,h=a['summary'],a['holdings']
            lines.append(fmt([f'base-{m}',labels[arm],s['position_oz'],num(s['residual_cash']),num(h['time_mean_oz']),
                num(h['time_mean_cash']),pct(s['exposure']),pct(h['peak_observed_weight']),pct(h['above_one_fraction']),
                num(s['costs']['funding']),a['same_open_flow']['incremental_bought_oz']]))
    lines+=['','Quantità, cassa ed esposizione medie pesano lo stato osservato per il tempo fino al successivo evento, includendo chiusure e weekend. Il picco osserva i mark H1 e i rollover. Il tempo oltre il 100% usa nozionale al midpoint diviso per NAV liquidabile e una tolleranza numerica di 10⁻¹². Un conto interamente investito può superare il 100% durante la detenzione quando i rollover erodono la cassa. La soglia di ingresso 1× e il drawdown a fine giornata restano quelli del protocollo.','',
            'La colonna sulle once incrementali ricalcola il solo ordine contemporaneo senza l’ultimo versamento, a inventario preesistente identico. La differenza fra i due interi percorsi comprende anche acquisti anticipati, rinviati o ridimensionati. G114 compra cumulativamente 745 once nel base-500 e 189 nel base-0, inclusi i riacquisti dopo riduzioni. Il PAC compra rispettivamente 44 e 8 once. Le serie complete distinguono questo effetto complessivo dal contributo locale.','',
            '## Granularità del contratto','',
            'Il conto maggiorato parte da 100.000 USD. L’apporto mensile diventa 5.000 oppure resta zero. Per entrambi i conti il lotto minimo resta 1 oncia e ogni costo è proporzionale alle once o al nozionale. Dopo la divisione per dieci, il passo economico equivale a 0,1 oncia. I risultati misurano l’arrotondamento e le sue conseguenze sul cammino delle quantità in questo modello.','',
            *table(['Scenario equivalente','Eccesso G114 − PAC standard USD','Eccesso ×10 normalizzato USD','Differenza USD','Eccesso sempre long − PAC ×10 normalizzato USD'],4)]
    for name in MAIN:
        for m in (500,0):
            key=f'{name}-{m}'
            one,ten=cases['1x-'+key],cases['10x-'+key]
            x=gap(one,'original_minus_pac'); y=gap(ten,'original_minus_pac')/10
            lines.append(fmt([key,num(x),num(y),num(y-x),num(gap(ten,'always_long_minus_pac')/10)]))
    lines+=['','## Finanziamento long isolato','',
            'Spread, commissione, slippage e tasso short restano quelli del caso base. Il tasso long è costante e ipotetico. Ogni rollover modifica entrambi i conti prima di ogni successivo acquisto. Per ciascuna riga, il costo diretto applica il tasso alle posizioni del percorso a tasso zero. Il residuo economico ricostruisce P&L di mercato, variazione degli attriti, costo dei rollover sulle quantità mutate e riserva.','',
            *table(['Tasso long','Flusso mensile USD','G114 − PAC USD','Sempre long − PAC USD','Taglio 50% vs sempre long USD','Δ G114 vs tasso zero USD','Diretto su once fisse USD','Ridimensionamento USD'],7)]
    for m in (500,0):
        for label in RATES:
            key=f'{label}-{m}';c=cases['1x-'+key];b=report['funding_rate_attribution_vs_zero'][key]['original']['total']
            lines.append(fmt([label.split('_')[1]+'%',m,num(gap(c,'original_minus_pac')),num(gap(c,'always_long_minus_pac')),
                num(gap(c,'original_minus_always_long')),num(b['profit_difference']),num(b['funding_direct_on_zero_rate_position']),
                num(b['total_sizing_feedback'])]))
    lines+=['','## Rischio e segmenti parziali','',
            *table(['Scenario','Eccesso ×0,50 USD','DD ×0,50','Anni vinti ×0,50','Eccesso ×0,75 USD','DD ×0,75','Anni vinti ×0,75'],6)]
    for name in MAIN:
        for m in (500,0):
            key=f'{name}-{m}';c=cases['1x-'+key];row=[key]
            for arm in FRACTIONS:
                pair=c['paired'][arm+'_minus_pac']
                row.extend([num(pair['total']['profit_difference']),pct(c['accounts'][arm]['summary']['drawdown']),f"{len(pair['won'])}/15"])
            lines.append(fmt(row))
    lines+=['','Nel base-500, il target dimezzato porta il drawdown al 26,51% e il saldo 17.917,38 USD sotto il PAC. Il target ×0,75 chiude 4.414,25 USD sopra il PAC con drawdown 39,38%. Nessuna delle due varianti supera il protocollo nei sei scenari.','',
            *table(['Anno','Periodo','Eccesso monetario G114 − PAC USD','Scarto TWR G114 − PAC pp','Eccesso G114 − sempre long USD','Scarto TWR G114 − sempre long pp'],4)]
    base=cases['1x-base-500']['paired']
    for year,row in base['original_minus_pac']['years'].items():
        ctl=base['original_minus_always_long']['years'][year]
        lines.append(fmt([year,'Completo' if row['required'] else 'Parziale',num(row['profit_difference']),num(row['twr_gap_pp']),
                          num(ctl['profit_difference']),num(ctl['twr_gap_pp'])]))
    lines+=['','Nel 2026 parziale il contributo di +12.053,38 USD vale il 42,94% dell’eccesso cumulato sul PAC. Il 2010 parziale contribuisce +121,06 USD. Entrambi restano nel saldo e sono esclusi dal conteggio delle quindici annualità complete.','',
            '## Riproduzione','',
            'La procedura richiede gli input HistData autorizzati e il congelamento originale nel deposito operativo GOLD. Gli hash della specifica e del segnale e il calendario sono registrati nei metadati. La verifica dei conti comprende NAV e cassa da eseguiti e rollover, P&L da inventario a inizio anno e variazioni di posizione, riserva, esposizione e confronto con le serie originali. Il protocollo misura il drawdown giornaliero. I mark orari descrivono il rischio di detenzione durante lo storico osservato.','',
            '```bash','python3 -m lean.gold.g114_diagnostics --output risultati/GOLD-331/g114',
            'python3 -m unittest tests.test_gold_g114_diagnostics -q','```','']
    residual=max(abs(v['residual']) for case in cases.values() for paired in case['paired'].values()
                 for v in [paired['total'],*paired['years'].values()])
    stats=dict(summary_by_scenario=compact,meta=meta,max_paired_accounting_residual_usd=residual,
               max_reconstructed_nav_error_usd=max(abs(a['nav_reconciliation_usd']) for c in cases.values() for a in c['accounts'].values()),
               detail_gz_sha256=digest(dest/'dettaglio.json.gz'))
    (dest/'sintesi.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False)+'\n')
    (dest/'README.md').write_text('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,required=True,help='Directory con prereg.json già congelato')
    parser.add_argument('--verify-queue',action='store_true')
    args=parser.parse_args()
    if args.verify_queue:
        with gzip.open(args.output/'dettaglio.json.gz','rt') as stream:
            result=json.load(stream)
    else:
        result=build(args.root,args.output)
        render(args.output,result)
    print(result['metadata'])
    print(verify_queue(args.root,args.output,result))
