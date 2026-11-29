"""Matched fixing/quote comparisons for unlevered balances on observed currency bid/ask."""
import csv
from bisect import bisect_left
from .core import *
from .matrix import SCENARIOS

def execute():
    rows=[]
    for a in ('EURUSD','GBPUSD','JPYUSD'):
        folder=DATA/'venues/HISTDATA'
        with (folder/(a+'.quotes.csv')).open() as f: data=[r for r in csv.DictReader(f) if r['date']>='2009-01-01']
        ds=[date.fromisoformat(r['date']) for r in data];ix={d:i for i,d in enumerate(ds)}
        b=np.array([float(r['bid']) for r in data]);ask=np.array([float(r['ask']) for r in data]);mid=(ask+b)/2
        assert all(ask>=b) and max((q-p).days for p,q in zip(ds,ds[1:]))<=14
        primary=Market(a,file_for(a))
        rules=['PAC',*RULES]
        if a=='JPYUSD':
            rules.append('EMA16-cap75')
            primary.add('EMA16-cap75',np.minimum(primary.raw['EMA16'],.75),64)
        for rule in rules:
            native,warm=signals(ds,mid,rule.split('-')[0])
            if rule=='EMA16-cap75':native=np.minimum(native,.75)
            left=max(date(2016,8,9),ds[warm]);end=min(ds[-1],STOP)
            for t,dep in SCENARIOS:
                for mode in ('prior_ECB','prior_HistData'):
                    cash=10000.;units=0.;index=1.;prev_nav=cash;prev=None;pending=True;fees=carry=0.;orders=0;path=[];exposure=0.
                    flat=SPECS['tariffs'][t][a][1];extra=.0001 if t=='stress' else 0
                    mark=b[bisect_left(ds,left)-1];last_price=mark
                    flow,cuts,ys=calendar(left,end)
                    for k in range(len(flow)):
                        day=left+DAY*k; add=int(flow[k])*dep
                        if add:cash+=add;pending=True
                        if t=='stress':
                            cost=units*.02/365.25;units-=cost;carry+=cost*last_price
                        if day in ix:
                            i=ix[day];mark=b[i]
                            j=bisect_left(primary.dates,day)-1
                            w=native[i-1] if mode=='prior_HistData' else primary.raw[rule][j]
                            if pending or w!=prev:
                                if w==1 and cash>2*flat:
                                    price=ask[i]*(1+extra);units+=(cash-flat)/price;cash=0;fees+=flat;orders+=1
                                elif w==0 and units*mark>flat:
                                    cash+=units*mark*(1-extra)-flat;units=0.;fees+=flat;orders+=1
                                elif 0<w<1:
                                    # Value the foreign balance at bid. Solve for the target
                                    # weight after the spread and fixed fee are paid.
                                    held=units*mark
                                    difference=w*(cash+held-flat)-held
                                    fill_price=ask[i]*(1+extra) if difference>0 else mark*(1-extra)
                                    units_to_trade=difference/(mark+w*(fill_price-mark))
                                    units_to_trade=max(-units,min(units_to_trade,max(0,cash-flat)/fill_price))
                                    if abs(units_to_trade*fill_price)>flat:
                                        cash-=units_to_trade*fill_price+flat
                                        units+=units_to_trade
                                        fees+=flat
                                        orders+=1
                                prev=w;pending=False
                        val=cash+max(0,units*mark*(1-extra)-flat)
                        index*=val/(prev_nav+add);path.append(index);prev_nav=val;last_price=mark
                        exposure+=units*mark/(cash+units*mark)
                    idx=np.array(path);yearly=idx[cuts]/np.r_[1,idx[cuts[:-1]]]-1
                    rows.append(dict(asset=a,rule=rule,signal=mode,tariff=t,deposit=dep,start=str(left),end=str(end),source_sha=sha(folder/(a+'.quotes.csv')),book=dict(final=val,twr=index-1,cagr=index**(365.25/len(flow))-1,dd=recovery(idx)[0],years=dict(zip(map(str,ys),yearly)),orders=orders,flat_fees=fees,carry=carry,mean_exposure=exposure/len(flow)),ecb=primary.account(rule,left,end,t,dep)))
    cap75=[row for row in rows if row['rule']=='EMA16-cap75']
    save(OUT/'yen-cap75-quotazioni.json',cap75)
    rows=[row for row in rows if row['rule']!='EMA16-cap75']
    save(OUT/'fx-bid-ask.json.gz',dict(method='Long foreign units/USD cash. Actual observed ask on purchase, bid on sale/mark. Additional zero or 1bp stress plus 2 or 4 USD fixed fee, zero interest or adverse 2% pa on foreign holdings. No order-book size or follower trades.',rows=rows))
if __name__=='__main__':execute()
