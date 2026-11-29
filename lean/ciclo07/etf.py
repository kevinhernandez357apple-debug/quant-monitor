"""Cash equity accounts on whole shares, ex-date claims and dated reinvestment; USD."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import html
import json
from pathlib import Path
import re

import numpy as np
from lean.ciclo05.relative import market
from lean.ciclo07.metrics import summarize
from lean.multi03.core import save,sha

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-07/PAC'
DATA=Path.home()/'.local/share/quant-monitor'
BLOBS=DATA/'multi03/source-blobs'
PRIVATE=DATA/'campagna07/fonti'
D=date.fromisoformat


@lru_cache(None)
def equity(symbol):
    path=BLOBS/f'etf-{symbol}-yahoo.raw'
    raw=json.loads(path.read_bytes())['chart']['result'][0]
    assert raw['meta']['symbol']==symbol
    def day(stamp):return datetime.fromtimestamp(stamp,timezone.utc).date()
    q=raw['indicators']['quote'][0]
    bars={day(t):(q['open'][i],q['close'][i],q['volume'][i]) for i,t in enumerate(raw['timestamp'])
          if all(q[k][i] is not None for k in ('open','close','volume')) and q['volume'][i]>0}
    if any(D('2017-01-01')<=day(v['date'])<=D('2026-09-30') for v in raw.get('events',{}).get('splits',{}).values()):
        raise ValueError('Share scale changed inside study')
    yahoo={day(v['date']):v['amount'] for v in raw['events']['dividends'].values()}
    dist={}
    if symbol=='VT':
        for row in re.findall('<tr[^>]*>(.*?)</tr>',(PRIVATE/'vt-hist').read_text(),re.S):
            text=re.sub('<[^>]*>',' ',html.unescape(row))
            m=re.search(r'(20\d\d-\d\d-\d\d)\s+(20\d\d-\d\d-\d\d)\s+\$([\d.]+)',text)
            if m and 'estimated' not in text.lower():
                dist[D(m[1])]=(D(m[2]),float(m[3]))
        s=html.unescape((PRIVATE/'vt-vanguard').read_text())
        sponsor=[json.loads(x) for x in re.findall(r'\{[^{}]{0,480}"type":"Dividend"[^{}]{0,80}\}',s)]
        if not sponsor:raise ValueError('Missing issuer observations')
        for item in sponsor:
            day_ex=datetime.strptime(item['reInvestDate'],'%m/%d/%Y').date()
            pay=datetime.strptime(item['payableDate'],'%m/%d/%Y').date()
            assert dist[day_ex]==(pay,float(item['share'].lstrip('$')))
    else:
        data=json.loads((BLOBS/'qqq-invesco-distributions.raw').read_bytes())
        for x in data['distributions']:
            ex=D(x['exDate']);pay=D(x['payDate'])
            if ex in dist and dist[ex][0]!=pay:raise ValueError('conflicting distributions')
            dist[ex]=(pay,float(x['distributionAmountPerUnit'])+dist.get(ex,(None,0.))[1])
    for ex,amount in yahoo.items():
        if D('2017-01-01')<=ex<=D('2026-09-30') and (ex not in dist or abs(dist[ex][1]-amount)>.00051):
            raise ValueError(('Unmatched dividend',symbol,ex))
    return bars,dist


@lru_cache(None)
def targets(symbol):
    m=market('GLOBAL' if symbol=='VT' else 'NASDAQ100')
    dates=m.dates;p=np.array(m.series.prices)
    spy=market('SP500');peer=dict(zip(spy.dates,spy.series.prices))
    common=sorted(set(dates)&set(peer));cj={d:i for i,d in enumerate(common)};close=dict(zip(dates,p))
    monthly={};regime={}
    logs=np.diff(np.log(p),prepend=np.nan)
    for i,d in enumerate(dates):
        if i<253:continue
        lag=float(p[i-1]/p[i-127]-1)
        regime[d]='bull' if lag>.10 else 'bear' if lag<-.10 else 'sideways'
        if d.month==dates[i-1].month:continue
        left=i-1
        while left>0 and dates[left-1].month==dates[i-1].month:left-=1
        risk=252*float(np.mean(logs[left:i]**2))
        vol=min(1,.15**2/risk) if i-left>=15 and risk>0 else 0.
        j=cj.get(d)
        if j is None or j<253:raise ValueError('Paired warmup incomplete')
        a,b=common[j-253],common[j-1]
        rel=int(close[b]/close[a] > peer[b]/peer[a])
        monthly[d.year,d.month]=dict(PAC=1.,PAC75=.75,VAR=vol,REL=rel,**{'REL-VAR':rel*vol})
    return monthly,regime


def flow_calendar(start,end):
    return tuple(d.isoformat() for i in range(1,(end-start).days+1) if (d:=start+timedelta(days=i)).day==1)


@lru_cache(maxsize=1500)
def account(symbol,rule,start,end,initial,flow,flow_dates,cost,detail=False):
    start,end=D(start),D(end)
    bars,divs=equity(symbol)
    signals,regimes=targets(symbol)
    prior=max(d for d in bars if d<start);last_close=bars[prior][1]
    fee,flat={'base':(.0003,1.),'stress':(.0006,2.)}[cost]
    cash=last_nav=float(initial);q=0;claim=basis=realized=0.
    cash_due=defaultdict(float)
    days=[];nav=[];units=[];flows=[];eligible=[];orders=[];trades=[];expos=[]
    fund_units=float(initial);total_friction=turnover=0.;period_month=None;pending=True;cycle_start=0.
    buckets=defaultdict(lambda:dict(pnl=0.,factor=1.,days=0,orders=0,cost=0.,exposure_sum=0.,closed=0))
    transitioned=0;recover_left=0;last_regime=None
    flow_set=set(flow_dates)
    for i in range((end-start).days+1):
        d=start+timedelta(days=i);ds=str(d)
        transfer=flow if ds in flow_set else 0.
        if transfer:
            fund_units+=transfer/(last_nav/fund_units);cash+=transfer;pending=True
        if d in divs:
            pay,amount=divs[d]
            if pay<d:raise ValueError('Payment precedes entitlement')
            income=q*amount;claim+=income;cash_due[pay]+=income;realized+=income
        payment=cash_due.pop(d,0.);claim-=payment;cash+=payment
        native=d in bars
        if payment:pending=True
        cost_today=0.;closed_today=0
        if native:
            op,last_close,volume=bars[d]
            month=d.year,d.month
            if month!=period_month:pending=True
            w=1. if rule=='PAC' else .75 if rule=='PAC75' else signals[month][rule];period_month=month
            regime=regimes.get(d,'warmup');transition=last_regime is not None and regime!=last_regime
            if transition and last_regime=='bear':recover_left=5
            last_regime=regime;is_recovery=recover_left>0;recover_left=max(0,recover_left-1)
            if pending:
                gap=w*(cash+q*op)-q*op
                qty=0
                if gap>flat and cash>flat:
                    qty=int(min((gap-w*flat)/(op*(1+w*fee)),(cash-flat)/(op*(1+fee))))
                elif gap<0 and q:
                    # Floor absolute requested quantity except a full exit; never short.
                    qty=-min(q,int((-gap+w*flat)/(op*(1-w*fee)))) if w else -q
                if qty and abs(qty)*op>flat:
                    if abs(qty)>volume:raise ValueError('Order exceeded total native shares')
                    notional=abs(qty)*op;cost_today=notional*fee+flat
                    if qty>0:
                        if q==0:cycle_start=realized
                        basis+=notional+cost_today
                    else:
                        release=basis*abs(qty)/q;basis-=release
                        realized+=notional-cost_today-release
                    cash-=qty*op+cost_today;q+=qty
                    orders.append([ds,qty,op,flat,notional*fee]);total_friction+=cost_today;turnover+=notional
                    if q==0:
                        trades.append(realized-cycle_start);closed_today=1
                        if abs(basis)>1e-6:raise ValueError('Closed basis residual')
                pending=False
            if cash< -1e-7 or q<0:raise ValueError('Impossible cash or inventory')
        reserve=(q*last_close*fee+flat) if q else 0.
        marked=cash+q*last_close+claim-reserve
        pnl=marked-last_nav-transfer;factor=marked/(last_nav+transfer)
        unreal=q*last_close-reserve-basis
        exposure=q*last_close/(cash+q*last_close+claim)
        if not np.isclose(realized+unreal,marked-(initial+flow*sum(x<=ds for x in flow_set)),atol=1e-5):
            raise ValueError('Realized plus inventory attribution')
        names=[last_regime or 'pre_session']
        if native and transition:names.append('transition')
        if native and is_recovery:names.append('early_recovery')
        for key in names:
            b=buckets[key];b['pnl']+=pnl;b['factor']*=factor;b['days']+=int(native)
            b['orders']+=int(cost_today>0);b['cost']+=cost_today;b['closed']+=closed_today
            b['exposure_sum']+=exposure*int(native)
        days.append(ds);nav.append(marked);units.append(marked/fund_units)
        expos.append(exposure);flows.append(transfer);eligible.append(native);last_nav=marked
    if not detail:return dict(final=marked,cagr=units[-1]**(365.25/len(days))-1,nav=nav,dates=days)
    path=np.asarray(units);peak=np.maximum.accumulate(np.r_[1.,path])[1:]
    dd=1-path/peak
    annual={};previous=1.
    for i,d in enumerate(days):
        if i==len(days)-1 or days[i+1][:4]!=d[:4]:
            annual[d[:4]]=units[i]/previous-1;previous=units[i]
    for b in buckets.values():
        b['exposure']=b.pop('exposure_sum')/b['days'] if b['days'] else None
        b['return']=b.pop('factor')-1
    return dict(initial=initial,monthly=flow,start=str(start),end=str(end),cost=cost,cap=None,asset=symbol,
                rule=rule,timeframe='D1',product='ETF spot, whole US shares',venue='US',is_passive=rule=='PAC',
                final=marked,deposited=initial+sum(flows),cagr=path[-1]**(365.25/len(days))-1,dd=float(max(dd)),
                twr=path[-1]-1,fees=len(orders)*flat,spread_slippage=total_friction-len(orders)*flat,
                financing=0.,orders=len(orders),closed=len(trades),exposure=float(np.mean(expos)),peak_margin=0.,
                avg_invested_usd=float(np.mean(np.array(expos)*np.array(nav))),capital_held_end_usd=q*last_close,
                turnover=turnover,realized_net=realized,unrealized_net=unreal,reserve=reserve,
                flow_dates=list(flow_dates),annual=annual,regimes=dict(buckets),
                daily=summarize(days,nav,flows,initial,eligible,trades),
                trace={'dates':days,'nav':nav,'dd':dd.tolist()},fills=orders)


def run():
    design=json.loads((OUT/'protocollo.json').read_bytes())
    for file,digest in design['files'].items():
        path=BLOBS/file if (BLOBS/file).is_file() else PRIVATE/file
        if sha(path)!=digest:raise ValueError(file)
    rows=[];curves={};all_fills={};all_regimes={}
    for lo,hi in design['periods']:
        for symbol in ('QQQ','VT'):
            for rule in (['PAC','PAC75','VAR','REL','REL-VAR'] if symbol=='QQQ' else ['PAC','PAC75','VAR']):
                for capital in design['capitals']:
                    for flow in design['monthly']:
                        calendar=flow_calendar(D(lo),D(hi)) if flow else ()
                        for tariff in design['tariffs']:
                            r=dict(account(symbol,rule,lo,hi,capital,flow,calendar,tariff,True))
                            id_='|'.join(map(str,('ETF',symbol,rule,lo,hi,capital,flow,tariff)))
                            own=account(symbol,'PAC',lo,hi,capital,flow,calendar,tariff)
                            r.update(id=id_,own_final=own['final'],own_cagr=own['cagr'])
                            tr=r.pop('trace');all_fills[id_]=r.pop('fills');all_regimes[id_]=r['regimes']
                            if capital==10000 and not flow and tariff=='base':
                                curves[id_]=dict(**tr,own_nav=own['nav'])
                            rows.append(r)
    save(OUT/'accounts.json.gz',rows);save(OUT/'curves.json.gz',curves)
    save(OUT/'trades.json.gz',all_fills)
    print('ETF accounts',len(rows))


if __name__=='__main__':run()
