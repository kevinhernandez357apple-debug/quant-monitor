"""Autonomous XAU/USD research, only aggregates of accessible Telegram tickets are published."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from .quotes import Quotes

UTC=timezone.utc
NY=ZoneInfo('America/New_York')
MIN=60000
HOUR=60*MIN
DAY=24*HOUR
START=int(datetime(2026,9,3,tzinfo=UTC).timestamp()*1000)
SPLIT=int(datetime(2026,11,1,tzinfo=UTC).timestamp()*1000)
END=int(datetime(2026,11,28,tzinfo=UTC).timestamp()*1000)
RULES=('sma20_100','breakout20','reversion20','ny_m5_gap')


def dt(ms):
    return datetime.fromtimestamp(ms/1000,UTC)


def ms(inst):
    return int(inst.timestamp()*1000)


@dataclass(frozen=True)
class Bar:
    start:int
    op:float
    hi:float
    lo:float
    cl:float


@dataclass(frozen=True)
class Alert:
    stamp:int
    direction:int
    distance:float=0.
    limit:float|None=None
    stop:float|None=None
    expiry:int|None=None
    close:int|None=None


def bars(quotes,step):
    result=[];tol=2*MIN if step==HOUR else MIN
    for q in quotes.arrays.values():
        stamp=q['ms']; key=stamp//step; begin=np.r_[0,1+np.flatnonzero(np.diff(key))]; end=np.r_[begin[1:]-1,len(q)-1]
        mid=(q['bid']+q['ask'])*.5
        high=np.maximum.reduceat(mid,begin);low=np.minimum.reduceat(mid,begin)
        for j,(a,b) in enumerate(zip(begin,end)):
            t=int(key[a])*step
            if stamp[a]-t<=tol and t+step-stamp[b]<=tol:
                result.append(Bar(t,float(mid[a]),float(high[j]),float(low[j]),float(mid[b])))
    if any(x.start>=y.start for x,y in zip(result,result[1:])):raise ValueError("Unordered source bars")
    return result


def h1_rules(b):
    x=np.array([v.cl for v in b]);hi=np.array([v.hi for v in b]);lo=np.array([v.lo for v in b])
    prev=np.r_[x[0],x[:-1]];tr=np.maximum(hi-lo,np.maximum(abs(hi-prev),abs(lo-prev)))
    out={k:[] for k in RULES[:3]}
    last_break=0
    for i in range(100,len(b)):
        t=b[i].start+HOUR
        if t>=END:break
        atr=tr[i-13:i+1].mean()
        prev_spread=x[i-20:i].mean()-x[i-100:i].mean()
        spread=x[i-19:i+1].mean()-x[i-99:i+1].mean()
        if spread>0>=prev_spread or spread<0<=prev_spread:
            out['sma20_100'].append(Alert(t,1 if spread>0 else -1,float(atr)))
        side=1 if x[i]>max(hi[i-20:i]) else -1 if x[i]<min(lo[i-20:i]) else 0
        if side and side!=last_break:
            out['breakout20'].append(Alert(t,side,float(atr)));last_break=side
        p=x[i-20:i];older=x[i-21:i-1];mean,sd=p.mean(),p.std(ddof=1);m0,s0=older.mean(),older.std(ddof=1)
        if x[i]<mean-2*sd and x[i-1]>=m0-2*s0:
            out['reversion20'].append(Alert(t,1,float(atr)))
        elif x[i]>mean+2*sd and x[i-1]<=m0+2*s0:
            out['reversion20'].append(Alert(t,-1,float(atr)))
    return {k:[v for v in vs if START<=v.stamp<END] for k,vs in out.items()}


def ny_setup(b):
    by_day=defaultdict(list)
    for v in b:
        local=dt(v.start).astimezone(NY)
        if START<=v.start<END and local.weekday()<5 and time(9,30)<=local.time()<time(12):
            by_day[local.date()].append(v)
    out=[]
    for day,bars_ in sorted(by_day.items()):
        stamp=lambda h,m: ms(datetime.combine(day,time(h,m),NY))
        opening=stamp(9,30);limit_time=stamp(12,0)
        by={v.start:v for v in bars_}
        if any(opening+m*MIN not in by for m in (0,5,10)):continue
        highs=max(by[opening+j*MIN].hi for j in (0,5,10))
        lows=min(by[opening+j*MIN].lo for j in (0,5,10))
        direction=0
        for v in bars_:
            if v.start<opening+15*MIN:continue
            close=v.start+5*MIN
            if close>=limit_time:break
            if v.hi>v.lo and abs(v.cl-v.op)>=(v.hi-v.lo)/2:
                d=1 if v.cl>highs else -1 if v.cl<lows else 0
                if d:direction=d
            a=by.get(v.start-10*MIN);b=by.get(v.start-5*MIN)
            if not a or not b or not direction:continue
            ok=(v.lo>a.hi if direction==1 else v.hi<a.lo)
            if ok:
                entry=(v.lo+a.hi)/2 if direction==1 else (v.hi+a.lo)/2
                stop=min(v.lo,a.lo,b.lo) if direction==1 else max(v.hi,a.hi,b.hi)
                out.append(Alert(close,direction,limit=entry,stop=stop,expiry=limit_time,close=stamp(16,0)))
                break
    return out


def side_prices(q,side,spread):
    mid=(q['ask']+q['bid'])*.5
    return mid+side*(q['ask']-q['bid'])*(.5*spread)


def simulate(a, quotes, cost, fold_end=END):
    side=a.direction;lat=int(cost["latency_s"]*1000);lag=a.stamp+lat
    end_entry=min(a.expiry or a.stamp+HOUR,fold_end)
    q=quotes.interval(lag,end_entry)
    if not len(q):return dict(state='no_entry_quotes',gap=True)
    px=side_prices(q,side,cost["spread_multiplier"])
    idx=0
    if a.limit is not None:
        reachable=np.flatnonzero((px-a.limit)*side<=0)
        if len(reachable)==0:
            gap=(int(q[0]['ms'])-lag>15*MIN or end_entry-int(q[-1]['ms'])>15*MIN or np.any(np.diff(q['ms'])>15*MIN))
            return dict(state='unfilled_limit',gap=bool(gap))
        idx=int(reachable[0])
    entry=float(px[idx])+side*cost['slippage_per_oz_side']
    if a.limit is not None:entry=min(entry,a.limit) if side==1 else max(entry,a.limit)
    t=int(q[idx]['ms'])
    gap=bool(int(q[0]['ms'])-lag>15*MIN or (idx and np.any(np.diff(q['ms'][:idx+1])>15*MIN)))
    stop=a.stop if a.stop is not None else entry-side*a.distance
    risk=(entry-stop)*side
    if risk<=0:return dict(state='entry_past_stop',gap=gap)
    tp=entry+side*risk*(1.5 if a.stop is not None else 2)
    deadline=a.close or t+DAY
    # Multiple records can share one millisecond. Preserve their original order
    # and process only records following the entry, including later same-ms ticks.
    ordinal = idx - int(q['ms'].searchsorted(t,side='left'))
    q=quotes.interval(t,min(deadline+3*DAY,fold_end))[ordinal+1:]
    censored='open_at_fold_end' if fold_end < END else 'open_at_last_quote'
    if len(q)==0:return dict(state=censored,entry=t,gap=True)
    exit_px=side_prices(q,-side,cost['spread_multiplier'])
    alive=q['ms']<deadline
    stop_idx=np.flatnonzero(((exit_px-stop)*side<=0)&alive)
    tp_idx=np.flatnonzero(((exit_px-tp)*side>=0)&alive)
    expiry_idx=np.flatnonzero(~alive)
    i=min((int(k[0]) for k in (stop_idx,tp_idx,expiry_idx) if len(k)),default=None)
    if i is None:return dict(state=censored,entry=t,gap=True)
    closed=int(q[i]['ms'])
    if len(tp_idx) and i==tp_idx[0]:
        price=tp;kind='target'
    else:
        price=float(exit_px[i])-side*cost['slippage_per_oz_side']
        kind='stop' if len(stop_idx) and i==stop_idx[0] else 'time_exit'
    gap=bool(gap or int(q[0]['ms'])-t>15*MIN or np.any(np.diff(q['ms'][:i+1])>15*MIN))
    cc=2*cost['commission_per_oz_side']
    fund=entry*cost['funding_pa']*(closed//DAY-t//DAY)/365.25
    pnl=(price-entry)*side-cc-fund
    return dict(state=kind,entry=t,exit=closed,pnl=float(pnl),r=float(pnl/risk),gap=gap)


def matching(algo,tickets):
    """Maximum-cardinality matching in 1-D with equal tolerances, independently by side."""
    distances=[];explained=0
    for side in (-1,1):
        a=sorted(t for t,s in algo if s==side);b=sorted(t for t,s in tickets if s==side)
        i=j=0
        while i<len(a) and j<len(b):
            if a[i]<b[j]-HOUR:i+=1
            elif b[j]<a[i]-HOUR:j+=1
            else:
                distances.append(abs(a[i]-b[j])/MIN);explained+=1;i+=1;j+=1
    return dict(channel=len(tickets),algorithm=len(algo),coincidences=explained,unexplained=len(tickets)-explained,
                extra=len(algo)-explained,median_absolute_minutes=float(np.median(distances)) if distances else None)


def stats(records):
    resolved=[r for r in records if 'pnl' in r]
    def summary(rows):
        rows=sorted(rows,key=lambda x:x['exit'])
        w=[r['pnl'] for r in rows if r['pnl']>0];l=[-r['pnl'] for r in rows if r['pnl']<0]
        gain=sum(w);loss=sum(l)
        events=sorted((v,delta) for r in rows if r['exit']>r['entry'] for v,delta in ((r['entry'],1),(r['exit'],-1)))
        held=0;maximum=int(bool(rows))
        for _,x in events:
            held+=x;maximum=max(maximum,held)
        acc=peak=dd=losing=streak=0
        for r in rows:
            acc+=r['pnl'];peak=max(peak,acc);dd=max(dd,peak-acc)
            streak=streak+1 if r['pnl']<0 else 0
            losing=max(streak,losing)
        return dict(n=len(rows),net_1oz_usd=acc,sum_r=sum(r['r'] for r in rows),mean_r=np.mean([r['r'] for r in rows]) if rows else None,
                    win_rate=len(w)/len(rows) if rows else None,profit_factor=gain/loss if loss else None,
                    mean_win_loss=(gain/len(w))/(loss/len(l)) if w and l else None,
                    settled_pnl_drawdown_usd=dd,max_overlapping_positions=maximum,longest_loss_streak=losing)
    return dict(alerts=len(records),states=dict(Counter(r['state'] for r in records)),uncertain_intervals=sum(r['gap'] for r in records),
                all_resolved=summary(resolved),continuous_quotes_only=summary([r for r in resolved if not r['gap']]))


def chance_reference(algo,tickets):
    # Keep each ticket's UTC time and side, reassign its date cyclically over
    # observed ticket days. This preserves bursts and is a descriptive control.
    days=sorted({stamp//DAY for stamp,_ in tickets})
    if len(days)<2:return None
    pos={d:i for i,d in enumerate(days)}
    counts=[]
    for offset in range(1,len(days)):
        rotated=[(days[(pos[t//DAY]+offset)%len(days)]*DAY+t%DAY,side) for t,side in tickets]
        counts.append(matching(algo,rotated)['coincidences'])
    return dict(rotations=len(counts),median=float(np.median(counts)),
                p10=float(np.quantile(counts,.1)),p90=float(np.quantile(counts,.9)))


def geometry(tickets,h1):
    closes=[v.start+HOUR for v in h1]
    tr=[max(v.hi-v.lo,abs(v.hi-h1[i-1].cl),abs(v.lo-h1[i-1].cl)) if i else v.hi-v.lo for i,v in enumerate(h1)]
    atr_risk=[];extreme=[];pullback=[];atr_level=[];reward=defaultdict(list)
    align=contrary=flat=momentum_aligned=0
    sides=Counter();days=Counter();hours=Counter();risk=defaultdict(list);width=defaultdict(list)
    for t in tickets:
        d=datetime.fromisoformat(t['available']).astimezone(UTC);side=t['side'];sides[side]+=1
        days[d.strftime('%a')]+=1;hours[f'{d.hour:02}']+=1
        if t.get('valid_stop') and all(t.get(k) is not None for k in ('low','high','stop')):
            mid=(t['low']+t['high'])/2;r=abs(t['stop']-mid)
            risk[side].append(r);width[side].append(abs(t['high']-t['low']))
            k=bisect_right(closes,ms(d))
            if k<100:continue
            window=h1[k-100:k];prev=window[-20:];atr=float(np.mean(tr[k-14:k]))
            if atr<=0:continue
            atr_risk.append(r/atr);atr_level.append(atr)
            mark=window[-1].cl
            side_sign=1 if side=='buy' else -1
            if (mark-window[-13].cl)*side_sign>0:momentum_aligned+=1
            band_high=max(b.hi for b in prev);band_low=min(b.lo for b in prev)
            if band_high>band_low:
                pullback.append(((band_high-mid) if side=='buy' else (mid-band_low))/(band_high-band_low))
            if t.get('targets_unit')=='pips' and t.get('target_template_valid') and r>0:
                for j,zone in enumerate(t['target_ranges'],1):
                    if len(zone) and zone[0] is not None:
                        reward[f'tp{j}_low'].append(float(zone[0])*.10/r)
            ref=max(b.hi for b in prev) if side=='buy' else min(b.lo for b in prev)
            extreme.append(abs(ref-mid)/atr)
            direction=(np.mean([b.cl for b in prev])-np.mean([b.cl for b in window]))*(1 if side=='buy' else -1)
            if direction>0:align+=1
            elif direction<0:contrary+=1
            else:flat+=1
    return dict(n=len(tickets),by_side=dict(sides),by_weekday_utc=dict(days),by_hour_utc=dict(sorted(hours.items())),
                median_zone_width_oz={s:float(np.median(v)) for s,v in width.items()},
                median_midzone_to_stop_usd_oz={s:float(np.median(v)) for s,v in risk.items()},
                number_with_valid_stop=sum(map(len,risk.values())),
                nominal_reward_risk_at_first_target_levels={k:{'n':len(v),'median_reward_to_risk':float(np.median(v))} for k,v in reward.items()},
                last_closed_h1=dict(n=align+contrary+flat,side_along_12h_momentum=momentum_aligned,
                                    median_atr14_usd_oz=float(np.median(atr_level)) if atr_level else None,
                                    median_fraction_of_20h_range_back_from_directional_extreme=float(np.median(pullback)) if pullback else None,side_along_sma20_100=align,side_against=contrary,flat=flat,
                                    median_risk_atr=float(np.median(atr_risk)) if atr_risk else None,
                                    median_distance_from_directional_20h_extreme_atr=float(np.median(extreme)) if extreme else None,
                                    within_one_atr_of_directional_20h_extreme=sum(x<=1 for x in extreme)))


def run(private,public,quotes):
    h1=bars(quotes,HOUR);m5=bars(quotes,5*MIN)
    rules=h1_rules(h1);rules['ny_m5_gap']=ny_setup(m5)
    # The channel ledger is opened only after the algorithm has produced all proposals.
    original=private.read_bytes();tickets=json.loads(original)
    duplicate_raw=private.with_name('duplicate-map.json').read_bytes()
    duplicates={int(k):int(v) for k,v in json.loads(duplicate_raw).items()}
    ident={int(x['id']):x for x in tickets}
    if (len(ident)!=len(tickets) or any(k not in ident or v not in ident or k==v or v in duplicates
                                        for k,v in duplicates.items())):
        raise ValueError("Mappa duplicati incoerente")
    f=json.loads((public.parent/'prereg.json').read_text())['protocol']['frictions']
    result={}
    for label,lo,hi in (('development',START,SPLIT),('november',SPLIT,END)):
        posts=[x for x in tickets if lo<=ms(datetime.fromisoformat(x['available']))<hi]
        subs=[x for x in posts if int(x['id']) not in duplicates]
        def clock(items):
            return [(ms(datetime.fromisoformat(x['available'])),1 if x['side']=='buy' else -1) for x in items]
        when=clock(subs)
        result[label]={'geometry':geometry(subs,h1),'all_post_denominator':len(posts),'duplicate_posts':len(posts)-len(subs),'rules':{}}
        for name,all_a in rules.items():
            a=[x for x in all_a if lo<=x.stamp<hi]
            sc={};entry_match={}
            for key,cost in f.items():
                rec=[simulate(x,quotes,cost,hi) for x in a]
                executable=[(r['entry'],x.direction) for x,r in zip(a,rec) if 'entry' in r and lo<=r['entry']<hi]
                entry_match[key]=matching(executable,when)
                sc[key]=stats(rec)
            alert_stamps=[(x.stamp,x.direction) for x in a]
            result[label]['rules'][name]=dict(alert_matching=matching(alert_stamps,when),
                                            all_post_sensitivity=matching(alert_stamps,clock(posts)),
                                            entry_matching=entry_match,scenarios=sc,
                                            rotated_day_reference=chance_reference([(x.stamp,x.direction) for x in a],when))
    keys=('available','side','low','high','stop','valid_stop','target_ranges','targets_unit','target_template_valid')
    used=sorted([tuple(x.get(k) for k in keys) for x in tickets if int(x['id']) not in duplicates],key=lambda x:(x[0],x[1]))
    used_digest=hashlib.sha256(json.dumps(used,separators=(',',':')).encode()).hexdigest()
    data=dict(duplicate_map_sha256=hashlib.sha256(duplicate_raw).hexdigest(),used_ticket_fields_sha256=used_digest,algorithm_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              source_ticket_snapshot_sha256=hashlib.sha256(original).hexdigest(),
              reference_definition="Published-ticket availability. Latest visible edited text effective at edit. Never actual observed historic delivery.",
              complete_h1_bars=len(h1),complete_m5_bars=len(m5),periods=result)
    (public/'confronto.json').write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print([(k,{r:v['alert_matching']['coincidences'] for r,v in d['rules'].items()}) for k,d in result.items()])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('public',type=Path);p.add_argument('--tickets',type=Path,
        default=Path.home()/'.local/share/quant-monitor/annaly/TELEGRAM-ANNALY-01/signals.json')
    a=p.parse_args();run(a.tickets,a.public,Quotes())
