"""Daily USD accounting for shared-capital, asynchronous spot portfolios."""
from bisect import bisect_left, bisect_right
from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
import math
import numpy as np
from lean.multiasset import engine

DAY=timedelta(days=1)
END=date(2025,12,31)


def year_starts(series, assets, cross=False):
    # Wait for minimum native history plus a full one-year lookback for cross-market scores.
    latest=max(max(series[a].dates[251],series[a].dates[0]+timedelta(days=364)) if cross else series[a].dates[251] for a in assets)
    return date(latest.year+1,1,1)


def cashflows(start,end,monthly):
    d=start
    yield start,-10000.
    if not monthly:return
    while d < end:
        d=(d.replace(day=28)+timedelta(days=4)).replace(day=1)
        if d<=end:yield d,-float(monthly)


def xirr(start,end,monthly,nav):
    """One sign change; solve monotonically for the log accumulation rate at liquidation."""
    last=end+DAY
    flows=list(cashflows(start,end,monthly))
    years=np.array([(last-d).days/365 for d,_ in flows])
    amounts=np.array([-v for _,v in flows])
    if nav<=0:raise ValueError("Nonpositive terminal wealth")
    hi,lo=1.,-1.
    def terminal(rate):return float(amounts@np.exp(rate*years))
    while terminal(lo)>nav:lo*=2
    while terminal(hi)<nav:hi*=2
    for _ in range(62):
        half=(lo+hi)/2
        if terminal(half)<nav:lo=half
        else:hi=half
    return math.expm1((lo+hi)/2)


def metrics(days,navs,flows,orders,fees,holding,exposure):
    nav=np.asarray(navs); prev=np.r_[10000.0,nav[:-1]]
    factor=nav/(prev+np.asarray(flows))
    indexed=np.cumprod(factor)
    peaks=np.maximum.accumulate(np.r_[1.0,indexed])[1:]
    years={}
    for i,day in enumerate(days):
        if i==0:ry=1.
        ry*=factor[i]
        if day==days[-1] or (day.month,day.day)==(12,31):
            years[str(day.year)]=float(ry-1)
            ry=1.
    monthly={d.isoformat():round(float(nav[i]),6) for i,d in enumerate(days) if d.day==monthrange(d.year,d.month)[1] or d==days[-1]}
    return dict(end_nav=float(nav[-1]),deposited=10000+sum(flows),cagr=float(indexed[-1]**(365.25/len(days))-1),
                twr=float(indexed[-1]-1),max_dd=float(np.max(1-indexed/peaks)),years=years,fees=float(fees),
                carry=float(holding),orders=orders,mean_exposure=float(exposure/len(days)),monthly_nav=monthly)


def public_account(acc,start,end,deposit):
    m={k:acc[k] for k in ("end_nav","deposited","cagr","twr","max_dd","years","fees","carry","orders","mean_exposure")}
    m["xirr"]=xirr(start,end,deposit,m["end_nav"])
    return m


def holding_apr(p,a,t):
    return p["holding_cost_apr"].get(a,{}).get(t,0)+(p["fx_long_daily_drag_apr"][t] if a=="EURUSD" else 0)


def single_signal(series,c):
    weights=engine.targets(series,{"asset":c["assets"][0],"method":c["method"],"params":c["params"],
                                   "confirm_days":c.get("confirm",1)})
    if c.get("risk")=="cap":
        return weights*.65
    if c.get("risk")!="vol":return weights
    x=np.diff(np.log(series.prices))
    alloc=np.zeros(len(weights))
    if len(x)>=63:
        vol=np.std(np.lib.stride_tricks.sliding_window_view(x,63),axis=1,ddof=1)*math.sqrt(365.25 if c["assets"][0] in ("BTC","ETH") else 252)
        alloc[63:]=np.floor(5*np.minimum(1.,.15/np.maximum(vol,1e-12))+1e-12)/5
    return weights*alloc


