"""Run registered weekly-review variants and the unchanged control independently of network jobs."""
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import numpy as np
from .core import DATA, OUT, SPECS, Market, date, file_for, save, sha
from .matrix import SCENARIOS


def weekly(dates, parent, weekday):
    target = np.zeros(len(parent))
    accepted = 0.
    for i,day in enumerate(dates):
        if day.weekday()==weekday:
            accepted=parent[i]
        target[i]=accepted
    return target


def execute(job, plan):
    a, parent=job['asset'],job['parent']
    first,last=map(date.fromisoformat,plan['period'])
    fingerprints=json.loads((OUT/'matrice/run-inputs.json').read_text())['input_sha256']
    m=Market(a,file_for(a));vt=Market('GLOBAL',file_for('GLOBAL'))
    for mk in (m,vt):
        if sha(mk.path)!=fingerprints[mk.asset]:
            raise ValueError('Input revision differs from frozen matrix: '+mk.asset)
    name=parent
    if job['weekday'] is not None:
        name=parent+'-weekly'
        m.add(name,weekly(m.dates,m.raw[parent],job['weekday']),m.dates.index(m.starts[parent]))
    rows=[]
    archived=json.loads((OUT/'classifiche.json').read_text())['rows']
    for t,dep in SCENARIOS:
        book=m.account(name,first,last,t,dep)
        reference=m.account(parent,first,last,t,dep)
        old=next(r for r in archived if (r['asset'],r['rule'],r['tariff'],r['deposit'])==(a,parent,t,dep))
        if abs(reference['final']-old['final'])>1e-5:raise AssertionError('Parent replication')
        rows.append(dict(cost=t,monthly=dep,book=book,parent=reference,own=m.account('PAC',first,last,t,dep),vt=vt.account('PAC',first,last,t,dep),
                         annual_difference_pp={y:100*(v-reference['years'][y]) for y,v in book['years'].items()}))
    return dict(id=job['id'],params=job,utc=datetime.now(timezone.utc).isoformat(),data=fingerprints[a],
                protocol=sha(OUT/'lotto-successivo.json'),runner=sha(Path(__file__)),rows=rows)


def run():
    folder=DATA/'queue'
    folder.mkdir(exist_ok=True,mode=0o700)
    plan=json.loads((OUT/'lotto-successivo.json').read_text())
    now=datetime.now(timezone.utc)
    with (folder/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        states=[]
        errors=[]
        for job in plan['jobs']:
            output=folder/(job['id']+'.json')
            state='scheduled'
            if not output.is_file() and datetime.fromisoformat(job['not_before'])<=now:
                try:save(output,execute(job,plan))
                except Exception as exc:
                    errors.append((job['id'],type(exc).__name__))
                    state='failed'
            if output.is_file():
                record=json.loads(output.read_text())
                if record['params']!=job or record['protocol']!=sha(OUT/'lotto-successivo.json'):
                    raise ValueError('Existing result belongs to a different protocol')
                state='completed'
            states.append(dict(id=job['id'],state=state,not_before=job['not_before'],sha256=sha(output) if output.is_file() else None))
        save(folder/'state.json',dict(checked=now.isoformat(),jobs=states,errors=errors))
        if errors:raise RuntimeError(errors)

if __name__=='__main__':run()
