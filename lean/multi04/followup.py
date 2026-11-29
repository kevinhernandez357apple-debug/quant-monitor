"""Causal risk-matched QQQ control and an execution delay stress chosen after MULTI-04."""
from bisect import bisect_left
from functools import lru_cache
import gzip
from lean.multi03.core import shift
from lean.multi03.matrix import windows
from lean.multi03.rank import facts
from .longcash import *

BATCH=OUT/'lotto-b'
LOCK=BATCH/'protocollo.json'


def matched(m):
    weights=np.zeros(len(m.dates));schedule={};first=None
    parent='MOM12:gate'
    for year in range(m.first.year,m.last.year+1):
        boundary=date(year,1,1);left=shift(boundary,-3);right=boundary-DAY
        if left<m.starts[parent]:continue
        i=bisect_left(m.dates,boundary);j=bisect_left(m.dates,date(year+1,1,1))
        if i==j:continue
        risk={}
        for label in ('PAC',parent):
            hist=m.account(label,left,right,trace=True)[1]
            risk[label]=float(daily_logs(hist).std(ddof=1))
        target=np.floor(20*min(1.,risk[parent]/risk['PAC']))/20
        weights[i:j]=target
        if first is None:first=i+1
        schedule[year]=dict(training=[str(left),str(right)],decision=str(m.dates[i]),first_possible_fill=str(m.dates[i+1]) if i+1<len(m.dates) else None,risk=risk,weight=target)
    m.add('PAC:matched',weights,first)
    return schedule


def control():
    m=primary('NASDAQ100');vt=primary('GLOBAL')
    schedule=matched(m);rule='PAC:matched'
    save(BATCH/'pesi-qqq.json',schedule)
    @lru_cache(maxsize=6000)
    def acc(code,l,h,t,dep):
        mk=vt if code=='VT' else m
        rule_='PAC' if code=='VT' else code
        return mk.account(rule_,l,h,t,dep) if l>=mk.starts[rule_] else None
    cases=[]; detail=[];st={d:{'3y':[],'5y':[]} for d in (0,500)}
    for (left,right),labels_ in windows(m,rule,(START,END),vt).items():
        values=[]
        for t,dep in SCENARIOS:
            books={r:acc(r,left,right,t,dep) for r in (rule,'PAC','MOM12:gate','MOM12','PAC:cap75','PAC:vol12','VT')}
            values.append({r:[b['cagr'],b['dd'],b['final']] if b else None for r,b in books.items()})
        detail.append([str(left),str(right),labels_,values])
        for y in (3,5):
            if 'rolling'+str(y) in labels_ and left>=START and right<=END:
                for i,d in [(0,0),(1,500)]:
                    st[d][str(y)+'y'].append(min(values[j][rule][0]-values[j]['PAC'][0] for j in (i,i+2)))
    for t,dep in SCENARIOS:
        books={r:acc(r,START,END,t,dep) for r in (rule,'PAC','MOM12:gate','MOM12','PAC:cap75','PAC:vol12','VT')}
        b,par,glob=books[rule],books['PAC'],books['VT']
        curves={k:mk.account(r,START,END,t,dep,trace=True)[1] for k,mk,r in [('strategy',m,rule),('parent',m,'PAC'),('own',m,'PAC'),('vt',vt,'PAC')]}
        c=dict(tariff=t,deposit=dep,strategy=b,parent=par,own=par,vt=glob,controls=books,
               annual_delta_parent_pp={y:100*(v-par['years'][y]) for y,v in b['years'].items()},
               delta_parent_pp=100*(b['cagr']-par['cagr']),delta_drawdown_pp=100*(b['dd']-par['dd']),
               regimes=regime_stats(m,START,END,curves),**facts(b,par,glob,str(START),str(END)))
        cases.append(c)
    for i,c in enumerate(cases):
        both=(cases[i%2],cases[i%2+2]);samples=dict(st[c['deposit']])
        samples['calendar']=[min(k['strategy']['years'][y]-k['own']['years'][y] for k in both) for y in c['complete_years']]
        s={k:dict(won=sum(x>1e-10 for x in v),n=len(v),median_excess_pp=100*float(np.median(v))) for k,v in samples.items()}
        c.update(stability=s,stable_score=float(np.mean([r['won']/r['n'] for r in s.values()])))
    save(BATCH/'finestre-qqq.json.gz',dict(scenarios=SCENARIOS,fields=['cagr','dd','final'],windows=detail))
    save(BATCH/'qqq.json.gz',[dict(id='NASDAQ100/'+rule,source='MULTI-04B',asset='NASDAQ100',rule=rule,parent='PAC',variant='matched',source_hash=sha(m.path),identical_native_targets=None,common_cases=cases)])


def delayed():
    plan=json.loads(LOCK.read_bytes());rows=[]
    for id_ in plan['sensitivity']['ids']:
        a,rule=id_.split('/');m=primary(a);parent=rule.split(':')[0]
        for code in (rule,parent):
            w=m.raw[code];m.add(code+':late',np.r_[0.,w[:-1]],m.dates.index(m.starts[code])+1)
        for t,dep in SCENARIOS:
            rows.append(dict(id=id_,cost=t,deposit=dep,books={k:m.account(k,START,END,t,dep) for k in (rule,rule+':late',parent,parent+':late','PAC')},vt=primary('GLOBAL').account('PAC',START,END,t,dep)))
    save(BATCH/'ritardo.json.gz',dict(protocol=sha(LOCK),rows=rows))


if __name__=='__main__':
    control()
    delayed()
