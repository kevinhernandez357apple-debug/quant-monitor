"""Four paired weekly signal experiments using only completed XAU/USD sessions."""
from bisect import bisect_left
import numpy as np
from .signals import D, H, daily_view

def score(card, treatment, close, high, low, activity):
    changes = np.diff(np.log(close))
    if card == "G136":
        return changes.sum() - (changes[np.argmax(np.abs(changes))] if treatment else 0.)
    if card == "G137":
        clv = (2*close-high-low)/np.maximum(high-low,1e-12)
        # Today's close is known; calibration uses pairs only through yesterday -> today.
        contrast = clv[-1]-np.mean(clv[:-1])
        if treatment:
            centered = clv[:-1]-np.mean(clv[:-1])
            return contrast * np.dot(centered,changes-changes.mean())
        return contrast
    if card == "G138":
        width = (high[1:]-low[1:])/close[:-1]
        large = width >= np.median(width)
        return changes[large if treatment else ~large].sum()
    if card == "G139":
        c=close[:-1]
        if treatment:
            order=np.argsort(c,kind="stable");w=activity[:-1][order]
            center=c[order[np.searchsorted(np.cumsum(w),w.sum()/2,side="left")]]
        else:
            # Same lower-median convention as an equally weighted empirical CDF.
            center=np.sort(c)[(len(c)-1)//2]
        return close[-1]-center
    raise ValueError(card)

def build_orders(bars, config):
    ts,_,days,_,high,low,close=daily_view(bars)
    card=config["card"];n=config["params"]["window"];treatment=config["params"]["treatment"]
    if n not in ((40,80) if card=="G137" else (20,60)) or type(treatment)!=bool:
        raise ValueError("Outside registered design")
    tick_counts=np.asarray(bars["ticks"])
    offsets=np.searchsorted(ts,days*D)
    ends=np.searchsorted(ts,(days+1)*D)
    total=np.r_[0,np.cumsum(tick_counts,dtype=np.int64)]
    activity=total[ends]-total[offsets]
    orders={}
    for i in range(n,len(days)):
        if (days[i]+3)%7 != 4:continue
        # Skip incomplete Fridays. No substitution after a holiday Friday.
        decision=int(days[i]+1)*D
        eligible=decision+2*D
        j=bisect_left(ts,eligible)
        if j==len(ts) or ts[j]>=eligible+2*D:continue
        section=slice(i-n,i+1)
        value=score(card,treatment,close[section],high[section],low[section],activity[section])
        orders[int(ts[j])]={"target":float(value>0),"style":"target","decision_time":decision}
    return orders
