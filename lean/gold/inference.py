"""Fronte storico e bootstrap a blocchi sincronizzati delle configurazioni GOLD concluse."""
from collections import Counter, defaultdict
from datetime import date
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np

B = 999
BLOCK = 20
SEED = 28112026
VERSION = "GOLD-01-selezione-2017-2025-v1"
START = date(2017,1,1)
END = date(2025,12,31)


def _atomic(path, write, binary=False):
    path.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode="wb" if binary else "w",dir=path.parent,delete=False) as f:
        try:
            write(f)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            os.unlink(f.name)
            raise
    os.replace(f.name,path)


def _write(path,obj):
    _atomic(path,lambda f: json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2))


def weekday_excess(active,pac):
    """Friday-to-Monday log return retains all weekend accruals and fills."""
    if len(active)!=len(pac):
        raise ValueError("Curve a lunghezza diversa")
    previous = None
    dates, diff = [],[]
    for a,p in zip(active,pac,strict=True):
        if a[0]!=p[0] or not np.isclose(a[2],p[2],rtol=0,atol=1e-8):
            raise ValueError("Calendario PAC o flusso non corrispondente")
        day = date.fromisoformat(a[0])
        if day.weekday()>=5:
            continue
        if day>END:
            break
        if a[3]<=0 or p[3]<=0:
            raise ValueError("Valore unitario non positivo, differenziale log indefinito")
        ratio = np.log(a[3])-np.log(p[3])
        if previous is not None and day>=START:
            dates.append(day.toordinal())
            diff.append(ratio-previous)
        previous=ratio
    if len(diff)<2*BLOCK or np.any(np.diff(dates)<=0):
        raise ValueError("Copertura temporale insufficiente o duplicata per blocchi da 20")
    return np.array(dates,dtype=np.int32), np.asarray(diff,dtype=float)


def bootstrap(values,starts):
    n=len(values)
    full,rem=divmod(n,BLOCK)
    cumulative=np.r_[0.,np.cumsum(np.r_[values,values[:BLOCK-1]])]
    fullsum=cumulative[BLOCK:BLOCK+n]-cumulative[:n]
    result=fullsum[starts[:,:full]].sum(axis=1)
    if rem:
        tail=cumulative[rem:rem+n]-cumulative[:n]
        result+=tail[starts[:,full]]
    return result/n


