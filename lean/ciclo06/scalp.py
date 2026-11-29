"""Attribute frozen OTC simulations using contemporaneous quotes and unchanged trade rules."""
from collections import defaultdict, deque
from datetime import date, timedelta
from math import floor, isclose
from pathlib import Path
import json

from lean.multi03.core import save, sha
from lean.scalp05 import paths
from lean.scalp05.next_wave import pressure
from lean.scalp05.replay import PERIODS
from lean.audit05 import scalp as audit
from lean.audit05.scalp_b import preceding_closes

PUBLIC = Path(__file__).resolve().parents[2] / 'risultati/CICLO-06/scalping'
PREVIOUS = PUBLIC.parents[1] / 'SCALP-05'
AUDIT = PUBLIC.parents[1] / 'AUDIT-05'
CONFIG = json.loads((PUBLIC/'protocollo.json').read_bytes())
FIELDS = ('gross_mid', 'spread', 'fees', 'slippage', 'funding', 'net', 'turnover')
RULES = CONFIG['rules']


def histories(venue, asset):
    if venue == 'Exness':
        evidence = paths.read(AUDIT/'scalp-b.json.gz')['warmup']
        warm = [r for r in evidence if r['symbol']==asset and r['venue']==venue]
        prior = preceding_closes(warm)
        sessions = ((paths.EPOCH+timedelta(days=n), q.view(paths.DT)) for n,q in audit.sessions(venue,asset))
    else:
        prior = deque(maxlen=20)
        sessions = paths.stream(asset)
        receipts = paths.read(PREVIOUS/('receipt-'+asset+'.json'))['tick_receipts']
        for ym, receipt in receipts.items():
            if sha(paths.TICK/(asset+ym+'.bin'))!=receipt['session_sha']:
                raise ValueError('Tick snapshot changed: '+asset+ym)
    return prior,sessions


def opportunities(venue, asset):
    prior,sessions=histories(venue,asset)
    simulations = defaultdict(dict)
    base_slip=paths.costs(asset,'base')[0]
    stress_slip=paths.costs(asset,'stress')[0]
    cases={'base':(base_slip,1000),'stress':(stress_slip,3000)}
    if venue=='HistData':
        cases.update(lag3=(base_slip,3000),delay5=(base_slip,5000),ideal=(0.,0))
    for day,tape in sessions:
        if day.weekday()>4:
            continue
        opening=(day-paths.EPOCH).days*paths.DAY+14*3600000
        q=tape[tape['t'].searchsorted(opening):]
        if not len(q):
            continue
        gate=int(prior[-1]>prior[0])-int(prior[-1]<prior[0]) if len(prior)==20 else None
        last_idx=q['t'].searchsorted(opening+3600000)
        if last_idx:
            prior.append((q['a'][last_idx-1]+q['b'][last_idx-1])*.5)
        breakout,_=paths.setup(day,q)
        imbalance,_=pressure(day,q)
        signals={r:(imbalance if r=='QI5' else breakout) for r in RULES}
        if breakout is not None and gate!=breakout[1]:
            signals['BO5T']=None
        midq=None
        for rule,sig in signals.items():
            if sig is None:
                continue
            for case,(slip,delay) in cases.items():
                # Use the identical signal; only execution and synthetic-bracket prices change.
                seen=q
                if case=='ideal':
                    if midq is None:
                        midq=q.copy()
                        midq['b']=midq['a']=(q['b']+q['a'])*.5
                    seen=midq
                event,why=paths.path(seen,sig,rule,slip,delay)
                if why=='await_exit':
                    raise ValueError((day,asset,case,rule,'quotes insufficient for exit'))
                if event:
                    ti=seen['t'].searchsorted([event['entry'],event['exit']])
                    if event['entry']//paths.DAY!=event['exit']//paths.DAY:
                        raise ValueError('Cross-day event needs carry and daily marking')
                    # All events settle before 17:00 New York by construction.
                    if int(event['exit']%paths.DAY)>=21*3600000:
                        raise ValueError('Financing timestamp requires review')
                    for name,k in zip(('mid_in','mid_out'),ti):
                        event[name]=float((seen['a'][k]+seen['b'][k])*.5)
                    simulations[rule,case][str(day)]=event
    return simulations


def amounts(event, units, asset, tariff):
    slip,fixed,prop=(0.,0.,0.) if tariff=='ideal' else paths.costs(asset,tariff)[:3]
    side=event['direction']
    entry=event['entry_quote']+side*slip
    exit_price=event['exit_quote']-side*slip
    turnover=units*(entry+exit_price)
    values=dict(gross_mid=side*units*(event['mid_out']-event['mid_in']),
                spread=units*(event['entry_spread']+event['exit_spread']),fees=units*2*fixed+turnover*prop,
                slippage=2*units*slip,funding=0.,turnover=turnover)
    values['net']=units*side*(exit_price-entry)-values['fees']
    difference=values['gross_mid']-sum(values[k] for k in ('spread','fees','slippage','funding'))-values['net']
    if abs(difference)>1e-7:
        raise ArithmeticError(('trade identity',difference))
    return values,abs(difference)


