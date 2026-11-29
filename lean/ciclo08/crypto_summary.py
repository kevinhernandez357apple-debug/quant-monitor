"""Aggregate observed P&L, execution frictions by causal regime, threshold days and selections."""
from collections import defaultdict
from datetime import date
import json
import numpy as np
from .crypto_data import PRIVATE,PUBLIC,store
from .crypto_engine import MIN,load_grid,phases
from .crypto_run import cases,parse,src_records


def main():
    accounts=parse(PUBLIC/'accounts.json.gz');rows={a['id']:a for a in accounts}
    attrib={}
    for case in cases():
        venue,asset,l,h,sample=case;lab='-'.join(map(str,case));folder=PRIVATE/'runs'
        if not (folder/(lab+'.json')).exists():continue
        grid=load_grid(src_records(*case[:4]),l,h)
        phase=phases(grid,l,venue,asset)
        for end in ['-ledgers','-disloc-ledgers']:
            for ident,trade in parse(folder/(lab+end+'.json.gz')).items():
                a=rows[ident];j=18 if a['cost']=='stress' else 12
                groups={p:dict(fees_usd=0.,spread_usd=0.,slippage_usd=0.,turnover_usd=0.,orders=0)
                        for p in ('bull','sideways','bear','unknown')}
                for t,side,n,px,fee,fx,cash,q,rate in trade:
                    i=int((t-grid[0,0])//MIN);g=groups[phase[i//1440-1]]
                    b,ask=grid[i,j+1:j+3]
                    g['fees_usd']+=fee*fx;g['spread_usd']+=n*(ask-b)*.5*fx
                    g['slippage_usd']+=n*abs(px-(ask if side==1 else b))*fx;g['turnover_usd']+=n*px*fx;g['orders']+=1
                for k in ('fees','spread','slippage'):
                    if abs(sum(g[k+'_usd'] for g in groups.values())-a[k])>1e-6:raise ValueError(('Regime attribution',ident,k))
                attrib[ident]=groups
    store(PUBLIC/'costi-regimi.json.gz',attrib)
    out={}
    for period in ('continuous','paired','isolated'):
        w=[a for a in accounts if a['period']==period and not a['is_passive']]
        out[period]=dict(active_scenarios=len(w),positive=sum(a['final']>a['initial']+1e-7 for a in w),
                         above_passive=sum(a['final']>a['own_final']+1e-7 for a in w),
                         positive_and_above=sum(a['final']>max(a['own_final'],a['initial'])+1e-7 for a in w))
    store(PUBLIC/'sintesi.json',out)


if __name__=='__main__':main()