def draws(n):
    return np.random.default_rng(SEED).integers(n,size=(B,(n+BLOCK-1)//BLOCK))


def frontier(rows):
    valid=[i for i,r in enumerate(rows) if r["worst_excess_pp"] is not None and r["robust_worst_pp"] is not None and not r["years_missing"]]
    if not valid:
        return []
    axes=np.array([[rows[i]["n_wins"],rows[i]["worst_excess_pp"],rows[i]["end_delta_usd"],
                    -rows[i]["drawdown"],-rows[i]["turnover"],-rows[i]["costs_usd"],
                    rows[i]["robust_worst_pp"]] for i in valid],dtype=float)
    return [rows[i]["id"] for j,i in enumerate(valid)
            if not np.any(np.all(axes>=axes[j],axis=1)&np.any(axes>axes[j],axis=1))]


def _summary(path):
    raw=json.loads(path.read_text())
    base=raw["scenarios"]["base-500"]
    compare=base["comparison"]
    s=base["strategy"]["summary"]
    worst=[r["comparison"]["worst_excess_pp"] for r in raw["scenarios"].values()]
    return dict(id=raw["id"],config=raw["config"],family=raw["family"],release=raw["source_release"],
                years_won=compare["years_won"],years_lost=compare["years_lost"],
                years_missing=raw["unverified_years"],n_wins=len(compare["years_won"]),
                worst_excess_pp=compare["worst_excess_pp"],end_delta_usd=compare["end_delta_usd"],
                drawdown=s["drawdown"],turnover=s["turnover"],costs_usd=sum(s["costs"].values()),
                robust_worst_pp=min(worst) if all(v is not None for v in worst) else None,
                base_pass=compare["passed"],scenarios_pass=all(raw["scenarios"][tag]["comparison"]["passed"]
                    for tag in ("base-500","adverse-500","neutral-500")))


def _job_stat(root,jid,cache,design):
    job=root/"jobs"/jid
    curve=job/"base-500.json.gz"
    result=job/"result.json"
    data_stat=curve.stat()
    res_stat=result.stat()
    stamp=f"{data_stat.st_size}/{data_stat.st_mtime_ns}/{res_stat.st_size}/{res_stat.st_mtime_ns}"
    cached=cache/(jid+".npz")
    if cached.is_file():
        with np.load(cached,allow_pickle=False) as stored:
            if str(stored["stamp"])==stamp:
                return json.loads(str(stored["row"])),str(stored["grid"]),stored["means"].copy()
    summary=_summary(result)
    with gzip.open(curve,"rt") as f:
        batch=json.load(f)
    dates,diff=weekday_excess(batch["strategy"]["curve"],batch["pac"]["curve"])
    key=hashlib.sha256(dates.astype("<i4").tobytes()).hexdigest()
    if key not in design:
        design[key]=draws(len(dates))
    means=bootstrap(diff,design[key])
    summary.update(starts=date.fromordinal(int(dates[0])).isoformat(),
                   ends=date.fromordinal(int(dates[-1])).isoformat(),
                   weekday_sessions=len(dates),mean_log_daily=float(np.mean(diff)),
                   marginal_interval_daily=np.quantile(means,[.025,.975]).tolist())
    _atomic(cached,lambda f:np.savez_compressed(f,stamp=stamp,row=json.dumps(summary),grid=key,means=means),True)
    return summary,key,means


def _update(db,root):
    rows=db.execute("SELECT id FROM jobs WHERE status IN ('completed','rejected') AND artifact IS NOT NULL ORDER BY id").fetchall()
    ids=[r[0] for r in rows]
    pending=db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('pending','running')").fetchone()[0]
    stamp=hashlib.sha256("|".join(ids).encode()).hexdigest()
    dest=root/"inferenza.json"
    previous=json.loads(dest.read_text()) if dest.exists() else {}
    if previous.get("version")!=VERSION:
        previous={}
    old=previous.get("completed",0)
    if previous.get("jobset")==stamp:
        return False
    if pending and len(ids)-old<8 and len(ids)>=old and old>0:
        return False
    if pending and not old and 0<len(ids)<8:
        return False
    groups=defaultdict(list)
    valid=[]
    omitted=[]
    cache=root/".inferenza-cache"/VERSION
    design={}
    for job_id in ids:
        try:
            row,grid,means=_job_stat(root,job_id,cache,design)
            valid.append(row)
            groups[grid].append((row,means))
        except (OSError,ValueError,KeyError) as ex:
            omitted.append({"id":job_id,"reason":str(ex)})
    cohorts=[]
    for grid,entries in groups.items():
        max_centered=np.maximum.reduce([a-row["mean_log_daily"] for row,a in entries])
        # Bonferroni across genuinely different date calendars.
        level=1-.05/len(groups)
        critical=float(np.quantile(max_centered,level,method="higher"))
        cohorts.append({"dates_sha256":grid,"n":len(entries),"first":entries[0][0]["starts"],
                        "last":entries[0][0]["ends"],"sessions":entries[0][0]["weekday_sessions"],
                        "confidence_in_group":level,"critical":critical})
        for row,_ in entries:
            row["lower_simultaneous_log_daily"]=row["mean_log_daily"]-critical
            row["lower_simultaneous_annual_log"]=252*row["lower_simultaneous_log_daily"]
    valid.sort(key=lambda r:(-r["n_wins"],-(r["worst_excess_pp"] if r["worst_excess_pp"] is not None else -1e200),
                             -r["end_delta_usd"],r["id"]))
    obj=dict(version=VERSION,jobset=stamp,completed=len(ids),analysed=len(valid),
             families=dict(Counter(r["family"] for r in valid)),replicates=B,seed=SEED,block_weekdays=BLOCK,
             basis="Scenario base con 500 USD/mese. Differenza log dei rendimenti unitari, chiusura feriale contro chiusura feriale; le variazioni di sabato/domenica confluiscono nella prima chiusura feriale successiva. Inclusi i feriali con un solo evento di finanziamento.",
             scope="Selezione storica 2017-2025, già osservata. Limite inferiore simultaneo unilaterale al 95% ottenuto dal massimo degli errori bootstrap centrati con blocchi circolari comuni; limiti marginali descrittivi al 95%. Unità annuali = log medio giornaliero moltiplicato per 252.",
             limitation="La periodicità fissa di 20 sedute non copre ogni dipendenza lunga o cambio strutturale. Le repliche condividono gli indici tra tutte le strategie della stessa griglia. Le precedenti campagne almeno in parte sovrapposte, comprese le 35 configurazioni documentate, non dispongono qui di curve omogenee per una correzione globale. Stime esplorative, non conferma indipendente.",
             nondominated_axes=["massimizzare anni vinti","massimizzare peggior differenza annuale","massimizzare delta saldo",
                                "minimizzare drawdown","minimizzare turnover","minimizzare costi contabilizzati","massimizzare peggior differenza in tutti i sei scenari"],
             nondominated_ids=frontier(valid),groups=cohorts,omitted=omitted,strategies=valid)
    _write(dest,obj)
    return True


def update(db,root):
    root=Path(root)
    with (root/"inference.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return _update(db,root)
