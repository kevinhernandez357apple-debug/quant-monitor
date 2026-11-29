"""Fresh venue pairs, extended FX with publication delay, execution and capacity checks."""
from datetime import timedelta
from bisect import bisect_right,bisect_left
from collections import defaultdict
import csv,json,math
from .core import *
from .matrix import SCENARIOS, HALVINGS

def volume_audit(m,rule,start,end,path,tariff='base',dep=0):
    with path.open() as f:v={date.fromisoformat(x['date']):x for x in csv.DictReader(f)}
    fee,flat=SPECS['tariffs'][tariff][m.asset];fee/=10000
    cash=10000.;units=0.;pending=True;prev=-1
    fills=over_1=impossible=0;worst=0.;initial=None
    for i in range((start-m.first).days,(end-m.first).days+1):
        d=m.first+i*DAY
        if dep and d>start and d.day==1:cash+=dep;pending=True
        if not m.native[i]:continue
        w=m.weights[rule][i];p=m.prices[i];held=units*p
        if not pending and w==prev:continue
        side=1 if w*(cash+held-flat)>held else -1
        n=abs((w*(cash+held-flat)-held)/(1+side*w*fee))
        n=min(n,max(0.,cash-flat)/(1+fee) if side>0 else held)
        if n>max(flat,1e-7):
            fills+=1
            bound=float(v[d]['daily_upper_usd']); lower=float(v[d]['daily_lower_usd'])
            stake=n/bound
            impossible+=int(stake>1)
            over_1+=int(stake>.01)
            if initial is None:initial=dict(day=str(d),order_usd=n,daily_turnover_upper_usd=bound,minimum_fraction=stake)
            worst=max(worst,stake)
            cash=max(0.,cash-side*n-flat-n*fee);units=0 if side<0 and n==held else max(0.,units+side*n/p)
        prev=w;pending=False
    return dict(fills=fills,definitely_over_one_percent=over_1,above_entire_daily_volume_even_at_day_high=impossible,max_minimum_participation=worst,first_fill=initial)

def crypto():
    start,end=map(date.fromisoformat,json.loads((OUT/'matrice/run-inputs.json').read_text())['common'])
    result=[]
    for a in ('BTC','ETH'):
        primary=Market(a,file_for(a)); venues={k:Market(a,DATA/'venues'/k/(a+'.csv')) for k in ('BITSTAMP','KRAKEN')}
        for rule in ('PAC',*RULES):
            matched=max(start,*(v.starts[rule] for v in venues.values()))
            for venue,m in venues.items():
                # Clone the PRIMARY live information set at each executable venue day.
                # Delay all reference decisions until the following labelled day.
                w=np.zeros(len(m.dates))
                for i,d in enumerate(m.dates):
                    j=bisect_right(primary.dates,d)-1
                    if j>=0:w[i]=primary.raw[rule][j]
                clone='primary_'+rule;m.add(clone,w,m.dates.index(m.starts[rule]))
                windows=[('common_two_exchanges',matched,end),('maximum_venue',m.starts[rule],m.last)]
                for number,(l,r) in enumerate(zip(HALVINGS,HALVINGS[1:])):
                    if a=='BTC' and m.starts[rule]<=l:windows.append(('cycle_'+str(number+1),l,r-DAY))
                for label,l,r in windows:
                    if r>m.last:continue
                    for tar,dep in SCENARIOS:
                        book=m.account(rule,l,r,tar,dep)
                        result.append(dict(asset=a,rule=rule,venue=venue,window=label,start=str(l),end=str(r),tariff=tar,deposit=dep,book=book,own=m.account('PAC',l,r,tar,dep),primary_model=primary.account(rule,l,r,tar,dep) if l>=primary.starts[rule] else None,
                                           primary_signal_venue_price=m.account(clone,l,r,tar,dep) if l>=primary.starts[rule] else None,
                                           capacity=volume_audit(m,rule,l,r,m.path.with_name(a+'.volume.csv'),tar,dep)))
    save(OUT/'borse-crypto.json.gz',result)

