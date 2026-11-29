"""Preregistered tranche B: investable cash sleeve for a frozen monthly QQQ decision."""
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
import fcntl
import html
import json
import math
import os
from pathlib import Path
import re

import numpy as np
from lean.ciclo07 import etf
from lean.ciclo07.metrics import summarize
from lean.multi03.core import save,sha

OUT=etf.OUT.parent/'PAC-B'
LOCAL=etf.DATA/'campagna07/bills'
FIRST,LAST=date(2021,1,1),date(2025,12,31)


def sources():
    assert sha(etf.OUT/'accounts.json.gz')==json.loads((etf.OUT/'lotto-b.json').read_bytes())['observed_sha']
    plan=json.loads((OUT/'protocollo-dati.json').read_bytes())
    for k,h in plan['input'].items():assert sha(etf.PRIVATE/k)==h
    assert sha(etf.OUT/'lotto-b.json')==plan['prior']
    s=html.unescape((etf.PRIVATE/'sgov-issuer').read_text())
    start=s.index('"exDate":{"name":"exDate"')
    obj=json.JSONDecoder().raw_decode(s,start-1)[0]
    conv=lambda d:datetime.strptime(str(d),'%Y%m%d').date()
    div={conv(ex):(conv(pay),float(amt)) for ex,pay,amt in zip(*(obj[k]['value'] for k in ['exDate','payableDate','totalDistribution']),strict=True)}
    src=json.loads((etf.PRIVATE/'sgov-yahoo').read_bytes())['chart']['result'][0]
    assert src['meta']['symbol']=='SGOV' and not src['events'].get('splits')
    day=lambda t: datetime.fromtimestamp(t,timezone.utc).date()
    yy={day(v['date']):v['amount'] for v in src['events']['dividends'].values()}
    ee={k:v for k,v in div.items() if FIRST<=k<=LAST and v[1]!=0}
    assert set(ee)=={k for k in yy if FIRST<=k<=LAST}
    assert max(abs(v[1]-yy[k]) for k,v in ee.items())<=.00051
    table=(etf.PRIVATE/'sgov-history').read_text()
    secondary={}
    for row in re.findall('<tr[^>]*>(.*?)</tr>',table,re.S):
        text=re.sub('<[^>]*>',' ',html.unescape(row))
        m=re.search(r'(20\d\d-\d\d-\d\d)\s+(20\d\d-\d\d-\d\d)\s+\$([\d.]+)',text)
        if m and 'estimated' not in text.lower():secondary[date.fromisoformat(m[1])]=(date.fromisoformat(m[2]),float(m[3]))
    differences={d:(ee[d],secondary.get(d)) for d in ee if ee[d]!=secondary.get(d)}
    # At the single conflicting pay date use the sponsor's published cash date.
    assert differences=={date(2025,2,3):((date(2025,2,6),.363396),(date(2025,2,7),.363396))}
    q=src['indicators']['quote'][0]
    bars={day(t):(q['open'][i],q['close'][i],q['volume'][i]) for i,t in enumerate(src['timestamp'])
          if all(q[z][i] is not None for z in ['open','close','volume']) and q['volume'][i]>0}
    qbar,qdist=etf.equity('QQQ')
    assert {d for d in bars if FIRST<=d<=LAST}=={d for d in qbar if FIRST<=d<=LAST}
    return {'QQQ':qbar,'SGOV':bars},{'QQQ':qdist,'SGOV':div},len(ee)


