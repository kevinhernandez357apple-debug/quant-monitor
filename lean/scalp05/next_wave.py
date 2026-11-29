"""Additional, separately registered entry rules after observation of the first batch."""
from collections import Counter
from .paths import *

def pressure(d,q):
    start=(d-EPOCH).days*DAY+14*3600000
    first,closed=q['t'].searchsorted([start+4*MIN,start+5*MIN])
    if len(np.unique((q['t'][:closed]-start)//MIN))!=5:return None,'incomplete_range'
    mid=(q['b'][:closed]+q['a'][:closed])*.5
    width=float(np.ptp(mid))
    if width<=0:return None,'zero_range'
    movement=np.sign(np.diff(mid[first:closed]))
    ticks=int(np.count_nonzero(movement))
    if ticks<10:return None,'few_revisions'
    imbalance=float(np.sum(movement)/ticks)
    if abs(imbalance)<.4:return None,'weak_imbalance'
    return (0,1 if imbalance>0 else -1,width,start+5*MIN),'triggered'

def extra(asset):
    paths,issues,days=collect(asset,['BO5T'])
    arm='QI5'
    configs={'base':(costs(asset,'base')[0],1000),'stress':(costs(asset,'stress')[0],3000),'delay5':(costs(asset,'base')[0],5000)}
    more=Counter()
    for c in configs:paths[arm+'/'+c]=[]
    for day,q in stream(asset):
        if day.weekday()>4:continue
        sig,why=pressure(day,q);more[why]+=1
        if sig is None:continue
        for c,(slip,delay) in configs.items():
            row,why=path(q,sig,arm,slip,delay)
            if why=='await_exit':raise RuntimeError('Need subsequent data for open quote-pressure trade')
            if row:
                row['day']=str(day);paths[arm+'/'+c].append(row)
            else:more[c+'_'+why]+=1
    issues['QI5']=dict(more)
    return paths,issues,days
