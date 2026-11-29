"""Exercise both independent 08 checks also at the verified official product minimum."""
import argparse
from collections import deque
from datetime import date,datetime,timezone
import numpy as np
from lean.ciclo08.swing_minimi import OUT,HERE,sha,read,save,official_replay
from lean.ciclo08.swing_verify import fill_kernel
from lean.ciclo08.swing_rules import DAY,features,target,RULES
from lean.ciclo08.swing_second import weights as relative
from lean.ciclo07.swing_books import EPOCH
from lean.ciclo07.swing_data import minute,bars_from_minute
from lean.audit05.venues import bitstamp,aggregate
from lean.multi03.core import recovery


def freeze():
    p=OUT/'minimi-controllo-protocollo.json'
    if p.exists():raise FileExistsError(p)
    save(p,dict(utc=datetime.now(timezone.utc).isoformat(),sha=sha(HERE/'swing_minimi_check.py'),execution_sha=sha(HERE/'swing_minimi.py'),
        basis='Tutti i 10k su campione comune, nuovo minimo e vecchio, indipendenza di feed segnale e book Python dai fill; condivisa la selezione dei fill sullo storico Kraken. Tutte le regole incluse REL21CLOCK7, BTC/ETH, H4/D1.') )


def check(m,b,g,w,a_key,row,minqty,rates,limits,first,last):
    n=last-first;fa,fb=np.searchsorted(b[:,0],[first*DAY,last*DAY]);size=row['orders'];prints=np.empty((max(1,size),4))
    daily=np.zeros((n,14));count=np.zeros(12);slots=np.zeros(fb-fa+1);vol=np.zeros(len(rates))
    rc=fill_kernel()(m,b,g,w,np.zeros(n),int(fa),int(fb),first,n,row['initial'],minqty,row['cap'],0.,.001,0,
                    daily,count,slots,limits,rates,len(rates),vol,prints,size)
    if rc or int(count[1])!=size:raise ArithmeticError(rc)
    printed=prints[:size];marks=np.searchsorted(m[:,0],np.arange(first+1,last+1)*DAY)-1
    idx=np.searchsorted(m[:,0],printed[:,0]-60)
    j=pos=0;cash=row['initial'];vol30=fees=impact=highest=0.;past=deque();maxgap=0.
    def tariff(t):
        nonlocal vol30
        while past and past[0][0]<t-30*DAY: vol30-=past.popleft()[1]
        return rates[np.searchsorted(limits,max(0.,vol30),side='right')-1]
    for i,mark in enumerate(marks):
        boundary=(first+i+1)*DAY
        while j<size and printed[j,0]<=boundary:
            t,q,p,f=printed[j];k=idx[j];usd=abs(q)*p;z=round(q*1e8)
            if abs(t-60-m[k,0])+abs(t-120-m[k-1,0]) or p!=m[k,4] or abs(q)<minqty-1e-12 or usd<.5 or abs(q*1e8-z)>1e-3:raise ArithmeticError('Native print')
            if abs(f-tariff(t))>1e-12:raise ArithmeticError('Fee tier')
            share=abs(q)/min(m[k-1,5],m[k,5]);highest=max(highest,share);fees+=usd*f;impact+=usd*.001
            cash-=q*p+usd*(f+.001);pos+=z
            if cash<-1e-6 or pos<0 or share>row['cap']+1e-10:raise ArithmeticError('Cash, position or capacity')
            past.append((t,usd));vol30+=usd;j+=1
        v=cash+(pos/1e8)*m[mark,4]*(1.-tariff(m[mark,0]+60)-.001)
        maxgap=max(maxgap,abs(v-daily[i,0]))
    if maxgap>1e-6 or abs(daily[-1,0]-row['final'])>1e-6 or abs(row['fees']-fees)+abs(row['spread']-impact)>1e-6:
        raise ArithmeticError(('Independent revaluation mismatch',row['id'],maxgap))
    return dict(id=row['id'],fills=size,max_daily_nav_difference=maxgap,fees=fees,impact=impact,max_participation=highest)


def execute():
    p=read(OUT/'minimi-controllo-protocollo.json')
    if sha(HERE/'swing_minimi_check.py')!=p['sha']:raise ValueError('Drift')
    config=read(OUT/'prereg.json');minqty=read(OUT/'minimi-protocollo.json')['limits']
    rates=np.array(config['tariff']['taker']);limits=np.array(config['tariff']['thresholds'])
    rows=read(OUT/'minimi-accounts.json.gz');common={r['id']:r for r in rows if r['initial']==10000 and r['primary_cap'] and (r['start'],r['end'])==('2020-01-01','2025-12-31')}
    lo,hi=date(2020,1,1),date(2025,12,31);first=(lo-EPOCH).days;last=(hi-EPOCH).days+1;l,h=first*DAY,last*DAY
    alt={};native={};m={};checks=[];external=[]
    for a in minqty:
        m[a]=minute(a);native[a]=bars_from_minute(m[a],DAY)[0];h4,_=bitstamp(a);alt[a]={'H4':np.array(h4),'D1':np.array(aggregate(h4,DAY))}
    for a in minqty:
        other='BTC' if a=='ETH' else 'ETH'
        for tf in ('H4','D1'):
            b,ix=bars_from_minute(m[a],DAY if tf=='D1' else DAY//6);g=np.r_[ix,len(m[a])].astype('int64')
            foreign=alt[a][tf];slot=np.searchsorted(foreign[:,0],b[:,0],side='right')-1
            vals=features(b,tf);other_vals=features(foreign,tf);mask=(b[:,0]>=l)&(b[:,0]<h)
            for rule in (*RULES,*(('REL21CLOCK7',) if tf=='D1' else ())):
                if rule=='REL21CLOCK7':w=relative(b,native[other],l,h);remote=relative(foreign,alt[other][tf],l,h)
                else:w=target(b,tf,rule,l,h,vals);remote=target(foreign,tf,rule,l,h,other_vals)
                w2=np.where(slot>=0,remote[np.maximum(0,slot)],0.)
                for cost in ('base','stress'):
                    ident='|'.join(map(str,('SWING08-VENUE',a,tf,rule,lo,hi,10000,cost,.0025)));row=common[ident]
                    d,tr,_,_=official_replay(a,m[a],b,g,w2,lo,hi,10000,cost,.0025,rates,limits,minqty[a])
                    external.append(dict(id=ident,native_final=row['final'],alternative_final=d[-1,0],closed=len(tr),
                        alt_cagr=(d[-1,0]/10000)**(365.25/len(d))-1,alt_dd=recovery(d[:,1])[0],disagree=int(np.sum(w[mask]!=w2[mask])),bars=int(mask.sum())))
                    if cost=='base':checks.append(check(m[a],b,g,w,a,row,minqty[a],rates,limits,first,last))
    save(OUT/'minimi-controlli.json.gz',dict(completed=datetime.now(timezone.utc).isoformat(),prereg=sha(OUT/'minimi-controllo-protocollo.json'),
        verified_checks=checks,bitstamp=external))
    print(len(checks),len(external),sum(v['fills'] for v in checks))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run'])
    if p.parse_args().action=='freeze':freeze()
    else:execute()
