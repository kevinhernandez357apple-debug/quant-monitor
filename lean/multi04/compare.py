"""Consolidate the historical rankings, include all prior hypotheses in the selection test."""
from collections import defaultdict
from functools import lru_cache
import gzip
import hashlib
from lean.multi03.core import SPECS, raw_targets
from lean.multi02.portfolio import Market as Rotation
from lean.multi03.validation import private_study
from .longcash import *


def archives():
    paths=sorted((OUT/'mercati').glob('*.json.gz'))
    if (OUT/'lotto-b/qqq.json.gz').is_file():paths.append(OUT/'lotto-b/qqq.json.gz')
    return [r for p in paths for r in json.loads(gzip.decompress(p.read_bytes()))]


def restore(m,rule):
    if rule in m.raw:return
    if rule=='PAC:matched':
        from .followup import matched
        matched(m)
        return
    p=m.series.prices
    if rule.endswith('-cap75') or rule.endswith('-confirm2'):
        parent,change=rule.split('-');raw=m.raw[parent]
        w=np.minimum(raw,.75) if change=='cap75' else np.zeros(len(raw))
        if change=='confirm2':
            for i in range(1,len(w)):w[i]=raw[i] if raw[i-1]==raw[i] else w[i-1]
        warm=m.dates.index(m.starts[parent])+(change=='confirm2')
    elif rule=='z20':
        w=raw_targets(p,'reversion',dict(window=20,sigma=2.));warm=21
    elif rule=='vol21':
        w=raw_targets(p,'vol_budget',dict(window=21,annual_target=.18),True);warm=22
    elif rule=='blend':
        w=(m.raw['EMA16']+m.raw['MOM12'])/2;warm=m.dates.index(m.starts['MOM12'])
    elif rule=='Study-1.35':
        w=private_study(m);warm=201
    else:raise KeyError(rule)
    m.add(rule,w,warm)


@lru_cache(maxsize=1)
def pooled():
    conf=dict(fees=SPECS['tariffs'],holding_cost_apr={'GOLD_ETC':{'base':.0036,'stress':.0036}},fx_long_daily_drag_apr={'base':0,'stress':.02})
    return Rotation(conf,{k:primary(k).series for k in ('GLOBAL','GOLD_ETC')})


@lru_cache(maxsize=1200)
def curve(a,r,t='base',dep=0):
    if '+' in a:
        return pooled().basket(('GLOBAL','GOLD_ETC'),'passive' if r=='PAC' else 'rotation',1,(.5,.5) if r=='PAC' else None,START,END,t,dep,daily_curve=True)
    m=primary(a);restore(m,r)
    return m.account(r,START,END,t,dep,trace=True)[1]


def infer(keys,vectors):
    x=np.stack(vectors,axis=1)
    means=x.mean(axis=0);n=len(x);L=20
    rng=np.random.default_rng(29112026);draws=[]
    centered=x-means
    acc=np.vstack([np.zeros(len(keys)),np.cumsum(np.vstack([centered,centered[:L]]),axis=0)])
    blocks=(n+L-1)//L;rem=n-(blocks-1)*L
    for _ in range(999):
        k=rng.integers(0,n,blocks)
        result=(acc[k[:-1]+L]-acc[k[:-1]]).sum(axis=0)+acc[k[-1]+rem]-acc[k[-1]]
        draws.append(result/n)
    draws=np.array(draws)
    return dict(n=n,block_days=L,reps=len(draws),seed=29112026,tests=len(keys),rows=[
        dict(id=key,avg_daily_log_excess=float(means[i]),p_raw=float((1+np.sum(draws[:,i]>=means[i]))/1000),
             p_max=float((1+np.sum(draws.max(axis=1)>=means[i]))/1000)) for i,key in enumerate(keys)])


def concentration(c):
    b,p=c['strategy'],c['parent']
    dx={y:float(np.log1p(v)-np.log1p(p['years'][y])) for y,v in b['years'].items()}
    best=sorted(dx,key=dx.get,reverse=True)[:2]
    return dict(annual_log_excess=dx,best_two=best,log_excess_excluding_best_two=sum(v for y,v in dx.items() if y not in best),
                full_years_with_positive_parent_excess=sum(dx[y]>1e-10 for y in c['complete_years']))


