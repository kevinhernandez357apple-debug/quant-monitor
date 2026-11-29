"""Blocked annual market selection and locked research variants. No live trading interface."""
from collections import deque
from datetime import datetime,timezone
from functools import lru_cache
import ast
import json
import math
import numpy as np
from .core import *
from .matrix import SCENARIOS
from lean.multiasset import engine
from lean.multi02.portfolio import Market as Rotation

def make_markets():
    return {a:Market(a,file_for(a)) for a in SPECS['assets']}

def lock(name, choices):
    path=OUT/name
    if path.exists():
        d=json.loads(path.read_text())
        if d['choices']!=choices:raise ValueError('Frozen choices differ: '+name)
    else:
        save(path,dict(utc=datetime.now(timezone.utc).isoformat(),choices=choices,protocol=sha(OUT/'protocollo.json'),data={a:sha(file_for(a)) for a in SPECS['assets']},implementation=sha(Path(__file__))))
    return path

def walk(m):
    plans=[]
    for year in range(1994,STOP.year+1):
        begin=date(year,1,1); left=shift(begin,-3);end=begin-DAY
        cases=[]
        for a,market in m.items():
            for rule in ('PAC',*RULES):
                if left<market.starts[rule]:continue
                b=market.account(rule,left,end)
                cases.append(dict(asset=a,rule=rule,cagr=b['cagr'],dd=b['dd']))
        if not cases:continue
        eligible=sorted(cases,key=lambda x:(-x['cagr'],x['asset'],x['rule']))
        ids=list({x['asset'] for x in cases})
        for mode in ('max','risk35'):
            selection=next((x for x in eligible if mode=='max' or x['dd']<=.35),None)
            plans.append(dict(year=year,train=[left.isoformat(),end.isoformat()],policy=mode,eligible_count=len(cases),assets=sorted(ids),all_36=len(cases)==45,pick=selection))
    frozen=lock('scelte-annuali.json',plans)
    arms=[]
    for fold in json.loads(frozen.read_text())['choices']:
        year=fold['year'];start=date(year,1,1);end=min(STOP,date(year,12,31));sel=fold['pick']
        for tariff,dep in SCENARIOS:
            if sel:
                a,rule=sel['asset'],sel['rule'];book=m[a].account(rule,start,end,tariff,dep);own=m[a].account('PAC',start,end,tariff,dep)
            else:
                book=dict(twr=0.,cagr=0.,dd=0.,final=10000+dep*((end.year-start.year)*12+end.month-start.month),exposure=0.);own=None
            vt=m['GLOBAL'].account('PAC',start,end,tariff,dep) if start>=m['GLOBAL'].first else None
            arms.append(dict(year=year,policy=fold['policy'],pick=sel,all_36=fold['all_36'],tariff=tariff,deposit=dep,book=book,own=own,vt=vt,
                        timing_pp=100*(book['twr']-own['twr']) if own else None,asset_vs_vt_pp=100*(own['twr']-vt['twr']) if vt and own else None))
    save(OUT/'walk-forward.json.gz',dict(selection_sha256=sha(frozen),tested_utc=datetime.now(timezone.utc).isoformat(),folds=arms))