def wallet(bars,divs,initial,flow,tariff,rule,delay):
    cash=float(initial);held={'QQQ':0,'SGOV':0};basis=dict.fromkeys(held,0.)
    unit_count=float(initial);prior_nav=float(initial);realized=claim=0.;paid=defaultdict(float)
    cost=0.;flat,rate=(1.,.0003) if tariff=='base' else (2.,.0006)
    totals={k:0. for k in ['turnover','invested','exposure']};prices={}
    for k in held:
        prices[k]=bars[k][max(d for d in bars[k] if d<FIRST)][1]
    signals,regimes=etf.targets('QQQ')
    nav=[];flows=[];dates=[];assets=[];orders=[];closed=[];active=[];years={};reg=defaultdict(lambda:dict(days=0,net_usd=0.,factor=1.,exposure=0.,orders=0,cost=0.))
    in_cycle=0.;selected=None;prev_year_end=1.;prior_state=None;recovery=0
    units=[];pending=True;previous_month=None
    for i in range((LAST-FIRST).days+1):
        d=FIRST+timedelta(days=i);di=str(d)
        transfer=flow if i and d.day==1 else 0
        if transfer:cash+=transfer;unit_count+=transfer/(prior_nav/unit_count);pending=True
        for k,row in held.items():
            if d in divs[k]:
                pay,per=divs[k][d];claim+=row*per;realized+=row*per;paid[pay]+=row*per
        pmt=paid.pop(d,0.);cash+=pmt;claim-=pmt
        if pmt:pending=True
        native=d in bars['QQQ'];daily_cost=0.;count=0;transition=False;early=False
        if native:
            month=(d.year,d.month)
            if month!=previous_month:pending=True
            previous_month=month
            weight=signals[month]['REL']
            target=rule if rule in held else 'QQQ' if weight else 'SGOV' if rule=='REL-BILLS' else None
            switch=False
            for k in held:
                if k!=target and held[k]:
                    v=held[k]*bars[k][d][0];charge=v*rate+flat
                    cash+=v-charge;realized+=v-charge-basis[k]
                    orders.append([di,k,-held[k],bars[k][d][0],charge]);totals['turnover']+=v
                    closed.append(realized-in_cycle);held[k]=0;basis[k]=0.
                    count+=1;daily_cost+=charge;switch=True
            defer=switch and delay
            if pending and target and not defer:
                px=bars[target][d][0];n=max(0,math.floor((cash-flat)/(px*(1+rate))))
                if n:
                    assert n<=bars[target][d][2]
                    if not held[target]:in_cycle=realized
                    v=n*px;charge=v*rate+flat
                    cash-=v+charge;basis[target]+=v+charge;held[target]+=n
                    daily_cost+=charge;count+=1;totals['turnover']+=v;orders.append([di,target,n,px,charge])
            pending=defer
            for k in held:prices[k]=bars[k][d][1]
            state=regimes[d];transition=prior_state is not None and state!=prior_state
            if transition and prior_state=='bear':recovery=5
            early=recovery>0;recovery=max(0,recovery-1);prior_state=state
        cost+=daily_cost
        inv=sum(held[k]*prices[k] for k in held)
        reserve=sum(held[k]*prices[k]*rate+flat for k in held if held[k])
        value=cash+inv+claim-reserve
        e=inv/(cash+inv+claim)
        totals['invested']+=inv;totals['exposure']+=e
        changes=value-prior_nav-transfer;factor=value/(prior_nav+transfer)
        for key in [prior_state or 'pre_session']+(['transition'] if transition else [])+(['early_recovery'] if early else []):
            rr=reg[key];rr['days']+=native;rr['factor']*=factor;rr['net_usd']+=changes
            rr['exposure']+=e*int(native);rr['orders']+=count;rr['cost']+=daily_cost
        if cash< -1e-6:raise ValueError('Negative cash')
        nav.append(value);units.append(value/unit_count);flows.append(transfer);dates.append(di);active.append(native)
        if d.month==12 and d.day==31:years[str(d.year)]=units[-1]/prev_year_end-1;prev_year_end=units[-1]
        prior_nav=value;selected=target if native else selected
    unreal=inv-reserve-sum(basis.values())
    assert math.isclose(realized+unreal,value-initial-sum(flows),abs_tol=1e-5)
    for rr in reg.values():
        rr['return']=rr.pop('factor')-1
        rr['exposure']=rr['exposure']/rr['days'] if rr['days'] else None
    dc=1-np.asarray(units)/np.maximum.accumulate(np.r_[1.,units])[1:]
    return dict(nav=nav,dates=dates,flows=flows,active=active,units=units,annual=years,regimes=dict(reg),
                final=value,cagr=units[-1]**(365.25/len(nav))-1,dd=float(max(dc)),twr=units[-1]-1,
                fees=len(orders)*flat,spread_slippage=cost-len(orders)*flat,financing=0.,orders=len(orders),closed=len(closed),
                realized_net=realized,unrealized_net=unreal,exposure=totals['exposure']/len(nav),
                avg_invested_usd=totals['invested']/len(nav),peak_margin=0.,turnover=totals['turnover'],
                daily=summarize(dates,nav,flows,initial,active,closed),ledger=orders)