def replay(events, asset, case, monthly, lo, hi):
    tariff=case if case in ('stress','ideal') else 'base'
    slip,fixed,prop=(0.,0.,0.) if tariff=='ideal' else paths.costs(asset,tariff)[:3]
    step=paths.PLAN['policies']['costs'][asset]['step']
    cash=10000.; paid=cash; shares=cash
    rows={}
    returns={}
    start_value=1.
    day=lo
    largest=0.
    while day<=hi:
        if day!=lo and day.day==1:
            shares+=monthly/(cash/shares)
            paid+=monthly; cash+=monthly
        event=events.get(str(day))
        if event:
            entry=event['entry_quote']+event['direction']*slip
            size=step*floor(.5*cash/(entry*(1+prop)+fixed)/step)
            if case=='partial':
                size=step*floor(.5*size/step)
            if size:
                vals,gap=amounts(event,size,asset,tariff)
                cash+=vals['net']
                largest=max(largest,gap)
                rows[str(day)]=dict(**vals,qty=size,direction=event['direction'],signal=event['signal'],
                                    entry=event['entry'],exit=event['exit'],reason=event['reason'],cash=cash)
        if day.month==12 and day.day==31 or day==hi:
            end_value=cash/shares
            returns[str(day.year)]=end_value/start_value-1
            start_value=end_value
        day+=timedelta(days=1)
    return dict(final=cash,paid=paid,twr=cash/shares-1,annual=returns,rows=rows,max_trade_gap_usd=largest)


def totals(rows):
    return {k:sum(r[k] for r in rows) for k in FIELDS}


def summary(wallet, lo, hi):
    rows=wallet['rows']
    values=totals(rows.values())
    cost=sum(values[k] for k in ('spread','fees','slippage','funding'))
    gross=values['gross_mid']
    by_year={y:totals([r for d,r in rows.items() if d[:4]==y]) for y in wallet['annual']}
    for y,yy in by_year.items():
        yy['trades']=sum(d.startswith(y) for d in rows)
        yy['net_flow_adjusted_return']=wallet['annual'][y]
    correct=abs(wallet['final']-wallet['paid']-values['net'])
    if correct>1e-6: raise ArithmeticError(('NAV identity',correct))
    eligible=[v for k,v in by_year.items() if lo<=date(int(k),1,1) and date(int(k),12,31)<=hi]
    return dict(**values,all_in_cost=cost,n=len(rows),positive_complete_gross_years=sum(v['gross_mid']>1e-8 for v in eligible),
                positive_complete_net_years=sum(v['net']>1e-8 for v in eligible),complete_years=len(eligible),
                gross_without_best_complete_year=gross-max((v['gross_mid'] for v in eligible),default=0.),
                gross_without_three_best_trades=gross-sum(sorted((v['gross_mid'] for v in rows.values()),reverse=True)[:3]),
                break_even_cost_fraction=gross/cost if cost else None,
                break_even_one_way_bps=10000*gross/values['turnover'] if values['turnover'] else None,
                observed_one_way_cost_bps=10000*cost/values['turnover'] if values['turnover'] else None,
                annual=by_year,final=wallet['final'],paid=wallet['paid'],twr=wallet['twr'],nav_quadrature=correct,
                max_trade_quadrature=wallet['max_trade_gap_usd'])


def compare(wallet, published, local_ledger=None):
    if abs(wallet['final']-published['final'])>1.e-6 or len(wallet['rows'])!=published['round_trips']:
        raise ValueError(('reference wallet',wallet['final'],published['final'],len(wallet['rows']),published['round_trips']))
    errors={'final_usd':abs(wallet['final']-published['final']), 'trade_usd':None}
    if local_ledger is not None:
        peak=0.
        if len(local_ledger)!=len(wallet['rows']): raise ValueError('reference ledger length')
        for r,v in zip(wallet['rows'].values(),local_ledger):
            for k in ('entry','exit','signal','direction','qty','reason'):
                if r[k]!=v[k]:raise ValueError(('reference ledger',k,r[k],v[k]))
            peak=max(peak,abs(r['net']-v['net']),abs(r['cash']-v['cash_after']),abs(r['fees']-v['fee']))
        if peak>1.e-6:raise ValueError(('reference ledger amounts',peak))
        errors['trade_usd']=peak
    return errors