class Market:
    def __init__(self,p,series):
        self.p,self.series=p,series

    @lru_cache(maxsize=None)
    def grid(self,a,start,end):
        q=self.series[a]
        idx=bisect_left(q.dates,start)
        if idx==0: raise ValueError(f"Prezzo precedente assente per {a}")
        dates=self.days(start,end)
        known=float(q.prices[idx-1])
        px=[];live=[];stale=0
        for d in dates:
            new=idx<len(q.dates) and q.dates[idx]==d
            if new:
                known=float(q.prices[idx]);idx+=1
            stale=max(stale,(d-q.dates[idx-1]).days)
            px.append(known);live.append(new)
        if stale>14:raise ValueError(f"Lacuna superiore a 14 giorni: {a}/{start.year}/{end.year}")
        return px,live

    @staticmethod
    @lru_cache(maxsize=None)
    def days(start,end):
        return tuple(start+timedelta(days=i) for i in range((end-start).days+1))

    def mark(self,a,day):
        s=self.series[a]
        i=bisect_right(s.dates,day)-1
        if i<0 or (day-s.dates[i]).days>14:raise ValueError("Prezzo laggato assente")
        return float(s.prices[i])

    @lru_cache(maxsize=None)
    def target(self,assets,method,day):
        """All as-of timestamps < the order calendar day across all source clocks."""
        prior=day-DAY
        n=len(assets); k=(n+1)//2
        # Rank equal scores by identifier, independently of array arrangement.
        if method=="cross_reversal":
            rr=[self.mark(a,prior)/self.mark(a,day-timedelta(days=28))-1 for a in assets]
            low=sorted(range(n),key=lambda j:(rr[j],assets[j]))[:k]
            return tuple(1/k if j in low and rr[j]<0 else 0. for j in range(n))
        if method in ("rotation","combination"):
            score=[self.mark(a,day-timedelta(days=28))/self.mark(a,day-timedelta(days=364))-1 for a in assets]
            chosen=sorted(range(n),key=lambda j:(-score[j],assets[j]))[:k]
            if method=="rotation":
                return tuple(1/k if j in chosen else 0. for j in range(n))
        elif method=="invvol":chosen=range(n)
        else:raise ValueError(method)
        # Completed UTC Fridays; weekends of crypto never leak into other assets' prior Friday.
        fri=prior-timedelta(days=(prior.weekday()-4)%7)
        vol=[]
        for a in assets:
            marks=[self.mark(a,fri-timedelta(weeks=w)) for w in range(26,-1,-1)]
            vol.append(max(.01,float(np.std(np.diff(np.log(marks)),ddof=1)*np.sqrt(52))))
        den=sum(1/vol[j] for j in chosen)
        out=[(1/vol[j])/den if j in chosen else 0. for j in range(n)]
        if method=="combination":
            for j,a in enumerate(assets):
                s=self.series[a];i=bisect_left(s.dates,day)
                if i<100:raise ValueError("Warm-up SMA100 assente")
                if s.prices[i-1]<=np.mean(s.prices[i-100:i]):out[j]=0.
        return tuple(out)

    @lru_cache(maxsize=None)
    def basket(self,assets,method,interval,static,start,end,tariff,monthly,*,daily_curve=False):
        """All legs share one cash wallet; new buy budgets fixed before potential fills."""
        n=len(assets);p=self.p
        fee=[p["fees"][tariff][a][0]/10000 for a in assets]
        flat=[p["fees"][tariff][a][1] for a in assets]
        hold=[holding_apr(p,a,tariff)/365.25 for a in assets]
        grids=[self.grid(a,start,end) for a in assets]
        days=self.days(start,end)
        units=[0.]*n
        prices=[self.mark(a,start-DAY) for a in assets]
        sales={}; buys={}; needs=None; sales_settlement=None
        cash=10000.; fees=carry=exposure=0.;orders=0
        turnover=0.
        flows=[];navs=[]
        prev_alloc=None
        for i,d in enumerate(days):
            flow=float(monthly) if d.day==1 and d>start else 0.
            cash+=flow
            flows.append(flow)
            for j,h in enumerate(hold):
                if h and units[j]>0:
                    charge=units[j]*h;units[j]-=charge;carry+=charge*prices[j]
            if d==start or d.day==1:
                if sales or buys or needs is not None:
                    raise ValueError(f"Piano mensile precedente non completato: {d}")
                period=(d.year-start.year)*12+d.month-start.month
                if method=="passive":
                    deposit=10000. if d==start else flow
                    buys={j:v*deposit for j,v in enumerate(static) if v*deposit>flat[j]}
                elif period%interval==0:
                    weights=self.target(assets,method,d)
                    marked=[u*x for u,x in zip(units,prices)]
                    equity=cash+sum(marked)
                    delta=[w*equity-m for w,m in zip(weights,marked)]
                    sales={j:min(units[j],-v/prices[j]) for j,v in enumerate(delta) if v < -max(flat[j],1e-6)}
                    needs={j:v*(1+fee[j])+flat[j] for j,v in enumerate(delta) if v>max(flat[j],1e-6)}
                    sales_settlement=None
                    prev_alloc=weights
                elif flow and prev_alloc is not None:
                    # Deploy only this month's new cash pro rata to the last approved targets.
                    buys={j:flow*w for j,w in enumerate(prev_alloc) if flow*w>flat[j]}
            if needs is not None and not sales and (sales_settlement is None or d>sales_settlement):
                scale=min(1.,cash/sum(needs.values())) if needs else 0.
                buys={j:n*scale for j,n in needs.items() if n*scale>flat[j]}
                needs=None
            for j,(px,live) in enumerate(grids):
                prices[j]=px[i]
                if not live[i]:continue
                if j in sales:
                    q=min(units[j],sales.pop(j));gross=q*prices[j]
                    if gross>flat[j]:
                        turnover+=gross
                        cost=gross*fee[j]+flat[j];units[j]-=q;cash+=gross-cost;fees+=cost;orders+=1
                    sales_settlement=d
                if j in buys:
                    budget=buys.pop(j)
                    if budget>cash+1e-6:raise ArithmeticError("Budgets supérieur à la trésorerie")
                    gross=(min(budget,cash)-flat[j])/(1+fee[j])
                    if gross>0:
                        turnover+=gross
                        cost=gross*fee[j]+flat[j];units[j]+=gross/prices[j];cash-=gross+cost;fees+=cost;orders+=1
            marked=[u*x for u,x in zip(units,prices)]
            if cash< -1e-6 or min(units)<-1e-8:raise ArithmeticError("Leva o short inattesi")
            navs.append(cash+sum(max(0,m*(1-f)-c) for m,f,c in zip(marked,fee,flat)))
            exposure+=sum(marked)/(cash+sum(marked))
        if daily_curve:
            prior=np.r_[10000.,np.asarray(navs)[:-1]]
            index=np.cumprod(np.asarray(navs)/(prior+np.asarray(flows)))
            if daily_curve == "detail":
                reserve=cash+sum(u*p for u,p in zip(units,prices))-navs[-1]
                return dict(index=index,navs=navs,flows=flows,fees=fees,carry=carry,exposure=exposure/len(days),
                            orders=orders,reserve=reserve,turnover=turnover)
            return index
        return public_account(metrics(days,navs,flows,orders,fees,carry,exposure),start,end,monthly)

    @lru_cache(maxsize=None)
    def passive(self,assets,weights,start,end,tariff,monthly):
        if len(assets)==1:
            a=assets[0];s=self.series[a]
            raw=engine.simulate(s,np.ones(len(s.dates)),start,end,self.p["fees"][tariff][a],10000,monthly,
                                holding_apr=holding_apr(self.p,a,tariff))
            return public_account(raw,start,end,monthly)
        return self.basket(assets,"passive",1,weights,start,end,tariff,monthly)


def windows(series,assets,kind):
    start=year_starts(series,assets,kind=="basket")
    bm=year_starts(series,["GLOBAL","SP500","NASDAQ100"])
    matched=max(start,bm)
    dev=max(start,date(2019,1,1))
    result={"common":(date(2023,1,1),END),"development":(dev,date(2022,12,31)),
            "long_matched":(matched,END),"native":(start,END)}
    if matched<date(2019,1,1):
        result["pre2019_matched"]=(matched,date(2018,12,31))
    return result
