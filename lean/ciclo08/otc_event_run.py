"""Post-FOMC directional reaction and its fixed matched-time placebo on native XAU quotes."""
from collections import defaultdict,Counter
from datetime import datetime,date,timedelta,timezone
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from lean.ciclo07.gold_signals import files,Q
from lean.ciclo08.otc_fed import DEST
from lean.ciclo08.otc_plan import OUT,load,save,sha
from lean.ciclo08.otc_report import COLUMNS
from lean.ciclo08.otc_run import prepare_cal,summarize_book
DAY=86400000
CASES={'base':(1000,.05,.05),'stress':(3000,.20,.10),'stress10s':(10000,.50,.10)}
def opportunities(venue):
    calendar=load(DEST/'calendario-fed.json')['rows'];by_month=defaultdict(list)
    for r in calendar:
        for name,key in [('FOMC-1M','utc'),('PLACEBO-7D','placebo_utc')]:
            if key in r:
                t=datetime.fromisoformat(r[key])
                by_month[t.strftime('%Y%m')].append((name,int(t.timestamp()*1000),str(t.date()),r['date']))
    hist,paths=files(venue);output=defaultdict(dict);quality=[]
    for info,native in zip(hist,paths):
        if info['month'] not in by_month:continue
        if sha(native)!=info['normalized_sha256']:raise ValueError(('Changed source',native))
        q=np.memmap(native,Q,'r');t=q['time']
        for name,T,day,matched in by_month[info['month']]:
            idx=t.searchsorted([T,T+60000]);i0=idx[0]-1;i1=idx[1]-1
            elig=i0>=0 and i1>i0 and 0<T-int(t[i0])<=5000 and 0<T+60000-int(t[i1])<=5000
            bins=(t[idx[0]:idx[1]]-T)//20000
            if not elig or len(np.unique(bins))!=3:
                quality.append(dict(arm=name,day=day,pair=matched,excluded='signal quotes missing/stale'));continue
            a=int(q[i0]['ask'])+int(q[i0]['bid']);b=int(q[i1]['ask'])+int(q[i1]['bid']);s=int(b>a)-int(b<a)
            if not s:
                quality.append(dict(arm=name,day=day,pair=matched,excluded='unchanged midpoint'));continue
            quality.append(dict(arm=name,day=day,pair=matched,side=s,before_age_ms=int(T-t[i0]),signal_age_ms=int(T+60000-t[i1])))
            for cost,(lag,slip,comm) in CASES.items():
                j,k=t.searchsorted([T+60000+lag,T+600000+lag])
                if j>=len(t) or t[j]>T+60000+lag+30000:
                    quality.append(dict(arm=name,day=day,pair=matched,cost=cost,excluded='entry expiry'));continue
                if k>=len(t) or k<=j or t[k]//DAY!=T//DAY:raise ValueError(('Exit unresolved',name,T))
                buy=float(q[j]['ask' if s>0 else 'bid'])/1e5+s*slip
                exits=q['bid' if s>0 else 'ask'][j:k+1]/1e5-s*slip
                mid0=(int(q[j]['bid'])+int(q[j]['ask']))/2e5;mid1=(int(q[k]['bid'])+int(q[k]['ask']))/2e5
                path=s*(exits-buy)
                output[name,cost][day]=dict(decision=T+60000,enter=int(t[j]),exit=int(t[k]),side=s,buy=buy,sell=float(exits[-1]),gross=s*(mid1-mid0),
                    spread=((int(q[j]['ask'])-int(q[j]['bid']))+(int(q[k]['ask'])-int(q[k]['bid'])))/2e5,
                    worst=float(np.min(path)),best=float(np.max(path)),gap=float(np.max(np.diff(t[j:k+1]))/1000))
    if len(set((q['arm'],q['day']) for q in quality))!=sum(map(len,by_month.values())):raise ValueError('Lost calendar records')
    return output,quality
def ledger(days,states,pool,initial,cost):
    _,slip,comm=CASES[cost];balance=initial;peak=initial;highdd=0.;fees=spread=slippage=gross=0.;exposure=0.;turnover=0.;held=0;peak_margin=0.
    rows=[];nav=[];under=0;phase=defaultdict(lambda:dict(closed=0,gross=0.,fees=0.,spread=0.,slippage=0.,net=0.,exposure_days=0.))
    for day,state in zip(days,states):
        d=str(day);ev=pool.get(d)
        if ev:
            qty=int(.50*balance/(ev['buy']+comm))
            if qty:
                fee=2*comm*qty;sp=qty*ev['spread'];imp=2*qty*slip;raw=qty*ev['gross']
                net=qty*ev['side']*(ev['sell']-ev['buy'])-fee
                if abs(net-raw+sp+imp+fee)>1e-6:raise ValueError('Price attribution')
                peak=max(peak,balance+qty*ev['best']-fee);down=balance+qty*ev['worst']-fee
                highdd=max(highdd,1-down/peak)
                if down<.025*qty*(ev['buy']+ev['side']*ev['worst']):raise ValueError('Maintenance')
                delta=ev['exit']-ev['enter'];held+=delta
                frac=delta/DAY*qty*ev['buy']/balance;exposure+=frac
                peak_margin=max(peak_margin,.05*ev['buy']*qty/balance)
                gross+=raw;fees+=fee;spread+=sp;slippage+=imp;balance+=net;turnover+=qty*(ev['buy']+ev['sell'])
                b=phase[str(state)]
                for k,v in [('closed',1),('gross',raw),('fees',fee),('spread',sp),('slippage',imp),('net',net),('exposure_days',frac)]:b[k]+=v
                rows.append([d,ev['decision'],ev['enter'],ev['exit'],ev['side'],qty,ev['buy'],ev['sell'],raw,fee,sp,imp,net,balance,ev['gap']])
            else:under+=1
        nav.append(balance)
    return np.array(nav),rows,dict(closed=len(rows),orders=2*len(rows),fees=fees,spread=spread,slippage=slippage,financing=0.,realized=balance-initial,
        unrealized=0.,gross_mid=gross,charges=fees+spread+slippage,turnover=turnover,dd_intratrade_upper=highdd,peak_margin_fraction=peak_margin,
        mean_duration_minutes=held/len(rows)/60000 if rows else None,exposure=exposure/len(days),excluded_minimum=under),phase
