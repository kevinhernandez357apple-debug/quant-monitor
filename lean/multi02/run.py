"""Run/recover the immutable MULTI-02 batches and their prespecified fee diagnostics."""
import argparse
import copy
import gzip
import json
from functools import lru_cache
from pathlib import Path
import numpy as np
from lean.multiasset import design as old,engine
from . import design
from .portfolio import END, Market, holding_apr, public_account, single_signal, windows, year_starts


def write(path,obj,compressed=False):
    raw=(json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
    if compressed:raw=gzip.compress(raw,compresslevel=6,mtime=0)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError(f"Collisione {path}")
    else:old.atomic_create(path,raw)


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix==".gz" else path.read_bytes())


def timestamped(path,fields):
    if path.exists():
        d=read(path)
        if fields!={k:v for k,v in d.items() if k!="utc"}:raise ValueError(f"Evento modificato {path}")
        return d
    d=dict(utc=old.utc(),**fields);write(path,d);return d


def compare(account,own,glob,fixed):
    ds={k:(account["end_nav"]-b["end_nav"] if b else None) for k,b in (("own",own),("global",glob),("fixed",fixed))}
    complete=list(account["years"])
    wins=[] if glob is None else [y for y in complete if account["years"][y]>max(own["years"][y],glob["years"][y])+1e-12]
    return dict(strategy=account,own=own,global_pac=glob,fixed_basket=fixed,delta_usd=ds,
                beats_both=bool(min(ds["own"],ds["global"])>1e-6) if glob else None,
                annual_wins_both=wins if glob else None,
                annual_and_risk=bool(len(wins)==len(complete) and account["max_dd"]<=.35) if glob else None)


