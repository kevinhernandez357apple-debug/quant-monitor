"""Riconcilia il checkpoint di 331 job GOLD con tre archivi preesistenti e un incremento."""
import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import sqlite3

from .astra_continuation import CONTROL_ID, reference_accounts, validate_accounts
from .astra_export import SCENARIOS, compact, digest, relative_text, safe_data, store

PREVIOUS = '8aa2ada85a7db1a593a790eed39da1784d25093e'
HISTORY = ('risultati/GOLD-01','risultati/GOLD-01-LOTTI-17-20/20261128T131850Z','risultati/GOLD-01-CONTROLLI-21-22')


def export(source,repo,queue):
    dest=repo/'risultati/GOLD-331'
    db=sqlite3.connect(queue.resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    db.execute('BEGIN')
    rows=list(db.execute("""SELECT j.id,j.alias,j.version,j.status,j.attempts,p.tranche,j.artifact
          FROM jobs j LEFT JOIN proposals p ON p.job=j.id WHERE j.artifact IS NOT NULL ORDER BY j.id"""))
    all_ids={j['id'] for j in rows}
    historical={f.parent.name:f.parent for directory in HISTORY for f in (repo/directory/'jobs').glob('*/result.json')}
    new=all_ids-set(historical)
    if len(all_ids)!=331 or len(historical)!=299 or len(new)!=32 or new!={j['id'] for j in rows if j['tranche'] and 23<=j['tranche']<=26}:
        raise ValueError('Il punto di ripresa richiede esattamente il checkpoint 299 più le tranche 23–26.')
    counts={s:Counter() for s in SCENARIOS}
    delta={s:Counter() for s in SCENARIOS}
    maximum=0.
    items=[]
    def portable(file,target):
        text=relative_text(file.read_text(),source,Path(__file__).resolve().parents[2])
        store(target,safe_data(target.name,text.encode()))
    for j in rows:
        job=j['id']
        src=source/'jobs'/job
        folder=historical.get(job,dest/'jobs'/job)
        checks={}
        for name in ('result.json',*(s+'.json.gz' for s in SCENARIOS)):
            path=folder/name
            raw=(src/name).read_bytes()
            if job in new:
                store(path,safe_data(name,raw))
            if digest(path.read_bytes())!=digest(raw):raise ValueError(str(path))
            checks[name]=digest(raw)
        if job in new:
            portable(source/'specs'/(job+'.json'),dest/'specs'/(job+'.json'))
            ref=reference_accounts(repo/HISTORY[0]/'jobs'/CONTROL_ID)
            accounts=validate_accounts(folder,ref)
            maximum=max(maximum,max(v['max_account_error_usd'] for v in accounts.values()))
        item=dict(job=job,alias=j['alias'],tranche=j['tranche'],release=j['version'],status=j['status'],attempts=j['attempts'],
                  directory=str(folder.relative_to(repo)),sha256=checks)
        items.append(item)
        result=json.loads((folder/'result.json').read_text())
        if result['id']!=job or result['source_release']!=j['version'] or set(result['scenarios'])!=set(SCENARIOS):raise ValueError(job)
        for tag,sc in result['scenarios'].items():
            c=sc['comparison']; label='above' if c['end_delta_usd']>0 else 'below' if c['end_delta_usd']<0 else 'equal'
            counts[tag][label]+=1;counts[tag]['passed']+=int(c['passed'])
            if job in new:
                delta[tag][label]+=1;delta[tag]['passed']+=int(c['passed'])
    for version in {r['version'] for r in rows if r['id'] in new}:
        release=source/'versions'/version
        freeze=json.loads((release/'freeze.json').read_text())
        portable(release/'freeze.json',dest/'versions'/version/'freeze.json')
        for name,sha in freeze['source_sha256'].items():
            raw=(release/'lean/gold'/name).read_bytes()
            if digest(raw)!=sha:raise ValueError('Freeze '+name)
            store(dest/'versions'/version/'lean/gold'/name,safe_data(name,raw))
    for name in ('preparazione-lotti-23-24.json','preparazione-lotti-25-26.json',
                 *(f'lotti/lotto-{n}.json' for n in range(23,27))):
        portable(source/'verifiche/astra'/name,dest/'registro'/name)
    records=[dict(x) for x in db.execute("SELECT id,alias,status,reason,next_step FROM jobs WHERE status NOT IN ('rejected','completed')")]
    state=dict(db.execute("SELECT k,v FROM state WHERE k IN ('health','heartbeat','current','paused','preparation')"))
    utc=queue.with_suffix('.utc').read_text().strip()
    ready=db.execute("SELECT count(*) FROM jobs WHERE status='pending' AND ready_at<=?",(datetime.fromisoformat(utc).timestamp(),)).fetchone()[0]
    manifest=dict(read_utc=utc,previous_commit=PREVIOUS,
                  total=len(rows),increment=32,scenario_count=6*len(rows),increment_scenarios=192,
                  jobset=digest('|'.join(sorted(all_ids)).encode()),state=state,job_counts=dict(db.execute('SELECT status,count(*) FROM jobs GROUP BY status')),
                  pending_ready=ready,other_jobs=records,scenarios=counts,incremental_scenarios=delta,max_incremental_reconciliation_usd=maximum,items=items)
    store(dest/'manifest.json',safe_data('manifest.json',compact(manifest)))
    db.close()
    print(manifest['read_utc'],len(items),counts['base-500'],delta['base-500'],maximum)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','source','queue'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();export(a.source.resolve(),a.repo.resolve(),a.queue)
