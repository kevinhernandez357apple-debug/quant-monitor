"""Conti CFD XAU/USD, in once intere, su quotazioni eseguibili comuni.

Il prezzo di ogni fill è il lato osservato. Slippage e ampliamento dello spread sono
addebiti distinti in USD. L'oro a collateralizzazione piena è rappresentato da un
saldo sintetico cash e un inventario con segno: cash + quantità × mark è l'equity.
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import math
from zoneinfo import ZoneInfo

import numpy as np

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DAY = 86400
HOUR = 3600
INITIAL = 10000.0
RISK = 0.005
MARGIN = 0.05
MAINTENANCE = MARGIN / 2
COST_NAMES = ("spread", "commission", "slippage", "spread_stress", "funding")


@dataclass(frozen=True)
class Costs:
    commission: float       # USD per oncia e lato
    slippage: float         # addebito aggiuntivo per oncia e lato
    spread_markup: float    # proporzione aggiuntiva del mezzo spread osservato
    long_rate: float        # costo positivo annuo sul nozionale USD
    short_rate: float


SCENARIOS = {
    "base": Costs(0.05, 0.05, 0.0, 0.05, 0.02),
    "adverse": Costs(0.10, 0.20, 0.5, 0.02, 0.08),
    "neutral": Costs(0.05, 0.05, 0.0, 0.0, 0.0),
    "high_funding": Costs(0.05, 0.05, 0.0, 0.08, 0.05),
}


def day_number(d):
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return (d - date(1970, 1, 1)).days


def as_date(n):
    return date(1970, 1, 1) + timedelta(days=n)


@dataclass
class Plan:
    start: int
    end: int
    bars: dict
    events: list
    month_first: set
    day_closes: dict
    calendar: dict
    first_ticks: np.ndarray
    hours: np.ndarray


def prepare(bars, start_day, end_day):
    """Giorni di flusso determinati solo dal primo tick disponibile del nuovo mese UTC."""
    start, end = day_number(start_day), day_number(end_day)
    if start > end:
        raise ValueError("Intervallo invertito")
    hours = np.asarray(bars["time"])
    a, z = np.searchsorted(hours,[start*DAY,(end+1)*DAY])
    if a >= z:
        raise ValueError("Nessuna barra nel periodo richiesto")
    fields = ("time", "first_tick_utc", "last_tick_utc", "bid_open", "ask_open", "bid_close", "ask_close")
    data = {k:np.asarray(bars[k])[a:z] for k in fields}
    hours = data["time"]
    first, last = data["first_tick_utc"], data["last_tick_utc"]
    if (any(len(v)!=len(hours) or not np.isfinite(v).all() for v in data.values())
        or np.any(hours % HOUR) or np.any(np.diff(hours)<=0)
        or np.any(first<hours) or np.any(last<first) or np.any(last>=hours+HOUR)):
        raise ValueError("Calendario e timestamp delle esecuzioni non validi")
    for pos in ("open", "close"):
        bid, ask = data["bid_"+pos],data["ask_"+pos]
        if np.any(bid<=0) or np.any(ask<bid):
            raise ValueError("Lati del prezzo non validi")
    # Ogni elemento di tipo 1 contiene un'apertura osservata e la chiusura della
    # sua H1. I rollover di calendario sono allineati a ore UTC intere.
    events = [(float(t),1,i,0.0) for i,t in enumerate(first)]
    calendar = defaultdict(set)
    days, starts = np.unique(hours//DAY,return_index=True)
    month_first = set()
    prev_month = None
    for day, idx in zip(days,starts):
        d = as_date(int(day))
        calendar[d.year].add(d)
        if prev_month!=(d.year,d.month):
            month_first.add(int(idx))
            prev_month = (d.year,d.month)
    for dn in range(int(days[0]),int(days[-1])+1):
        d = as_date(dn)
        if d.weekday()>4:
            continue
        t = datetime.combine(d,time(17),NY).timestamp()
        if first[0] < t <= last[-1]:
            prev = int(np.searchsorted(last,t,side="left"))-1
            # A l'heure entière du reset on utilise la dernière vraie clôture
            # observée avant l'instant du reset.
            if prev >= 0:
                mark = float((data["bid_close"][prev]+data["ask_close"][prev])/2)
                events.append((t,0,3 if d.weekday()==2 else 1,mark))
    events.sort(key=lambda v:(v[0],v[1]))
    # Clôture UTC de chaque date avec au moins une observation ou un financement.
    closes = {}
    for index,e in enumerate(events):
        closes[int(e[0]//DAY)] = index
    dates = {idx:as_date(dn) for dn,idx in closes.items()}
    return Plan(start,end,data,events,month_first,dates,dict(calendar),first,hours)


class Account:
    def __init__(self, costs):
        self.costs = costs
        self.cash = INITIAL
        self.qty = 0
        self.units = INITIAL
        self.contributed = INITIAL
        self.gross_pnl = 0.0
        self.cost = dict.fromkeys(COST_NAMES,0.0)
        self.last_mid = None
        self.last_bid = self.last_ask = None
        self.peak_leverage = 0.0
        self.drawdown = 0.0
        self.peak_unit_price = 1.0
        self.year_peak = 1.0
        self.year_dd = 0.0
        self.last_nav = INITIAL
        self.last_unit_price = 1.0
        self.flow_today = 0.0
        self.stop = None
        self.stop_order_at = None
        self.margin_order_at = None
        self.stop_block = 0
        self.episode_pnl = 0.0
        self.closed_net = []
        self.trades = []
        self.funding = []
        self.flows = []
        self.curve = []
        self.annual = {}
        self.year_start = None
        self.invalid_nav = False
        self.rejections = 0
        self.margin_liquidations = 0
        self.exposure_sum = 0.0
        self.net_exposure_sum = 0.0
        self.marked_days = 0
        self.turnover = 0.0
        self.trade_spread_start = 0.0

    def reserve(self):
        if not self.qty:
            return 0.0
        half = (self.last_ask - self.last_bid)/2
        return abs(self.qty)*(half*(1+self.costs.spread_markup)+self.costs.slippage+self.costs.commission)

    def nav(self):
        return self.cash + self.qty*(self.last_mid or 0) - self.reserve()

    def mark(self,bid,ask):
        mid=(bid+ask)/2
        if self.last_mid is not None:
            move=self.qty*(mid-self.last_mid)
            self.gross_pnl+=move
            self.episode_pnl+=move
        self.last_mid,self.last_bid,self.last_ask=mid,bid,ask

    def deposit(self,amount,at):
        before=self.nav()
        if before<=0:
            self.invalid_nav=True
            self.cash+=amount
            self.contributed+=amount
            self.flow_today+=amount
            self.flows.append([at,amount,before])
            return
        self.units += amount/(before/self.units)
        self.cash += amount
        self.contributed += amount
        self.flow_today += amount
        self.flows.append([at,amount,before])

    def finance(self,t,nights,mark):
        if not self.qty:
            return
        rate=self.costs.long_rate if self.qty>0 else self.costs.short_rate
        amount=abs(self.qty)*mark*rate*nights/365
        self.cash-=amount
        self.cost["funding"]+=amount
        self.episode_pnl-=amount
        if rate:
            self.funding.append([t,self.qty,mark,nights,rate,amount])

    def risk_closeout(self):
        return self.qty and self.nav() <= MAINTENANCE*abs(self.qty)*self.last_mid

    def desired(self,weight,style,stop_distance):
        current=self.qty
        c=self.costs
        mid=self.last_mid
        half=(self.last_ask-self.last_bid)/2
        friction=half*(1+c.spread_markup)+c.commission+c.slippage
        nav=self.nav()
        if nav<=0:
            return 0
        if style=="new_cash":
            if weight<=0:
                return current
            if current<0:
                raise ValueError("new_cash richiede un conto long/flat")
            # Spend from the residual cash account; financing can exhaust it.
            desired=current+math.floor(max(0,self.cash)/(mid+friction))
        else:
            desired=math.trunc(weight*nav/mid)
        if self.stop is not None and desired*current>0 and abs(desired)>abs(current):
            current_distance=abs(mid-self.stop)
            limit=math.floor(RISK*nav/(current_distance+2*friction))
            desired=(1 if desired>0 else -1)*min(abs(desired),max(abs(current),limit))
        if stop_distance is not None and desired:
            limit=math.floor(RISK*nav/(stop_distance+2*friction))
            desired=(1 if desired>0 else -1)*min(abs(desired),limit)
        # Leverage checked on post-order liquidatable NAV. Risk-reducing orders may
        # leave an already overweight position; cash-only mandates never force sales.
        if desired and (desired*current<0 or abs(desired)>abs(current)):
            sign=1 if desired>0 else -1
            prior=max(0,sign*current)
            # A same-side reduction to zero is already included in current NAV.
            # Each additional same-side ounce uses two half-spreads plus round-trip fees.
            max_units=math.floor((nav+2*prior*friction)/(mid+2*friction))
            desired=sign*max(prior,min(abs(desired),max_units))
        return desired

    def execute(self,target,t,decision,reason,distance=None):
        change=target-self.qty
        if not change:
            return
        old=self.qty
        fill=self.last_ask if change>0 else self.last_bid
        size=abs(change)
        spread=size*(self.last_ask-self.last_bid)/2
        fee=size*self.costs.commission
        slip=size*self.costs.slippage
        extra=spread*self.costs.spread_markup
        fees=fee+slip+extra
        self.cash-=change*fill+fees
        for name,cost in (("spread",spread),("commission",fee),("slippage",slip),("spread_stress",extra)):
            self.cost[name]+=cost
        # At a reversal, split friction between the outgoing and incoming episodes.
        incurred=spread+fees
        if old and old*target<=0:
            closed_share=abs(old)/size
            self.closed_net.append(self.episode_pnl-incurred*closed_share)
            self.episode_pnl=-incurred*(1-closed_share)
            self.stop=None
        else:
            self.episode_pnl-=incurred
        self.qty=target
        if target and distance is not None and (not old or old*target<0):
            self.stop=fill-(1 if target>0 else -1)*distance
        self.turnover+=size*self.last_mid
        nav=self.nav()
        if target and (old*target<0 or abs(target)>abs(old)) and nav>0:
            lev=abs(target)*self.last_mid/nav
            if lev>1+1e-9:
                raise ArithmeticError("Superato limite 1x all'ingresso")
            self.peak_leverage=max(self.peak_leverage,lev)
        self.trades.append(dict(decision_time=decision,fill_time=t,qty=change,position=target,
                                bid=self.last_bid,ask=self.last_ask,fill=fill,
                                commission=fee,slippage=slip,spread=spread,spread_stress=extra,
                                reason=reason,nav=nav))

    def start_year(self,year):
        self.year_start=dict(year=year,nav=self.last_nav,unit=self.last_unit_price,
                             contributed=self.contributed,gross=self.gross_pnl,reserve=self.reserve(),
                             costs=self.cost.copy(),orders=len(self.trades),turnover=self.turnover,
                             exposure=self.exposure_sum,net_exposure=self.net_exposure_sum,days=self.marked_days, elapsed=self.elapsed,
                             gross_seconds=self.gross_seconds,signed_seconds=self.signed_seconds)
        self.year_peak=self.last_unit_price
        self.year_dd=0.0

    def day_end(self,day):
        nav=self.nav()
        unit=nav/self.units
        self.invalid_nav |= unit<=0
        self.peak_unit_price=max(self.peak_unit_price,unit)
        self.year_peak=max(self.year_peak,unit)
        self.drawdown=max(self.drawdown,1-unit/self.peak_unit_price)
        self.year_dd=max(self.year_dd,1-unit/self.year_peak) if self.year_peak>0 else 1
        self.curve.append([day.isoformat(),nav,self.flow_today,unit])
        exposure=self.qty*self.last_mid/nav if self.last_mid and nav>0 else 0.
        self.exposure_sum+=abs(exposure)
        self.net_exposure_sum+=exposure
        self.marked_days+=1
        self.flow_today=0.0
        self.last_nav,self.last_unit_price=nav,unit

    def end_year(self):
        s=self.year_start
        flow=self.contributed-s["contributed"]
        costs={k:v-s["costs"][k] for k,v in self.cost.items()}
        y=str(s["year"])
        days=self.marked_days-s["days"]
        self.annual[y]=dict(start_nav=s["nav"],end_nav=self.last_nav,flows=flow,
             profit=self.last_nav-s["nav"]-flow, twr=self.last_unit_price/s["unit"]-1 if s["unit"]>0 else None,
             drawdown=self.year_dd,average_close_exposure=(self.exposure_sum-s["exposure"])/days if days else None,
             exposure=(self.gross_seconds-s["gross_seconds"])/(self.elapsed-s["elapsed"]) if self.elapsed>s["elapsed"] else None,
             net_exposure=(self.signed_seconds-s["signed_seconds"])/(self.elapsed-s["elapsed"]) if self.elapsed>s["elapsed"] else None,
             executions=len(self.trades)-s["orders"],turnover=self.turnover-s["turnover"],
             gross_market_pnl=self.gross_pnl-s["gross"],costs=costs,
             liquidation_reserve_change=self.reserve()-s["reserve"])

    def summary(self):
        reserve=self.reserve()
        net=self.last_nav-self.contributed
        check=self.gross_pnl-sum(self.cost.values())-reserve-net
        if abs(check)>max(2e-6,1e-10*self.contributed):
            raise ArithmeticError(f"Attribuzione USD non riconciliata: {check}")
        wins=[v for v in self.closed_net if v>0]
        losses=[-v for v in self.closed_net if v<0]
        total_time=getattr(self,"elapsed",0.)
        return dict(final=self.last_nav,contributed=self.contributed,profit=net,
            twr=self.last_unit_price-1,drawdown=self.drawdown,executions=len(self.trades),
            closed_trades=len(self.closed_net),win_rate=len(wins)/len(self.closed_net) if self.closed_net else None,
            profit_factor=sum(wins)/sum(losses) if losses else None,
            top5_share_of_closed_winners=sum(sorted(wins,reverse=True)[:5])/sum(wins) if wins else None,
            gross_market_pnl=self.gross_pnl,costs=self.cost,liquidation_reserve=reserve,
            position_oz=self.qty,residual_cash=self.cash,turnover=self.turnover,
            peak_entry_exposure=self.peak_leverage,
            exposure=self.gross_seconds/total_time if total_time else 0,
            net_exposure=self.signed_seconds/total_time if total_time else 0,
            average_close_exposure=self.exposure_sum/self.marked_days if self.marked_days else 0,
            margin_closeouts=self.margin_liquidations,rejections=self.rejections,invalid_nav=self.invalid_nav,
            attribution_error=check)

    def accrue(self,t):
        """Gross and net time-weighted exposures between observed events, including weekends."""
        if self.last_clock is not None:
            dt=t-self.last_clock
            if dt<0:
                raise ValueError("Eventi quotazione/funding fuori sequenza")
            nav=self.nav()
            gross=self.qty*(self.last_mid or 0)/nav if nav>0 else 0
            self.elapsed+=dt
            self.gross_seconds+=abs(gross)*dt
            self.signed_seconds+=gross*dt
        self.last_clock=t


def _assign_orders(plan,orders):
    """Resolve the next observed open strictly after the information timestamp."""
    result={}
    rejected=0
    for hour,sig in sorted(orders.items()):
        if not plan.start*DAY<=hour<(plan.end+1)*DAY:
            continue
        decision=float(sig.get("decision_time",hour))
        weight=float(sig["target"])
        style=sig.get("style","target")
        distance=sig.get("stop_distance")
        if not math.isfinite(decision) or not math.isfinite(weight) or abs(weight)>1+1e-12:
            raise ValueError("Istante o esposizione richiesti non validi")
        if style not in ("target","new_cash"):
            raise ValueError(f"Stile ordine sconosciuto: {style}")
        if distance is not None and not (math.isfinite(distance) and distance>0):
            raise ValueError("Distanza dello stop non valida")
        idx=max(bisect_left(plan.hours,hour),bisect_right(plan.first_ticks,decision))
        if idx==len(plan.hours) or (sig.get("valid_until") is not None and plan.first_ticks[idx]>sig["valid_until"]):
            rejected+=1
            continue
        if idx in result:
            rejected+=1  # superseded unfilled order
        result[idx]=(decision,weight,style,distance)
    return result,rejected


def _account(plan,orders,monthly,costs,is_pac,*,rebalance_band=0.0,account_factory=Account):
    if not 0 <= rebalance_band < 1:
        raise ValueError("Banda di ribilanciamento fuori intervallo")
    acc=account_factory(costs)
    acc.elapsed=acc.gross_seconds=acc.signed_seconds=0.0
    acc.last_clock=None
    arr=plan.bars
    # Convert numpy scalars to regular python numbers once per prepared account:
    # no fixed point approximation, instrument data already verified by prepare.
    bo,ao,bc,ac = (arr[k] for k in ("bid_open","ask_open","bid_close","ask_close"))
    ticks,hours=arr["last_tick_utc"],plan.hours
    scheduled,acc.rejections=_assign_orders(plan,orders)
    year=None
    for n,(t,kind,i,mark) in enumerate(plan.events):
        day=int(t//DAY)
        # A first observation after New Year may arrive after a weekend. Split the
        # time exposure at midnight so neither year acquires the other's hours.
        if year is None or day>=year_limit:
            if year is not None:
                acc.accrue(year_limit*DAY)
                acc.end_year()
            year=as_date(day).year
            year_limit=day_number(date(year+1,1,1))
            acc.start_year(year)
        if kind==0:
            acc.accrue(t)
            acc.finance(t,i,mark)
        else:
            acc.accrue(t)
            acc.mark(float(bo[i]),float(ao[i]))
            monthly_open=i in plan.month_first
            if monthly_open and i!=0 and monthly:
                acc.deposit(monthly,t)
            if acc.margin_order_at is not None or acc.risk_closeout():
                acc.execute(0,t,acc.margin_order_at if acc.margin_order_at is not None else t,"margin")
                acc.margin_order_at=None
                acc.margin_liquidations+=1
                acc.stop_order_at=None
            elif acc.stop_order_at is not None:
                if t>acc.stop_order_at:
                    acc.stop_block=(1 if acc.qty>0 else -1) if acc.qty else 0
                    acc.execute(0,t,acc.stop_order_at,"stop_close_H1")
                    acc.stop_order_at=None
            elif is_pac:
                if monthly_open and (monthly>0 or i==0):
                    target=acc.desired(1,"new_cash",None)
                    acc.execute(target,t,None,"PAC_iniziale" if i==0 else "PAC_versamento")
            elif i in scheduled:
                when,weight,style,distance=scheduled[i]
                direction=(weight>0)-(weight<0)
                if not acc.stop_block or acc.stop_block!=direction:
                    acc.stop_block=0
                    if not acc.invalid_nav:
                        target=acc.desired(weight,style,distance)
                        if rebalance_band and acc.nav()>0 and style=="target" and distance is None and acc.stop is None:
                            actual=acc.qty*acc.last_mid/acc.nav()
                            if abs(actual)<=1 and abs(actual-weight)<=rebalance_band:
                                target=acc.qty
                        acc.execute(target,t,when,style,distance)
            acc.accrue(float(ticks[i]))
            acc.mark(float(bc[i]),float(ac[i]))
            if acc.risk_closeout():
                acc.margin_order_at=float(ticks[i])
            if acc.stop is not None and acc.stop_order_at is None:
                # Close-confirmed protective order. No intrabar price/path is presumed.
                triggered=(acc.qty>0 and acc.last_bid<=acc.stop) or (acc.qty<0 and acc.last_ask>=acc.stop)
                if triggered:
                    acc.stop_order_at=float(hours[i]+HOUR)
        if n in plan.day_closes:
            acc.day_end(plan.day_closes[n])
    acc.end_year()
    return dict(summary=acc.summary(),annual=acc.annual,curve=acc.curve,trades=acc.trades,
                funding=acc.funding,flows=acc.flows,last_quote=[acc.last_bid,acc.last_ask])


def coverage(plan,year):
    seen=plan.calendar.get(year,set())
    weekdays=[d for d in seen if d.weekday()<5]
    by_month=[sum(d.month==m for d in weekdays) for m in range(1,13)]
    return bool(len(weekdays)>=220 and min(by_month)>=12)


def comparison(strategy,pac,full_years,eligible,max_drawdown=0.35,monthly=500):
    """Winning is conjunction over required years; a tie counts as a loss."""
    expected=set(int(y) for y in full_years)
    if isinstance(eligible,dict):
        eligible={int(k) for k,v in eligible.items() if v}
    else:
        eligible=set(eligible)
    keys=sorted(expected|{int(y) for y in strategy["annual"]}|{int(y) for y in pac["annual"]})
    annual=[]
    won,lost,missing=[],[],[]
    deltas=[]
    for y in keys:
        a,b=strategy["annual"].get(str(y)),pac["annual"].get(str(y))
        sa=a.get("twr") if a else None
        pa=b.get("twr") if b else None
        gap=100*(sa-pa) if pa is not None and sa is not None else None
        complete=y in expected and y in eligible and gap is not None
        if y in expected:
            if not complete:
                missing.append(y)
            else:
                deltas.append(gap)
                (won if gap>1e-9 else lost).append(y)
        annual.append(dict(year=y,complete=complete,required=y in expected,strategy_twr=sa,pac_twr=pa,
                           excess_pp=gap,strategy=a,pac=b))
    x,p=strategy["summary"],pac["summary"]
    end_delta=x["final"]-p["final"]
    risk=(not x["invalid_nav"] and x["drawdown"]<=max_drawdown and x["peak_entry_exposure"]<=1+1e-9
          and x["margin_closeouts"]==0)
    return dict(annual=annual,years_won=won,years_lost=lost,years_missing=missing,
                worst_excess_pp=min(deltas) if deltas else None,end_delta_usd=end_delta,risk_pass=risk,
                passed=bool(expected) and not lost and not missing and risk and (not monthly or end_delta>1e-7),
                funding_savings=p["costs"]["funding"]-x["costs"]["funding"],
                delta_ex_funding_bookkeeping=end_delta-(p["costs"]["funding"]-x["costs"]["funding"]))


def audit_account(account,plan,scenario):
    """Recompute closing collateral, fees, funding and marked NAV from the order ledger."""
    c=SCENARIOS[scenario]
    ledger=account["trades"]
    fees=dict.fromkeys(COST_NAMES,0.)
    cash=INITIAL+sum(x[1] for x in account["flows"])
    qty=0
    times=[]
    positions=[]
    for r in ledger:
        n=r["qty"]
        side=r["ask"] if n>0 else r["bid"]
        if r["fill"]!=side or n==0 or (r["decision_time"] is not None and
             r["reason"]!="margin" and r["decision_time"]>=r["fill_time"]):
            raise ArithmeticError("Fill non osservabile o non causale")
        if times and r["fill_time"]<times[-1]:
            raise ArithmeticError("Cronologia fill fuori ordine")
        size=abs(n)
        spread=size*(r["ask"]-r["bid"])/2
        fees["spread"]+=spread
        fees["commission"]+=size*c.commission
        fees["slippage"]+=size*c.slippage
        fees["spread_stress"]+=spread*c.spread_markup
        cash-=n*side+size*(c.commission+c.slippage)+spread*c.spread_markup
        qty+=n
        if qty!=r["position"]:
            raise ArithmeticError("Inventario non riconciliato")
        times.append(r["fill_time"])
        positions.append(qty)
    actual={x[0]:x for x in account["funding"]}
    if len(actual)!=len(account["funding"]):
        raise ArithmeticError("Rollover duplicato")
    checked=0
    if times and (c.long_rate or c.short_rate):
        dates=[as_date(int(t//DAY)) for t in (plan.first_ticks[0],plan.bars["last_tick_utc"][-1])]
        day=dates[0]
        while day<=dates[1]:
            t=datetime.combine(day,time(17),NY).timestamp()
            i=bisect_left(times,t)-1
            held=positions[i] if i>=0 else 0
            if day.weekday()<5 and held and plan.first_ticks[0]<t<=plan.bars["last_tick_utc"][-1]:
                # Strictly preceding paired quote; financing is applied before any fill
                # timestamped at exactly the daily cut-off.
                j=bisect_left(plan.bars["last_tick_utc"],t)-1
                mark=(float(plan.bars["bid_close"][j])+float(plan.bars["ask_close"][j]))/2
                nights=3 if day.weekday()==2 else 1
                rate=c.long_rate if held>0 else c.short_rate
                amount=abs(held)*mark*rate*nights/365
                row=actual.get(t)
                if rate:
                    if row is None or not all(math.isclose(a,b,abs_tol=1e-9) for a,b in
                            zip(row[1:],(held,mark,nights,rate,amount),strict=True)):
                        raise ArithmeticError("Finanziamento non riconciliato")
                    checked+=1
                fees["funding"]+=amount
            day+=timedelta(days=1)
    if checked!=len(actual):
        raise ArithmeticError("Rollover inatteso")
    cash-=fees["funding"]
    bid,ask=account["last_quote"]
    mark=bid if qty>=0 else ask
    final=cash+qty*mark-abs(qty)*(c.commission+c.slippage+c.spread_markup*(ask-bid)/2)
    s=account["summary"]
    if (qty!=s["position_oz"] or not math.isclose(final,s["final"],abs_tol=2e-6,rel_tol=1e-12)
        or any(not math.isclose(v,s["costs"][k],abs_tol=1e-7,rel_tol=1e-12) for k,v in fees.items())):
        raise ArithmeticError("Saldo o attriti non riconciliati")
    for a in account["annual"].values():
        expected=a["gross_market_pnl"]-sum(a["costs"].values())-a["liquidation_reserve_change"]
        if not math.isclose(a["profit"],expected,abs_tol=2e-6,rel_tol=1e-12):
            raise ArithmeticError("Attribuzione annuale non riconciliata")
    return dict(reconciled_nav=final,nav_difference=final-s["final"],checked_resets=checked,
                checked_fills=len(ledger),ending_oz=qty)


def evaluate(bars,orders,start_day,end_day,full_years,monthly=500,scenario="base",max_drawdown=.35,plan=None,rebalance_band=0.0):
    """Una simulazione paired (strategia + PAC). Identica griglia, costi, flussi e NAV."""
    if monthly<0 or not math.isfinite(monthly):
        raise ValueError("Versamento mensile non valido")
    costs=SCENARIOS[scenario]
    if plan is None:
        plan=prepare(bars,start_day,end_day)
    elif (day_number(start_day),day_number(end_day))!=(plan.start,plan.end):
        raise ValueError("Date del piano non corrispondenti")
    if not hasattr(plan,"pac_cache"):
        plan.pac_cache={}
    key=(monthly,scenario)
    if key not in plan.pac_cache:
        plan.pac_cache[key]=_account(plan,{},monthly,costs,True)
        plan.pac_cache[key]["audit"]=audit_account(plan.pac_cache[key],plan,scenario)
    pac=plan.pac_cache[key]
    active=_account(plan,orders,monthly,costs,False,rebalance_band=rebalance_band)
    active["audit"]=audit_account(active,plan,scenario)
    if [(r[0],r[1]) for r in active["flows"]]!=[(r[0],r[1]) for r in pac["flows"]]:
        raise ArithmeticError("Flussi asincroni")
    eligible={year for year in full_years if coverage(plan,int(year))}
    result=comparison(active,pac,full_years,eligible,max_drawdown,monthly)
    return dict(strategy=active,pac=pac,comparison=result,scenario=scenario,monthly=monthly)
