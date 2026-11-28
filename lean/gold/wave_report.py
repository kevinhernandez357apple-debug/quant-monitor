"""Esiti dei 24 esperimenti preregistrati, stabilità appaiata e controlli storici."""
from collections import defaultdict
from contextlib import closing
from html import escape
import json
import sqlite3

from .checkpoint import fmt, row, table, write_html
from .coordinator import ROOT, atomic


def make(root=ROOT):
    dest=root/'verifiche'
    old=json.loads((dest/'copertura-107.json').read_text())
    plan=json.loads((dest/'prereg-lotto-24.json').read_text())
    old_by={r['alias']:r for r in old['configs']}
    tested=[]
    with closing(sqlite3.connect((root/'queue.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        for cfg in sorted(plan['configs'],key=lambda c:c['id']):
            job=db.execute('SELECT * FROM jobs WHERE alias=? AND artifact IS NOT NULL ORDER BY rowid LIMIT 1',(cfg['id'],)).fetchone()
            if job is None:
                raise ValueError('Esito mancante per '+cfg['id'])
            result=row(job)
            if result['config']!=cfg:
                raise ValueError('Regola differente dalla preregistrazione '+cfg['id'])
            tested.append(result)
    by_card=defaultdict(list)
    items=[]; summaries=[]; annual=[]; controls=[]; pairs=[]
    for r in tested:
        cfg=r['config'];alias=r['alias'];case=r['cases']['base-500']
        stats=case['strategy'];costs=stats['costs']
        by_card[r['card']].append(r)
        refrows=[]
        for alias_control in cfg['controls']:
            ref=old_by.get(alias_control) or next((z for z in tested if z['alias']==alias_control),None)
            if ref is None:
                raise ValueError('Controllo con alias non registrata '+alias_control)
            refcase=ref['cases']['base-500']; refannual={v['year']:v for v in refcase['annual']}
            match=[(v['year'],(v['strategy_twr']-refannual[v['year']]['strategy_twr'])*100)
                   for v in case['annual'] if v['required'] and v['complete'] and refannual[v['year']]['complete']]
            refrows.append(dict(control=alias_control,balance_difference_usd=case['delta']-refcase['delta'],
                                drawdown_difference_pp=100*(stats['drawdown']-refcase['strategy']['drawdown']),
                                annual_net_twr_difference_pp=dict(match)))
            controls.append((alias,alias_control,fmt(refrows[-1]['balance_difference_usd']),sum(d>0 for y,d in match),
                             fmt(min(d for y,d in match)),fmt(refrows[-1]['drawdown_difference_pp'])))
        for y in case['annual']:
            annual.append([alias,y['year'], 'intero' if y['required'] and y['complete'] else 'parziale o incompleto',
                           fmt(100*y['strategy_twr']),fmt(100*y['pac_twr']),fmt(y['excess_pp'])])
        summaries.append([alias, r['family'],len(case['won']),', '.join(map(str,case['lost'])),fmt(case['worst_pp']),
                          fmt(stats['final']),fmt(case['delta']),fmt(stats['drawdown']*100),fmt(stats['exposure']*100),
                          stats['executions'],fmt(sum(costs.values())-costs['funding']),fmt(costs['funding']),
                          fmt(r['cases']['neutral-500']['delta']),fmt(r['cases']['adverse-500']['delta'])])
        items.append(dict(result=r,relative_to_controls=refrows))
    stability=[]
    for card,rows in by_card.items():
        if len(rows)!=2: raise ValueError('Numero inatteso di varianti '+card)
        a,b=(r['cases']['base-500'] for r in rows)
        diff_annual=[(x['year'],x['excess_pp']-y['excess_pp']) for x,y in zip(a['annual'],b['annual'],strict=True) if x['required']]
        if any(x['year']!=y['year'] for x,y in zip(a['annual'],b['annual'],strict=True)): raise ValueError('Calendari diversi')
        worst=max(diff_annual,key=lambda item:abs(item[1]))
        same=len(set(a['won'])&set(b['won']))+len(set(a['lost'])&set(b['lost']))
        stability.append(dict(card=card,first=rows[0]['alias'],second=rows[1]['alias'],same_annual_verdict=same,
                              max_abs_annual_delta_pp=abs(worst[1]),max_year=worst[0],
                              saldo_difference_usd=a['delta']-b['delta'],parameters=[r['config']['params'] for r in rows]))
        pairs.append((card,escape(str(rows[0]['config']['params'])),escape(str(rows[1]['config']['params'])),same,
                      fmt(abs(worst[1])),worst[0],fmt(a['delta']-b['delta'])))
    info=dict(prereg_utc=plan['timestamp_utc'],checkpoint=107,asset='XAU/USD',results=items,pairs=stability)
    atomic(dest/'risultati-lotto-24.json',info)
    desc='<p>Confronto di 24 configurazioni in otto famiglie con il PAC sullo stesso CFD oro, 10.000 USD iniziali e 500 al mese. I 15 anni civili completi sono 2011–2025. Ogni conto prosegue oltre i confini annuali. Un anno vinto richiede TWR netto strettamente superiore. I saldi includono il 2010 e il 2026 parziali. Limite di drawdown 35%.</p>'
    desc+=table(['Configurazione','Famiglia','Anni vinti','Anni persi o pari','Peggior Δ pp','Saldo USD','Δ PAC USD','DD %','Esposizione media assoluta %','Esecuzioni','Attriti USD escl. funding','Funding USD','Δ PAC funding zero USD','Δ PAC avverso USD'],summaries)
    desc+='<h2>Stabilità delle due varianti</h2><p>La colonna degli anni concordi conta gli anni con lo stesso esito rispetto al PAC. Il massimo scarto misura la distanza assoluta tra i due TWR nello stesso anno. I parametri riportano anche i confronti strutturali tra versioni di un meccanismo. Due osservazioni per scheda costituiscono una sensibilità locale.</p>'
    desc+=table(['Scheda','Variante 01','Variante 02','Anni concordi / 15','Massima distanza pp','Anno','Saldo 01 meno 02 USD'],pairs)
    desc+='<h2>Confronti con i controlli preregistrati</h2>'+table(['Configurazione','Controllo','Saldo meno controllo USD','Anni sopra il controllo','Peggior scarto pp','Δ drawdown pp'],controls)
    desc+='<h2>Rendimenti anno per anno</h2>'+table(['Configurazione','Anno','Copertura','TWR netto strategia %','TWR netto PAC %','Δ punti percentuali'],annual)
    desc+='<p><a href="risultati-lotto-24.json">Dettaglio numerico di tutti gli scenari e dei confronti annuali</a> · <a href="prereg-lotto-24.json">Regole congelate</a></p>'
    write_html(dest/'risultati-lotto-24.html','Secondo lotto GOLD · 24 configurazioni',desc)
    return info


def followup(root=ROOT):
    dest=root/'verifiche'
    targets=json.loads((dest/'prosecuzione-G095-G098.json').read_text())['configurations']
    precontrols=dest/'prereg-controlli-post107.json'
    if precontrols.exists():
        targets=targets+json.loads(precontrols.read_text())['configurations']
    rows=[]; annual=[]; raw=[]
    with closing(sqlite3.connect((root/'queue.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        for cfg in targets:
            job=db.execute('SELECT * FROM jobs WHERE alias=? ORDER BY rowid DESC LIMIT 1',(cfg['id'],)).fetchone()
            if not job or not job['artifact']:
                continue
            r=row(job)
            if r['config']!=cfg:
                raise ValueError('Configurazione differente dal piano congelato')
            kind='Controllo diagnostico' if cfg['card']<'G095' or 'CTRL' in cfg['id'] else 'Prosecuzione'
            raw.append(dict(kind=kind,**r))
            m=r['cases']['base-500']; a=m['strategy']
            rows.append((escape(r['alias']),kind,escape(cfg['hypothesis']),len(m['won']),
                         ', '.join(map(str,m['lost'])),fmt(m['worst_pp']),fmt(a['final']),fmt(m['delta']),
                         fmt(a['drawdown']*100),fmt(a['exposure']*100),fmt(a['costs']['funding']),
                         fmt(r['cases']['neutral-500']['delta'])))
            for y in m['annual']:
                annual.append((r['alias'],y['year'],'intero' if y['required'] else 'parziale',fmt(100*y['strategy_twr']),
                               fmt(100*y['pac_twr']),fmt(y['excess_pp'])))
    atomic(dest/'prosecuzione-risultati.json',raw)
    html='<p>Quattro ipotesi distinte dopo il lotto di 24 e controlli successivi sulle decisioni di ingresso, di allocazione e di calendario. I controlli sono confronti diagnostici separati nel conteggio scientifico. Tutti entrano nel registro statistico cumulativo.</p>'
    html+=table(['ID','Tipo','Ipotesi','Anni sopra il PAC','Anni persi o pari','Peggior Δ pp','Saldo USD','Δ PAC USD','DD %','Esposizione %','Funding USD','Δ PAC senza funding USD'],rows)
    html+='<h2>Anno per anno</h2>'+table(['ID','Anno','Copertura','TWR strategia %','TWR PAC %','Δ pp'],annual)
    html+='<p><a href="prosecuzione-risultati.json">Dati completi nei sei scenari</a></p>'
    write_html(dest/'prosecuzione-risultati.html','GOLD · Prosecuzione e controlli',html)


if __name__=='__main__':
    make()
    if (ROOT/'verifiche/prosecuzione-G095-G098.json').exists():
        followup()
