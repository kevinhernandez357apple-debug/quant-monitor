"""Replica dei segnali ETH MULTI-01 su chiusure di scambi ETH/USD di Kraken."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, deque
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from lean.multiasset.engine import Series, load_series, simulate, targets
from .kraken_data import ROOT, acquire

DAY = timedelta(days=1)
D = Decimal
RULES = ("ETH-ema_cross-1","M15-turnover-ETH-ema_cross-1")
THRESHOLDS = (0,2500,10000,25000,50000,100000,250000,500000,1000000,2500000,
              5000000,10000000,50000000,100000000,250000000,400000000,500000000)
TAKER_BPS = (80,60,38,35,30,25,22,20,18,15,12,10,9,8,7,6,5)
FROZEN = "3386c7aae4423a8ade2abb0ae9af8897d8a9eb04282198e0f409592ad282ea85"


def write(p, doc):
    value=(json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
    if p.exists() and p.read_bytes()!=value:
        raise ValueError(f"Documento già presente con valori diversi: {p.name}")
    if not p.exists():
        p.write_bytes(value)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_kraken(root):
    archive={}
    with (root/"ETHUSD_1440.csv").open() as src:
        for t,o,h,l,c,v,n in csv.reader(src):
            ts=int(t)
            day=datetime.fromtimestamp(ts,timezone.utc).date()
            if day in archive or ts%86400 or not D(0)<D(l)<=min(D(o),D(c))<=max(D(o),D(c))<=D(h) or D(v)<=0 or int(n)<=0:
                raise ValueError("OHLC giornaliero non valido")
            archive[day]=(D(o),D(h),D(l),D(c),int(n))
    last_archive=max(archive)
    info=json.loads((root/"recent.json").read_bytes())
    if info["error"]:
        raise ValueError(info["error"])
    now=datetime.fromisoformat(json.loads((root/"receipt.json").read_bytes())["utc"]).date()
    common=[]
    close_diffs, count_diffs, additions=0,0,0
    for stamp,o,h,l,c,_,v,n in info["result"]["XETHZUSD"]:
        d=datetime.fromtimestamp(stamp,timezone.utc).date()
        if d>=now:
            continue
        if stamp%86400 or int(n)<=0 or D(v)<=0:
            raise ValueError("Intervallo REST non valido")
        if d in archive:
            common.append(d)
            close_diffs+=archive[d][3]!=D(c)
            count_diffs+=archive[d][4]!=int(n)
        elif d>last_archive:
            archive[d]=(D(o),D(h),D(l),D(c),int(n))
            additions+=1
    if len(common)<30 or close_diffs or count_diffs:
        raise ValueError("Le quotazioni chiuse dei due canali Kraken non si riconciliano")
    days=sorted(archive)
    native=Series(days,np.array([float(archive[d][3]) for d in days]))
    dates={date(y,m,15) for y in (2018,2020,2023,2025) for m in (1,9)}
    samples={d:[] for d in dates}
    with (root/"ETHUSD_60.csv").open() as fp:
        for t,o,h,l,c,v,n in csv.reader(fp):
            day=datetime.fromtimestamp(int(t),timezone.utc).date()
            if day in samples:
                samples[day].append((int(t),D(o),D(h),D(l),D(c),int(n)))
    hourly=[]
    for day,rows in sorted(samples.items()):
        rows.sort()
        aggregate=(rows[0][1],max(r[2] for r in rows),min(r[3] for r in rows),rows[-1][4],sum(r[5] for r in rows))
        if aggregate!=archive[day]:
            raise ValueError(f"Aggregazione H1 diversa dal D1: {day}")
        hourly.append({"utc_date":str(day),"hours":len(rows),"four_prices_and_trades_equal":True})
    gaps=[str(d+DAY*i) for d,n in zip(days,days[1:]) for i in range(1,(n-d).days)]
    return native,{"from":str(days[0]),"archive_until":str(last_archive),"through":str(days[-1]),"observations":len(days),
                   "dates_without_exchange_trades":gaps,"closed_rest_overlap_days":len(common),
                   "closed_rest_close_differences":close_diffs,"closed_rest_trade_differences":count_diffs,
                   "additional_rest_days":additions,"hourly_to_daily":hourly}


def xirr(start,end,initial,flow,cash_out):
    """Tasso effettivo annuo ACT/365. Apporti a inizio giornata, valore terminale a fine giornata."""
    payments=[(start,-float(initial))]
    if flow:
        for y in range(start.year,end.year+1):
            for m in range(1,13):
                d=date(y,m,1)
                if start<d<=end:
                    payments.append((d,-float(flow)))
    terminal=end+DAY
    def fv(log_rate):
        return sum(v*math.exp(log_rate*(terminal-d).days/365.) for d,v in payments)+cash_out
    if cash_out<=0:
        raise ValueError("Liquidazione XIRR non positiva")
    lo,hi=-1.,1.
    while fv(lo)<0:
        lo*=2
    while fv(hi)>0:
        hi*=2
    for _ in range(80):
        mid=(lo+hi)/2
        if fv(mid)>0:
            lo=mid
        else:
            hi=mid
    return math.expm1((hi+lo)/2)


def enrich(account,start,end,flow):
    account=dict(account)
    account["xirr"]=xirr(start,end,10000,flow,account["end_nav"])
    opening=10000
    years={}
    for y in range(start.year,end.year+1):
        a=max(start,date(y,1,1)); b=min(end,date(y,12,31))
        end_nav=account["monthly_nav"][b.isoformat()]
        jan=flow if a>start else 0
        years[str(y)]={"start_nav_before_flow":opening,"end_nav":end_nav,
                       "twr":account["years"][str(y)],"xirr":xirr(a,b,opening+jan,flow,end_nav),
                       "complete":a==date(y,1,1) and b==date(y,12,31)}
        opening=end_nav
    account["annual"]=years
    return {k:v for k,v in account.items() if k not in {"monthly_nav","years","sharpe"}}


class Wallet:
    def __init__(self, pair):
        self.cash=D(10000)
        self.qty=D(0)
        self.pair=pair
        self.tick=D(pair["tick_size"])
        self.lot=D(1).scaleb(-pair["lot_decimals"])
        self.history=deque()
        self.orders=0
        self.fees=D(0)
        self.execution_drag=D(0)
        self.minimum_rejects=0
        self.rates=Counter()

    def terms(self, d, price, model, buy):
        # Orders use the volume of completed orders strictly earlier than this fill.
        while self.history and self.history[0][0]<=d-timedelta(days=30):
            self.history.popleft()
        rate=80
        if model=="rolling":
            volume=sum((v for _,v in self.history),D(0))
            rate=TAKER_BPS[bisect_right(THRESHOLDS,volume)-1]
        slip=D(45 if model=="stress" else 5)/10000
        side=price*(1+slip if buy else 1-slip)
        side=(side/self.tick).to_integral_value(rounding=ROUND_CEILING if buy else ROUND_FLOOR)*self.tick
        return side,D(rate)/10000

    def eligible(self,qty,notional):
        return qty>=D(self.pair["ordermin"]) and notional>=D(self.pair["costmin"])

    def fill(self,d,price,weight,model):
        buy=bool(weight)
        side,rate=self.terms(d,price,model,buy)
        quantity=(self.cash/(side*(1+rate)) if buy else self.qty).quantize(self.lot,rounding=ROUND_FLOOR)
        notional=side*quantity
        if not self.eligible(quantity,notional):
            if quantity>0:
                self.minimum_rejects+=1
            return
        commission=notional*rate
        if buy:
            self.cash-=notional+commission
            self.qty+=quantity
        else:
            self.cash+=notional-commission
            self.qty-=quantity
        if min(self.cash,self.qty)<0:
            raise ArithmeticError("Saldo spot negativo")
        self.fees+=commission
        self.orders+=1
        self.rates[str(int(rate*10000))]+=1
        self.execution_drag+=abs(side-price)*quantity
        self.history.append((d,notional))

    def liquidation(self,d,price,model):
        bid,rate=self.terms(d,price,model,False)
        notional=self.qty*bid
        if not self.eligible(self.qty,notional):
            return self.cash
        return self.cash+notional*(1-rate)


def venue_account(mkt,signal,w,start,end,flow,model,pair):
    wallet=Wallet(pair)
    i=bisect_left(mkt.dates,start)
    if i<252 or bisect_left(signal.dates,start)<252:
        raise ValueError("Warm-up insufficiente")
    prior_price=D(str(mkt.prices[i-1]))
    nav=10000.; index=peak=annual_start=1.
    dd=0.;last=None;pending=True;years={};monthly={};deposits=10000; d=start
    while d<=end:
        add=flow if d>start and d.day==1 else 0
        if add:
            wallet.cash+=D(add)
            deposits+=add
            pending=True
        if i<len(mkt.dates) and d==mkt.dates[i]:
            sig_idx=bisect_left(signal.dates,d)-1
            if sig_idx<0 or signal.dates[sig_idx]>=d:
                raise ValueError("Segnale non antecedente")
            target=int(w[sig_idx])
            prior_price=D(str(mkt.prices[i]))
            if pending or last!=target:
                wallet.fill(d,prior_price,target,model)
                last,pending=target,False
            i+=1
        marked=float(wallet.liquidation(d,prior_price,model))
        index*=marked/(nav+add)
        nav=marked
        peak=max(peak,index); dd=max(dd,1-index/peak)
        if d==end or (d+DAY).month!=d.month:
            monthly[str(d)]=nav
        if d==end or (d+DAY).year!=d.year:
            years[str(d.year)]=index/annual_start-1
            annual_start=index
        d+=DAY
    return {"end_nav":nav,"twr":index-1,"cagr":index**(365.25/((end-start).days+1))-1,"max_dd":dd,
            "orders":wallet.orders,"fees":float(wallet.fees),"execution_drag":float(wallet.execution_drag),
            "closing_reserve":float(wallet.cash+wallet.qty*prior_price)-nav,
            "unsellable_eth":float(wallet.qty) if wallet.qty and nav==float(wallet.cash) else 0.,
            "minimum_rejects":wallet.minimum_rejects,"fee_bps_order_counts":wallet.rates,
            "deposited":deposits,"years":years,"monthly_nav":monthly}


def cfg(n):
    return {"asset":"ETH","method":"ema_cross","params":{"fast":16,"slow":64},"confirm_days":n}


def build(data_root,study,indices,prior):
    protocol=json.loads((study/"prereg.json").read_bytes())
    receipt=acquire(data_root)
    venue,quality=parse_kraken(data_root)
    pair=json.loads((data_root/"assetpairs.json").read_bytes())["result"]["XETHZUSD"]
    if pair["wsname"]!="ETH/USD" or pair["lot_multiplier"]!=1 or pair["status"]!="online":
        raise ValueError("Metadati del mercato incompatibili")
    quality["pair"]={k:pair[k] for k in ("wsname","execution_venue","pair_decimals","lot_decimals","ordermin","costmin","tick_size")}
    write(study/"sources.json",{"provider_receipt":receipt,"reference_fingerprints":{a:sha(indices/(a+".csv")) for a in ("ETH","GLOBAL")},
                               "quality":quality,"rule_prereg_sha256":sha(study/"prereg.json")})
    ref=load_series(indices/"ETH.csv")
    vt=load_series(indices/"GLOBAL.csv")
    mkts={"reference":ref,"venue":venue}
    weights={k:{n:targets(s,cfg(n)) for n in (1,3)} for k,s in mkts.items()}
    for key,s in mkts.items():
        for n in (1,3):
            for cutoff in (len(s.dates)//2,len(s.dates)*4//5):
                if not np.array_equal(weights[key][n][:cutoff],targets(Series(s.dates[:cutoff],s.prices[:cutoff]),cfg(n))):
                    raise ValueError("Un segnale è cambiato al controllo del prefisso")
    windows={name:tuple(map(date.fromisoformat,ds)) for name,ds in protocol['windows'].items()}

    @lru_cache(maxsize=None)
    def bench(asset,k,window,flow,model,cont):
        a,b=windows[window]
        source=vt if asset=="VT" else mkts[k]
        stress=model=="stress"
        if asset=="VT" or cont:
            tariff = ([6,2] if stress else [3,1]) if asset=="VT" else ([125,0] if stress else [85,0])
            account=simulate(source,np.ones(len(source.prices)),a,b,tariff,10000,flow)
        else:
            account=venue_account(source,source,np.ones(len(source.prices)),a,b,flow,model,pair)
        return enrich(account,a,b,flow)

    rows=[]
    mismatches={}
    paths={"A":("reference","reference"),"A_grid":("reference","reference"),
           "B":("reference","venue"),"C":("venue","venue")}
    for window,(a,b) in windows.items():
        if min(ref.dates[-1],vt.dates[-1],venue.dates[-1])+7*DAY<b:
            raise ValueError("Copertura comune insufficiente")
        common=sorted(set(ref.dates)&set(venue.dates))
        common=[d for d in common if a<=d<=b]
        mismatches[window]={"shared_closes":len(common),"different_signal_closes":{}}
        for n in (1,3):
            diffs=sum(weights["reference"][n][bisect_left(ref.dates,d)]!=weights["venue"][n][bisect_left(venue.dates,d)] for d in common)
            mismatches[window]["different_signal_closes"][str(n)]=int(diffs)
        for path,(sig,mark) in paths.items():
            s,k=mkts[sig],mkts[mark]
            for n in (1,3):
                w=weights[sig][n]
                for flow in (0,500):
                    for model in (("base","stress") if path=="A" else ("base","stress","rolling")):
                        own=bench("ETH",mark,window,flow,model,path=="A")
                        world=bench("VT","reference",window,flow,model,True)
                        if path=="A":
                            result=simulate(k,w,a,b,[125 if model=="stress" else 85,0],10000,flow)
                        else:
                            result=venue_account(k,s,w,a,b,flow,model,pair)
                        strategy=enrich(result,a,b,flow)
                        wins=[y for y,v in strategy["annual"].items() if v["complete"] and v["twr"]>max(own["annual"][y]["twr"],world["annual"][y]["twr"])+1e-12]
                        count=sum(v["complete"] for v in strategy["annual"].values())
                        row={"path":path,"window":window,"id":RULES[n==3],"monthly_deposit":flow,"cost":model,
                             "strategy":strategy,"own_pac":own,"global_pac":world,
                             "delta_own":strategy["end_nav"]-own["end_nav"],"delta_global":strategy["end_nav"]-world["end_nav"],
                             "years_won_both":wins,"years_complete":count,
                             "passed_annual_drawdown":bool(count and len(wins)==count and strategy["max_dd"]<=.35)}
                        rows.append(row)
    checks=check_original(rows,prior)
    write(study/"results.json",{"registered_sha256":sha(study/"prereg.json"),"source_sha256":sha(study/"sources.json"),
                                 "signal_comparison":mismatches,"original_reconciliation":checks,"comparisons":rows})


def check_original(rows,prior):
    ids=set(RULES)
    originals={r["id"]:r for p in (prior/"batches").glob("*.json") for r in json.loads(p.read_bytes())["configs"] if r["id"] in ids}
    labels={"development":"train","continuous":"full","validation":"holdout"}
    max_nav,max_dd,count=0,0,0
    for r in rows:
        if r["path"]!="A" or r["monthly_deposit"]!=500 or r["window"] not in labels:
            continue
        prev=originals[r["id"]]["scenarios"][r["cost"]][labels[r["window"]]]
        for old_key,new_key in (("strategy","strategy"),("own","own_pac"),("global","global_pac")):
            max_nav=max(max_nav,abs(prev[old_key]["end_nav"]-r[new_key]["end_nav"]))
            max_dd=max(max_dd,abs(prev[old_key]["max_dd"]-r[new_key]["max_dd"]))
            count+=1
    if count!=36 or max_nav>1e-7 or max_dd>1e-12:
        raise ValueError(f"Interruzione della replica originale: {count}, {max_nav}, {max_dd}")
    return {"accounts":count,"max_abs_nav_usd":max_nav,"max_abs_dd_fraction":max_dd}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--prior",type=Path,required=True)
    parser.add_argument("--raw",type=Path,default=ROOT)
    parser.add_argument("--daily",type=Path,default=Path.home()/".local/share/quant-monitor/multiasset/data-versions"/FROZEN)
    args=parser.parse_args()
    build(args.raw,args.out,args.daily,args.prior)
