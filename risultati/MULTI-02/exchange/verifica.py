"""Verifica standalone del fascicolo ETH di MULTI-02, senza scaricare quotazioni."""
from datetime import date, timedelta
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def check(ok,message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rate_residual(start,end,result,flow):
    rate=result["xirr"]
    terminal=end+timedelta(days=1)
    start_debit=10000*(1+rate)**((terminal-start).days/365)
    monthly=0.
    for year in range(start.year,end.year+1):
        for month in range(1,13):
            tick=date(year,month,1)
            if start<tick<=end:
                monthly+=flow*(1+rate)**((terminal-tick).days/365)
    return abs(result["end_nav"]-start_debit-monthly)


def verify():
    data=json.loads((ROOT/"results.json").read_bytes())
    protocol=json.loads((ROOT/"prereg.json").read_bytes())
    inputs=json.loads((ROOT/"sources.json").read_bytes())
    check(digest(ROOT/"prereg.json")==data["registered_sha256"]==inputs["rule_prereg_sha256"],"digest del disegno")
    check(digest(ROOT/"sources.json")==data["source_sha256"],"digest degli input")
    rows=data["comparisons"]
    keys={(r["path"],r["id"],r["cost"],r["window"],r["monthly_deposit"]) for r in rows}
    expected={(path,rule,cost,window,flow) for path in ("A","A_grid","B","C") for rule in protocol["source_rules"]
        for cost in (("base","stress") if path=="A" else ("base","stress","rolling")) for window in protocol["windows"] for flow in (0,500)}
    check(keys==expected and len(rows)==len(keys),"copertura")
    largest=0.
    for r in rows:
        a,b=map(date.fromisoformat,protocol["windows"][r["window"]])
        for field in ("strategy","own_pac","global_pac"):
            c=r[field]
            err=rate_residual(a,b,c,r["monthly_deposit"])
            largest=max(largest,err)
            check(err<1e-5,"XIRR")
            growth=1.
            for outcome in c["annual"].values():
                growth*=1+outcome["twr"]
            check(isclose(growth,1+c["twr"],abs_tol=2e-12,rel_tol=2e-12),"TWR annuale")
            check(isclose(growth**(365.25/((b-a).days+1))-1,c["cagr"],abs_tol=2e-12),"TWR annualizzato")
        own=r["strategy"]["end_nav"]-r["own_pac"]["end_nav"]
        world=r["strategy"]["end_nav"]-r["global_pac"]["end_nav"]
        check(own==r["delta_own"] and world==r["delta_global"],"saldi discordanti")
    # Compare the original reference data directly to the previously published batch files.
    prev=ROOT.parents[1]/"MULTI-01/batches"
    original={r["id"]:r for n in ("007","015") for r in json.loads((prev/(n+".json")).read_bytes())["configs"] if r["id"] in protocol["source_rules"]}
    trans={"development":"train","validation":"holdout","continuous":"full"}
    n=0
    for r in rows:
        if r["path"]=="A" and r["monthly_deposit"]==500 and r["window"] in trans:
            o=original[r["id"]]["scenarios"][r["cost"]][trans[r["window"]]]
            for x,y in (("strategy","strategy"),("own_pac","own"),("global_pac","global")):
                check(r[x]["end_nav"]==o[y]["end_nav"] and r[x]["max_dd"]==o[y]["max_dd"],"provenienza MULTI-01")
                n+=1
    check(n==36,"controlli genitore")
    print(f"{len(rows)} confronti, {n} conti originali identici, residuo XIRR massimo {largest:.3g} USD")


if __name__=="__main__":
    verify()
