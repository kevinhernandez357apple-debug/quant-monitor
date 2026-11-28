from pathlib import Path
import gzip,json
from datetime import date,timedelta
import numpy as np
import sys
repo=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
p=repo/'risultati/GOLD-331/statistica'
registry=json.loads((p.parent/'manifest.json').read_text())
folders={r['job']:repo/r['directory'] for r in registry['items']}
first=json.loads((p/'blocco-20.json').read_text())
ordered=sorted([r['id'] for r in first['strategies']])
assert len(ordered)==331 and len(set(ordered))==331
series=[]; master=None
for j in ordered:
 with gzip.open(folders[j]/'base-500.json.gz','rt') as f:d=json.load(f)
 a=d['strategy']['curve'];b=d['pac']['curve']
 keys=[i for i,r in enumerate(a) if date.fromisoformat(r[0]).weekday()<5]
 assert [a[k][0] for k in keys]==[b[k][0] for k in keys]
 dates=[a[k][0] for k in keys]
 ux=np.array([a[k][3]/b[k][3] for k in keys])
 keep=np.array(['2017-01-01'<=v<='2025-12-31' for v in dates[1:]])
 ds=np.array(dates[1:])[keep].tolist()
 if master is None: master=ds
 assert ds==master
 series.append(np.diff(np.log(ux))[keep])
matrix=np.array(series).T; n=matrix.shape[0]; ref=matrix.mean(axis=0)
for l in (10,20,60):
 data=json.loads((p/f'blocco-{l}.json').read_text()); rows={v['id']:v for v in data['strategies']}
 pars=data['parameters']; rng=np.random.default_rng(pars['seed']);B=pars['replicates']
 starts=rng.integers(n,size=(B,(n+l-1)//l))
 freq=np.empty((B,n),dtype=float)
 for i in range(B):
  sample=((starts[i,:,None]+np.arange(l))%n).ravel()[:n]
  freq[i]=np.bincount(sample,minlength=n)/n
 means=freq@matrix
 critical=np.sort(np.max(means-ref,axis=1))[int(np.ceil((B-1)*.95))]
 lb=ref-critical
 max_s=max(abs(lb[k]-rows[j]['lower_simultaneous_log_daily']) for k,j in enumerate(ordered))
 max_m=max(abs(ref[k]-rows[j]['mean_log_daily']) for k,j in enumerate(ordered))
 diff=abs(critical-data['groups'][0]['critical'])
 intervals=np.quantile(means,[.025,.975],axis=0)
 marginal=max(max(abs(intervals[:,k]-rows[j]['marginal_interval_daily'])) for k,j in enumerate(ordered))
 print(l,n,diff,max_s,max_m,marginal, int((lb>0).sum()),flush=True)
 assert max(diff,max_s,max_m,marginal)<1e-14
ref20=json.loads((p/'originale-331-blocco20.json').read_text())
for key in ('strategies','nondominated_ids','groups','jobset'):
 print('blocco20 archiviato',key,ref20[key]==first[key])
 assert ref20[key]==first[key]