def monetary_history():
    result=[]
    for a in ('GBPUSD','JPYUSD','EURUSD'):
        m=Market(a,DATA/'venues/FED'/(a+'.csv'))
        primary=Market(a,file_for(a))
        for rule in ('PAC',*RULES):
            n=m.dates.index(m.starts[rule])
            if rule!='PAC':
                prior=np.array([bisect_right(m.dates,d-timedelta(days=8))-1 for d in m.dates])
                first_raw=n-1
                delayed=np.where(prior>=first_raw,m.raw[rule][np.maximum(0,prior)],0.)
                n=int(np.flatnonzero(prior>=first_raw)[0])+1
                m.add(rule+'-delayed',delayed,n)
            actual=rule if rule=='PAC' else rule+'-delayed'
            bounds=[('fed_maximum',m.starts[actual],m.last),('ECB_overlap',max(primary.starts[rule],m.starts[actual]),min(m.last,primary.last))]
            for label,start,end in bounds:
                for t,dep in SCENARIOS:
                    result.append(dict(asset=a,rule=rule,window=label,start=str(start),end=str(end),tariff=t,deposit=dep,book=m.account(actual,start,end,t,dep),own=m.account('PAC',start,end,t,dep),
                                       alternative_ecb=primary.account(rule,start,end,t,dep) if label=='ECB_overlap' else None))
    save(OUT/'valute-fed.json.gz',result)

def exchange_etf():
    start,end=map(date.fromisoformat,json.loads((OUT/'matrice/run-inputs.json').read_text())['common'])
    result=[]
    for a in ('GLOBAL','SP500','NASDAQ100'):
        direct=Market(a,DATA/'venues/YAHOO_TR'/(a+'.csv'))
        primary=Market(a,file_for(a))
        quoted=DATA/'venues/YAHOO_QUOTES'
        with (quoted/(a+'.csv')).open() as f:market={date.fromisoformat(row['date']):(float(row['open']),float(row['close'])) for row in csv.DictReader(f)}
        div=defaultdict(float)
        for event in json.loads((quoted/(a+'.events.json')).read_text()):
            if 'amount' in event:div[date.fromisoformat(event['day'])]+=event['amount']
        for rule in ('PAC',*RULES):
            for t,dep in SCENARIOS:
                fee,flat=SPECS['tariffs'][t][a];fee/=10000
                wallet=engine_wallet();pending=True;old=-1.
                flow,cuts,ys=calendar(start,end);last_nav=10000.;twr=1.;index=[];income=0.;last_mark=direct.series.prices[bisect_left(direct.dates,start)-1]
                for i in range(len(flow)):
                    day=start+i*DAY
                    inflow=int(flow[i])*dep
                    if inflow:pending=True;wallet.cash+=inflow
                    if day in market:
                        op,cl=market[day];cash_div=div[day]*wallet.units
                        wallet.cash+=cash_div;income+=cash_div
                        prev=bisect_left(direct.dates,day)-1; w=direct.raw[rule][prev]
                        if pending or old!=w or (cash_div and w>0):
                            wallet.rebalance(op,w,fee,flat,0);pending=False;old=w
                        last_mark=cl
                    nav=wallet.liquidation(last_mark,fee,flat);twr*=nav/(last_nav+inflow);last_nav=nav;index.append(twr)
                result.append(dict(asset=a,rule=rule,tariff=t,deposit=dep,start=str(start),end=str(end),primary=primary.account(rule,start,end,t,dep),alternative_close=direct.account(rule,start,end,t,dep),trade_open=dict(final=nav,twr=twr-1,cagr=twr**(365.25/len(flow))-1,dd=recovery(np.array(index))[0],cash_dividends=income,fees=wallet.fees,orders=wallet.orders)))
    save(OUT/'etf-apertura.json.gz',result)
def engine_wallet():
    from lean.multiasset.engine import Account
    return Account(10000.)
if __name__=='__main__':
    crypto();monetary_history();exchange_etf()