def fixed_chain(base,stress,opps,asset,rule):
    """Ordered accounting bridge; identify timing/repricing separately from size adjustments."""
    original=base['rows']
    total=sum(r['net'] for r in original.values())
    steps={'base':total}
    unmatched={}
    changed={}
    for label,model in [('stress_fees_base_path','base'),('three_second_base_bracket','lag3'),('stress_trigger_fixed_qty','stress')]:
        path=opps[rule,model]
        pnl=0.;absent=0;timing=0;exits=0
        for d,r in original.items():
            event=path.get(d)
            if event is None:
                absent+=1
                continue
            if event['signal']!=r['signal'] or event['direction']!=r['direction']:
                raise ValueError('signal identity changed')
            vals,_=amounts(event,r['qty'],asset,'stress')
            pnl+=vals['net']
            timing+=event['entry']!=r['entry'] or event['exit']!=r['exit']
            exits+=event['reason']!=r['reason']
        steps[label]=pnl;unmatched[label]=absent;changed[label]={'timing':timing,'reason':exits}
    steps['actual_stress']=sum(r['net'] for r in stress['rows'].values())
    vals=list(steps.values())
    return dict(pnl_at_each_step=steps,
                deltas=dict(zip(('charges_only','one_to_three_second_delay','bracket_slippage_change','sizing_and_admission'),
                                [b-a for a,b in zip(vals,vals[1:])])),
                base_positions_without_counterfactual_fill=unmatched, original_positions_with_changed_execution=changed,
                actual_only_dates=len(stress['rows'].keys()-original.keys()),base_only_dates=len(original.keys()-stress['rows'].keys()))


def run():
    for f,digest in CONFIG['inputs'].items():
        if sha(PUBLIC.parents[2]/f)!=digest:raise ValueError('Frozen dependency changed: '+f)
    primary=paths.read(PREVIOUS/'conti.json.gz')
    refs={}
    for label in ('scalp-conti','scalp-b'):
        for r in paths.read(AUDIT/(label+'.json.gz'))['rows']:
            if r['venue']=='Exness':
                refs[r.get('symbol',r.get('asset')),r['rule'],r.get('tariff',r.get('cost')),r.get('monthly',r.get('deposit'))]=r['book']
    results=[];bridges=[];trades=[]
    for asset in CONFIG['assets']:
        for venue in ('HistData','Exness'):
            opps=opportunities(venue,asset)
            for rule in RULES:
                for period,(lo,hi) in PERIODS.items():
                    if venue=='Exness' and period!='audit23':continue
                    cases=['base','stress']
                    if period=='common':
                        cases+=['partial','delay5','ideal']
                    for dep in (0,500):
                        wallets={}
                        for case in cases:
                            if case=='partial': pcase='base'
                            else: pcase=case
                            w=replay(opps[rule,pcase],asset,case,dep,lo,hi)
                            wallets[case]=w
                            key=dict(venue=venue,asset=asset,rule=rule,period=period,cost=case,deposit=dep)
                            out=dict(**key,**summary(w,lo,hi))
                            if venue=='HistData' and case!='ideal':
                                previous=next(r for r in primary if all(r[k]==v for k,v in
                                              [('asset',asset),('rule',rule),('cost',case),('mode',period),('deposit',dep)]))
                                ledger=paths.CACHE/'livres'/f'{asset}_{rule}_{case}_{dep}_{period}.json.gz'
                                ref=previous['book']
                                out['matched']=compare(w,ref,paths.read(ledger)['rows'])
                                if max((abs(ref['years'][y]-v) for y,v in w['annual'].items()),default=0.)>1.e-9:
                                    raise ValueError((key,'annual TWR mismatch'))
                                for field,original in [('spread','spread'),('slippage','slippage'),('fees','fees'),('funding','carry')]:
                                    if not isclose(out[field],ref[original],abs_tol=1.e-6):
                                        raise ValueError((key,field))
                            elif venue=='Exness':
                                out['matched']=compare(w,refs[asset,rule,case,dep])
                            results.append(out)
                            if case=='base' and not dep and (period=='common' or venue=='Exness'):
                                for d,r in w['rows'].items():
                                    trades.append([venue,asset,rule,d,r['qty'],*[r[k] for k in FIELDS],r['cash']])
                        if period=='common':
                            bridges.append(dict(venue=venue,asset=asset,rule=rule,deposit=dep,
                                                **fixed_chain(wallets['base'],wallets['stress'],opps,asset,rule)))
            print(venue,asset,len(results),'accounts validated',flush=True)
    save(PUBLIC/'conti.json.gz',results)
    save(PUBLIC/'percorsi.json.gz',bridges)
    save(PUBLIC/'trade.json.gz',dict(columns=['venue','asset','rule','date','size',*FIELDS,'cash_after'],rows=trades))
    save(PUBLIC/'ricevuta.json',dict(protocol=sha(PUBLIC/'protocollo.json'),code=sha(Path(__file__)),
         original_accounts=sum('matched'in v for v in results),diagnostics=sum('matched'not in v for v in results),
         accounts=len(results),public_trade_records=len(trades),max_nav_error=max(v['nav_quadrature'] for v in results),
         max_quote_trade_identity_error=max(v['max_trade_quadrature'] for v in results),
         max_original_final_error=max(v['matched']['final_usd'] for v in results if 'matched' in v),
         max_original_trade_error=max(v['matched']['trade_usd'] or 0. for v in results if 'matched' in v),
         outputs={f:sha(PUBLIC/f) for f in ('conti.json.gz','percorsi.json.gz','trade.json.gz')}))


if __name__=='__main__':
    run()
