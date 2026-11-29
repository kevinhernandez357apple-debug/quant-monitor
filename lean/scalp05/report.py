"""Reconcile named arms, derivations, public aggregate trade records and chronological diagnostics."""
import json,math
from collections import Counter
from .paths import read,write,OUT,CACHE
from .data import digest
import numpy as np

def run():
    rows=[];modes={}
    for a in ('EURUSD','XAUUSD'):
        for batch in ('','-B'):
            rows.extend(read(OUT/('books'+batch+'-'+a+'.json.gz')))
            for key,obj in read(OUT/('curves'+batch+'-'+a+'.json.gz')).items():
                dst=modes.setdefault(key,dict(dates=obj['dates'],index={}))
                if dst['dates']!=obj['dates']:raise ValueError('unaligned curves')
                dst['index'].update(obj['index'])
    write(OUT/'conti.json.gz',rows)
    for key,val in modes.items():
        name='curve' if key=='common' else 'curve-'+key
        write(OUT/(name+'.json.gz'),val)
    rank={};summary=[]
    for r in rows:
        if r['mode']=='common' and r['cost']=='base' and r['deposit']==0:
            summary.append(r)
            src=CACHE/'livres'/(r['asset']+'_'+r['rule']+'_base_0_common.json.gz')
            book=read(src)
            records=[[x['signal'],x['entry']-x['signal'],x['exit']-x['entry'],x['direction'],x['qty'],x['reason'],round(x['fee'],8),round(x['net'],8),round(x['cash_after'],8)] for x in book['rows']]
            write(OUT/'registri'/(r['asset']+'-'+r['rule']+'.json.gz'),dict(fields=['signal_epoch_ms','fill_latency_ms','held_ms','direction','units','reason','fee_USD','net_USD','cash_after_USD'],source_hash=digest(src),rows=records))
    for mode in sorted(modes):
        for tariff in ('base','stress'):
            for dep in (0,500):
                selected=[r for r in rows if r['mode']==mode and r['cost']==tariff and r['deposit']==dep]
                tab={r['asset']+'/'+r['rule']:r['book'] for r in selected}
                for r in selected:tab.update({r['asset']+'/PAC':r['own'],'VT/PAC':r['vt']})
                rank[mode+'/'+tariff+'/'+str(dep)]={key:sorted([k for k,b in tab.items() if b['dd']<=cap],key=lambda k:-tab[k]['cagr']) for key,cap in [('net',1),('risk35',.35)]}
    # Expanding choice among 12 scalping rules on a strictly lagged three-calendar-year train.
    # Selection remains on an already examined dataset; test-year results read on continuous paths.
    native=modes['native'];date_strings=native['dates'];curves=native['index']
    def observed(idx,year):
        a=np.searchsorted(date_strings,str(year)+'-01-01');b=np.searchsorted(date_strings,str(year+1)+'-01-01')
        return idx[b-1]/(idx[a-1] if a else 1.)-1
    wf=[]
    for y in range(2017,2027):
        scores={k:math.prod(1+observed(x,z) for z in range(y-3,y))-1 for k,x in curves.items() if not k.endswith('/PAC')}
        best=sorted(scores,key=lambda k:(-scores[k],k))[0];own=best.split('/')[0]+'/PAC'
        wf.append(dict(year=y,train=[y-3,y-1],selected=best,training_total=scores[best],realized=observed(curves[best],y),passive=observed(curves[own],y),last=native['dates'][-1] if y==2026 else f'{y}-12-31'))
    write(OUT/'classifiche.json',rank);write(OUT/'walk-forward.json',dict(policy='Past three calendar years on continuous base, zero-flow liquidatable unit indices. First candidate by lexicographic ID for exact ties. Marked years exploratory; later candidates already designed with historical knowledge.',folds=wf))

if __name__=='__main__':run()
