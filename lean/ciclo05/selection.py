"""Chronological market choice under the frozen monthly rules and cash-flow controls."""
from datetime import date
from .relative import PEERS,construct,market
from .report import OUT
from lean.multi03.core import save,sha


def run():
    sources={asset:construct(asset,'PRIMARY')[0] for asset in PEERS}
    sources['GLOBAL']=market('GLOBAL')
    alternatives=[(a,r) for a in sorted(sources) for r in (('PAC',) if a=='GLOBAL' else ('REL','ABS','PAC'))]
    trials=[]
    for y in range(2020,2027):
        train=(date(y-3,1,1),date(y-1,12,31))
        test=(date(y,1,1),min(date(y,12,31),date(2026,9,30)))
        scores={(a,r):sources[a].account(r,*train,'base',0) for a,r in alternatives}
        order=sorted(alternatives,key=lambda k:(-scores[k]['cagr'],k))
        policies={'maximum':order,'maximum_DD35':[k for k in order if scores[k]['dd']<=.35],
                  'passive_asset_choice':[k for k in order if k[1]=='PAC']}
        annual=dict(training=[str(t) for t in train],test=[str(t) for t in test],
                    scores={'/'.join(k):{'net':v['cagr'],'dd':v['dd']} for k,v in scores.items()},decisions={})
        for name,choices in policies.items():
            chosen=choices[0] if choices else None
            rows=[]
            for cost in ('base','stress'):
                for flow in (0,500):
                    if chosen:
                        a,rule=chosen
                        own=sources[a].account('PAC',*test,cost,flow)
                        active=sources[a].account(rule,*test,cost,flow)
                    else:
                        months=test[1].month-test[0].month
                        active={'cagr':0.,'twr':0.,'dd':0.,'final':10000+flow*months,'xirr':0.}
                        own=active
                    vt=sources['GLOBAL'].account('PAC',*test,cost,flow)
                    rows.append(dict(tariff=cost,deposit=flow,selected=active,own=own,vt=vt))
            annual['decisions'][name]=dict(choice=list(chosen or ('USD','CASH')),accounts=rows)
        trials.append(annual)
    save(OUT/'selezione-annuale.json.gz',dict(plan=sha(OUT/'selezione-protocollo.json'),years=trials))


if __name__=='__main__':run()
