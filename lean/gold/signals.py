"""Segnali XAUUSD. I target sono eleggibili solo dopo osservazioni già disponibili."""
from calendar import monthrange
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from math import exp, log, sqrt
from zoneinfo import ZoneInfo
import csv
import gzip

import numpy as np
from .catalog import external_files, quarter_files, silver_files

H = 3600
D = 86400
UTC = timezone.utc
LONDON = ZoneInfo("Europe/London")
NY = ZoneInfo("America/New_York")


def lag(x, n=1):
    out = np.full(len(x), np.nan)
    if n < len(x):
        out[n:] = x[:-n]
    return out


def roll(x, n, op):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    window = np.lib.stride_tricks.sliding_window_view(x, n)
    out[n-1:] = op(window, axis=1)
    return out


def ema(x, gain):
    val = np.nan
    out = np.full(len(x),np.nan)
    for i,v in enumerate(x):
        if np.isfinite(v):
            val = v if not np.isfinite(val) else val + gain*(v-val)
        out[i]=val
    return out


def norm(x, mean, scale):
    return np.divide(x-mean, scale, out=np.full(len(x), np.nan), where=scale>0)


def daily_view(bars):
    ts = np.asarray(bars["time"])
    if not len(ts) or np.any(np.diff(ts)<=0) or np.any(ts % H):
        raise ValueError("Occorrono aperture H1 UTC crescenti e uniche")
    first = np.r_[0, np.flatnonzero(np.diff(ts//D))+1]
    last = np.r_[first[1:]-1,len(ts)-1]
    keep = (last-first+1>=12) & (((ts[first]//D+3)%7)<5)
    first, last = first[keep], last[keep]
    days = ts[first]//D
    starts = np.asarray(bars["first_tick_utc"])
    if np.any(starts < ts) or np.any(starts >= ts+H):
        raise ValueError("Incoerenza prima quotazione")
    midpoint = [(np.asarray(bars["bid_"+col])+np.asarray(bars["ask_"+col]))/2
                for col in ("open","high","low","close")]
    hi=np.array([max(midpoint[1][a:b+1]) for a,b in zip(first,last)])
    lo=np.array([min(midpoint[2][a:b+1]) for a,b in zip(first,last)])
    return ts,midpoint,days,midpoint[0][first],hi,lo,midpoint[3][last]


def change_positions(open_long, exit_long, open_short=None, exit_short=None):
    pos=0
    result=np.zeros(len(open_long))
    for i in range(len(result)):
        if open_long[i]:
            pos=1
        elif open_short is not None and open_short[i]:
            pos=-1
        elif (pos==1 and exit_long[i]) or (pos==-1 and exit_short is not None and exit_short[i]):
            pos=0
        result[i]=pos
    return result


def timed(opening, closing, max_age, references=None, price=None, above=False):
    """Un ingresso per episodio, uscita alla scadenza o su condizione già osservata."""
    result=np.zeros(len(opening))
    start=None
    for i in range(len(result)):
        if start is not None:
            hit=(references is not None and
                 (price[i]>=references[start] if above else price[i]<references[start]))
            if i-start>=max_age or closing[i] or hit:
                start=None
        elif opening[i]:
            start=i
        result[i]=float(start is not None)
    return result


def retest(c,hi,lo):
    old_high=lag(roll(hi,20,np.max))
    signal=np.zeros(len(c),bool)
    refs=np.full(len(c),np.nan)
    recent=None
    for i in range(len(c)):
        if recent is not None:
            start,level=recent
            if i-start>5:
                recent=None
            elif lo[i]<=level<c[i]:
                signal[i]=True
                refs[i]=level
                recent=None
        if not signal[i] and c[i]>old_high[i]:
            recent=(i,old_high[i])
    return timed(signal,np.zeros(len(c),bool),10,refs,c)


def rolling_training(c, card, base):
    """Stima cronologica: tutte le etichette del training terminano prima di i-1."""
    r=np.log(c/lag(c))
    features=np.column_stack((r,np.log(c/lag(c,5)),np.log(c/lag(c,20)),roll(r,20,np.std)))
    result=np.full(len(c),np.nan)
    predictors=None
    for i in range(275,len(c)):
        if (i-275)%21==0:
            rows=np.arange(i-254,i-2)
            if card==64:
                rows=rows[base[rows]]
            if len(rows)<60:
                predictors=None
                continue
            x,y=features[rows],r[rows+1]
            mu,scale=x.mean(axis=0),x.std(axis=0)
            scale=np.where(scale>1e-10,scale,1)
            x=(x-mu)/scale
            if card in (58,63):
                mean=y.mean()
                coeff=np.linalg.solve(x.T@x+25*np.eye(x.shape[1]),x.T@(y-mean))
                predictors=("linear",mean,coeff)
            elif card in (59,64):
                # Newton con penalità 4 sui pesi e regolarizzazione numerica sull’intercetta.
                design=np.column_stack((np.ones(len(x)),x))
                labels=(y>0.0002).astype(float)
                coeff=np.zeros(design.shape[1])
                penalty=np.diag([1e-6,4.,4.,4.,4.])
                for _ in range(12):
                    f=1/(1+np.exp(-np.clip(design@coeff,-25,25)))
                    w=np.clip(f*(1-f),1e-6,None)
                    step=np.linalg.solve(design.T@(w[:,None]*design)+penalty,
                                         design.T@(labels-f)-penalty@coeff)
                    coeff+=step
                    if np.linalg.norm(step)<1e-7:
                        break
                predictors=("logit",coeff)
            elif card in (60,61):
                # Blocchi contigui e seme fissato prima dei risultati.
                rng=np.random.default_rng(20261128)
                forest=[]
                for _ in range(1 if card==60 else 9):
                    a=0 if card==60 else int(rng.integers(len(x)-180+1))
                    indices=np.arange(a,len(x) if card==60 else a+180)
                    dimensions=range(4) if card==60 else rng.choice(4,2,replace=False)
                    best=(np.inf,0,0.,float(y[indices].mean()),float(y[indices].mean()))
                    for k in dimensions:
                        for split in np.quantile(x[indices,k],[.25,.5,.75]):
                            mask=x[indices,k]<=split
                            if min(mask.sum(),(~mask).sum())<30:
                                continue
                            y1,y2=y[indices[mask]],y[indices[~mask]]
                            loss=np.sum((y1-y1.mean())**2)+np.sum((y2-y2.mean())**2)
                            if loss<best[0]:
                                best=(loss,k,split,y1.mean(),y2.mean())
                    forest.append(best[1:])
                predictors=("forest",forest)
            else:
                predictors=("quantile",x,y)
        if predictors is None or not np.all(np.isfinite(features[i])):
            continue
        v=(features[i]-mu)/scale
        kind=predictors[0]
        if kind=="linear":
            estimate=predictors[1]+v@predictors[2]
        elif kind=="logit":
            logit=predictors[1][0]+v@predictors[1][1:]
            estimate=float(logit>log(.55/.45))
        elif kind=="forest":
            estimate=np.mean([y1 if v[k]<=cut else y2 for k,cut,y1,y2 in predictors[1]])
        else:
            nearest=np.argsort(np.sum((predictors[1]-v)**2,axis=1),kind="stable")[:40]
            estimate=np.quantile(predictors[2][nearest],.25)
        result[i]=float(estimate>0.0001)
        if card==63 and result[i] and features[i,3]>0:
            result[i]=min(1.,.10/(features[i,3]*sqrt(252)))
        if card==64:
            result[i]*=base[i]
    return result


def daily_targets(card,p,direction,days,o,hi,lo,c):
    size=len(c)
    if size==0:
        return np.array([]),None
    lc=np.log(c)
    r=lc-lag(lc)
    pc=lag(c)
    tr=np.maximum(hi-lo,np.maximum(abs(hi-pc),abs(lo-pc)))
    atr=roll(tr,14,np.mean)
    s20=roll(c,20,np.mean)
    s100=roll(c,100,np.mean)
    v20=roll(r,20,np.std)
    v100=roll(r,100,np.std)
    z=norm(c,lag(s20),lag(roll(c,20,np.std)))
    upper=lag(roll(hi,20,np.max))
    lower=lag(roll(lo,20,np.min))
    ten_low=lag(roll(lo,10,np.min))
    base=s20>s100
    m20=lc-lag(lc,20)
    efficiency=norm(abs(c-lag(c,20)),np.zeros(size),roll(abs(c-pc),20,np.sum))
    stop=None
    warmup=1
    if card==1:
        ma=s100
        band=p["band"]
        target=change_positions(c>(1+band)*ma,c<(1-band)*ma)
        warmup=100
    elif card==2:
        delta=roll(c,p["fast"],np.mean)-roll(c,p["slow"],np.mean)
        target=np.sign(delta) if direction=="LS" else (delta>0)
        warmup=p["slow"]
    elif card==3:
        m=lc-lag(lc,p["n"])
        target=np.sign(m) if direction=="LS" else (m>0)
        warmup=p["n"]+1
    elif card==4:
        target=np.zeros(size)
        if size>=60:
            target[59:]=np.lib.stride_tricks.sliding_window_view(lc,60)@(np.arange(60)-29.5)>0
        warmup=60
    elif card==5:
        er=norm(abs(c-lag(c,10)),np.zeros(size),roll(abs(c-pc),10,np.sum))
        ama=c[0]; target=np.zeros(size)
        for i in range(10,size):
            gain=(np.nan_to_num(er[i])*(2/3-2/31)+2/31)**2
            ama+=gain*(c[i]-ama)
            target[i]=c[i]>ama
        warmup=30
    elif card==6:
        target=(roll((r>0).astype(float),20,np.sum)>=12)&(m20>0)
        warmup=21
    elif card==7:
        target=sum((lc>lag(lc,n)).astype(int) for n in (20,60,120))>=2
        warmup=121
    elif card==8:
        target=timed((c>s100)&(lag(r)<0)&(r>0),c<s100,5)
        warmup=100
    elif card==9:
        n,e=p["n"],p["exit"]
        up,down=lag(roll(hi,n,np.max)),lag(roll(lo,n,np.min))
        target=change_positions(c>up,c<lag(roll(lo,e,np.min)),c<down if direction=="LS" else None,
                                c>lag(roll(hi,e,np.max)))
        warmup=n+1
    elif card==10:
        target=change_positions(c>lag(s20)+1.5*lag(atr),c<s20)
        warmup=21
    elif card==11:
        thin=lag(roll(r,10,np.std))<0.7*lag(roll(r,60,np.std))
        target=change_positions((c>upper)&thin,c<ten_low)
        warmup=62
    elif card==12:
        inside=(lag(hi)<=lag(hi,2))&(lag(lo)>=lag(lo,2))
        target=timed(inside&(c>lag(hi,2)),np.zeros(size,bool),5,lag(lo,2),c)
        warmup=3
    elif card==13:
        span=hi-lo
        small=lag(span)<=lag(roll(span,p["n"],np.min))
        target=timed(small&(c>lag(hi)),np.zeros(size,bool),5,lag(lo),c)
        warmup=p["n"]+1
    elif card==14:
        target=change_positions(c>lag(hi),c<lag(lo))
        warmup=2
    elif card==15:
        target=retest(c,hi,lo); warmup=21
    elif card==16:
        target=np.zeros(size); ph=pl=np.nan; pos=0
        for i in range(4,size):
            band=slice(i-4,i+1)
            if hi[i-2]==max(hi[band]) and np.count_nonzero(hi[band]==hi[i-2])==1: ph=hi[i-2]
            if lo[i-2]==min(lo[band]) and np.count_nonzero(lo[band]==lo[i-2])==1: pl=lo[i-2]
            if c[i]>ph: pos=1
            elif c[i]<pl: pos=0
            target[i]=pos
        warmup=5
    elif card in (17,35):
        n=p.get("n",20)
        score=norm(c,lag(roll(c,n,np.mean)),lag(roll(c,n,np.std)))
        entries=score < -p.get("z",2)
        if card==35: entries &= v20<v100
        target=timed(entries,score>=0,5); stop=2*atr
        warmup=max(n+1,101 if card==35 else 15)
    elif card==18:
        target=timed((lag(z)<=-2)&(z>-2),z>=0,5); warmup=22
    elif card==19:
        up=roll(np.maximum(r,0),7,np.mean); down=roll(np.maximum(-r,0),7,np.mean)
        rsi=100*norm(up,np.zeros(size),up+down)
        entries=(lag(rsi)<=25)&(rsi>25)
        if p["filter"]: entries &= c>s100
        target=timed(entries,rsi>60,10); warmup=100 if p["filter"] else 9
    elif card==20:
        target=timed(r<lag(roll(r,60,np.mean))-2*lag(roll(r,60,np.std)),np.zeros(size,bool),3)
        warmup=62
    elif card==21:
        target=timed((lo<lower)&(c>lower),np.zeros(size,bool),3); warmup=21
    elif card==23:
        target=timed(c<pc-1.25*lag(atr),np.zeros(size,bool),3,pc,c,True); warmup=16
    elif card==24:
        level=ema(c,.1)
        residual=c-lag(level)
        sd=lag(roll(residual,30,np.std))
        target=timed(residual< -2*sd,c>=lag(level),5);warmup=32
    elif card in (33,34):
        target=(c>s100)&((v20<v100) if card==33 else (v20>v100));warmup=101
    elif card==36:
        shock=r < -2*lag(roll(r,40,np.std))
        entry=np.zeros(size,bool)
        age=None
        for i in range(size):
            if age is not None and 0<i-age<=3 and r[i]>0 and hi[i]-lo[i]<hi[age]-lo[age]:
                entry[i]=True; age=None
            if shock[i]: age=i
        target=timed(entry,np.zeros(size,bool),5);warmup=42
    elif card==37:
        atr_ratio=atr/c
        quartile=roll(atr_ratio,120,lambda x,axis:np.quantile(x,.25,axis=axis))
        target=change_positions((c>upper)&(lag(atr_ratio)<=lag(quartile,2)),c<ten_low);warmup=136
    elif card==38:
        target=np.where(efficiency>.40,m20>0,z< -1.5);warmup=21
    elif card==39:
        rp=lag(r)
        cov=roll(r*rp,60,np.mean)-roll(r,60,np.mean)*roll(rp,60,np.mean)
        rho=norm(cov,np.zeros(size),roll(r,60,np.std)*roll(rp,60,np.std))
        m5=lc-lag(lc,5)
        target=((rho>.10)&(m5>0))|((rho<-.10)&(m5<0));warmup=62
    elif card==40:
        prev=.5; target=np.zeros(size)
        scale=lag(roll(r,60,np.std)); ma=roll(c,60,np.mean)
        for i in range(61,size):
            vol=scale[i]
            if not np.isfinite(vol) or vol<=0: continue
            prior=.95*prev+.05*(1-prev)
            z2=(r[i]/vol)**2
            logodds=log(prior/(1-prior))+log(1.8/.7)-.5*z2*(1/.7**2-1/1.8**2)
            prev=1/(1+exp(-float(np.clip(logodds,-35,35))))
            target[i]=c[i]>ma[i] and prev>.65
        warmup=62
    elif card==57:
        rp=lag(r)
        a=roll(rp,252,np.mean); b=roll(r,252,np.mean)
        beta=norm(roll(rp*r,252,np.mean)-a*b,np.zeros(size),roll(rp,252,np.var))
        target=b+beta*(r-a)>.0001;warmup=254
    elif card in range(58,65):
        target=rolling_training(c,card,base);warmup=276
    elif card==65:
        target=base;warmup=100
    elif card==66:
        target=c<s20;warmup=20
    elif card==67:
        target=np.full(size,p["weight"])
    elif card==68:
        target=np.clip(norm(np.full(size,p["vol"]),np.zeros(size),v20*sqrt(252)),0,1)
        warmup=21
    elif card==69:
        dd=c/roll(c,63,np.max)-1
        target=np.ones(size); locked=False
        for i,value in enumerate(dd):
            if value<-.10: locked=True
            elif value>=-.03: locked=False
            target[i]=.25 if locked else 1.
        warmup=63
    elif card==70:
        target=p["core"]+(1-p["core"])*base;warmup=100
    elif card in (71,72):
        trend=base.astype(float)
        breakout=change_positions(c>upper,c<ten_low)
        inverse=np.clip(norm(np.full(size,.10),np.zeros(size),v20*sqrt(252)),0,1)
        # La componente vol conserva il target fino alla prossima settimana.
        week=None; wvol=0.; vols=[]
        for i,d in enumerate(days):
            current=(int(d)+3)//7
            if current!=week and i and np.isfinite(inverse[i-1]): wvol=inverse[i-1]
            vols.append(wvol);week=current
        components=np.column_stack((trend,breakout,vols))
        target=components.mean(axis=1);warmup=100
        if card==72:
            target=np.full(size,np.nan);weights=np.full(3,1/3);lastmonth=None
            history=np.zeros_like(components)
            history[1:]=components[:-1]*r[1:,None]
            for i in range(227,size):
                month=datetime.fromtimestamp(int(days[i])*D,UTC).strftime("%Y-%m")
                if month!=lastmonth:
                    risk=np.maximum(np.std(history[i-126:i],axis=0),.0001)
                    desired=1/risk;desired/=desired.sum()
                    diff=desired-weights
                    weights+=diff*min(1,.1/max(np.max(np.abs(diff)),1e-12))
                    lastmonth=month
                target[i]=np.clip(components[i]@weights,0.,1.)
            warmup=228
    elif card==73:
        agree=(m20>0)&(lc>lag(lc,120))
        target=agree*np.where(efficiency>=.4,1.,.5);warmup=121
    elif card==74:
        up=roll(np.maximum(r,0)**2,60,np.sum); down=roll(np.minimum(r,0)**2,60,np.sum)
        target=np.where(down>2*up,.5,1.);warmup=61
    elif card==75:
        ma=roll(c,50,np.mean)
        target=change_positions(roll((c>ma).astype(float),3,np.sum)==3,roll((c<ma).astype(float),3,np.sum)==3)
        warmup=52
    elif card==76:
        target=change_positions((c>upper)&(c>=lo+.75*(hi-lo)),c<ten_low);warmup=21
    else:
        raise ValueError(f"Scheda {card} senza regola D1")
    target=np.asarray(target,dtype=float)
    target[:warmup-1]=np.nan
    return target,stop

@lru_cache(maxsize=8)
def calendar_fields(start,stop,zone):
    """Indice delle ore civili, senza ricavare un calendario dai prezzi futuri."""
    tz=ZoneInfo(zone)
    out=np.empty((1+(stop-start)//H,4),dtype=np.int32)
    for j,t in enumerate(range(start,stop+1,H)):
        local=datetime.fromtimestamp(t,tz)
        out[j]=(local.date().toordinal(),local.weekday(),local.hour,local.month)
    return out


def intraday_orders(card,p,direction,ts,price):
    o,hi,lo,c=price
    localzone="Europe/London" if card in (22,25,31,45) else ("America/New_York" if card==26 else "UTC")
    fields=calendar_fields(int(ts[0]),int(ts[-1]),localzone)[(ts-ts[0])//H]
    pos=0;expiry=None; lastday=None
    past=defaultdict(lambda:deque(maxlen=60))
    day_hours={}
    orders={}
    entered=False; broke=False
    tr=np.maximum(hi-lo,np.maximum(abs(hi-lag(c)),abs(lo-lag(c))))
    atr=roll(tr,20,np.mean) if card==22 else None
    def emit(t,side,decision):
        orders[int(t)]=dict(target=float(side),style="target",decision_time=int(decision))
    for i,(t,(day,weekday,hour,month)) in enumerate(zip(ts,fields)):
        forced_exit=bool(pos and expiry is not None and t>=expiry)
        if forced_exit:
            emit(t,0,expiry-1);pos=0;expiry=None
        if day!=lastday:
            day_hours={};entered=False;broke=False;lastday=day
        if forced_exit:
            day_hours[int(hour)]=i
            continue
        if card==45:
            if i:
                oldhour=int(fields[i-1,2])
                if fields[i-1,1]<5: past[oldhour].append(log(c[i-1]/o[i-1]))
            samples=past[hour]
            side=int(weekday<5 and len(samples)==60 and np.mean(samples)>.0001)
            if i and side!=pos:
                emit(t,side,int(ts[i-1])+H);pos=side
            continue
        if card==32:
            if i>=2 and not pos and ts[i-1]-ts[i-2]>=30*H and ts[i-1]+H==t:
                if o[i-1]/c[i-2] < .995 and c[i-1]>o[i-1]:
                    emit(t,1,t);pos=1;expiry=t+6*H
            continue
        # Le sole righe già concluse nella sessione UTC/locale sono in day_hours.
        # L'ora corrente entra nel registro per il prossimo giro.
        if weekday<5:
            delta=int(t-ts[i-1]) if i else 0
            k=i-1
            if card in (25,26):
                opening=8 if card==25 else 9
                n=p["range_hours"]
                if not entered and opening+n<hour<=14 and delta==H:
                    initial=[day_hours.get(h) for h in range(opening,opening+n)]
                    if all(v is not None for v in initial):
                        side=1 if c[k]>max(hi[initial]) else (-1 if direction=="LS" and c[k]<min(lo[initial]) else 0)
                        if side:
                            emit(t,side,t);pos=side;entered=True;expiry=t+(16-hour)*H
            elif card in (27,28,29,30):
                idx=[day_hours.get(h) for h in range(6)]
                if all(v is not None for v in idx):
                    if card in (29,30) and hour==7:
                        side=1 if (c[idx[-1]]>o[idx[0]] if card==29 else c[idx[-1]]<o[idx[0]]) else 0
                        if side:
                            emit(t,side,ts[idx[-1]]+H);pos=side;expiry=t+5*H
                    if card in (27,28) and 7<hour<=13 and delta==H and not entered:
                        side=0
                        upper=max(hi[idx]);lower=min(lo[idx])
                        if card==27:
                            side=1 if c[k]>upper else (-1 if direction=="LS" and c[k]<lower else 0)
                        else:
                            if broke and lower<c[k]<=upper: side=1
                            if c[k]<lower: broke=True
                        if side:
                            emit(t,side,t);pos=side;entered=True;expiry=t+(16-hour)*H
            elif card==31 and hour==13 and 8 in day_hours and 9 in day_hours:
                if c[day_hours[9]]>o[day_hours[8]]:
                    emit(t,1,ts[day_hours[9]]+H);pos=1;expiry=t+3*H
            elif card==22 and 8 in day_hours and delta==H and 9<=hour<16:
                anchor=o[day_hours[8]]
                if not pos and not entered and hour<=14 and c[k]<anchor-atr[k]:
                    emit(t,1,t);pos=1;entered=True;expiry=t+(16-hour)*H
                elif pos and c[k]>=anchor:
                    emit(t,0,t);pos=0;expiry=None
        day_hours[int(hour)]=i
    return orders


@lru_cache(maxsize=4096)
def month_window(daynum):
    d=datetime.fromtimestamp(daynum*D,UTC).date()
    last=monthrange(d.year,d.month)[1]
    lo=sum((d-timedelta(days=i)).weekday()<5 for i in range(d.day))
    hi=sum((d+timedelta(days=i)).weekday()<5 for i in range(last-d.day+1))
    return lo,hi,d.weekday(),d.year,d.month


@lru_cache(maxsize=2)
def external_series(card):
    paths=external_files()[card]
    if card==53:
        with paths[0].open() as f:
            vt=list(csv.DictReader(f))
        time=np.array([datetime.fromisoformat(v["close_utc"]).timestamp()+2*D for v in vt])
        price=np.array([float(v["adjusted_close"]) for v in vt])
        return time,np.log(price/lag(price,60))
    sources=[]
    # Tutte le valute usano la stessa chiusura delle 23 UTC.
    for path in paths:
        d={}
        with gzip.open(path,"rt") as f:
            for row in csv.DictReader(f):
                t=int(datetime.fromisoformat(row["time"]).timestamp())
                if t% D==22*H:
                    d[t]=(float(row["bid_close"])+float(row["ask_close"]))/2
        sources.append(d)
    times=np.array(sorted(set.intersection(*(set(d) for d in sources))),dtype=np.int64)
    logp=np.column_stack([np.log([d[int(t)] for t in times]) for d in sources])
    index=(-logp[:,0]-logp[:,1]+logp[:,2])/3
    return times+H+D,index-lag(index,20)


def half_hour_ranges(quarters):
    """Range 08:00–08:30 di Londra, solo se entrambe le M15 sono presenti."""
    ts=quarters["time"]
    hours=ts//H
    ref=int(hours[0]*H)
    civil=calendar_fields(ref,int(hours[-1]*H),"Europe/London")
    a=np.flatnonzero((ts%H==0) & (civil[hours-hours[0],2]==8) & (civil[hours-hours[0],1]<5))
    a=a[a+1<len(ts)]
    a=a[ts[a+1]-ts[a]==900]
    high=(quarters["bid_high"]+quarters["ask_high"])*.5
    return {int(ts[j]):float(max(high[j],high[j+1])) for j in a}


@lru_cache(maxsize=1)
def observed_half_hours():
    with np.load(quarter_files()[0],allow_pickle=False) as data:
        return half_hour_ranges({k:data[k] for k in ("time","bid_high","ask_high")})


def london_half_hour(ts,mid_closes,last_ticks,ranges):
    local=calendar_fields(int(ts[0]),int(ts[-1]),"Europe/London")[(ts-ts[0])//H]
    orders={}
    expiry=None
    used=None
    for i,(t,(day,weekday,hour,_)) in enumerate(zip(ts,local)):
        if expiry is not None and t>=expiry:
            orders[int(t)]=dict(target=0.,style="target",decision_time=int(expiry-1))
            expiry=None
            continue
        if (expiry is not None or used==day or weekday>=5 or not 9<=hour<=14
            or i==0 or ts[i-1]+H!=t):
            continue
        opening=int(t-(hour-8)*H)
        if opening not in ranges or last_ticks[i-1] < opening+1800:
            continue
        if mid_closes[i-1]>ranges[opening]:
            orders[int(t)]=dict(target=1.,style="target",decision_time=int(t))
            used=day
            expiry=int(t+(16-hour)*H)
    return orders


@lru_cache(maxsize=1)
def observed_silver():
    values={}
    with gzip.open(silver_files()[0],"rt") as f:
        for row in csv.DictReader(f):
            t=int(datetime.fromisoformat(row["time"]).timestamp())
            if t%D!=15*H or ((t//D+3)%7)>=5:
                continue
            tick=datetime.fromisoformat(row["last_tick_utc"]).timestamp()
            if t+H-60<=tick<t+H:
                values[t]=(float(row["bid_close"])+float(row["ask_close"]))/2
    return values


def lagged_ratio_orders(ts,close,last_ticks,silver):
    """Rapporto a due serie sincronizzate, sola esposizione all'oro dopo due giorni completi."""
    samples=[]
    for i in np.flatnonzero((ts%D==15*H)&(((ts//D+3)%7)<5)):
        t=int(ts[i])
        if t in silver and t+H-60<=last_ticks[i]<t+H:
            if close[i]<=0 or silver[t]<=0:
                raise ValueError("Quotazione non positiva per il rapporto oro/argento")
            samples.append((t+H,log(close[i]/silver[t])))
    # Nessuna esposizione durante il warm-up. Un gap spegne stato e latch della soglia.
    levels=deque(maxlen=60)
    active=False; age=0; was_below=False; last=None
    schedule=[]; states=[]
    for t,r in samples:
        if last is not None and t-last>5*D:
            active=False;was_below=False;age=0
        if len(levels)==60 and t-levels[0][0]<=110*D:
            previous=np.fromiter((v for _,v in levels),float)
            sigma=np.std(previous)
            if sigma>0:
                mean=np.mean(previous)
                z=(r-mean)/sigma
                threshold=(np.quantile(previous,.25)-mean)/sigma
                if active:
                    age+=1
                    if z>=0 or age>=10:
                        active=False
                elif was_below and threshold<=z<0:
                    active=True;age=0
                was_below=z<threshold
            else:
                active=False;was_below=False
        else:
            active=False;was_below=False
        levels.append((t,r))
        schedule.append((t//D+3)*D)
        states.append((t,active))
        last=t
    orders={}
    idx=-1
    day_before=None
    for t in ts:
        day=int(t)//D
        if day==day_before or (day+3)%7>=5:
            continue
        day_before=day
        decision=day*D
        while idx+1<len(schedule) and schedule[idx+1]<=decision:
            idx+=1
        position=idx>=0 and decision-states[idx][0]<=120*H and states[idx][1]
        orders[int(t)]=dict(target=float(position),style="target",decision_time=decision)
    return orders


def build_orders(bars,config):
    """Target a bordo barra. Ogni valore di mercato utilizzato è disponibile a decision_time."""
    card=int(config["card"][1:])
    if config.get("status")=="blocked_data":
        raise ValueError(config["reason"])
    if config.get("confirmation_reviews"):
        from .adaptive_program import build_orders as confirm_orders
        return confirm_orders(bars,config)
    if 99 <= card <= 106:
        from .astra_wave import build_orders as astra_orders
        return astra_orders(bars,config)
    if 107 <= card <= 110:
        from .astra_followup import build_orders as followup_orders
        return followup_orders(bars,config)
    if 111 <= card <= 118:
        from .wave_after_astra import build_orders as post_astra_orders
        return post_astra_orders(bars,config)
    if 119 <= card <= 122:
        from .wave_execution_delay import build_orders as delayed_orders
        return delayed_orders(bars,config)
    if 123 <= card <= 130:
        from .wave_next_research import build_orders as research_orders
        return research_orders(bars,config)
    if 136 <= card <= 139:
        from .weekly_evidence import build_orders as weekly_orders
        return weekly_orders(bars,config)
    if 131 <= card <= 135:
        from .wave_after_331 import build_orders as post_331_orders
        return post_331_orders(bars,config)
    if config.get("variant"):
        from .variants import build_variant
        return build_variant(bars, config)
    if config.get("research_role") == "ablation":
        from .wave_controls import build_orders as control_orders
        return control_orders(bars, config)
    if 95 <= card <= 98:
        from .after_wave import build_orders as after_orders
        return after_orders(bars, config)
    if 89 <= card <= 94:
        from .wave_alloc import build_orders as wave_orders
        return wave_orders(bars, config)
    if 83 <= card <= 88:
        from .wave_trend import build_orders as wave_orders
        return wave_orders(bars, config)
    if card >= 77:
        from .next_batch import build_extra
        return build_extra(bars, config)
    ts,midpoint,days,o,hi,lo,c=daily_view(bars)
    p=config["params"]
    if card==52:
        return lagged_ratio_orders(ts,midpoint[3],bars["last_tick_utc"],observed_silver())
    if card==25 and p.get("range_minutes")==30:
        return london_half_hour(ts,midpoint[3],bars["last_tick_utc"],observed_half_hours())
    if card in {22,25,26,27,28,29,30,31,32,45}:
        return intraday_orders(card,p,config["direction"],ts,midpoint)
    if config.get("timeframe")=="H4":
        start=np.flatnonzero(ts%(4*H)==0)
        start=start[start+3<len(ts)]
        start=start[ts[start+3]==ts[start]+3*H]
        hf=np.asarray(midpoint[1]);lf=np.asarray(midpoint[2])
        high=np.maximum.reduce([hf[start+k] for k in range(4)])
        low=np.minimum.reduce([lf[start+k] for k in range(4)])
        signal,_=daily_targets(card,p,config["direction"],ts[start]//D,
                               midpoint[0][start],high,low,midpoint[3][start+3])
        orders={}
        for group,side in zip(start,signal):
            available=int(ts[group]+4*H)
            idx=group+4
            if idx<len(ts) and ts[idx]-available<=72*H and np.isfinite(side):
                orders[int(ts[idx])]=dict(target=float(side),style="target",decision_time=available)
        return orders
    if len(days)==0:
        return {}
    calendar_strategy=card in {41,42,43,44,46,47,48,49,53}
    if calendar_strategy:
        if card==44:
            avg_week={}
            for j in range(7):
                pnl=(np.log(c/o))
                valid=(days+3)%7==j
                count=roll(valid.astype(float),252,np.sum)
                sums=roll(np.where(valid,pnl,0.),252,np.sum)
                avg_week[j]=np.where(count>=30,sums>0,False)
        if card==46:
            month_closes=defaultdict(lambda:deque(maxlen=5))
            previous_month=None;firstopen=None;lastclose=None
        if card==48:
            fast=roll(c,20,np.mean);slow=roll(c,100,np.mean)
        if card in (49,53):
            times,values=external_series(card)
        target,stops=None,None
    else:
        target,stops=daily_targets(card,p,config["direction"],days,o,hi,lo,c)
    orders={}
    prior_group=None; previous_single=None
    for j,day in enumerate(days):
        earliest=(int(day)+1)*D
        # Decisioni su giornata UTC conclusa. Esecuzione rinviata al feriale.
        while ((earliest//D+3)%7)>=5: earliest+=D
        idx=int(np.searchsorted(ts,earliest))
        if idx>=len(ts) or ts[idx]-earliest>72*H:
            continue
        t=int(ts[idx]); next_day=t//D
        if ((next_day+3)%7)>=5:
            continue
        decision=(int(day)+1)*D
        lower,upper,weekday,year,month=month_window(next_day)
        evaluation_day=month_window(int(day))
        group=year*12+month if card==67 else (next_day+3)//7
        if calendar_strategy:
            if card==41: side=lower<=3
            elif card==42: side=upper<=3
            elif card==43: side=lower<=2 or upper<=2
            elif card==44: side=avg_week[weekday][j] if j>=251 else np.nan
            elif card==46:
                prev_key=evaluation_day[3:]
                if prev_key!=previous_month:
                    if previous_month is not None:
                        month_closes[previous_month[1]].append(log(lastclose/firstopen))
                    previous_month=prev_key;firstopen=o[j]
                lastclose=c[j]
                if prev_key!=(year,month):
                    # All’inizio del nuovo mese la precedente seduta è conclusa.
                    series=list(month_closes[month])
                else:
                    series=month_closes[month]
                side=float(np.mean(series)>0) if len(series)>=3 else np.nan
            elif card==47: side=month in (3,6,9,12) and upper<=5
            elif card==48:
                side=bool(fast[j]>slow[j] and (lower<=5 or upper<=5)) if j>=99 else np.nan
            elif card in (49,53):
                prior=int(np.searchsorted(times,decision,side="right")-1)
                side=(float(values[prior]<0) if prior>=0 and np.isfinite(values[prior])
                      and decision-times[prior] <= 7*D else 0.)
        else:
            side=target[j]
        if card in (67,68):
            if group==prior_group or not np.isfinite(side): continue
            prior_group=group
        if card==66 and lower>=5: side=1.
        if not np.isfinite(side): continue
        # Uno stop non riapre lo stesso setup giornaliero prima che l'indicatore sia tornato flat.
        if card in (17,35):
            if previous_single==side: continue
            previous_single=side
        event=dict(target=float(side),style="new_cash" if card in (65,66) else "target",decision_time=decision)
        if stops is not None and side:
            distance=float(stops[j])
            if not np.isfinite(distance) or distance<=0: continue
            event["stop_distance"]=distance
        orders[t]=event
    return orders


def generate(bars,config):
    """Vista vettoriale degli stessi ordini per il controllo sui prefissi."""
    times=np.asarray(bars["time"])
    targets=np.full(len(times),np.nan)
    stops=np.full(len(times),np.nan)
    for when,order in build_orders(bars,config).items():
        i=np.searchsorted(times,when)
        targets[i]=order["target"]
        if "stop_distance" in order: stops[i]=order["stop_distance"]
    return dict(target=targets,stop_distance=stops if np.any(np.isfinite(stops)) else None,
                mode="contributions" if config["card"] in ("G065","G066") else "target")
