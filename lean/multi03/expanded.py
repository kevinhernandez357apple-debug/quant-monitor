"""Rank locked successors against the original matrix on the same days. Keep the first rankings."""
import json
from functools import lru_cache
import numpy as np
from .core import *
from .rank import facts
from .validation import make_markets, adaptive, alternatives, leaders
from .matrix import next_month,SCENARIOS
from lean.multi02.portfolio import Market as Rotation

def pooled_summary(raw,start,end,dep):
    idx=raw['index'];nav=raw['navs'][-1];n=len(idx)
    flow,cuts,ys=calendar(start,end)
    yearly=dict(zip(map(str,ys),map(float,idx[cuts]/np.r_[1.,idx[cuts[:-1]]]-1)))
    dd,rec,ongoing,underwater=recovery(idx)
    return dict(final=nav,deposited=10000+sum(raw['flows']),twr=idx[-1]-1,cagr=idx[-1]**(365.25/n)-1,
                dd=dd,dd_recovery_days=rec,dd_unrecovered=ongoing,longest_underwater_days=underwater,
                xirr=annual_irr(start,end,dep,nav),exposure=raw['exposure'],orders=raw['orders'],fees=raw['fees'],
                carry=raw['carry'],closing_reserve=raw['reserve'],turnover=raw['turnover'],years=yearly,
                worst_full_year=min((x for y,x in yearly.items() if str(start)<=y+'-01-01' and y+'-12-31'<=str(end)),default=None))

def main():
    m=make_markets(); children=adaptive(m)+leaders(m); alt,_=alternatives(m)
    basket=('GLOBAL','GOLD_ETC');a_both='+'.join(basket)
    config=dict(fees=SPECS['tariffs'],holding_cost_apr={'GOLD_ETC':{'base':.0036,'stress':.0036}},fx_long_daily_drag_apr={'base':0,'stress':.02})
    rot=Rotation(config,{a:v.series for a,v in m.items() if a in basket})
    base=json.loads((OUT/'classifiche.json').read_text());start,end=map(date.fromisoformat,base['common'])
    @lru_cache(maxsize=None)
    def acct(a,rule,l,r,t,dep):
        if a!=a_both:return m[a].account(rule,l,r,t,dep)
        method='passive' if rule=='PAC' else 'rotation'
        weights=(.5,.5) if rule=='PAC' else None
        return pooled_summary(rot.basket(basket,method,1,weights,l,r,t,dep,daily_curve='detail'),l,r,dep)
    detail=[]
    for a,rule in children+alt+[(a_both,'PAC'),(a_both,'rotation')]:
        for dep in (0,500):
            values={x:[] for x in ('3y','5y','calendar')}
            left=start if start.day==1 else next_month(start)
            while left<=end:
                for n in (3,5):
                    last=shift(left,n)-DAY
                    if last>end:continue
                    diff=min(acct(a,rule,left,last,t,dep)['cagr']-acct(a,'PAC',left,last,t,dep)['cagr'] for t in ('base','stress'))
                    values[f'{n}y'].append(diff)
                left=next_month(left)
            for y in range(start.year+1,end.year):
                values['calendar'].append(min(acct(a,rule,start,end,t,dep)['years'][str(y)]-acct(a,'PAC',start,end,t,dep)['years'][str(y)] for t in ('base','stress')))
            stab={k:dict(won=sum(float(x)>1e-10 for x in v),n=len(v),median_excess_pp=float(100*np.median(v))) for k,v in values.items()}
            for t in ('base','stress'):
                book=acct(a,rule,start,end,t,dep); own=acct(a,'PAC',start,end,t,dep); vt=acct('GLOBAL','PAC',start,end,t,dep)
                detail.append(dict(asset=a,instrument={'NASDAQ100':'QQQ','GLOBAL':'VT','SP500':'SPY','JPYUSD':'USD/JPY · JPY detenuti'}.get(a,a),rule=rule,start=str(start),end=str(end),tariff=t,deposit=dep,**book,**facts(book,own,vt,str(start),str(end)),stability=stab,stable_score=float(np.mean([x['won']/x['n'] for x in stab.values()])),stress_drawdown=acct(a,rule,start,end,'stress',dep)['dd']))
    all_rows=base['rows']+detail
    ranks={}
    for t,d in SCENARIOS:
        rows=[x for x in all_rows if x['tariff']==t and x['deposit']==d]
        absolute=sorted(rows,key=lambda x:(-x['cagr'],x['asset'],x['rule']))
        uid=lambda items:[v['asset']+'/'+v['rule'] for v in items]
        ranks[t+'-'+str(d)]=dict(annualized=uid(absolute),risk35=uid(x for x in absolute if x['dd']<=.35),stability=uid(sorted(rows,key=lambda x:(-x['stable_score'],x['stress_drawdown'],x['asset'],x['rule']))))
    save(OUT/'classifiche-estese.json',dict(common=base['common'],rankings=ranks,rows=all_rows,extra_rule_count=len(children+alt)+1,notes='Historical explanatory comparison after original matrix selection. Relative rotation benchmark is half of contributions to each instrument.'))
if __name__=='__main__':main()