def main():
    old=json.loads((PREVIOUS/'classifiche-estese.json').read_text())['rows']
    byid={(x['asset'],x['rule'],x['tariff'],x['deposit']):dict(x) for x in old}
    col={}
    for (a,r,t,dep),row in byid.items():
        idx=curve(a,r,t,dep)
        if abs(row['twr']-(idx[-1]-1))>max(1e-8,abs(row['twr'])*1e-10):
            raise ArithmeticError(('previous parity',a,r,t,dep))
        # A mixed portfolio has no single instrument regime; leave explicitly unavailable.
        row['regimes']=None if '+' in a else regime_stats(primary(a),START,END,{'strategy':idx,'own':curve(a,'PAC',t,dep)})
        row['source']='MULTI-03'
        row['parent']=None
        if t=='base' and dep==0 and r!='PAC':
            col[a+'/'+r]=daily_logs(idx/curve(a,'PAC'))
    duplicate={};paired={};study=[]
    # Trace equality at fixed dates and economic input, with separate native-history flags.
    signatures={}
    def fingerprint(a,rule):
        if '+' in a:return (a,rule)
        m=primary(a);restore(m,rule)
        left=(START-m.first).days;right=(END-m.first).days+1
        return a,hashlib.sha256(m.weights[rule][left:right].tobytes()).hexdigest()
    for a,r,_,_ in byid:
        signatures.setdefault(fingerprint(a,r),a+'/'+r)
    for bundle in archives():
        a=bundle['asset'];r=bundle['rule'];p=bundle['parent'];key=bundle['id']
        if bundle['variant'] is None:continue
        sig=fingerprint(a,r)
        match=signatures.get(sig)
        signatures.setdefault(sig,key)
        duplicate[key]=dict(full_native=bundle['identical_native_targets'],same_common=match)
        e=bundle['common_cases']
        base=e[0];stress=e[2]
        concentration_base=concentration(base)
        flag=base['delta_parent_pp']>0 and stress['delta_parent_pp']>0 and base['delta_drawdown_pp']<=1e-8 and concentration_base['full_years_with_positive_parent_excess']>=5
        study.append(dict(id=key,direct_parent=p,base_excess_parent_pp=base['delta_parent_pp'],stress_excess_parent_pp=stress['delta_parent_pp'],delta_dd_pp=base['delta_drawdown_pp'],strong_historical=flag,**concentration_base))
        if not match:
            idx=curve(a,r);col[key]=daily_logs(idx/curve(a,'PAC'))
            paired[key]=daily_logs(idx/curve(a,p))
        for c in e:
            row=dict(asset=a,instrument=next(x['instrument'] for x in old if x['asset']==a),rule=r,source=bundle.get('source','MULTI-04'),parent=p,
                      start=str(START),end=str(END),tariff=c['tariff'],deposit=c['deposit'],**c['strategy'])
            for k in ('cagr_own','cagr_vt','excess_own_pp','excess_vt_pp','every_year_own','complete_years','years_above_below_tied_own','years_above_below_tied_vt','stability','stable_score','regimes','delta_parent_pp','delta_drawdown_pp'):
                row[k]=c[k]
            row['same_common']=match
            byid[a,r,c['tariff'],c['deposit']]=row
    rows=list(byid.values()); ranks={}
    for t,d in SCENARIOS:
        sample=[r for r in rows if r['tariff']==t and r['deposit']==d and not r.get('same_common')]
        ordered=sorted(sample,key=lambda r:(-r['cagr'],r['asset'],r['rule']))
        def ids(v):return [r['asset']+'/'+r['rule'] for r in v]
        stressdd={r['asset']+'/'+r['rule']:r['dd'] for r in rows if r['tariff']=='stress' and r['deposit']==d}
        ranks[t+'-'+str(d)]=dict(annualized=ids(ordered),risk35=ids(r for r in ordered if r['dd']<=.35),
            stability=ids(sorted(sample,key=lambda r:(-r['stable_score'],stressdd[r['asset']+'/'+r['rule']],r['asset'],r['rule']))))
    save(OUT/'classifiche.json.gz',dict(common=PLAN['common'],rankings=ranks,rows=rows,duplicates=duplicate))
    save(OUT/'attribuzione-anni.json',study)
    keys=[*col,*['parent:'+x for x in paired]]
    save(OUT/'inferenza.json',infer(keys,[*col.values(),*paired.values()]))
    print({k:v[:2] for k,v in ranks['base-0'].items()},'selection contrasts',len(keys))

if __name__=='__main__':main()
