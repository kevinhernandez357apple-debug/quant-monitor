"""Matched cash-flow comparison for every one of the 118 earlier MULTI-01 rules."""
import argparse
from datetime import date
from functools import lru_cache
from pathlib import Path
import numpy as np
from lean.multiasset import engine,design as old
from . import design
from .run import read,write
from .portfolio import END,holding_apr,public_account


def replay(previous,out,data):
    plans=[(p,read(p)) for p in sorted((previous/"batches").glob("*.json"))]
    ids=[r["id"] for _,doc in plans for r in doc["configs"]]
    if len(ids)!=118 or len(set(ids))!=118:raise ValueError("Identificativi MULTI-01 incoerenti")
    prereg=old.freeze(out/"legacy-flows/prereg.json",[dict(id=x) for x in ids],{
        "objective":"Replay original 118 exact targets, native bars, account windows and fee models with 10000 USD initial, zero or 500 per month. Reconcile 500 arm to all existing 118 results. Annual TWR, annualized TWR and ACT/365 XIRR with end-of-day liquidation.",
        "prior_batches":{p.name:engine.file_sha(p) for p,_ in plans},
        "data_sha256":{a:engine.file_sha(data/(a+".csv")) for a in design.ASSETS},
    })
    params=old.read_design(previous/"prereg/effective-96-v2.json")["protocol"]
    series={a:engine.load_series(data/(a+".csv"),END) for a in design.ASSETS}
    @lru_cache(maxsize=None)
    def passive(a,start,end,t,dep):
        s=series[a]
        raw=engine.simulate(s,np.ones(len(s.prices)),start,end,params["fees"][t][a],10000,dep,holding_apr=holding_apr(params,a,t))
        return public_account(raw,start,end,dep)
    maxdiff=0.;checks=0;output=[]
    for _,b in plans:
        for original in b["configs"]:
            c={k:v for k,v in original.items() if k not in ("scenarios","windows")}
            a=c["asset"];s=series[a];w=engine.targets(s,c)
            runs={}
            for name,dates in original["windows"].items():
                start,end=map(date.fromisoformat,dates);cases={}
                for t in ("base","stress"):
                    for dep in (0,500):
                        active=engine.simulate(s,w,start,end,params["fees"][t][a],10000,dep,float(c.get("rebalance_band",0)),holding_apr(params,a,t))
                        accounts=[public_account(active,start,end,dep),passive(a,start,end,t,dep),passive("GLOBAL",start,end,t,dep)]
                        diffs=[accounts[0]["end_nav"]-v["end_nav"] for v in accounts[1:]]
                        cases[f"{t}-{dep}"]=dict(zip(("strategy","own","global_pac"),accounts),delta_usd=diffs,beats_both=min(diffs)>1e-6)
                        if dep==500:
                            for acc,tag in zip(accounts,("strategy","own","global")):
                                orig=original["scenarios"][t][name][tag]
                                for key in ("end_nav","twr","max_dd","orders","fees"):
                                    maxdiff=max(maxdiff,abs(orig[key]-acc[key]))
                                if acc["years"]!=orig["years"]:raise ValueError("Divergenza dei TWR annuali")
                                checks+=1
                runs[name]=dict(start=dates[0],end=dates[1],cases=cases)
            output.append(dict(spec=c,windows=runs))
    if maxdiff>1e-7:raise ArithmeticError(f"Replica incompatibile: {maxdiff}")
    result=dict(prereg_sha256=prereg["sha256"],rows=output,reconciled_accounts=checks,max_abs_difference=maxdiff)
    write(out/"legacy-flows/results.json.gz",result,True)
    print("118 previous rules",checks,"replicated accounts; max discrepancy",maxdiff,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--previous",type=Path,default=old.OUT)
    p.add_argument("--out",type=Path,default=design.OUT);p.add_argument("--data",type=Path,default=design.DATA)
    a=p.parse_args();replay(a.previous,a.out,a.data)
