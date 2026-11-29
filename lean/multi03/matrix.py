"""Frozen matrix. Each portfolio starts flat at the beginning of its requested window."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from datetime import datetime,timezone
import argparse
import json
from pathlib import Path
import gzip
from .core import Market, RULES, DATA, OUT, STOP, SPECS, METRICS, DAY, date, shift, file_for, prefix_test, sha, save
from lean.multiasset import engine

HALVINGS=[date(2012,11,28),date(2016,7,9),date(2020,5,11),date(2024,4,20)]
ETH_PHASES=[date(2015,7,30),date(2016,7,20),date(2022,9,15)]

def next_month(d):
    return date(d.year+(d.month==12), d.month%12+1, 1)

def starts(markets):
    bound=max(v for m in markets for v in m.starts.values())
    common=set.intersection(*(set(m.dates) for m in markets))
    return min(d for d in common if d>=bound),max(common)

def windows(m,rule,common,vt):
    first=m.starts[rule];last=m.last
    result={}
    def add(label,start,end):
        if first<=start<=end<=last:result.setdefault((start,end),[]).append(label)
    add('maximum',first,last)
    if vt.first>first:add('matched_VT',vt.first,min(last,vt.last))
    if common:add('common',*common)
    for year in range(first.year,last.year+1):
        add('year' if year<last.year else 'latest_year',max(first,date(year,1,1)),min(last,date(year,12,31)))
    boundaries=HALVINGS if m.asset=='BTC' else ETH_PHASES if m.asset=='ETH' else []
    if boundaries:
        edges=[date.min,*boundaries,last+DAY]
        for i,(a,b) in enumerate(zip(edges,edges[1:])):
            left=max(first,a);right=min(last,b-DAY)
            if left<=right:
                typ='halving' if m.asset=='BTC' else 'eth_phase'
                closed=a>=first and b in boundaries
                add(f'{typ}-{i}-'+('full' if closed else 'partial'),left,right)
    entry=first if first.day==1 else next_month(first)
    while entry<=last:
        for n in (3,5):
            end=shift(entry,n)-DAY
            if end<=last:add(f'rolling{n}',entry,end)
        entry=next_month(entry)
    return result

def pack(acc):
    return [acc[k] for k in METRICS]
def unpack(arr):
    return dict(zip(METRICS,arr,strict=True))
SCENARIOS=[(t,d) for t in ('base','stress') for d in (0,500)]

def single(args):
    a,path,vtpath,common,folder=args
    m=Market(a,path); vt=m if a=='GLOBAL' else Market('GLOBAL',vtpath)
    prefix_test(m)
    work={}
    @lru_cache(maxsize=None)
    def calc(role,rule,start,end):
        market=m if role=='asset' else vt
        if start<market.starts[rule] or end>market.last:return None
        return [pack(market.account(rule,start,end,t,dep)) for t,dep in SCENARIOS]
    for rule in ('PAC',*RULES):
        for (left,right),labels in windows(m,rule,common,vt).items():
            key=left.isoformat()+'_'+right.isoformat()
            if key not in work:
                work[key]=dict(labels={},books={},vt=calc('vt','PAC',left,right))
                work[key]['books']['PAC']=calc('asset','PAC',left,right)
            work[key]['books'][rule]=calc('asset',rule,left,right)
            work[key]['labels'][rule]=labels
    parity=[]
    for rule in ('PAC',*RULES):
        left=max(date(2023,1,1),m.dates[252],m.starts[rule]);right=min(m.last,date(2025,12,31))
        for t,dep in SCENARIOS:
            apr=.0036 if a=='GOLD_ETC' else (.02 if a in ('EURUSD','GBPUSD','JPYUSD') and t=='stress' else 0.)
            ref=engine.simulate(m.series,m.raw[rule],left,right,SPECS['tariffs'][t][a],10000,dep,holding_apr=apr)
            v=m.account(rule,left,right,t,dep)
            errs={k:abs(ref[k1]-v[k]) for k,k1 in [('final','end_nav'),('dd','max_dd'),('orders','orders'),('fees','fees'),('exposure','mean_exposure'),('twr','twr'),('cagr','cagr')]}
            assert max(errs.values())<1e-5,(a,rule,t,dep,errs)
            parity.append(dict(rule=rule,tariff=t,deposit=dep,errors=errs))
    out=Path(folder)
    save(out/(a+'.json.gz'),dict(asset=a,source_sha=sha(path),vt_sha=sha(vtpath),first=m.first.isoformat(),last=m.last.isoformat(),first_trade={k:v.isoformat() for k,v in m.starts.items()},metrics=METRICS,scenarios=SCENARIOS,windows=work,original_engine_check=parity))
    return a,len(work),len(parity)

def execute(assets,directory,legacy=False):
    inputs={a:(DATA.parent/'multiasset/daily'/(a+'.csv') if legacy else file_for(a)) for a in set(['GLOBAL',*assets])}
    vt=inputs['GLOBAL']
    before={k:sha(v) for k,v in inputs.items()}
    common=None if legacy else starts([Market(a,inputs[a]) for a in assets])
    stamp=dict(utc=datetime.now(timezone.utc).isoformat(),input_sha256=before,protocol_sha256=sha(OUT/'protocollo.json'),code={p.name:sha(p) for p in (Path(__file__),Path(__file__).with_name('core.py'),Path(__file__).with_name('account.cpp'),Path(engine.__file__))},common=[d.isoformat() for d in common] if common else None)
    directory.mkdir(parents=True,exist_ok=True)
    save(directory/'run-inputs.json',stamp)
    with ProcessPoolExecutor(max_workers=min(len(assets),7)) as pool:
        results=list(pool.map(single,[(a,inputs[a],vt,common,directory) for a in assets]))
    assert before=={k:sha(v) for k,v in inputs.items()}
    save(directory/'run-results.json',dict(utc=datetime.now(timezone.utc).isoformat(),records=results,files={a:sha(directory/(a+'.json.gz')) for a in assets}))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--legacy-crypto',action='store_true')
    args=p.parse_args()
    execute(['BTC','ETH'] if args.legacy_crypto else SPECS['assets'],OUT/('storico-2015' if args.legacy_crypto else 'matrice'),args.legacy_crypto)
