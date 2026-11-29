"""Synchronous circular block max tests of matched daily active-minus-passive log returns."""
from collections import Counter
from datetime import date, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from lean.multi03.core import save
from lean.multi04 import short_replay
from lean.multi04.compare import pooled, restore
from lean.multi04.longcash import primary
from lean.swing05.engine import book, create_signals, COST
from lean.swing05.inputs import load_market

RESULT = Path(__file__).resolve().parents[2]/'risultati'
SEED, REPEATS, LENGTH = 20261129, 999, 20
END = date(2026,9,30)


def compressed(path):
    return json.loads(gzip.decompress((RESULT/path).read_bytes()))


class PortfolioSet:
    def __init__(self, start):
        self.start = start
        self.dates = [str(start+timedelta(days=i)) for i in range((END-start).days+1)]
        self.curves = {}
        self.pairs = {}

    def register(self, name, values):
        series = np.asarray(values,dtype='f8')
        if series.shape!=(len(self.dates),) or not np.isfinite(series).all() or series.min()<0:
            raise ValueError(('unit NAV dates or positivity',name,series.shape))
        self.curves[name]=series

    def add(self, name, own, parent=None):
        self.pairs[(name,own)]='own-product PAC'
        if parent and parent!=own:
            self.pairs[(name,parent)]='direct parent'


def swing(c):
    folder=RESULT/'SWING-05'
    rules=json.loads((folder/'protocollo.json').read_text())['rules']
    cap_parents={'BREAK40x20CAP40':'BREAK40x20','EMA16C2STRENGTHCAP40':'EMA16C2STRENGTH','PACCAP40':'PAC'}
    if c.start.year==2017:
        original=compressed('SWING-05/daily-common.json.gz')
        if original['dates']!=c.dates:raise ValueError('swing calendar')
        tranche=compressed('SWING-05/lotto-b/daily-common.json.gz')
        series=dict(original['nav_unit'],**tranche['nav_unit'])
    else:
        series={}
        for a in ('ETH','BTC'):
            for tf in ('D1','H4'):
                b,hashes=load_market(a,tf)
                if hashes!=json.loads((folder/'protocollo.json').read_text())['markets'][a+'/'+tf]['sha256']:
                    raise ValueError('swing source drift')
                w=create_signals(b)
                if (a,tf)==('ETH','D1'):
                    for k,p in cap_parents.items():w[k]=w[p]*.40
                for r in w:
                    series[a+'/'+tf+'/'+r]=book(a,b,w,r,c.start,END,COST['base'],0,2)[1]
    for key,v in series.items():
        name='Swing/'+key;c.register(name,v)
        prefix,rule=name.rsplit('/',1)
        if rule!='PAC':
            parent=cap_parents.get(rule) or rules[rule]['parent']
            c.add(name,prefix+'/PAC',prefix+'/'+parent)


def scalp(c):
    part='curve' if c.start.year==2017 else 'curve-derivatives'
    traces=compressed('SCALP-05/'+part+'.json.gz')
    if c.dates!=traces['dates']:raise ValueError('scalp calendar')
    # BO30 and MR30 change only holding time; QI5 and BO5T use B's explicit parent.
    parents={'BO30':'BO5','MR30':'MR5',**json.loads((RESULT/'SCALP-05/protocollo-b.json').read_bytes())['parent']}
    for key,value in traces['index'].items():
        name='Scalp/'+key;prefix,rule=name.rsplit('/',1)
        c.register(name,value)
        if rule!='PAC':c.add(name,prefix+'/PAC',prefix+'/'+parents[rule] if rule in parents else None)


def relatives(c):
    for key,value in compressed('CICLO-05/relativa/curve.json.gz').items():
        asset,venue,rule,left,right,cost,flow=key.split('|')
        if [venue,left,right,cost,flow]!=['PRIMARY',str(c.start),str(END),'base','0']:continue
        prefix='Relative/'+asset+'/';name=prefix+rule;c.register(name,value)
        if rule!='PAC':c.add(name,prefix+'PAC',prefix+'ABS' if rule=='REL' else None)