def run(destination):
    bars,dist,n=sources();rows=[];curve={};fills={};discrepancy=[]
    for initial in (1000,5000,10000,25000):
        for flow in (0,500):
            for tariff in ('base','stress'):
                combo=[wallet(bars,dist,initial/2,flow/2,tariff,k,False) for k in ['QQQ','SGOV']]
                mixed=sum(v['final'] for v in combo)
                cashpac=wallet(bars,dist,initial,flow,tariff,'QQQ',False)
                parent=wallet(bars,dist,initial,flow,tariff,'REL-CASH',False)
                for rule,delay in [('REL-BILLS',False),('REL-BILLS',True),('REL-CASH',False),('QQQ',False),('SGOV',False)]:
                    r=parent.copy() if rule=='REL-CASH' else cashpac.copy() if rule=='QQQ' else wallet(bars,dist,initial,flow,tariff,rule,delay)
                    label=rule+('-D1' if delay else '')
                    idx=f'BILLS|{label}|{initial}|{flow}|{tariff}'
                    t={k:r.pop(k) for k in ['dates','nav','flows','active','units','ledger']}
                    own=r if rule=='SGOV' else cashpac
                    r.update(id=idx,asset='SGOV' if rule=='SGOV' else 'QQQ',rule=label,product='ETF SGOV' if rule=='SGOV' else 'ETF QQQ / SGOV' if rule=='REL-BILLS' else 'ETF QQQ',venue='US',initial=initial,
                             timeframe='D1',monthly=flow,cap=None,cost=tariff,start=str(FIRST),end=str(LAST),
                             is_passive=rule in ('QQQ','SGOV'),deposited=initial+sum(t['flows']),
                             flow_dates=[d for d,f in zip(t['dates'],t['flows']) if f],own_final=own['final'],own_cagr=own['cagr'],
                             mixed_passive_final=mixed,parent_final=parent['final'])
                    if initial==10000 and not flow and tariff=='base':
                        curve[idx]=dict(dates=t['dates'],nav=t['nav'],own_nav=t['nav'] if rule=='SGOV' else cashpac['nav'])
                    fills[idx]=t['ledger'];rows.append(r)
                independent=etf.account('QQQ','REL',str(FIRST),str(LAST),initial,flow,etf.flow_calendar(FIRST,LAST) if flow else (),tariff)
                # A separately implemented parent must reproduce the frozen execution schedule.
                gap=parent['final']-independent['final']
                if abs(gap)>.001:raise ValueError(('Cash parent check',initial,flow,tariff,gap))
                discrepancy.append([initial,flow,tariff,gap])
    destination.mkdir(parents=True,exist_ok=True)
    for name,obj in [('accounts',rows),('curves',curve),('trades',fills)]:save(destination/(name+'.json.gz'),obj)
    candidates=[r for r in rows if r['rule'].startswith('REL-BILLS')]
    return dict(accounts=len(rows),corporate_events=n,initial_parent_convention_checks=discrepancy,
                beats_parent=sum(r['final']>r['parent_final'] for r in candidates),
                beats_qqq=sum(r['final']>r['own_final'] for r in candidates),scenarios=len(candidates))


def main():
    LOCAL.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (LOCAL/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        rec=LOCAL/'receipt.json'
        if rec.exists():
            r=json.loads(rec.read_bytes())
            if r['code']!=sha(Path(__file__)) or any(sha(LOCAL/k)!=v for k,v in r['outputs'].items()):raise ValueError('Frozen bills run changed')
            return
        began=datetime.now(timezone.utc).isoformat();out=run(LOCAL)
        save(rec,dict(**out,code=sha(Path(__file__)),protocol=sha(etf.OUT/'lotto-b.json'),sources=sha(OUT/'protocollo-dati.json'),
                      started=began,finished=datetime.now(timezone.utc).isoformat(),invocation=os.environ.get('INVOCATION_ID','interactive'),
                      outputs={p.name:sha(p) for p in sorted(LOCAL.glob('*.json.gz'))}))


if __name__=='__main__':main()