def run():
    p=load(DEST/'protocollo.json')
    if p['calendar_sha']!=sha(DEST/'calendario-fed.json'):raise ValueError('Frozen event selection changed')
    previous=load(OUT/'accounts.json.gz');oldcurves=load(OUT/'curves.json.gz')
    byid={r['id']:r for r in previous}
    cal=load(DEST/'calendario-fed.json')['rows'];day_pair={r['date']:r['placebo_utc'][:10] for r in cal if 'placebo_utc' in r}
    rows=[];curves={};fills={};coverage={};comparison=[];stress10=[]
    windows=load(OUT/'protocollo.json')['periods']
    for venue in ('HistData-EU','Exness'):
        events,quality=opportunities(venue);coverage[venue]=quality
        for window in ('common','development','later','matched_replica'):
            l,h=windows[window];left,right=map(date.fromisoformat,(l,h));days=[left+timedelta(days=i) for i in range((right-left).days+1)]
            eligible,states,_=prepare_cal('XAUUSD',venue,days,None)
            for initial in (100,1000,10000):
                for cost in CASES:
                    if cost=='stress10s' and (initial!=10000 or window!='common'):continue
                    oldcost='stress' if cost=='stress10s' else cost
                    active={}
                    for rule in ('FOMC-1M','PLACEBO-7D','PAC','CASH'):
                        key='|'.join(map(str,['EVENT',venue,rule,window,initial,cost]))
                        oldkey='|'.join(map(str,['XAUUSD',venue,rule if rule in ('PAC','CASH') else 'PAC',window,initial,oldcost]))
                        bench=byid[oldkey];orig=oldcurves[oldkey]
                        if rule in ('PAC','CASH'):
                            if cost=='stress10s':continue
                            row=dict(bench,id=key);curve=orig
                        else:
                            nav,book,detail,phase=ledger(days,states,events[rule,cost],initial,cost)
                            own=np.asarray(orig['own_nav']);active[rule]={t[0]:t for t in book}
                            row=dict(id=key,asset='XAUUSD',venue=venue,rule=rule,tf='M1',product=bench['product'],start=l,end=h,initial=initial,cost=cost,
                                window=window,is_control=rule=='PLACEBO-7D',note='Gold CFD. A single timed attempt per confirmed official event or matched placebo; all eligible session days in denominators. Exposure = entry notional/equity times observed holding time / calendar time.',
                                **summarize_book(days,nav,own,eligible,states,initial,detail,book,phase))
                            if not book:
                                for state in row['regimes'].values():state.update(closed=0,exposure=0.,gross=0.,fees=0.,spread=0.,slippage=0.)
                            curve=dict(dates=list(map(str,days)),nav=nav.round(8).tolist(),own_nav=orig['own_nav'],eligible=eligible.tolist())
                            if cost=='stress10s':stress10.append(row);continue
                            fills[key]=book
                        rows.append(row);curves[key]=curve
                    if initial==10000 and cost in ('base','stress'):
                        on,off=active['FOMC-1M'],active['PLACEBO-7D']
                        diff=[on[a][12]-off[b][12] for a,b in day_pair.items() if a in on and b in off]
                        z=sum(v>1e-8 for v in diff);n=sum(abs(v)>1e-8 for v in diff)
                        comparison.append(dict(venue=venue,window=window,cost=cost,pairs=len(diff),positive=z,
                            mean_event_minus_placebo_usd=float(np.mean(diff)) if diff else None,sum_difference_usd=sum(diff),
                            descriptive_one_sided_sign_p=binomtest(z,n,.5,alternative='greater').pvalue if n else None))
    if len(rows)!=192 or len(fills)!=96:raise ValueError((len(rows),len(fills)))
    save(DEST/'accounts.json.gz',rows);save(DEST/'curves.json.gz',curves);save(DEST/'fills.json.gz',dict(columns=COLUMNS,accounts=fills))
    save(DEST/'controlli.json',dict(paired=comparison,extra_stress=[{k:r[k] for k in ('id','rule','cost','net_usd','closed','gross_mid','charges','dd','mean_trade')} for r in stress10],coverage=coverage,
        verified_utc=datetime.now(timezone.utc).isoformat(),protocol_sha=sha(DEST/'protocollo.json'),results_sha=sha(DEST/'accounts.json.gz')))
    return rows
if __name__=='__main__':
    results=run()
    for r in results:
        if r['window']=='common' and r['initial']==10000 and r['rule'] in ('FOMC-1M','PLACEBO-7D'):
            print(r['venue'],r['rule'],r['cost'],r['closed'],round(r['gross_mid'],2),round(r['charges'],2),round(r['net_usd'],2))