class Run:
    def __init__(self,p,data):
        self.protocol=p
        self.series={a:engine.load_series(data/(a+".csv"),END) for a in design.ASSETS}
        self.market=Market(p,self.series)

    def calculate(self,c):
        assets=tuple(c["assets"]);p=self.protocol
        dates=windows(self.series,assets,c["kind"])
        if c["kind"]=="single":
            a=assets[0];s=self.series[a]
            weights=single_signal(s,c)
            for cutoff in (len(s.prices)//2,4*len(s.prices)//5):
                small=engine.Series(s.dates[:cutoff],s.prices[:cutoff])
                if not np.array_equal(single_signal(small,c),weights[:cutoff]):
                    raise ArithmeticError("Decisione modificata dal futuro")
        fixed=p["fixed_passive_basket"];bf=tuple(fixed);wf=tuple(fixed.values())
        benchmark_start=year_starts(self.series,list(bf))
        @lru_cache(maxsize=None)
        def simulation(start,end,t,dep):
            own=self.market.passive(assets,tuple([1/len(assets)]*len(assets)),start,end,t,dep)
            if start>=benchmark_start:
                glob=self.market.passive(("GLOBAL",),(1.,),start,end,t,dep)
                basket=self.market.passive(bf,wf,start,end,t,dep)
            else:
                glob=basket=None
            if c["kind"]=="single":
                account=engine.simulate(s,weights,start,end,p["fees"][t][a],10000,dep,holding_apr=holding_apr(p,a,t))
                account=public_account(account,start,end,dep)
            else:
                account=self.market.basket(assets,c["method"],c["params"]["interval_months"],(),start,end,t,dep)
            return compare(account,own,glob,basket)
        profiles={}
        for k,(start,end) in dates.items():
            profiles[k]=dict(start=start.isoformat(),end=end.isoformat(),
                             cases={f"{t}-{d}":simulation(start,end,t,d) for t in p["cost_labels"] for d in p["flow_usd"]})
        return dict(spec=c,windows=profiles)

    def batch(self,path,number,plan,specs,hashes,versions):
        if path.exists():
            d=read(path)
            if (d["design"]!=plan["sha256"] or d["data"]!=hashes or d["code"]!=versions or
                old.digest({k:v for k,v in d.items() if k!="sha256"})!=d["sha256"]):
                raise ValueError("Lotto precedente incompatibile")
            return d
        start=old.utc()
        rows=[self.calculate(c) for c in specs]
        d=dict(batch=number,design=plan["sha256"],data=hashes,code=versions,started_utc=start,finished_utc=old.utc(),rows=rows)
        d["sha256"]=old.digest(d);write(path,d,True)
        return d


def review(rows):
    universe=[]
    for r in rows:
        if r["spec"]["kind"]!="basket":continue
        tr=r["windows"]["development"]["cases"]["base-500"]["strategy"]
        universe.append((tr["fees"],r["spec"]["id"],r["spec"]))
    fees,ident,spec=sorted(universe,key=lambda k:(-k[0],k[1]))[0]
    child=copy.deepcopy(spec)
    child.update(id=ident+"-quarterly",batch=5,parent=ident,category="adaptive execution variant")
    child["params"]["interval_months"]=3
    return child,dict(parent=ident,development_base_500_fees=fees,
                      all_four_training_fees={b:a for a,b,_ in universe},
                      question="Can quarterly decisions reduce fees while preserving annualized return and drawdown?",
                      selection="Largest absolute base training fees among the four pooled rules of this batch.",
                      child=child["id"])


def run(out,data):
    plan=old.read_design(out/"prereg.json")
    if plan["configs"]!=design.configs():raise ValueError("Lista di 48 diversa dal disegno")
    hashes={a:engine.file_sha(data/(a+".csv")) for a in design.ASSETS}
    versions={p.name:engine.file_sha(p) for p in (Path(__file__),Path(__file__).with_name("design.py"),Path(__file__).with_name("portfolio.py"),Path(engine.__file__))}
    runner=Run(plan["protocol"],data)
    plans=[];results=[];private={}
    for n in range(1,5):
        selected=[c for c in plan["configs"] if c["batch"]==n]
        release=timestamped(out/f"release/{n:02d}.json",dict(batch=n,plan=plan["sha256"],ids=[c["id"] for c in selected],
                              previous_review=engine.file_sha(out/f"reviews/{n-1:02d}.json") if n>1 else None))
        d=runner.batch(out/f"batches/{n:02d}.json.gz",n,plan,selected,hashes,versions)
        if d["started_utc"]<release["utc"]:raise ValueError("Ordine temporale errato")
        child,decision=review(d["rows"])
        review_event=timestamped(out/f"reviews/{n:02d}.json",dict(batch=n,parent_result_sha=d["sha256"],**decision))
        if review_event["utc"]<d["finished_utc"]:raise ValueError("Revisione anticipata")
        frozen=old.freeze(out/f"next/from-{n:02d}.json",[child],plan["protocol"],
                          {"review_sha256":engine.file_sha(out/f"reviews/{n:02d}.json")})
        plans.append(frozen);results.append(d)
        private.update({r["spec"]["id"]:r for r in d["rows"]})
        print("Completed batch",n,len(d["rows"]),d["finished_utc"],flush=True)
    extra=old.freeze(out/"next/batch-05.json",[q["configs"][0] for q in plans],plan["protocol"],
                     {"source_plans":[q["sha256"] for q in plans]})
    d=runner.batch(out/"batches/05.json.gz",5,extra,extra["configs"],hashes,versions)
    after=[]
    for child in d["rows"]:
        cfg=child["spec"];parent=private[cfg["parent"]];metrics={}
        for t in ("base-500","stress-500"):
            a,b=(v["windows"]["development"]["cases"][t]["strategy"] for v in (child,parent))
            metrics[t]=dict(fee_ratio=a["fees"]/b["fees"] if b["fees"] else None,
                            cagr_difference=a["cagr"]-b["cagr"],dd_difference=a["max_dd"]-b["max_dd"])
        passed=all(m["fee_ratio"] is not None and m["fee_ratio"]<=.8 and m["cagr_difference"]>=-.01 and m["dd_difference"]<=.03 for m in metrics.values())
        after.append(dict(id=cfg["id"],parent=cfg["parent"],passed_development=passed,metrics=metrics,
                          next_step="Independent-market and execution replication before any promotion." if passed else "Close this quarterly comparison."))
    timestamped(out/"reviews/05.json",dict(batch=5,parent_result_sha=d["sha256"],conclusions=after))
    print("Completed batch 5",len(d["rows"]),d["finished_utc"],flush=True)
    results.append(d)
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,default=design.OUT)
    p.add_argument("--data",type=Path,default=design.DATA)
    args=p.parse_args();run(args.out,args.data)
