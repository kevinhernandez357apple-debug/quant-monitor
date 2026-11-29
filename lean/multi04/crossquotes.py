"""Reprice the non-crypto transfers. Keep currency conversions independent of margin contracts."""
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
import csv
from lean.multi03.core import DATA,SPECS,calendar,recovery
from lean.multi03.sources import ecb, equity_gold, save_bars
from .longcash import *


def read_csv(p):
    with p.open() as f:return list(csv.DictReader(f))


def price_inputs(a):
    sources=[]
    if a in ('EURUSD','GBPUSD','JPYUSD'):
        path=DATA/'venues/HISTDATA'/(a+'.quotes.csv')
        q={date.fromisoformat(r['date']):(float(r['bid']),float(r['ask']),float(r['bid'])) for r in read_csv(path) if r['date']>='2009-01-01'}
        p=DATA/'venues/HISTDATA'/(a+'.csv')
        return p,q,{},'OTC bid/ask, spreads observés, clôture du dernier intervalle disponible', [path,p]
    if a=='GOLD_ETC':
        rates=ecb('USD');dates=sorted(rates)
        cl,_=equity_gold(rates)
        cache=DATA.parent/'multi04';cache.mkdir(exist_ok=True,mode=0o700)
        p=cache/'gold-exchange.csv';save_bars(p,{day:[x]*4 for day,x in cl.items()})
        path=DATA/'source-blobs/gold-xetr-daily.raw'
        data=json.loads(path.read_bytes())['chart']['result'][0];quote=data['indicators']['quote'][0];q={}
        for t,op in zip(data['timestamp'],quote['open']):
            day=datetime.fromtimestamp(t,ZoneInfo('Europe/Berlin')).date()
            k=bisect_left(dates,day)
            if day in cl and op and k:
                trade=float(op)*float(rates[dates[k-1]])
                q[day]=(trade,trade,float(cl[day]))
        return p,q,{},'Xetra apertura in EUR × fixing BCE precedente; chiusura convertita al fixing del giorno; FX effettivo intraday ignoto',[p,path,DATA/'source-blobs/ecb-USD.raw']
    quotes=DATA/'venues/YAHOO_QUOTES'
    path=quotes/(a+'.csv');events=quotes/(a+'.events.json')
    p=DATA/'venues/YAHOO_TR'/(a+'.csv')
    q={date.fromisoformat(r['date']):(float(r['open']),float(r['open']),float(r['close'])) for r in read_csv(path)}
    div=defaultdict(float)
    for e in json.loads(events.read_bytes()):
        if 'amount' in e:div[date.fromisoformat(e['day'])]+=e['amount']
    return p,q,div,'Apertura osservata, chiusura di mercato, dividendi Yahoo alla data ex. Replica QQQ con calendario emittente in verifica/.',[p,path,events]


def quote_book(m,rule,left,end,quote,div,tariff,dep):
    fx=m.asset in ('EURUSD','GBPUSD','JPYUSD')
    var,flat=SPECS['tariffs'][tariff][m.asset]
    rate=(0.0001 if tariff=='stress' else 0.) if fx else var/10000
    apr=(.02 if tariff=='stress' else 0.) if fx else (.0036 if m.asset=='GOLD_ETC' else 0.)
    flows,cuts,years=calendar(left,end); dollars=10000.;units=0.;previous=10000.;idx=1.;series=[]
    pending=True;previous_weight=None;orders=0;fees=carry=0.;mark=0
    for i,monthly in enumerate(flows):
        day=left+i*DAY;flow=int(monthly)*dep
        dollars+=flow;pending=pending or bool(flow)
        charge=units*apr/365.25;carry+=charge*mark;units-=charge
        if day in quote:
            bid,ask,close=quote[day];income=div.get(day,0.)*units;dollars+=income
            prev=bisect_left(m.dates,day)-1
            weight=m.raw[rule][prev]
            if pending or weight!=previous_weight or (income and weight):
                held=units*bid;diff=weight*(dollars+held-flat)-held
                px=ask*(1+rate) if diff>0 else bid*(1-rate)
                delta=diff/(bid+weight*(px-bid))
                delta=max(-units,min(delta,max(0.,dollars-flat)/px))
                if abs(delta*px)>max(flat,1e-7):
                    dollars-=delta*px+flat;units+=delta
                    fees+=flat+abs(delta)*(ask if delta>0 else bid)*rate;orders+=1
                    if dollars< -1e-6 or units< -1e-9:raise ArithmeticError('unfunded')
                previous_weight=weight;pending=False
            mark=close
        nav=dollars+max(0.,units*mark*(1-rate)-flat)
        idx*=nav/(previous+flow);previous=nav;series.append(idx)
    y=np.asarray(series)[cuts]/np.r_[1.,np.asarray(series)[cuts[:-1]]]-1
    return dict(final=nav,cagr=idx**(365.25/len(series))-1,dd=recovery(series)[0],orders=orders,explicit_fees=fees,carry=carry,years=dict(zip(map(str,years),map(float,y))))


def main():
    rows=[]
    for a in (a for a in PLAN['inputs'] if a not in CRYPTO):
        p,q,div,method,files=price_inputs(a)
        alt=configure(Market(a,p));primary_market=primary(a)
        left=max(START, date(2021,11,29) if a=='GOLD_ETC' else START,min(q),max(alt.starts[r] for r in alt.starts if ':' in r))
        end=min(END,max(q),alt.last,primary_market.last)
        for rule in ['PAC','MOM12',*[r for r in alt.raw if ':' in r]]:
            for t,dep in SCENARIOS:
                rows.append(dict(asset=a,rule=rule,tariff=t,deposit=dep,start=str(left),end=str(end),method=method,source_sha={v.name:sha(v) for v in files},
                       primary_close=primary_market.account(rule,left,end,t,dep),alternative_close=alt.account(rule,left,end,t,dep),
                       executable_model=quote_book(alt,rule,left,end,q,div,t,dep)))
    save(OUT/'trasferimenti-quotazioni.json.gz',rows)


if __name__=='__main__':main()