def adaptive(m):
    first,last=date(2019,1,1),date(2021,12,31)
    candidates=[]
    for a,mk in m.items():
        pac=mk.account('PAC',first,last,'stress')
        for rule in RULES:
            if mk.starts[rule]>first:continue
            stress=mk.account(rule,first,last,'stress')
            base=mk.account(rule,first,last)
            candidates.append(dict(asset=a,parent=rule,excess=stress['cagr']-pac['cagr'],dd=base['dd']))
    candidates.sort(key=lambda x:(x['excess']<=0,x['dd']>.35,-x['excess'],x['asset'],x['parent']))
    picked=[]
    for c in candidates:
        if any(x['asset']==c['asset'] for x in picked):continue
        picked.append(c)
        if len(picked)==3:break
    lock('genitori.json',dict(train=[str(first),str(last)],parents=picked,all=candidates,changes=['cap75','confirm2'],evaluation_start='2022-01-01'))
    result=[]; variations=[]
    for pick in picked:
        a,rule=pick['asset'],pick['parent'];mk=m[a];raw=mk.raw[rule]
        confirm=np.zeros(len(raw));accepted=0.
        for i in range(1,len(raw)):
            if raw[i]==raw[i-1]:accepted=raw[i]
            confirm[i]=accepted
        for label,target in (('cap75',np.minimum(raw,.75)),('confirm2',confirm)):
            name=rule+'-'+label;mk.add(name,target,mk.dates.index(mk.starts[rule])+(label=='confirm2'))
            variations.append((a,name))
            for t,dep in SCENARIOS:
                start=date(2022,1,1);ref=mk.account(rule,start,STOP,t,dep);v=mk.account(name,start,STOP,t,dep)
                result.append(dict(asset=a,rule=name,parent=rule,start=str(start),end=str(STOP),tariff=t,deposit=dep,book=v,original=ref,own=mk.account('PAC',start,STOP,t,dep),vt=m['GLOBAL'].account('PAC',start,STOP,t,dep),delta_cagr_pp=100*(v['cagr']-ref['cagr']),delta_dd_pp=100*(v['dd']-ref['dd']),annual_delta_pp={y:100*(x-ref['years'][y]) for y,x in v['years'].items()}))
    save(OUT/'varianti.json',dict(cases=result,selection=sha(OUT/'genitori.json')))
    return variations

def private_study(m):
    # Only build the helper definitions from the explicitly fingerprinted owner's copy.
    # Top-level code from the archived audit also creates reports and must stay dormant.
    p=DATA.parent/'tradingview-revision/rev2/local_tests.py'
    h=json.loads((OUT.parent/'TRADEX-02/pine-risultati.json').read_text())['private_drivers_sha256']['local_tests.py']
    if sha(p)!=h:raise ValueError('Private source revision changed')
    tree=ast.parse(p.read_text())
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('sma','ema','signals','rsi')]
    ctx={'np':np,'math':math,'deque':deque}
    exec(compile(tree,'private-owner-extract','exec'),ctx)
    bars=[[(d-EPOCH).days*86400,x,x,x,x,0] for d,x in zip(m.dates,m.series.prices)]
    events=ctx['signals'](bars,'Study 1.35')
    state=False;target=[]
    for row in bars:
        state=events.get(row[0],state);target.append(float(state))
    return np.array(target)

def alternatives(m):
    cases=[]
    for a,rule,warm in [('SP500','z20',20),('BTC','vol21',22),('GLOBAL','blend',0),('BTC','Study-1.35',201)]:
        mk=m[a];x=mk.series.prices
        if rule=='z20':w=raw_targets(x,'reversion',dict(window=20,sigma=2.0));warm=21
        if rule=='vol21':w=raw_targets(x,'vol_budget',dict(window=21,annual_target=.18),True)
        if rule=='blend':
            w=(mk.raw['EMA16']+mk.raw['MOM12'])/2;warm=mk.dates.index(mk.starts['MOM12'])
        if rule=='Study-1.35':w=private_study(mk)
        mk.add(rule,w,warm);cases.append((a,rule))
    periods=json.loads((OUT/'matrice/run-inputs.json').read_text())['common'];start,end=map(date.fromisoformat,periods)
    results=[]
    for a,rule in cases:
        for t,dep in SCENARIOS:
            results.append(dict(asset=a,rule=rule,tariff=t,deposit=dep,book=m[a].account(rule,start,end,t,dep),own=m[a].account('PAC',start,end,t,dep),vt=m['GLOBAL'].account('PAC',start,end,t,dep)))
    # MULTI-02 existing named rotation, relative 364-to-28 days with one month skipped.
    conf=dict(fees=SPECS['tariffs'],holding_cost_apr={'GOLD_ETC':{'base':.0036,'stress':.0036}},fx_long_daily_drag_apr={'base':0,'stress':.02})
    rot=Rotation(conf,{a:mk.series for a,mk in m.items()});assets=('GLOBAL','GOLD_ETC')
    for t,dep in SCENARIOS:
        key=dict(asset='+'.join(assets),rule='rotation',tariff=t,deposit=dep)
        results.append(dict(**key,book=rot.basket(assets,'rotation',1,None,start,end,t,dep),own=rot.passive(assets,(.5,.5),start,end,t,dep),vt=m['GLOBAL'].account('PAC',start,end,t,dep),gold=m['GOLD_ETC'].account('PAC',start,end,t,dep)))
    save(OUT/'famiglie.json',dict(period=periods,rows=results))
    active=rot.basket(assets,'rotation',1,None,start,end,'base',0,daily_curve=True)
    control=rot.basket(assets,'passive',1,(.5,.5),start,end,'base',0,daily_curve=True)
    return cases, np.diff(np.log(np.r_[1.,active/control]))