def previous(c):
    catalog=compressed('MULTI-04/classifiche.json.gz')
    # Include aliases as well: two rules may diverge on different dates. Exact paired
    # daily evidence counts once when it forms the same contrast within tolerance.
    rows=[r for r in catalog['rows'] if r['tariff']=='base' and r['deposit']==0]
    olds=sorted({(r['asset'],r['rule']) for r in rows})
    parent_lookup={(r['asset'],r['rule']):r.get('parent') for r in rows}
    for a,r in olds:
        if '+' in a:
            values=pooled().basket(('GLOBAL','GOLD_ETC'),'passive' if r=='PAC' else 'rotation',1,
                    (.5,.5) if r=='PAC' else None,c.start,END,'base',0,daily_curve=True)
        else:
            market=primary(a);restore(market,r)
            values=market.account(r,c.start,END,'base',0,trace=True)[1]
        prefix='Previous/'+a+'/';c.register(prefix+r,values)
        if r=='PAC':continue
        p=parent_lookup[a,r]
        if not p and r.endswith(('-confirm2','-cap75')):
            p=r.split('-')[0]
        c.add(prefix+r,prefix+'PAC',prefix+p if p and (a,p) in olds else None)


def derivatives(c):
    prior_fx=json.loads((short_replay.ROOT/'conversion.json').read_bytes())
    derivative_curves=compressed('CICLO-05/perpetual/curve.json.gz')
    for a in ('BTC','ETH'):
        market=primary(a)
        quotes,meta=short_replay.source_bars(a)
        prefix='PreviousPerpetual/'+a+'/'
        def trace(rule,flat_weight):
            values=[]
            short_replay.run(market,rule,quotes,meta,prior_fx,c.start,END,'base',0,flat_weight,daily_trace=values)
            return values
        # Same engine, same passive contract. The separately checked ledger
        # is essential when ETH's passive benchmark is liquidated to zero.
        c.register(prefix+'PAC',derivative_curves['|'.join([a,'PAC',str(c.start),str(END),'base','0'])])
        for asset,rule in short_replay.CONFIGS:
            if asset!=a:continue
            long_name=prefix+rule+'@long'
            c.register(long_name,trace(rule,0.));c.add(long_name,prefix+'PAC')
            child=prefix+rule+'@short'
            c.register(child,trace(rule,-.5));c.add(child,prefix+'PAC',long_name)
    for key,idx in derivative_curves.items():
        a,r,left,right,t,d=key.split('|')
        if (left,right,t,d)!=(str(c.start),str(END),'base','0'):continue
        prefix='Perpetual/'+a+'/';name=prefix+r;c.register(name,idx)
        if r in ('L','LS'):c.add(name,prefix+'PAC',prefix+'L' if r=='LS' else None)
        # A pure sensitivity to delayed fills is reported in the product audit.
        # Count these inspected paths too, including their parent at the same delay.
        if r.endswith('-delay'):
            c.add(name,prefix+'PAC',prefix+('L-delay' if r=='LS-delay' else 'L'))


