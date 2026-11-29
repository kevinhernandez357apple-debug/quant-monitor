"""Noon gold swing, executable quote sides and signed broker rollover at New York cutoff."""
from collections import defaultdict
from datetime import date,timedelta
from functools import lru_cache
import json
import math
from pathlib import Path
import numpy as np

from lean.ciclo07.gold_data import CACHE as OLD
from lean.ciclo07.gold_signals import files,Q,DAY
from lean.ciclo07.metrics import summarize
from lean.gold.astra_funding import calendar,ny_cutoff
from lean.multi03.core import sha,save

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-08/ORO-SWING'
GOLD=ROOT/'risultati/CICLO-07/GOLD-M15-RETEST-01'
SOURCE=Path.home()/'.local/share/quant-monitor/gold/GOLD-01/verifiche/fonti-20261128'
EPOCH=date(1970,1,1)


class Feed:
    def __init__(self,venue):
        meta,self.files=files(venue)
        self.ends=np.asarray([v['end'] for v in meta])
        self.a=np.load(OLD/f'{venue}-M15.npy',mmap_mode='r')
        cov=json.loads((GOLD/f'coverage-{venue}.json').read_bytes())
        if sha(OLD/f'{venue}-M15.npy')!=cov['normalized_bars_sha256']:raise ValueError('M15 revised')
        self.daily=self.bars(DAY)
        self.daily=self.daily[np.asarray([(int(k//DAY)+3)%7<5 for k in self.daily[:,0]])]
        self.h4=self.bars(DAY//6)

    @lru_cache(maxsize=6)
    def ticks(self,i):
        return np.memmap(self.files[i],Q,'r')

    def quote(self,t,after):
        i=int(self.ends.searchsorted(t))
        if i>=len(self.files):i=len(self.files)-1
        q=self.ticks(i);j=int(q['time'].searchsorted(t))
        if not after:j-=1
        if j<0 and i:q=self.ticks(i-1);j=len(q)-1
        if not 0<=j<len(q):return None
        z=q[j]
        return int(z['time']),float(z['bid'])/1e5,float(z['ask'])/1e5

    def bars(self,step):
        a=self.a;key=a[:,0].astype('i8')//step
        ix=np.r_[0,np.where(np.diff(key))[0]+1];end=np.r_[ix[1:]-1,len(a)-1]
        return np.column_stack([key[ix]*step,np.maximum.reduceat(a[:,4],ix),
                                np.minimum.reduceat(a[:,5],ix),a[end,6],a[end,2]])

    def day(self,d):
        start=(d-EPOCH).days*DAY;noon=start+DAY//2
        i,j=self.a[:,0].searchsorted([start,start+DAY]);bars=self.a[i:j]
        avail=d.weekday()<5 and bool(len(bars[(bars[:,0]>=start+7*3600000)&(bars[:,0]<start+16*3600000)]))
        ticks={cost:self.quote(noon+delay,True) for cost,delay in [('base',1000),('stress',3000)]} if avail else {}
        for k,quote in ticks.items():
            if quote is None or quote[0]>noon+60000:ticks[k]=None
        last=self.quote(start+DAY,False);fix=self.quote(ny_cutoff(d)*1000,False)
        prior=self.daily[:int(self.daily[:,0].searchsorted(start))]
        h=self.h4[:int(self.h4[:,0].searchsorted(noon))]
        if len(prior)<64:raise ValueError('Insufficient warmup')
        ret=np.diff(np.log(prior[-64:,3]));vol=np.std(ret,ddof=1)*np.sqrt(63)
        state='bull' if sum(ret)>vol else 'bear' if sum(ret)<-vol else 'sideways'
        previous=prior[-21:-1,3]
        atr=float(np.maximum(prior[-20:,1]-prior[-20:,2],np.maximum(abs(prior[-20:,1]-previous),abs(prior[-20:,2]-previous))).mean())
        trend=np.sign(prior[-1,3]-prior[-64,3]);dip=np.diff(prior[-3:,3])
        pull=int(trend) if trend and all(trend*dip<0) else 0
        br=0
        if len(h)>=21 and 0<noon-h[-1,4]<=900000:
            br=int(h[-1,3]>h[-21:-1,1].max())-int(h[-1,3]<h[-21:-1,2].min())
        def extremes(b):
            return None if not len(b) else (float(min(b[:,11])),float(max(b[:,12])))
        # Include the short overlap around the noon fill in both margin bounds.
        return dict(d=str(d),eligible=avail,quote=ticks,last=last,mark=(fix[1]+fix[2])/2,
           age=(ny_cutoff(d)*1000-fix[0])/1000,regime=state,atr=atr,known=h[-1,3],
           BR20=br,PULL2=pull,pre=extremes(bars[bars[:,0]<=noon]),post=extremes(bars[bars[:,0]>=noon]))


def wallet(tape,asset_rates,entity,capital,rule,mode,cost):
    step=.1 if entity=='BVI' else 1.
    slip,fee=(.05,.05) if cost=='base' else (.20,.10)
    cash=float(capital);qty=entry=entry_cash=0.;entered=-1;index=-1
    nav=[];trades=[];journal=[];fees=spread=impact=carry=0.;ignored=reject=0
    hold={'BR20':3,'PULL2':5,'PAC':10**9}[rule];native=[];days=[];held=[];gross_days=0.
    reg=defaultdict(lambda:dict(days=0,pnl=0.,closed=0,fees=0.,spread=0.,slippage=0.,financing=0.,exposure=0.))
    top=opened=capital;bound=worst_margin=exposure=0.;wait=0
    def liquidation(bid,ask):
        if not qty:return cash
        return cash+qty*((bid-slip if qty>0 else ask+slip)-entry)-abs(qty)*fee
    def check(extrema):
        nonlocal top,bound,worst_margin
        if not extrema:return
        low,high=extrema
        p_bad=low if qty>0 else high;p_good=high if qty>0 else low
        values=[liquidation(px,px) for px in (p_good,p_bad)]
        top=max(top,values[0]);bound=max(bound,1-values[1]/top)
        if qty:
            margin=abs(qty)*p_bad*.025
            worst_margin=max(worst_margin,margin/values[1])
            if values[1]<=margin:raise ArithmeticError('Requires individual tick liquidation replay')
    for j,v in enumerate(tape):
        cur=date.fromisoformat(v['d']);k=v['regime'];bucket=reg[k]
        before=nav[-1] if nav else capital
        native.append(v['eligible']);days.append(v['d']);index+=int(v['eligible'])
        q=v['quote'].get(cost);closed=False;check(v['pre'])
        if q:
            ts,bid,ask=q
            if qty and rule!='PAC' and index-entered>=hold:
                side=-int(np.sign(qty));px=(ask+slip if side>0 else bid-slip)
                amount=abs(qty);c=amount*fee
                cash+=qty*(px-entry)-c
                trades.append(cash-entry_cash);held.append((ts-opened)/DAY);bucket['closed']+=1
                journal.append([ts,side,amount,px,c,'exit'])
                qty=0.;closed=True
                fees+=c;bucket['fees']+=c
                impact+=amount*slip;bucket['slippage']+=amount*slip
                drag=amount*(ask-bid)/2;spread+=drag;bucket['spread']+=drag
            side=1 if rule=='PAC' else v[rule]
            if mode=='long' and side<0:side=0
            if not qty and side and not closed:
                wanted=cash/(v['known']+slip+fee) if rule=='PAC' else min(cash*.01/v['atr'],1.5*cash/v['known'])
                amt=math.floor(wanted/step)*step
                px=ask+slip if side>0 else bid-slip
                if rule=='PAC':amt=min(amt,math.floor(cash/(px+fee)/step)*step)
                if amt and .05*amt*px+fee*amt<=cash:
                    entry_cash=cash;qty=side*amt;entry=px;entered=index;opened=ts
                    c=amt*fee;cash-=c;fees+=c;bucket['fees']+=c
                    impact+=amt*slip;bucket['slippage']+=amt*slip
                    drag=amt*(ask-bid)/2;spread+=drag;bucket['spread']+=drag
                    journal.append([ts,side,amt,px,c,'entry'])
                else:reject+=1
        elif v['eligible']:
            if qty and index-entered>=hold:wait+=1
            elif not qty and (rule=='PAC' or v[rule]):ignored+=1
        cf=asset_rates[ny_cutoff(cur)].cashflow(qty,v['mark'])
        # A debit is included before checking the day's worst post-entry margin.
        if cf<0:cash+=cf
        check(v['post'])
        if cf>=0:cash+=cf
        carry-=cf;bucket['financing']-=cf
        _,b,a=v['last'];value=liquidation(b,a)
        if value<=0:raise ArithmeticError('Insolvent')
        expo=abs(qty)*(a+b)/2/value;exposure+=expo;bucket['exposure']+=expo
        bucket['pnl']+=value-before;bucket['days']+=1
        gross_days+=abs(qty)*(a+b)/2;nav.append(value)
    for val in reg.values():val['exposure']/=val['days']
    s=summarize(days,nav,np.zeros(len(days)),capital,native,trades)
    arr=np.r_[capital,nav];dd=float(max(1-arr/np.maximum.accumulate(arr)))
    if abs(sum(b['pnl'] for b in reg.values())-(nav[-1]-capital))>1e-5:raise AssertionError('regime')
    return dict(final=nav[-1],dd=dd,dd_intraday_bound=bound,closed=len(trades),orders=len(journal),
       exposure=exposure/len(tape),fees=fees,spread=spread,slippage=impact,financing=carry,
       realized=cash-capital,unrealized=nav[-1]-cash,mean_trade=s['mean_closed_trade_usd'],
       positive_days=s['positive'],negative_days=s['negative'],zero_days=s['zero'],days=s['days'],
       mean_day=s['mean_day_usd'],mean_win_day=s['avg_win_usd'],mean_loss_day=s['avg_loss_usd'],worst_day=s['worst_day_usd'],
       weeks=len({(date.fromisoformat(d).isocalendar()[:2]) for d,e in zip(days,native) if e}),regimes=dict(reg),duration_days=np.mean(held) if held else None,
       avg_deployed_usd=gross_days/len(days),margin_use_bound=worst_margin,skipped_small=reject,
       skipped_quote=ignored,delayed_exit_noons=wait,last_quantity=qty,worst_week=s['worst_week_usd']),nav,journal


def run():
    spec=json.loads((OUT/'protocollo.json').read_bytes())
    if any(sha(GOLD/f)!=h for f,h in spec['input'].items()):raise ValueError('Gold inputs changed')
    funding_spec=json.loads((ROOT/'risultati/GOLD-FUNDING-01/prereg.json').read_bytes())
    if any(sha(SOURCE/f)!=h for f,h in funding_spec['inputs'].items()):raise ValueError('Rollover revised')
    rows=[];curves={};orders={};qa={}
    for venue in ['HistData-EU','Exness']:
        feed=Feed(venue)
        day=lru_cache(maxsize=None)(feed.day)
        for entity,windows in spec['samples'].items():
            if entity=='BVI' and venue=='Exness':continue
            rates=calendar(SOURCE,entity.lower())
            for sample in windows:
                lo,hi=map(date.fromisoformat,sample.split('/'))
                tape=[day(lo+timedelta(days=i)) for i in range(1+(hi-lo).days)]
                ds=[v['d'] for v in tape];eligible=[v['eligible'] for v in tape]
                qa[venue+'/'+entity+'/'+sample]=dict(eligible=sum(eligible),noon_missing=sum(v['eligible'] and not v['quote']['base'] for v in tape),
                    positive_settlement_mark_age_over_600s=sum(v['age']>600 and rates[ny_cutoff(date.fromisoformat(v['d']))].days>0 for v in tape))
                for capital in spec['capital']:
                    for cost in spec['cost']:
                        pac,pn,pl=wallet(tape,rates,entity,capital,'PAC','long',cost)
                        for rule,mode in [('PAC','long'),('BR20','long'),('BR20','both'),('PULL2','long'),('PULL2','both')]:
                            r,n,log=(dict(pac),pn,pl) if rule=='PAC' else wallet(tape,rates,entity,capital,rule,mode,cost)
                            name=f'{rule}-{mode}' if rule!='PAC' else rule
                            idx='|'.join(map(str,[venue,entity,name,sample,capital,cost]))
                            r.update(id=idx,asset='XAUUSD',product=f'XAUUSD CFD {entity} funding / USD proxy',venue=venue,
                                rule=name,tf='D1' if rule=='PULL2' else 'H4' if rule=='BR20' else 'daily noon',
                                start=str(lo),end=str(hi),initial=capital,cost=cost,own_final=pac['final'],is_passive=rule=='PAC',
                                note='Observed bid/ask from an alternate feed; posted rollover; modeled side commission, slippage and margin; no size at quote.')
                            curves[idx]=dict(dates=ds,nav=n,own_nav=pn,eligible=eligible);orders[idx]=log;rows.append(r)
    for name,obj in [('accounts',rows),('curves',curves),('orders',orders)]:save(OUT/(name+'.json.gz'),obj)
    save(OUT/'coverage.json',qa)


if __name__=='__main__':run()
