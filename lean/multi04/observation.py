"""Record actual observations from the existing marks journal; evaluate paper targets causally."""
import argparse
import gzip
from contextlib import closing
from datetime import datetime,timezone
import fcntl
import sqlite3

from lean.multi03.core import DATA, RULES, signals, EPOCH, METRICS
from lean.multiasset.engine import Series
from .longcash import *
from .followup import matched

LOCAL=DATA.parent/'multi04'
LOCKFILE=OUT/'osservazione-protocollo.json'


def extend_market(asset,marks):
    m=Market(asset,file_for(asset))
    if sha(m.path)!=PLAN['inputs'][asset]:raise ValueError('Changed research baseline')
    extra=[(date.fromisoformat(r[0]),r[2]) for r in marks if r[0]>str(END)]
    m.dates=m.dates+[d for d,_ in extra]
    m.series=Series(m.dates,np.r_[m.series.prices,[v for _,v in extra]])
    m.last=m.dates[-1];m.ordinals=np.array([(d-m.first).days for d in m.dates])
    m.native=np.zeros((m.last-m.first).days+1,dtype=np.uint8);m.native[m.ordinals]=1
    m.lookup=np.cumsum(m.native)-1;m.prices=m.series.prices[m.lookup]
    for r in ('PAC',*RULES):
        w,warm=signals(m.dates,m.series.prices,r);m.add(r,w,warm)
    configure(m)
    if asset=='NASDAQ100':matched(m)
    if asset=='ETH':neutral(m)
    return m


def neutral(m):
    parent='EMA16-confirm2';ratio,_=changes(m.series.prices)
    w=np.select([ratio>1.10,ratio<.90,np.isfinite(ratio)],[1.,.25,.75],0.)
    m.add(parent+':neutral75',w*m.raw[parent],127)


def history_job():
    doc=json.loads(LOCKFILE.read_text());job=doc['next']
    root=LOCAL/'queue';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    p=root/(job['id']+'.json.gz')
    now=datetime.now(timezone.utc)
    with (root/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not p.exists() and now>=datetime.fromisoformat(job['not_before']):
            record=neutral_replay()
            save(p,record)
        if p.exists() and json.loads(gzip.decompress(p.read_bytes()))['protocol']!=sha(LOCKFILE):
            raise ValueError('Preregistration mismatch')
        save(root/'status.json',dict(checked=now.isoformat(),job=job['id'],not_before=job['not_before'],state='completed' if p.is_file() else 'scheduled',sha256=sha(p) if p.is_file() else None))


def neutral_replay():
    rows=[]
    venues={'PRIMARY':file_for('ETH'),**{v:DATA/'venues'/v/'ETH.csv' for v in ('KRAKEN','BITSTAMP')}}
    ledger=json.loads((OUT/'lotto-b/input-eth-neutral75.json').read_text())
    if ledger['prior_protocol_sha256']!=sha(LOCKFILE) or ledger['feeds']!={v:sha(p) for v,p in venues.items()}:
        raise ValueError('ETH-NEUTRAL75 input or preregistration changed')
    markets={a:configure(Market('ETH',p)) for a,p in venues.items()}
    for m in markets.values():neutral(m)
    left=max(START,*(m.starts['EMA16-confirm2:neutral75'] for m in markets.values()))
    right=min(END,*(m.last for m in markets.values()))
    for name,m in markets.items():
        for a,b in sorted({(left,right),(START,END)} if name=='PRIMARY' else {(left,right)}):
            for t,dep in SCENARIOS:
                rules=['EMA16-confirm2:neutral75','EMA16-confirm2:strength','EMA16-confirm2','PAC']
                books={r:m.account(r,a,b,t,dep) for r in rules}
                idx={r:m.account(r,a,b,t,dep,trace=True)[1] for r in rules}
                rows.append(dict(feed=name,input=sha(m.path),period=[str(a),str(b)],cost=t,deposit=dep,books=books,vt=primary('GLOBAL').account('PAC',a,b,t,dep),regimes=regime_stats(m,a,b,idx)))
    return dict(protocol=sha(LOCKFILE),utc=datetime.now(timezone.utc).isoformat(),rows=rows)


def observe():
    doc=json.loads(LOCKFILE.read_bytes());digest=sha(LOCKFILE)
    now=datetime.now(timezone.utc).isoformat()
    directory=LOCAL/'forward';directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    dbfile=directory/'shadow.sqlite3';source=DATA/'forward/receipts.sqlite3'
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(dbfile)) as db:
        db.execute('create table if not exists targets(asset,rule,day,created,mark_observed,weight,protocol,primary key(asset,rule,day))')
        db.execute('create table if not exists marks_used(asset,rule,day,target_day,mark_observed,price,primary key(asset,rule,day))')
        books={};errors={}
        for asset,rules in doc['arms'].items():
            try:
                marks=src.execute('select day,first_received,price from marks where asset=? and first_received<=? order by day',(asset,now)).fetchall()
                if not marks:raise RuntimeError('No input receipt')
                m=extend_market(asset,marks)
                day,obs,_=marks[-1]
                for rule in rules:
                    with db:
                        db.execute('insert or ignore into targets values(?,?,?,?,?,?,?)',(asset,rule,day,now,obs,float(m.raw[rule][-1]),digest))
                        candidates=db.execute('select day,created,weight,protocol from targets where asset=? and rule=? order by created',(asset,rule)).fetchall()
                        if any(x[3]!=digest for x in candidates):raise RuntimeError('Different frozen version')
                        valid={}
                        for day_,receipt,px in marks:
                            possible=[x for x in candidates if day_>x[1][:10] and receipt>x[1]]
                            if not possible:continue
                            latest=possible[-1]
                            db.execute('insert or ignore into marks_used values(?,?,?,?,?,?)',(asset,rule,day_,latest[0],receipt,px))
                            valid[date.fromisoformat(day_)]=latest[2]
                    if valid:
                        left,right=min(valid),max(valid);weight=0.;ws=[]
                        for d in m.dates:
                            if d in valid:weight=valid[d]
                            ws.append(weight)
                        key='observed:'+rule;m.weights[key]=np.array(ws)[m.lookup];m.starts[key]=left
                        books[asset+'/'+rule]=[dict(tariff=t,deposit=dep,from_day=str(left),to_day=str(right),account=m.account(key,left,right,t,dep)) for t,dep in SCENARIOS]
            except Exception as exc:errors[asset]=type(exc).__name__+': '+str(exc)
        counts={t:db.execute('select count(*) from '+t).fetchone()[0] for t in ('targets','marks_used')}
        status=dict(checked=now,protocol=digest,counts=counts,first_mark_received={asset:src.execute('select max(first_received) from marks where asset=?',(asset,)).fetchone()[0] for asset in doc['arms']},errors=errors,accounts=books)
        save(directory/'status.json',status)
        if errors:raise RuntimeError(errors)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['observe','queue'])
    choice=parser.parse_args().mode
    if choice=='observe':observe()
    else:history_job()
