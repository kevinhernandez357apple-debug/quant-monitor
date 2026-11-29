"""Rebuild QQQ decisions on three input combinations, and price the resulting shares."""
from bisect import bisect_left
from datetime import date
from lean.multi03.core import DATA, file_for, save, sha
from lean.multiasset.engine import load_series
from lean.multi04.independent_qqq import book, instruments
from lean.ciclo05.report import OUT
from lean.ciclo05.relative import construct


def prices(path):
    s=load_series(path)
    return dict(zip(s.dates,s.prices))


def schedule(q, peer, dates):
    days=sorted(q.keys() & peer.keys())
    previous=None
    weights={'REL':[],'ABS':[],'PAC':[],'PAC75':[]}
    decision=[]
    r=a=0.
    first=None
    for i,d in enumerate(dates):
        key=(d.year,d.month)
        if i==0:continue
        if key!=previous:
            j=bisect_left(days,d)-1
            if j>=252:
                first=first or d
                rel=q[days[j]]/q[days[j-252]]
                r=float(rel>peer[days[j]]/peer[days[j-252]])
                a=float(rel>1)
            previous=key
        # The account consumes the latest dated decision strictly before today's bar.
        decision.append(dates[i-1])
        for name,value in [('REL',r),('ABS',a),('PAC',1.),('PAC75',.75)]:
            weights[name].append(value)
    return first,decision,weights


def main():
    bars,events,md=instruments()
    traded=sorted(bars)
    end=date(2026,9,30)
    engine,_=construct('NASDAQ100','PRIMARY')
    reference=dict(zip(engine.dates,engine.weights['REL'][[(d-engine.first).days for d in engine.dates]]))
    rows=[];receipts={};logs={}; targets={}
    for name,own,other in [('PRIMARY',file_for('NASDAQ100'),file_for('SP500')),
                           ('YAHOO_TR',DATA/'venues/YAHOO_TR/NASDAQ100.csv',DATA/'venues/YAHOO_TR/SP500.csv'),
                           ('INVESCO+YAHOO',DATA/'venues/INVESCO_NAV/NASDAQ100.csv',DATA/'venues/YAHOO_TR/SP500.csv')]:
        first,dates,w=schedule(prices(own),prices(other),traded)
        if not first:raise ValueError(name)
        targets[name]={str(d):v for d,v in zip(traded[1:],w['REL']) if first<=d<=end}
        differences=sum(reference[d]!=v for d,v in zip(traded[1:],w['REL']) if first<=d<=end and d in reference)
        if name=='PRIMARY' and differences:raise ValueError('Primary monthly target mismatch')
        receipts[name]={'inputs':[sha(own),sha(other)],'first_signal':str(first),'days_different_from_primary':int(differences)}
        for start in (date(2017,1,1),date(2018,1,1)):
            if start<first:continue
            for rule,weight in w.items():
                for tariff in ('base','stress'):
                    for flow in (0,500):
                        for where in ('open','close'):
                            for whole in (True,False):
                                account,ledger=book(bars,events,dates,weight,start,end,tariff,flow,where,whole)
                                ident='|'.join(map(str,(name,start,rule,tariff,flow,where,whole)))
                                rows.append(dict(key=ident,source=name,start=str(start),end=str(end),rule=rule,tariff=tariff,flow=flow,fill=where,whole=whole,book=account))
                                if where=='open' and whole and flow==0 and tariff=='base':logs[ident]=ledger
    save(OUT/'qqq-verifica/conti.json.gz',rows)
    save(OUT/'qqq-verifica/eseguiti.json.gz',logs)
    save(OUT/'qqq-verifica/segnali.json.gz',targets)
    save(OUT/'qqq-verifica/fonti.json',dict(sources=receipts,dividends=md,rows=len(rows),plan_sha=sha(OUT/'qqq-controllo-protocollo.json')))


if __name__=='__main__':main()
