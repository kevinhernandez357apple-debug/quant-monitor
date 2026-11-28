"""Replica l'inferenza sullo stesso insieme di curve con le tre lunghezze preregistrate."""
import argparse
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from . import inference


def run(root, snapshot, directory):
    reg=json.loads((directory/'prereg.json').read_text())
    ref=directory/'originale-331-blocco20.json'
    if inference.file_sha(ref)!=reg['reference_sha256']:
        raise ValueError('Inferenza originale diversa dalla preregistrazione')
    policy=replace(inference.design_default(),scenario=reg['scenario'],seed=reg['seed'],replicates=reg['replicates'],
                   start=inference.date.fromisoformat(reg['start']),end=inference.date.fromisoformat(reg['end']))
    reports=[]
    with closing(sqlite3.connect(snapshot.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        for block in reg['blocks']:
            path=directory/f'blocco-{block}.json'
            inference._update(db,root,replace(policy,block=block),path)
            rows=json.loads(path.read_text())
            if rows['analysed']!=rows['completed'] or rows['completed']!=reg['n'] or rows['jobset']!=reg['jobset']:
                raise ValueError('Procedura applicata a curve differenti dalla preregistrazione')
            upper=max(rows['strategies'],key=lambda x:x['lower_simultaneous_annual_log'])
            reports.append(dict(block=block,positive=sum(s['lower_simultaneous_log_daily']>0 for s in rows['strategies']),
                   highest_annual_log=upper['lower_simultaneous_annual_log'],alias=upper['config'],
                   critical=rows['groups'][0]['critical'],analysis_key=rows['analysis_key']))
    original=json.loads(ref.read_text());check=json.loads((directory/'blocco-20.json').read_text())
    if original['strategies']!=check['strategies'] or original['groups']!=check['groups'] or len({r['analysis_key'] for r in reports})!=len(reports):
        raise ValueError('Verifica del riferimento o delle chiavi fallita')
    report=dict(identical_reference_rows=reg['n'],results=reports)
    inference._write(directory/'confronto.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for opt in ('root','snapshot','directory'):
        p.add_argument('--'+opt,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.root,a.snapshot,a.directory),ensure_ascii=False))
