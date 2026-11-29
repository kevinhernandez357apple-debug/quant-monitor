"""Execute the frozen rules, save aggregate evidence and private fill ledgers."""
import argparse
from datetime import date,datetime,timezone,timedelta
from functools import lru_cache
import json
from pathlib import Path
from .account import active,dates,passive,vt
from .data import OUT,CACHE,digest
from .paths import collect,write,read,TICK,PLAN,EPOCH,DAY,START,END

PERIODS={'common':(date(2017,1,1),date(2026,9,30)), 'native':(START,END),
         'derivatives':(date(2020,1,1),date(2026,9,30)), 'audit23':(date(2023,1,1),date(2024,12,31))}
def run(asset,rules,later=False):
    label='B' if later else 'A'
    ledger_dir=CACHE/'livres';ledger_dir.mkdir(mode=0o700,exist_ok=True)
    ids=read(OUT/'input.json')['assets'][asset]
    needed=[k for k in ids if START.strftime('%Y%m')<=k<=END.strftime('%Y%m')]
    receipts={}
    for mo in needed:
        r=read(TICK/(asset+mo+'.json')); f=TICK/(asset+mo+'.bin')
        if r['source']!=ids[mo]['sha256'] or r['extractor']!=digest(Path(__file__).with_name('extract.cpp')) or r['session_sha']!=digest(f):raise ValueError('tick digest mismatch')
        receipts[mo]=r
    if later:
        from .next_wave import extra
        all_paths,coverage,available=extra(asset)
    else:
        all_paths,coverage,available=collect(asset,rules)
    outcomes=[];metrics=[];curveidx={};fill_hash={}
    cases=['base','stress','delay5','partial']
    for rule in rules:
        for case in cases:
            priced=all_paths[rule+'/'+('base' if case=='partial' else case)]
            tariff='stress' if case=='stress' else 'base'
            for mode,(l,r) in PERIODS.items():
                if mode!='common' and case not in ('base','stress'):continue
                for dep in (0,500):
                    book,idx,ledger=active(asset,priced,l,r,tariff,dep,case=='partial')
                    bench,bidx=passive(asset,l,r,tariff,dep)
                    v=vt(l,r,tariff,dep)
                    years=[str(y) for y in range(l.year,r.year+1) if date(y,1,1)>=l and date(y,12,31)<=r]
                    diffs=[book['years'][y]-bench['years'][y] for y in years]
                    row=dict(asset=asset,rule=rule,mode=mode,period=[str(l),str(r)],cost=case,deposit=dep,book=book,own=bench,vt=v,
                             years_above_own=sum(x>1e-10 for x in diffs),years_below_own=sum(x< -1e-10 for x in diffs),years_tied_own=sum(abs(x)<=1e-10 for x in diffs),complete_years=len(years),
                             every_year_own=bool(years) and all(x>1e-10 for x in diffs),worst_annual_excess_pp=100*min(diffs) if diffs else None)
                    outcomes.append(row)
                    base=asset+'_'+rule+'_'+case+'_'+str(dep)+'_'+mode
                    f=ledger_dir/(base+'.json.gz')
                    write(f,dict(rows=ledger,summary=book));fill_hash[base]=digest(f)
                    if case=='base' and dep==0:
                        curveidx.setdefault(mode,dict(dates=list(map(str,dates(l,r))),index={}))
                        curveidx[mode]['index'][asset+'/'+rule]=idx;curveidx[mode]['index'][asset+'/PAC']=bidx
    if later:
        previous=read(OUT/('books-'+asset+'.json.gz'))
        for row in outcomes:
            parent=next(v for v in previous if v['rule']==read(OUT/'protocollo-b.json')['parent'][row['rule']] and all(row[k]==v[k] for k in ['mode','cost','deposit']))
            row['direct_parent']=parent['rule'];row['parent']=parent['book']
    else:
        for row in outcomes:
            if row['rule'].endswith('30'):
                parent=next(v for v in outcomes if v['rule']==row['rule'][:-2]+'5' and all(row[k]==v[k] for k in ('mode','cost','deposit')))
                row.update(direct_parent=parent['rule'],parent=parent['book'])
    suffix=('-B' if later else '')+'-'+asset
    write(OUT/('books'+suffix+'.json.gz'),outcomes);write(OUT/('curves'+suffix+'.json.gz'),curveidx)
    write(OUT/('receipt'+suffix+'.json'),dict(utc=datetime.now(timezone.utc).isoformat(),protocol=digest(OUT/('protocollo-b.json' if later else 'protocollo.json')),
        sources=digest(OUT/'input.json'),coverage=coverage,native_days_with_quotes=len(set(available)),first_available=available[0],last_available=available[-1],tick_receipts=receipts,
        ledgers=fill_hash,rows=len(outcomes),code={n:digest(Path(__file__).with_name(n)) for n in ('paths.py','account.py','replay.py')}))
    print(asset,label,len(outcomes),coverage,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('asset',choices=['XAUUSD','EURUSD']);p.add_argument('--second',action='store_true')
    a=p.parse_args();rules=read(OUT/'protocollo-b.json')['arms'][a.asset] if a.second else PLAN['arms'][a.asset];run(a.asset,rules,a.second)
