"""Una configurazione GOLD su input congelati. Tutte le scritture finali sono atomiche."""
import argparse
from datetime import date, datetime, timezone
import gzip
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import numpy as np

from .engine import evaluate, prepare
from .signals import build_orders


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_bytes(data):
    def convert(obj):
        if isinstance(obj, np.generic):
            return obj.item()
        if isinstance(obj,(date,datetime)):
            return obj.isoformat()
        raise TypeError(type(obj).__name__)
    return json.dumps(data,ensure_ascii=False,allow_nan=False,default=convert,separators=(",",":")).encode()


def reconcile(account, scenario):
    """Ricostruzione separata dal motore a partire dai singoli movimenti monetari."""
    fee,slip,markup,long_rate,short_rate = {
        "base":(.05,.05,0,.05,.02), "adverse":(.10,.20,.5,.02,.08), "neutral":(.05,.05,0,0,0)
    }[scenario]
    qty=0
    cash=10000+sum(f[1] for f in account["flows"])
    def same(a,b):
        if not math.isclose(a,b,abs_tol=1e-6,rel_tol=1e-10):
            raise ArithmeticError(f"Riconciliazione USD fallita {a} / {b}")
    for row in account["trades"]:
        q=row["qty"]
        fill=row["ask"] if q>0 else row["bid"]
        half=(row["ask"]-row["bid"])/2
        same(fill,row["fill"]);same(qty+q,row["position"])
        same(abs(q)*fee,row["commission"]);same(abs(q)*slip,row["slippage"])
        cash-=q*fill+abs(q)*(fee+slip+markup*half)
        qty+=q
    funding=0.
    for _,units,mark,nights,rate,amount in account["funding"]:
        expected=long_rate if units>0 else short_rate
        same(rate,expected)
        charge=abs(units)*mark*nights*expected/365
        same(charge,amount)
        funding+=charge
    same(funding,account["summary"]["costs"]["funding"])
    bid,ask=account["last_quote"]
    reserve=abs(qty)*(slip+fee+markup*(ask-bid)/2)
    nav=cash-funding+qty*(bid if qty>=0 else ask)-reserve
    same(nav,account["summary"]["final"])
    annual=account["annual"].values()
    same(sum(x["flows"] for x in annual),sum(f[1] for f in account["flows"]))
    same(math.prod(1+x["twr"] for x in annual if x["twr"] is not None)-1,account["summary"]["twr"])
    return abs(nav-account["summary"]["final"])


def run(spec_path, destination):
    spec=json.loads(spec_path.read_text())
    if (destination/"result.json").is_file():
        return
    cfg, freeze = spec["config"],spec["freeze"]
    for path, sha in freeze["inputs"].items():
        if digest(path) != sha:
            raise ValueError("Input differente dal congelamento: "+path)
    with np.load(freeze["grid"],allow_pickle=False) as data:
        bars = {key:data[key] for key in data.files}
    min_time=freeze["warmup_epoch"]
    usable=bars["time"]>=min_time
    bars={k:v[usable] for k,v in bars.items()}
    orders=build_orders(bars,cfg)
    order_sha=hashlib.sha256(json_bytes(sorted((int(k),val) for k,val in orders.items()))).hexdigest()
    # Ricostruzione causale sul solo sviluppo, con storico troncato; nessun accesso al forward.
    cutoff=freeze["prefix_cutoff_epoch"]
    mask=bars["time"]+3600<=cutoff
    sub={k:v[mask] for k,v in bars.items()}
    prefix=build_orders(sub,cfg)
    # Ignora gli ordini in attesa della prima quotazione oltre il termine.
    prefix_keys={int(t):o for t,o in prefix.items() if int(t)<cutoff}
    if prefix_keys!={int(t):o for t,o in orders.items() if int(t)<cutoff}:
        raise ValueError("Il prefisso modifica un segnale precedentemente disponibile")
    plan=prepare(bars,freeze["start"],freeze["end"])
    external_coverage = {}
    if cfg.get("external_coverage_report"):
        report_path = cfg["external_coverage_report"]
        if report_path not in freeze["inputs"]:
            raise ValueError("Relazione di copertura esterna non congelata")
        report = json.loads(Path(report_path).read_text())
        for path, expected in report["sources"].items():
            if freeze["inputs"].get(path) != expected:
                raise ValueError("La copertura esterna si riferisce a una sorgente diversa")
        counts = report["matched_days_by_month"]
        unverified = []
        for year in freeze["full_years"]:
            months = [counts.get(f"{year}-{month:02}", 0) for month in range(1, 13)]
            if min(months) < 12 or sum(months) < 220:
                unverified.append(year)
        external_coverage["XAGUSD"] = {"unverified_years": unverified}
    results={}
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage=Path(tmp)/"run"
        stage.mkdir()
        for scenario in ("base","adverse","neutral"):
            for monthly in (500,0):
                run=evaluate(bars,orders,freeze["start"],freeze["end"],freeze["full_years"],monthly=monthly,scenario=scenario,max_drawdown=.35,plan=plan,
                             rebalance_band=cfg.get("rebalance_band",0.0))
                tag=f"{scenario}-{monthly}"
                run["reconciliation_error_usd"]={k:reconcile(run[k],scenario) for k in ("strategy","pac")}
                large={k:{s:run[k][s] for s in ("curve","trades","funding","flows")} for k in ("strategy","pac")}
                for k in ("strategy","pac"):
                    run[k]={key:v for key,v in run[k].items() if key not in large[k]}
                with (stage/(tag+".json.gz")).open("wb") as f, gzip.GzipFile(fileobj=f,mode="wb",mtime=0) as gz:
                    gz.write(json_bytes(large))
                results[tag]=run
        base=results["base-500"]["comparison"]
        external_missing = {y for details in external_coverage.values() for y in details["unverified_years"]}
        missing=sorted(set(freeze["coverage_missing_years"]) | set(base["years_missing"]) | external_missing)
        if base["passed"] and not missing:
            if all(results[s+"-500"]["comparison"]["passed"] for s in ("adverse","neutral")):
                outcome,reason="completed","Candidata storica da sottoporre alle prove di robustezza e a verifica prospettica"
            else:
                outcome,reason="completed","Inconcludente: il vantaggio dipende dagli attriti o dal finanziamento"
        else:
            outcome="rejected" if base["years_lost"] or base["end_delta_usd"]<=0 or not base["risk_pass"] else "completed"
            reason=(f"Anni non superati: {base['years_lost']}. Anni mancanti/incompleti: {missing}. "
                    f"Differenza saldo USD {base['end_delta_usd']:.2f}. Vincolo rischio {'superato' if base['risk_pass'] else 'fallito'}.")
        result=dict(id=spec["id"],config=cfg["id"],family=cfg["family"],signal_digest=order_sha,
                    source_release=freeze["version"],seed=28112026,decision=outcome,reason=reason,
                    unverified_years=missing,external_coverage=external_coverage,prefix_decisions=len(prefix_keys),signals=len(orders),
                    finished=datetime.now(timezone.utc).isoformat(),scenarios=results)
        (stage/"result.json").write_bytes(json_bytes(result))
        stage.rename(destination)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    pathname=args.spec.with_suffix(".lock")
    with pathname.open("a") as mutex:
        fcntl.flock(mutex,fcntl.LOCK_EX)
        run(args.spec,args.output)
