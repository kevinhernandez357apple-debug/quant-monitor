"""Score every frozen combination of real capital, deposits, cost and source."""
import json,gzip,sys
from pathlib import Path
import numpy as np
from .gold_accounts import passive,active,calendar_for,PERIODS,ARMS
from .gold_data import CACHE,PUBLIC,save,sha


def run(venue):
    reg=json.loads((PUBLIC/'protocollo.json').read_text())
    complete=[];curves={};registry={}
    store=CACHE/'ledgers';store.mkdir(exist_ok=True,mode=0o700)
    for window,(left,right) in PERIODS.items():
        if window=='native' and venue=='Exness':continue
        cal=calendar_for(venue,left,right)
        eligible=[r[3] for r in cal];dates=[r[1] for r in cal]
        for init in reg['initial']:
            for flow in reg['monthly']:
                for cost in reg['cost']:
                    own,own_hist,_=passive(venue,cal,init,flow,cost)
                    for rule in ('PAC',*ARMS):
                        if rule=='PAC':b,nav=own,own_hist;book=[]
                        else:b,nav,_,book=active(venue,cal,init,flow,cost,rule)
                        key='G07-'+':'.join(map(str,(venue,window,rule,init,flow,cost)))
                        private=store/f'{key}.json.gz'
                        if rule!='PAC':save(private,book);registry[key]=dict(fills=len(book)*2,sha256=sha(private))
                        row=dict(id=key,asset='XAUUSD',rule='PAC' if rule=='PAC' else rule+' long/short',timeframe='M15',
                                product='OTC CFD gold/USD',venue=venue,start=left,end=right,initial=init,monthly=flow,cost=cost,cap=None,
                                period=window,is_passive=rule=='PAC',clock='documented fixed EST' if venue=='HistData' else 'empirically reconstructed EU offset' if venue=='HistData-EU' else 'native UTC',independent_price_source='HistData' if venue.startswith('HistData') else 'Exness',own_final=own['final'],own_cagr=own['cagr'],
                                fee_currency='USD',lot_step_oz=1,**b)
                        row['excess_own_pp']=100*(row['cagr']-own['cagr'])
                        complete.append(row)
                        if init==10000 and flow==0 and cost=='base':
                            curves[key]=dict(dates=dates,nav=nav.tolist(),own_nav=own_hist.tolist(),eligible=eligible)
        print(venue,window,len(complete),flush=True)
    save(CACHE/f'accounts-{venue}.json.gz',complete);save(CACHE/f'curves-{venue}.json.gz',curves)
    save(PUBLIC/f'ledgers-{venue}.json.gz',registry)


def combine():
    ac=[];curves={}
    for venue in ('HistData','Exness','HistData-EU'):
        ac+=json.loads(gzip.decompress((CACHE/f'accounts-{venue}.json.gz').read_bytes()))
        curves.update(json.loads(gzip.decompress((CACHE/f'curves-{venue}.json.gz').read_bytes())))
    if len(ac)!=640 or len({r['id'] for r in ac})!=len(ac):raise ValueError('Missing portfolios')
    parents={'BO long/short':'PAC','CONF long/short':'BO long/short','RETEST long/short':'CONF long/short','FILTER long/short':'RETEST long/short'}
    keys={(r['venue'],r['period'],r['initial'],r['monthly'],r['cost'],r['rule']):r for r in ac}
    for r in ac:
        parent=parents.get(r['rule'])
        if parent:
            p=keys[(r['venue'],r['period'],r['initial'],r['monthly'],r['cost'],parent)]
            r['parent']=parent;r['parent_cagr']=p['cagr'];r['excess_parent_pp']=100*(r['cagr']-p['cagr'])
    save(PUBLIC/'accounts.json.gz',ac);save(PUBLIC/'curves.json.gz',curves)
    print(len(ac),len(curves))


if __name__=='__main__':
    if sys.argv[1]=='combine':combine()
    else:run(sys.argv[1])
