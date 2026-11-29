"""Read-only retrospective replay over receipts from the existing minute collector, after freeze."""
from bisect import bisect_right
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime,timezone
from decimal import Decimal, ROUND_DOWN
import hashlib
import json
from pathlib import Path
import sqlite3
import zlib

from lean.ciclo08.crypto_data import ROOT, store
from lean.ciclo08.forward import STORE as MONITOR

OUT = ROOT/'risultati/CICLO-09/PULL60-FORWARD'
PRIVATE = MONITOR.parent.parent/'ciclo09/shadow'
CONTRACT = ROOT/'risultati/CICLO-09/sede-italia.json'
TIERS = ROOT/'risultati/CICLO-07/PROSPETTICO/protocollo-fasce.json'
D = Decimal
ZERO = D(0)
UTC = timezone.utc


def epoch(date_string):
    return int(datetime.fromisoformat(date_string).replace(tzinfo=UTC).timestamp())//60


@dataclass
class Account:
    capital: int
    cost: str
    rule: str
    contract: dict
    tiers: list
    cash: Decimal = field(init=False)
    quantity: Decimal = ZERO
    basis: Decimal = ZERO
    realized: Decimal = ZERO
    fee_paid: Decimal = ZERO
    turnover: Decimal = ZERO
    opened: float|None = None
    due_buy: int|None = None
    cycles: int = 0
    missed: int = 0
    last_bid: Decimal|None = None
    bid_size: Decimal = ZERO
    closed_pnl: Decimal = ZERO
    cycle_pnl: Decimal = ZERO
    daily: list = field(default_factory=list)
    day_cost: Decimal = ZERO
    day_peak: Decimal = ZERO
    day_minutes: int = 0
    fills: list = field(default_factory=list)

    def __post_init__(self):
        self.cash=D(self.capital)
        self.stress=self.cost=='stress'
        self.lag=2 if self.stress else 1
        self.cap=D('.02' if self.stress else '.10')
        self.slip=D('.0004' if self.stress else '.0001')
        self.minimum=D(self.contract['ordermin'])
        self.quote_min=D(self.contract['costmin'])
        self.step=D(1).scaleb(-self.contract['lot_decimals'])

    def rate(self):
        if self.stress:return D('.008')
        i=bisect_right([D(str(t[0])) for t in self.tiers],self.turnover)-1
        return D(str(self.tiers[i][1]))

    def tradable(self,qty,price):
        return qty>=self.minimum and qty*price>=self.quote_min

    def target(self,slot,closing,signal):
        if self.rule=='PULL60' and signal and self.opened is None and slot+183<closing:
            self.due_buy=slot+self.lag

    def apply(self,slot,first,observed):
        buy=self.due_buy==slot
        if buy:self.due_buy=None
        if observed is None:
            self.missed+=int(buy)
            return
        received,book=observed
        bid,bq=(D(str(x)) for x in book['bids'][0][:2])
        ask,aq=(D(str(x)) for x in book['asks'][0][:2])
        self.last_bid=bid
        self.bid_size=bq
        fee=self.rate()
        sell=(self.rule=='PULL60' and self.opened is not None and
              received>=self.opened+10800+(60 if self.stress else 0))
        if self.rule=='PAC':buy=slot>=first+self.lag and self.cash>=self.quote_min
        if sell:buy=False
        if not (buy or sell):return
        px=ask*(1+self.slip) if buy else bid*(1-self.slip)
        available=self.cash/(px*(1+fee)) if buy else self.quantity
        qty=min(available,self.cap*(aq if buy else bq)).quantize(self.step,rounding=ROUND_DOWN)
        if not self.tradable(qty,px):
            if buy and self.rule=='PULL60':self.missed+=1
            return
        gross=qty*px
        charge=gross*fee
        if buy:
            if self.opened is None:self.opened=received
            self.quantity+=qty
            self.cash-=gross+charge
            self.basis+=gross+charge
        else:
            released=self.basis*qty/self.quantity
            self.quantity-=qty
            self.basis-=released
            self.realized+=gross-charge-released
            self.cycle_pnl+=gross-charge-released
            self.cash+=gross-charge
            if not self.tradable(self.quantity,bid):
                self.opened=None
                self.cycles+=1
                self.closed_pnl+=self.cycle_pnl
                self.cycle_pnl=ZERO
        self.fee_paid+=charge
        self.turnover+=gross
        self.fills.append([slot,received,'buy' if buy else 'sell',float(qty),float(px),float(charge)])

    def nav(self):
        if self.last_bid is None or not self.tradable(self.quantity,self.last_bid):return self.cash
        return self.cash+self.quantity*self.last_bid*(1-self.slip)*(1-self.rate())

    def mark_minute(self,slot,last):
        self.day_cost+=self.basis
        self.day_peak=max(self.day_peak,self.basis)
        self.day_minutes+=1
        if (slot+1)%1440 and slot!=last:return
        nav=self.nav()
        self.daily.append(dict(utc_date=datetime.fromtimestamp(slot*60,UTC).date().isoformat(),
                               complete_day=self.day_minutes==1440,minutes=self.day_minutes,
                               nav=float(nav),cash=float(self.cash),realized_sales_to_date=float(self.realized),
                               closed_net_to_date=float(self.closed_pnl),closed_to_date=self.cycles,
                               mean_invested_at_minute_end_usd=float(self.day_cost/self.day_minutes),
                               peak_invested_at_minute_end_usd=float(self.day_peak)))
        self.day_cost=ZERO
        self.day_peak=ZERO
        self.day_minutes=0

    def summary(self):
        qty=min(self.quantity,self.bid_size*self.cap).quantize(self.step,rounding=ROUND_DOWN)
        immediate=(qty*self.last_bid*(1-self.slip)*(1-self.rate())
                   if self.last_bid and self.tradable(qty,self.last_bid*(1-self.slip)) else ZERO)
        return dict(initial=self.capital,cost=self.cost,rule=self.rule,final_mark_usd=float(self.nav()),
                    realized_sales_usd=float(self.realized),completed_cycle_pnl_usd=float(self.closed_pnl),
                    terminal_liquidatable_at_last_displayed_bbo_usd=float(immediate),daily=self.daily,cash_available=float(self.cash),
                    inventory_cost_usd=float(self.basis),inventory_qty=float(self.quantity),fees=float(self.fee_paid),
                    reserved_open_and_dust_usd=float(self.nav()-self.capital-self.realized),closed=self.cycles,
                    orders=len(self.fills),missed_entries=self.missed)


