"""Conservative missing-quote experiment and separately sourced overnight benchmark."""
from datetime import date
from collections import Counter
from .account import active,passive
from .paths import read,write,OUT,CACHE,collect,EPOCH,DAY
from .next_wave import extra
from .data import BASE,digest
def main():
    res=[];sensitivity=[]
    left,right=date(2025,12,1),date(2026,9,30)
    for asset in ('XAUUSD','EURUSD'):
        rules=read(OUT/'protocollo.json')['arms'][asset]
        opportunity,_,_=collect(asset,rules);eff,_,_=extra(asset);opportunity.update(eff)
        for k,paths in opportunity.items():
            rule,case=k.split('/')
            if case!='base':continue
            affected=sum(p['max_gap_ms']>30000 for p in paths if '2017-01-01'<=p['day']<='2026-09-30')
            poisoned=[]
            for p in paths:
                if p['max_gap_ms']>30000:
                    p=dict(p);p['exit_price']-=p['direction']*p['width'];p['worst']=min(p['worst'],p['direction']*(p['exit_price']-p['entry_price']))
                poisoned.append(p)
            for dep in (0,500):
                book,_,_=active(asset,poisoned,date(2017,1,1),date(2026,9,30),case,dep)
                orig,_,_=active(asset,paths,date(2017,1,1),date(2026,9,30),case,dep)
                sensitivity.append(dict(asset=asset,rule=rule,deposit=dep,wide_gaps_potential_paths=affected,unshocked=orig['cagr'],shocked=book['cagr'],shocked_dd=book['dd']))
                a,_,_=active(asset,paths,left,right,case,dep)
                if a['carry']!=0:raise ValueError('Need posted financing on active book')
                modeled,_=passive(asset,left,right,case,dep);actual,_=passive(asset,left,right,case,dep,True)
                res.append(dict(asset=asset,rule=rule,deposit=dep,strategy=a,synthetic_pac=modeled,posted_bvi_pac=actual))
    write(OUT/'qualita-esecuzione.json.gz',dict(prereg=digest(OUT/'diagnostica-protocollo.json'),gaps=sensitivity,bvi_period=[str(left),str(right)],posted_accounts=res,source={
        'EURUSD':digest(BASE/'multi04/margin/eurusd-financing.json'),
        'XAUUSD':digest(BASE/'gold/GOLD-01/verifiche/fonti-20261128/oanda-bvi-xauusd.csv')}))
if __name__=='__main__':main()
