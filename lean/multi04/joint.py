"""Compare spot and funded perpetuals on identical dates, including synchronized selection risk."""
from functools import lru_cache
import gzip
from .compare import pooled,restore,infer
from .longcash import *
from lean.multi03.core import shift, recovery
from lean.multi03.matrix import next_month
from . import short_replay as perps


def compare_all():
    data=json.loads(gzip.decompress((OUT/'classifiche.json.gz').read_bytes()))
    ids=data['rankings']['base-0']['annualized']
    frozen=json.loads(gzip.decompress((OUT/'short/conti.json.gz').read_bytes()))
    fx=json.loads((perps.ROOT/'conversion.json').read_bytes())
    contracts={a:perps.source_bars(a) for a in CRYPTO}
    results={};tests={}
    for window in sorted({r['window'] for r in frozen}):
        contract=[r for r in frozen if r['window']==window]
        first=date.fromisoformat(contract[0]['from_date']);end=date.fromisoformat(contract[0]['to_date'])
        @lru_cache(maxsize=550)
        def path(asset,rule,t,dep):
            if '+' in asset:
                return pooled().basket(('GLOBAL','GOLD_ETC'),'passive' if rule=='PAC' else 'rotation',1,(.5,.5) if rule=='PAC' else None,first,end,t,dep,daily_curve=True)
            m=primary(asset);restore(m,rule)
            return m.account(rule,first,end,t,dep,trace=True)[1]
        def matched_score(idx,own):
            values={'calendar':[],'3y':[],'5y':[]}
            months=first if first.day==1 else next_month(first)
            def wins(l,h):
                i=(l-first).days;j=(h-first).days
                advantage=min(float((idx[t][j]/(idx[t][i-1] if i else 1))/(own[t][j]/(own[t][i-1] if i else 1))-1) for t in ('base','stress'))
                return advantage>1e-10
            for y in range(first.year,end.year+1):
                l,r=date(y,1,1),date(y,12,31)
                if first<=l<=r<=end:values['calendar'].append(wins(l,r))
            while months<=end:
                for n in (3,5):
                    r=shift(months,n)-DAY
                    if r<=end:values[str(n)+'y'].append(wins(months,r))
                months=next_month(months)
            parts={k:[int(sum(v)),len(v)] for k,v in values.items() if v}
            return parts,float(np.mean([w/n for w,n in parts.values()]))
        series_to_test={}
        table=[]
        def save_entries(id_,asset,rule,case,children,dd_intra=None):
            dep=case;own={t:path(asset,'PAC',t,dep) for t in ('base','stress')}
            score,stable=matched_score(children,own)
            for t,idx in children.items():
                vt=path('GLOBAL','PAC',t,dep)
                ann=lambda x:float(x[-1]**(365.25/len(x))-1)
                reg=None if '+' in asset else regime_stats(primary(asset),first,end,{'strategy':idx,'own':own[t]})
                packed=lambda k: {tag:{'n':x['days'],'c':x.get('cumulative')} for tag,x in reg[k].items()} if reg else None
                table.append(dict(id=id_,deposit=dep,tariff=t,cagr=ann(idx),own=ann(own[t]),vt=ann(vt),dd=recovery(idx)[0],reg=packed('strategy'),pacreg=packed('own'),
                    hourly_lower_dd_equivalent=dd_intra[t] if dd_intra else None,stable=stable,paired_wins=score))
                if not dep and t=='base' and rule!='PAC':
                    series_to_test[id_]=daily_logs(idx/own[t])
        for id_ in ids:
            a,r=id_.split('/')
            for dep in (0,500):save_entries(id_,a,r,dep,{t:path(a,r,t,dep) for t in ('base','stress')})
        for a,r in perps.CONFIGS:
            m=primary(a);book,terms=contracts[a]
            for name,w in [('derivatives_parent',0.),('short_child',-.5)]:
                for dep in (0,500):
                    curves={};hour={}
                    for t in ('base','stress'):
                        trace=[];b=perps.run(m,r,book,terms,fx,first,end,t,dep,w,daily_trace=trace)
                        old=next(j[name] for j in contract if j['asset']==a and j['rule']==r and j['tariff']==t and j['monthly_usd']==dep)
                        if b!=old:raise AssertionError(('Short replay changed',a,r,name))
                        curves[t]=np.array(trace);hour[t]=b['hourly_mark_dd_lower']
                    save_entries(a+'/'+r+'@'+name,a,r,dep,curves,hour)
        rr={}
        for t,dep in SCENARIOS:
            ls=[x for x in table if x['tariff']==t and x['deposit']==dep]
            sort=sorted(ls,key=lambda x:-x['cagr'])
            rr[t+'-'+str(dep)]={'annualized':[x['id'] for x in sort],'risk35_daily':[x['id'] for x in sort if x['dd']<=.35],
                 'stability':[x['id'] for x in sorted(ls,key=lambda x:(-x['stable'],x['dd'],x['id']))]}
        results[window]=dict(period=[str(first),str(end)],rows=table,rankings=rr)
        tests[window]=infer(list(series_to_test),list(series_to_test.values()))
        path.cache_clear()
    save(OUT/'classifiche-periodo-derivati.json.gz',dict(semantics='All books start together. Rolling stability measures slices of continuous funded paths, rather than restarting separate accounts. Counts cover all available 3/5y starting months and full civil years. Daily DD ranking, hourly DD shown separately where available. The shorter 2024 window cannot yet support a 3y or 5y interval.',periods=results))
    save(OUT/'inferenza-periodo-derivati.json.gz',tests)

if __name__=='__main__':compare_all()
