"""Maximum native histories and dated annual choices under the unchanged MULTI-03 policies."""
from functools import lru_cache
import gzip
from lean.multi03.core import shift
from lean.multi03.expanded import pooled_summary
from .compare import restore,pooled
from .longcash import *


def main():
    scores=json.loads(gzip.decompress((OUT/'classifiche.json.gz').read_bytes()))
    ids=scores['rankings']['base-0']['annualized']
    # At maximum native history, common-period duplicates can have distinct older weights.
    all_ids=sorted({r['asset']+'/'+r['rule'] for r in scores['rows']})
    markets={}
    for key in all_ids:
        a,r=key.split('/')
        if '+' not in a:
            m=primary(a);restore(m,r);markets[key]=m
    @lru_cache(maxsize=8000)
    def run(key,l,h,t='base',d=0):
        if key in markets:return markets[key].account(key.split('/')[1],l,h,t,d)
        r=key.split('/')[1]
        return pooled_summary(pooled().basket(('GLOBAL','GOLD_ETC'),'passive' if r=='PAC' else 'rotation',1,(.5,.5) if r=='PAC' else None,l,h,t,d,daily_curve='detail'),l,h,d)
    rows=[]
    for key,m in markets.items():
        a,r=key.split('/');l=m.starts[r];h=m.last;vt=primary('GLOBAL')
        rows.append(dict(id=key,period=[str(l),str(h)],cases=[dict(cost=t,deposit=d,book=run(key,l,h,t,d),own=run(a+'/PAC',l,h,t,d),
            vt=run('GLOBAL/PAC',l,h,t,d) if l>=vt.first else None) for t,d in SCENARIOS]))
    save(OUT/'massimi-nativi.json.gz',rows)
    folds=[]
    for year in range(2020,END.year+1):
        left=date(year-3,1,1);start=date(year,1,1);stop=min(END,date(year,12,31))
        results=[(key,run(key,left,start-DAY)) for key in ids]
        results.sort(key=lambda z:(-z[1]['cagr'],z[0]))
        for label,threshold in [('max',1.),('risk35',.35)]:
            key,b=next((key,b) for key,b in results if b['dd']<=threshold)
            a=key.split('/')[0];own=a+'/PAC'
            cases=[]
            for t,dep in SCENARIOS:
                cases.append(dict(tariff=t,deposit=dep,book=run(key,start,stop,t,dep),
                    own=run(own,start,stop,t,dep),vt=run('GLOBAL/PAC',start,stop,t,dep)))
            folds.append(dict(policy=label,training=[str(left),str(start-DAY)],selected=key,training_cagr=b['cagr'],training_dd=b['dd'],
                              evaluation=[str(start),str(stop)],cases=cases))
    save(OUT/'selezione-annuale.json.gz',dict(design='Apply unchanged MULTI-03 previous-three-complete-calendar-years selection to the expanded 93 spot alternatives. Retrospective expanding family menu. Each test year starts a new 10k account; no chaining independent account sizes.',folds=folds))

if __name__=='__main__':main()
