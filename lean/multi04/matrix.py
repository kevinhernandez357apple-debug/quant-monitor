"""Run only the preregistered comparisons. Historical controls are evaluated on matching dates."""
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime,timezone
from functools import lru_cache
from hashlib import sha256
import gzip
import json
import numpy as np
from lean.multi03.core import SPECS, recovery, date
from lean.multi03.matrix import windows
from lean.multi03.rank import facts,NAMES
from .longcash import *


def run_asset(asset):
    m,global_market=primary(asset),primary('GLOBAL')
    groups=[(j['parent'],j['change']) for j in PLAN['jobs'] if j['asset']==asset]
    parent_rules={parent for parent,_ in groups}
    original={k:v for k,v in m.raw.items() if ':' not in k}
    if asset in CRYPTO:
        parent_rules.update(rule for a,rule in PARENTS if a==asset)
    @lru_cache(maxsize=30000)
    def book(role,r,l,h,t,dep):
        mk=m if role=='own' else global_market
        return mk.account(r,l,h,t,dep) if l>=mk.starts[r] and h<=mk.last else None
    output=[];same={}
    # Trace the unchanged controls from this same market and handle unavailable VT before inception.
    arms=[(p,None) for p in sorted(parent_rules|{'PAC'})]+groups
    for parent,variant in arms:
        rule=parent+':'+variant if variant else parent
        target=m.raw[rule]
        digest=sha256(target.tobytes()).hexdigest()
        same_as=None
        for label,old in original.items():
            if variant and np.array_equal(old,target):
                same_as=label;break
        if same_as is None and variant:same_as=same.get(digest)
        same.setdefault(digest,rule)
        def paired(l,h,t,dep):
            return {name:book(role,k,l,h,t,dep) for name,role,k in [('strategy','own',rule),('parent','own',parent),('own','own','PAC'),('vt','vt','PAC')]}
        cases=[]
        for t,dep in SCENARIOS:
            books=paired(START,END,t,dep);curves={}
            for label,code,mk in [('strategy',rule,m),('parent',parent,m),('own','PAC',m),('vt','PAC',global_market)]:
                curves[label]=mk.account(code,START,END,t,dep,trace=True)[1]
            b,par=books['strategy'],books['parent']
            deltas={y:100*(ret-par['years'][y]) for y,ret in b['years'].items()}
            cases.append(dict(tariff=t,deposit=dep,**books,annual_delta_parent_pp=deltas,
                              delta_parent_pp=100*(b['cagr']-par['cagr']),delta_drawdown_pp=100*(b['dd']-par['dd']),
                              regimes=regime_stats(m,START,END,curves),**facts(b,books['own'],books['vt'],str(START),str(END))))
        detail=[];score={}
        for (l,h),lab in windows(m,rule,(START,END),global_market).items():
            if lab==['common']:continue
            isrolling=any(v.startswith('rolling') for v in lab)
            values=[paired(l,h,t,dep) for t,dep in SCENARIOS]
            if isrolling:
                # Compact all rolling restarts, including their separately funded balances.
                compact=[[None if v is None else [v['cagr'],v['dd'],v['final']] for v in x.values()] for x in values]
                detail.append([str(l),str(h),lab,compact])
                if l>=START and h<=END:
                    group=next(v for v in lab if v.startswith('rolling'))
                    for i,dep in ((0,0),(1,500)):
                        excess=min(values[j]['strategy']['cagr']-values[j]['own']['cagr'] for j in (i,i+2))
                        score.setdefault((dep,group),[]).append(excess)
            else:
                detail.append([str(l),str(h),lab,values])
        for i,c in enumerate(cases):
            dep=c['deposit'];base=cases[i%2];stress=cases[i%2+2]
            annual=[min(k['strategy']['years'][y]-k['own']['years'][y] for k in (base,stress)) for y in c['complete_years']]
            sets={'calendar':annual,'3y':score.get((dep,'rolling3'),[]),'5y':score.get((dep,'rolling5'),[])}
            st={k:dict(won=sum(x>1e-10 for x in v),n=len(v),median_excess_pp=100*float(np.median(v))) for k,v in sets.items() if v}
            c['stability']=st
            c['stable_score']=float(np.mean([x['won']/x['n'] for x in st.values()]))
        output.append(dict(id=asset+'/'+rule,asset=asset,rule=rule,parent=parent,variant=variant,
                       source_hash=sha(m.path),weights_sha256=digest,first_trade=str(m.starts[rule]),
                       identical_native_targets=same_as,common_cases=cases))
        save(OUT/'finestre'/(asset+'-'+rule.replace(':','_')+'.json.gz'),dict(id=asset+'/'+rule,scenarios=SCENARIOS,rolling_book_order=['strategy','parent','own','vt'],rolling_fields=['cagr','dd','final'],windows=detail))
    save(OUT/'mercati'/(asset+'.json.gz'),output)
    return asset,len(output)


def main():
    if not (OUT/'perdite-genitori.json').is_file():raise ValueError('Run parent attribution first')
    stamp={'began':datetime.now(timezone.utc).isoformat(),'protocol':sha(OUT/'protocollo.json'),'attribution':sha(OUT/'perdite-genitori.json'),
           'code':{p:sha(Path(__file__).with_name(p)) for p in ('matrix.py','longcash.py')}}
    with ProcessPoolExecutor(max_workers=2) as pool:
        stamp['completed_assets']=list(pool.map(run_asset,PLAN['inputs']))
    stamp['finished']=datetime.now(timezone.utc).isoformat()
    save(OUT/'esecuzione.json',stamp)

if __name__=='__main__':main()
