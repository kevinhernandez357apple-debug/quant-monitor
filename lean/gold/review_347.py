"""Congela i 16 job 27–28 e applica i criteri dichiarati nel loro codice preregistrato."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from .astra_continuation import CONTROL_ID, connection, reference_accounts, validate_accounts
from .astra_export import SCENARIOS, compact, digest, relative_text, safe_data, store

FOLDER = 'risultati/GOLD-347'
BASE = 'risultati/GOLD-331'
FRICTION = ('spread','commission','slippage','spread_stress')


def summarize(scenario):
    a = scenario['strategy']['summary']
    c = scenario['comparison']
    return dict(final=a['final'], pac=scenario['pac']['summary']['final'], delta=c['end_delta_usd'],
                annual_won=len(c['years_won']), years_won=c['years_won'], years_lost_or_tied=c['years_lost'],
                worst_pp=c['worst_excess_pp'], dd=a['drawdown'], execution_cost=sum(a['costs'][k] for k in FRICTION),
                costs=a['costs'], exposure=a['exposure'], turnover=a['turnover'], executions=a['executions'],
                annual_excess_pp={str(row['year']):row['excess_pp'] for row in c['annual'] if row['required']},
                passed=c['passed'])


def decision(child, parent):
    c,p=child['base-500'],parent['base-500']
    conditions={}
    for tag in ('base-500','base-0'):
        conditions['dd_'+tag]=child[tag]['dd'] <= .35
        conditions['wins_'+tag]=child[tag]['annual_won'] >= parent[tag]['annual_won']
    conditions['worst_base_500']=c['worst_pp']-p['worst_pp'] >= 1.
    for tag in ('adverse-500','neutral-500'):
        conditions['worst_'+tag]=child[tag]['worst_pp'] >= parent[tag]['worst_pp']-1.
    conditions['friction_base_500']=c['execution_cost'] <= 1.10*p['execution_cost']+.01
    return dict(criteria=conditions,passed=all(conditions.values()),failed=[k for k,v in conditions.items() if not v])


def checksums(src, target):
    totals={}
    for name in ('result.json',*(s+'.json.gz' for s in SCENARIOS)):
        data=(src/name).read_bytes()
        store(target/name,safe_data(name,data))
        totals[name]=digest(data)
        if digest((target/name).read_bytes())!=totals[name]:
            raise ValueError('Copia divergente '+name)
    return totals


def export(source,repo,queue):
    dest=repo/FOLDER
    base=json.loads((repo/BASE/'manifest.json').read_text())
    previous={x['job']:x for x in base['items']}
    db=connection(queue)
    utc=queue.with_suffix('.utc').read_text().strip()
    epoch=datetime.fromisoformat(utc).timestamp()
    rows=list(db.execute("""SELECT j.id,j.alias,j.version,j.status,j.attempts,j.config,j.updated,p.tranche,p.added
        FROM jobs j LEFT JOIN proposals p ON p.job=j.id WHERE j.artifact IS NOT NULL ORDER BY j.id"""))
    new=[x for x in rows if x['id'] not in previous]
    ids={j['id'] for j in rows}
    if (len(previous),len(new),len(ids))!=(331,16,347) or ids!=set(previous)|{j['id'] for j in new} or {j['tranche'] for j in new}!={27,28}:
        raise ValueError('Il set congelato deve contenere tutti e soli i 331 più le tranche 27/28.')
    unique={j['version'] for j in new}
    if len(unique)!=1:
        raise ValueError('Release incoerente')
    version=unique.pop()
    rel=source/'versions'/version
    def normal_copy(src,target):
        raw=relative_text(src.read_text(),source,Path(__file__).resolve().parents[2]).encode()
        store(target,safe_data(target.name,raw))
    for j in new:
        checksums(source/'jobs'/j['id'],dest/'jobs'/j['id'])
    for name in ('piano-27-28.json','preparazione-lotti-27-28.json','lotti/lotto-27.json','lotti/lotto-28.json'):
        normal_copy(source/'verifiche/astra'/name,dest/'registro'/name)
    for j in new:
        normal_copy(source/'specs'/(j['id']+'.json'),dest/'specs'/(j['id']+'.json'))
    baseline_pre=[x for x in (source/'verifiche/astra').glob('prereg-????????????????.json') if
                  {z['id'] for z in json.loads(x.read_text())['configs']}=={j['alias'] for j in new}]
    if len(baseline_pre)!=1:raise ValueError('Preregistrazione del lotto ambigua')
    normal_copy(baseline_pre[0],dest/'registro'/baseline_pre[0].name)
    registration=json.loads(baseline_pre[0].read_text())
    normal_copy(rel/'freeze.json',dest/'versions'/version/'freeze.json')
    frozen=json.loads((rel/'freeze.json').read_text())
    for fname,expected in frozen['source_sha256'].items():
        raw=(rel/'lean/gold'/fname).read_bytes()
        if digest(raw)!=expected:raise ValueError('Sorgente divergente')
        store(dest/'versions'/version/'lean/gold'/fname,safe_data(fname,raw))
    counts={s:Counter() for s in SCENARIOS}
    added={s:Counter() for s in SCENARIOS}
    reference=reference_accounts(repo/'risultati/GOLD-01/jobs'/CONTROL_ID)
    items=[]
    review=[]
    max_error=0.
    families={}
    results={}
    for row in rows:
        job=row['id']
        d=repo/previous[job]['directory'] if job in previous else dest/'jobs'/job
        result=json.loads((d/'result.json').read_text())
        if (result['id'],result['config'],result['source_release'])!=(job,row['alias'],row['version']):
            raise ValueError('Alias o versione discordanti')
        if job in previous and digest((d/'result.json').read_bytes())!=previous[job]['sha256']['result.json']:
            raise ValueError('Il precedente archivio risulta mutato')
        results[row['alias']]=result
        for s,sc in result['scenarios'].items():
            c=sc['comparison']
            sign='above' if c['end_delta_usd']>0 else 'below' if c['end_delta_usd']<0 else 'equal'
            counts[s][sign]+=1;counts[s]['passed']+=int(c['passed'])
            if job not in previous:
                added[s][sign]+=1;added[s]['passed']+=int(c['passed'])
    for s in SCENARIOS:
        for k in ('above','below','equal','passed'):
            if counts[s][k]-added[s][k]!=base['scenarios'][s].get(k,0):raise ValueError('Cumulativo divergente '+s)
    gate_text=None
    for row in sorted(new,key=lambda v:(v['tranche'],v['alias'])):
        job,alias=row['id'],row['alias'];cfg=json.loads(row['config']);parent=cfg['paired_control']
        run=dict(db.execute('SELECT started,ended FROM runs WHERE job=? ORDER BY attempt LIMIT 1',(job,)).fetchone())
        if not registration['utc']<=row['added']<=run['started']<=run['ended']<=utc:
            raise ValueError('Preregistrazione o completamento incompatibile '+job)
        if gate_text is None:gate_text=cfg['next_step']
        if gate_text!=cfg['next_step']:raise ValueError('Criteri di giudizio non uniformi')
        folder=dest/'jobs'/job
        audit=validate_accounts(folder,reference)
        max_error=max(max_error,max(v['max_account_error_usd'] for v in audit.values()))
        item=dict(job=job,alias=alias,release=version,tranche=row['tranche'],kind=cfg['research_kind'],stage=row['status'],
                  config='specs/'+job+'.json',directory='jobs/'+job,added=row['added'],run=run,
                  result_sha256=digest((folder/'result.json').read_bytes()),ledger_sha256={tag:digest((folder/(tag+'.json.gz')).read_bytes()) for tag in SCENARIOS})
        items.append(item)
        cases={tag:summarize(results[alias]['scenarios'][tag]) for tag in SCENARIOS}
        controls={tag:summarize(results[parent]['scenarios'][tag]) for tag in SCENARIOS}
        criteria=decision(cases,controls)
        review.append(dict(alias=alias,job=job,parent=parent,parent_job=results[parent]['id'],parameters=cfg['params'],
                           scenarios=cases,paired_scenarios=controls,criteria=criteria))
        family=families.setdefault(cfg['card'],dict(question=cfg['hypothesis'],kind=cfg['research_kind'],trials=[],eligible=[]))
        family['trials'].append(alias)
        if criteria['passed']:family['eligible'].append(alias)
    for family in families.values():
        family['decision']=('Verificare con replica indipendente prima di un solo approfondimento.' if family['eligible'] else
                            'Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa.')
    gates=dict(gate_verbatim=gate_text,execution_cost_definition=FRICTION,scenario_set=SCENARIOS,families=families,configurations=review)
    store(dest/'criteri-e-risultati.json',compact(gates))
    status=dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status"))
    state=dict(db.execute("SELECT k,v FROM state WHERE k IN ('health','heartbeat','current','paused','preparation')"))
    pending=db.execute("SELECT count(*) FROM jobs WHERE status='pending' AND ready_at<=?",(epoch,)).fetchone()[0]
    table=['# Lotti 27–28 · checkpoint 347','',f"Osservazione {utc}. {len(new)} job aggiuntivi, ciascuno nei sei scenari. "
           f"Il conteggio cumulativo sale da 331 a 347 configurazioni e da 1.986 a 2.082 confronti. Il servizio riferisce **{state['health']}**. "
           f"Nella transazione risultano {pending} pendenti pronti, {status.get('running',0)} attivi, {status.get('blocked_data',0)} bloccati sui dati e {status.get('paused',0)} sospesi.",
           '',f"Dal 21 maggio 2010 al 13 novembre 2026, nel caso base con capitale iniziale di 10.000 USD e versamenti di 500 USD mensili, "
           f"l’incremento registra {added['base-500']['above']} configurazioni sopra il PAC sul saldo, {added['base-500']['below']} sotto e {added['base-500']['equal']} pari. "
           f"Il totale cumulativo registra {counts['base-500']['above']} sopra, {counts['base-500']['below']} sotto e {counts['base-500']['equal']} pari. "
           f"Le promozioni economiche nella base sono {counts['base-500']['passed']}. La finestra annuale comprende 2011–2025.",
           '', '## Decisione sulle cinque griglie','',gate_text,'',
           '| Griglia | Varianti o controlli | Superstiti della griglia | Decisione |','|---|---:|---|---|']
    for card,f in families.items():
        table.append(f"| {card} | {len(f['trials'])} | {', '.join(f['eligible']) or '0'} | {f['decision']} |")
    table+=['','## Confronti con i genitori','',
            'Le differenze nei peggiori eccessi annuali indicano, in punti percentuali, il peggior eccesso sul PAC del figlio meno quello del genitore. '
            'Le due colonne DD si riferiscono al figlio e misurano il drawdown a fine giornata con e senza flussi. '
            'Gli anni sono vinti contro il PAC. Gli attriti includono spread osservato, maggiorazione di spread, commissioni e slippage.',
            '', '| Figlio | Genitore | DD base 500 / 0 | Anni base 500 figlio/genitore | Anni base 0 figlio/genitore | Δ peggiore base 500 | Δ peggiore avverso 500 | Δ peggiore neutro 500 | Attriti base 500 figlio/genitore USD | Criteri mancati |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for r in review:
        l,rhs=r['scenarios'],r['paired_scenarios'];a,b=l['base-500'],rhs['base-500']
        worst=[l[t]['worst_pp']-rhs[t]['worst_pp'] for t in ('base-500','adverse-500','neutral-500')]
        table.append(f"| [{r['alias']}](jobs/{r['job']}/result.json) | {r['parent']} | {a['dd']*100:.2f}% / {l['base-0']['dd']*100:.2f}% | {a['annual_won']}/{b['annual_won']} | {l['base-0']['annual_won']}/{rhs['base-0']['annual_won']} | " +
                     ' | '.join(f'{v:+.2f}' for v in worst)+f" | {a['execution_cost']:.2f}/{b['execution_cost']:.2f} | {', '.join(r['criteria']['failed']) or 'tutti superati'} |")
    table+=['','[Tutti i risultati e i criteri sui sei scenari](criteri-e-risultati.json) · [Manifest con impronte](manifest.json) · [Specifiche](specs/) · [Registro del preparatore](registro/) · [Versione congelata](versions/) · [Checkpoint precedente](../GOLD-331/manifest.json) · [Programma di verifica](../../lean/gold/review_347.py)','']
    store(dest/'README.md','\n'.join(table).encode())
    files={x.relative_to(dest).as_posix():digest(x.read_bytes()) for x in sorted(dest.rglob('*')) if x.is_file() and x!=dest/'manifest.json'}
    manifest=dict(read_utc=utc,total=347,increment=16,scenarios=counts,incremental_scenarios=added,
                  jobset=digest('|'.join(sorted(ids)).encode()),base331_sha256=digest((repo/BASE/'manifest.json').read_bytes()),
                  base331_jobset=base['jobset'],mandate_reference_commit='8aa2ada85a7db1a593a790eed39da1784d25093e',
                  release=version,input_grid_sha256=frozen['inputs'][frozen['grid']],job_counts=status,state=state,pending_ready=pending,
                  max_account_error_usd=max_error,incremental_items=items,prereg=baseline_pre[0].name,
                  runs_sha256=digest(Path(__file__).read_bytes()),files=files)
    store(dest/'manifest.json',compact(manifest));db.close()
    print(utc,counts['base-500'],added['base-500'],max_error,{c:f['eligible'] for c,f in families.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','source','queue'):parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    export(a.source.resolve(),a.repo.resolve(),a.queue.resolve())