def leaders(m):
    selected=json.loads((OUT/'leader-selezionati.json').read_text())['choices']['parents']
    start,end=map(date.fromisoformat,json.loads((OUT/'matrice/run-inputs.json').read_text())['common'])
    new=[];rows=[]
    for a,rule in selected:
        mk=m[a];w=mk.raw[rule]
        confirm=np.zeros(len(w))
        for i in range(1,len(w)):
            confirm[i]=w[i] if w[i]==w[i-1] else confirm[i-1]
        for change,weights in [('cap75',np.minimum(w,.75)),('confirm2',confirm)]:
            child=rule+'-'+change
            mk.add(child,weights,mk.dates.index(mk.starts[rule])+(change=='confirm2'))
            new.append((a,child))
            for t,dep in SCENARIOS:
                ref=mk.account(rule,start,end,t,dep);v=mk.account(child,start,end,t,dep)
                rows.append(dict(asset=a,rule=child,parent=rule,tariff=t,deposit=dep,book=v,original=ref,own=mk.account('PAC',start,end,t,dep),vt=m['GLOBAL'].account('PAC',start,end,t,dep),delta_cagr_pp=100*(v['cagr']-ref['cagr']),delta_dd_pp=100*(v['dd']-ref['dd']),annual_delta_pp={y:100*(x-ref['years'][y]) for y,x in v['years'].items()}))
    save(OUT/'varianti-leader.json',dict(status='historical sensitivity after inspecting rankings',period=[str(start),str(end)],rows=rows))
    return new

def inference(m,more,rotation_returns=None):
    start,end=map(date.fromisoformat,json.loads((OUT/'matrice/run-inputs.json').read_text())['common'])
    rng=np.random.default_rng(29112026)
    cols=[];keys=[]
    passive={a:mk.account('PAC',start,end,trace=True)[1] for a,mk in m.items()}
    for a,rule in [(a,rule) for a in m for rule in RULES]+more:
        x=m[a].account(rule,start,end,trace=True)[1]
        cols.append(np.diff(np.log(np.r_[1,x/passive[a]])));keys.append(a+'/'+rule)
    if rotation_returns is not None:cols.append(rotation_returns);keys.append('GLOBAL+GOLD_ETC/rotation')
    x=np.stack(cols,axis=1)
    n=len(x);block=20;blocks=(n+block-1)//block
    start_idx=rng.integers(0,n,(999,blocks))
    observed=x.mean(axis=0)
    centered=x-observed
    cum=np.vstack([np.zeros(len(keys)),np.cumsum(np.vstack([centered,centered[:block]]),axis=0)])
    net=cum[start_idx+block]-cum[start_idx]
    rem=n-(blocks-1)*block
    net[:,-1,:]=cum[start_idx[:,-1]+rem]-cum[start_idx[:,-1]]
    draws=net.sum(axis=1)/n
    result=[]
    for k,key in enumerate(keys):
        result.append(dict(id=key,mean_daily_log_excess=observed[k],p_raw=(1+np.sum(draws[:,k]>=observed[k]))/1000,p_family36=(1+np.sum(draws[:,:36].max(axis=1)>=observed[k]))/1000 if k<36 else None,p_family_all=(1+np.sum(draws.max(axis=1)>=observed[k]))/1000))
    save(OUT/'inferenza.json',dict(n=n,labels=len(keys),block=block,draws=999,rows=result,scope='Common period base tariff, zero flows, centered synchronized log excess, adjustment over the 36 and expanded tests in this lot. Prior campaigns reported separately; overlap and adaptive training remain exploratory.'))
if __name__=='__main__':
    m=make_markets();walk(m);v=adaptive(m);new,rot=alternatives(m);lead=leaders(m);inference(m,v+lead+new,rot)
