"""Compare exactly matching windows and project the three preregistered rankings."""
import gzip,json
from statistics import median
from .core import OUT,RULES,SPECS,save,date
from .matrix import unpack,SCENARIOS
NAMES=dict(GLOBAL='VT',SP500='SPY',NASDAQ100='QQQ',GOLD_ETC='Xetra-Gold/4GLD',JPYUSD='USD/JPY · JPY detenuti')
def facts(row,own,vt,start,end):
    y=[s for s in row['years'] if start<=s+'-01-01' and s+'-12-31'<=end]
    def wins(other):
        if other is None:return None
        diff=[row['years'][s]-other['years'][s] for s in y]
        return [sum(x>1e-10 for x in diff),sum(x< -1e-10 for x in diff),sum(abs(x)<=1e-10 for x in diff)]
    return dict(cagr_own=own['cagr'],excess_own_pp=100*(row['cagr']-own['cagr']),cagr_vt=vt['cagr'] if vt else None,excess_vt_pp=100*(row['cagr']-vt['cagr']) if vt else None,
                years_above_below_tied_own=wins(own),years_above_below_tied_vt=wins(vt),every_year_own=bool(y) and wins(own)[0]==len(y),complete_years=y)
def generate():
    root=OUT/'matrice'
    start,end=json.loads((root/'run-inputs.json').read_text())['common']
    both=[]; full=[]
    for a in SPECS['assets']:
        with gzip.open(root/(a+'.json.gz'),'rt') as f:d=json.load(f)
        for rule in ('PAC',*RULES):
            for i,(tariff,deposit) in enumerate(SCENARIOS):
                scores={}
                for (l,r),rec in [(k.split('_'),v) for k,v in d['windows'].items() if rule in v['labels']]:
                    labels=rec['labels'][rule]
                    book,own=map(unpack,(rec['books'][rule][i],rec['books']['PAC'][i]))
                    vt=unpack(rec['vt'][i]) if rec['vt'] else None
                    output=dict(asset=a,instrument=NAMES.get(a,a),rule=rule,start=l,end=r,tariff=tariff,deposit=deposit,**book,**facts(book,own,vt,l,r))
                    if 'maximum' in labels:full.append(output)
                    if 'common' in labels:common=output
                    if l<start or r>end:continue
                    group='3y' if 'rolling3' in labels else '5y' if 'rolling5' in labels else None
                    if group:
                        # paired base and stress at the same starting dates and flows
                        diff=min(unpack(rec['books'][rule][k])['cagr']-unpack(rec['books']['PAC'][k])['cagr'] for k in (i%2,i%2+2))
                        scores.setdefault(group,[]).append(diff)
                common_row=d['windows'][start+'_'+end]
                dy=common['complete_years']
                scores['calendar']=[min(unpack(common_row['books'][rule][j])['years'][y]-unpack(common_row['books']['PAC'][j])['years'][y] for j in (i%2,i%2+2)) for y in dy]
                stability={name:dict(won=sum(v>1e-10 for v in diff),n=len(diff),median_excess_pp=100*median(diff))
                           for name,diff in scores.items() if diff}
                common.update(stability=stability,stable_score=sum(x['won']/x['n'] for x in stability.values())/len(stability),
                              stress_drawdown=unpack(common_row['books'][rule][i%2+2])['dd'])
                both.append(common)
    ranks={}
    for ix,(t,d) in enumerate(SCENARIOS):
        rows=[r for r in both if r['tariff']==t and r['deposit']==d]
        def ids(rs):return [x['asset']+'/'+x['rule'] for x in rs]
        raw=sorted(rows,key=lambda x:(-x['cagr'],x['asset'],x['rule']))
        ranks[t+'-'+str(d)]=dict(annualized=ids(raw),risk35=ids([x for x in raw if x['dd']<=.35]),
            stability=ids(sorted(rows,key=lambda x:(-x['stable_score'],x['stress_drawdown'],x['asset'],x['rule']))))
    save(OUT/'classifiche.json',dict(common=[start,end],rankings=ranks,rows=both,maximum=full,definitions=dict(recovery='Calendar days from the peak of maximum daily TWR drawdown until recovery or sample end, open if unrecovered.',stability='Equal mean of proportions with strictly positive paired excess at both costs in 3y windows, 5y windows, and complete calendar years. Monthly overlapping windows.')))
if __name__=='__main__':generate()