def evaluate(c):
    lookup={};unique=[];design=[];undefined=[]
    for (active,reference),relation in sorted(c.pairs.items()):
        zeros={p:c.dates[int(np.flatnonzero(c.curves[p]==0.)[0])] for p in (active,reference) if (c.curves[p]==0.).any()}
        if zeros:
            undefined.append(dict(id=active,comparison=reference,first_zero_unit_nav=zeros,reason='Log return undefined at and after ruin; full economic loss retained in account results.'))
            continue
        x=np.diff(np.log(np.r_[1.,c.curves[active]/c.curves[reference]]))
        rounded=np.round(x,12)
        rounded[rounded==0.]=0.
        fp=hashlib.sha256(rounded.astype('<f8').tobytes()).hexdigest()
        if fp not in lookup:
            lookup[fp]=len(unique);unique.append(x)
        elif not np.allclose(x,unique[lookup[fp]],rtol=0,atol=1.1e-12):
            raise ValueError('relative series digest clash')
        design.append(dict(id=active,comparison=reference,relation=relation,column=lookup[fp],excess_fingerprint=fp))
    x=np.column_stack(unique)
    means=x.mean(axis=0)
    centered=x-means
    n=len(x);blocks=(n+LENGTH-1)//LENGTH;remaining=n-(blocks-1)*LENGTH
    summed=np.vstack((np.zeros(x.shape[1]),np.cumsum(np.vstack((centered,centered[:LENGTH])),axis=0)))
    rng=np.random.default_rng(SEED);draws=[]
    for _ in range(REPEATS):
        starts=rng.integers(0,n,blocks)
        values=(summed[starts[:-1]+LENGTH]-summed[starts[:-1]]).sum(axis=0)+summed[starts[-1]+remaining]-summed[starts[-1]]
        draws.append(values/n)
    draws=np.array(draws);maxima=draws.max(axis=1)
    new={p['column'] for p in design if not p['id'].startswith(('Previous/','PreviousPerpetual/'))}
    newmax=draws[:,sorted(new)].max(axis=1)
    for row in design:
        j=row['column'];mean=means[j]
        row.update(annual_log_excess=float(365.25*mean),p_raw=(1+int(np.count_nonzero(draws[:,j]>=mean)))/(1+REPEATS),
            p_family=(1+int(np.count_nonzero(maxima>=mean)))/(1+REPEATS),
            lower95_annual_log=float(365.25*(mean-np.quantile(maxima,.95,method='higher'))))
        row['p_two_periods']=min(1.,2*row['p_family'])
        if j in new:row['p_new_family']=(1+int(np.count_nonzero(newmax>=mean)))/(1+REPEATS)
    ids={p['id'] for p in design}
    return dict(start=str(c.start),end=str(END),days=n,all_inputs=len(c.curves),named_active_paths=len(ids),
         active_by_group=dict(Counter(k.split('/')[0] for k in sorted(ids))),named_contrasts=len(design),distinct_contrasts=len(unique),undefined_contrasts=undefined,
         new_unique_contrasts=len(new),most_favourable_p_family=min(p['p_family'] for p in design),
         most_favourable_new_p_family=min(p['p_family'] for p in design if not p['id'].startswith(('Previous/','PreviousPerpetual/'))),contrasts=design)


def main():
    results=[]
    for year in (2017,2020):
        c=PortfolioSet(date(year,1,1));swing(c);scalp(c);relatives(c);previous(c)
        if year==2020:derivatives(c)
        results.append(evaluate(c))
    path=RESULT/'CICLO-05/inferenza.json.gz'
    save(path,dict(seed=SEED,replicates=REPEATS,block_length_calendar_days=LENGTH,confidence=.95,
       method='Equal calendar-date daily log NAV minus log benchmark return, base 10k zero flow, first-day costs relative to initial unit 1. Fresh matched start for every primary sample. Synchronous fixed-length circular block bootstrap of centered column returns, final block truncated to observed length, one-sided max of mean across all included contrasts, finite-sample add-one p. Two-period Bonferroni bound also shown. Annual log excess is additive log units, not percentage-point CAGR. All comparisons within an asset/product execution convention; past rule authorship and analytical choices can extend selection beyond measured contrasts.',
       included='All accessible common zero-flow paths SWING-05 A+B, SCALP-05 A+B, relative and absolute controls, MULTI-04 named spot candidates and rotation. In 2020 add previous and new perpetuals with same-product passive, and new delay checks. Canonical duplicate contrast columns defined by equal rounded daily log differentials at 12 decimals. Different execution models can produce distinct contrasts for the same indicator.',
       omitted='TradeX/Annaly (signal chronology and intraday accounts), GOLD-01 and earlier search grids lacking common product/account conventions are outside this matched pooled family. Secondary venue/flow/cost/lag/rolling sensitivities except named derivative delays generally describe robustness; the historical search over all such choices is larger. The 2024 product-control slice is not a third discovery test. No independent prospective observation is used.',
       periods=results))
    for p in results:print(p['start'],p['all_inputs'],p['named_contrasts'],p['distinct_contrasts'],p['most_favourable_new_p_family'],p['most_favourable_p_family'])

if __name__=='__main__':main()