def pull(mids,slot):
    times=[slot-60*i for i in range(8)]
    if not all(t in mids for t in times):return None
    return mids[times[1]]>mids[times[7]] and mids[slot]<mids[times[1]]


def collect(cutoff=None):
    version=json.loads((OUT/'versione.json').read_bytes())
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=version['code_sha256']:
        raise ValueError('Paper observer version differs from the frozen one')
    if hashlib.sha256((OUT/'protocollo.json').read_bytes()).hexdigest()!=version['spec_sha256']:
        raise ValueError('Paper protocol differs from the frozen one')
    spec=json.loads((OUT/'protocollo.json').read_bytes())
    for file,key in [(TIERS,'base_prior_sha256'),(CONTRACT,'contract_sha256')]:
        if hashlib.sha256(file.read_bytes()).hexdigest()!=spec[key]:raise ValueError('Frozen terms changed')
    freeze=datetime.fromisoformat(spec['preregistered_utc']).timestamp()
    terms=json.loads(CONTRACT.read_bytes())['market']
    tiers=json.loads(TIERS.read_bytes())['spot_taker_tiers']
    now=int(datetime.now(UTC).timestamp())//60
    cutoff=min(now,now if cutoff is None else cutoff) # Only complete elapsed minutes.
    session=(MONITOR/'l2.sqlite3').as_uri()+'?mode=ro'
    rows=[]
    traces={}
    with closing(sqlite3.connect(session,uri=True)) as db:
        db.execute('BEGIN')
        for symbol,term in [('ETH','XETHZUSD'),('BTC','XXBTZUSD')]:
            books={}; mids={}
            q='select slot,received,book from sampling where asset=? and accepted=1 and slot<? and received>? order by slot'
            for t,received,blob in db.execute(q,(symbol,cutoff,freeze)):
                book=json.loads(zlib.decompress(blob)); books[t]=(received,{s:[book[s][0]] for s in ('bids','asks')})
                if t%60==0:mids[t]=(D(book['bids'][0][0])+D(book['asks'][0][0]))/2
            for start,end in spec['periods_utc_exclusive']:
                left,right=epoch(start),epoch(end)
                last=min(cutoff,right)
                elapsed=max(0,last-left)
                wallets=[Account(cap,condition,rule,terms[term],tiers)
                         for cap in spec['capital'] for condition in ['base','stress'] for rule in ['PULL60','PAC']]
                signal_count=missing_hours=0
                for t in range(left,last):
                    if t%60==0:
                        signal=pull(mids,t);missing_hours+=int(signal is None);signal_count+=int(bool(signal))
                        for w in wallets:w.target(t,right,signal)
                    for w in wallets:
                        w.apply(t,left,books.get(t))
                        w.mark_minute(t,last-1)
                accepted=sum(left<=k<last for k in books)
                records=[w.summary() for w in wallets] if elapsed else []
                for w in wallets:
                    key='|'.join(map(str,(symbol,start,w.rule,w.capital,w.cost)))
                    traces[key]=w.fills
                rows.append(dict(symbol=symbol,start=start,end_exclusive=end,elapsed_minutes=elapsed,
                    warm_hour_boundaries_since_freeze=sum(t<left for t in mids),usable=accepted,
                    complete=last==right,coverage=accepted/elapsed if elapsed else None,signals=signal_count,
                    unavailable_hour_decisions=missing_hours,coverage_gate=bool(last==right and accepted>=.98*elapsed and not missing_hours),
                    wallets=records))
    PRIVATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    store(PRIVATE/'fills.json.gz',traces)
    receipt=dict(asof=datetime.fromtimestamp(cutoff*60,UTC).isoformat(),freeze=spec['preregistered_utc'],
                 spec_sha256=hashlib.sha256((OUT/'protocollo.json').read_bytes()).hexdigest(),windows=rows,
                 source='Existing A08 SQLite, read-only. Zero trading endpoints or new collectors.')
    store(PRIVATE/'receipt.json',receipt)
    return receipt


if __name__=='__main__':
    print(json.dumps(collect(),separators=(',',':')))
