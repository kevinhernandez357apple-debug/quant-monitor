"""Coda locale GOLD. Avvio, stato e pausa di simulazioni offline riprendibili."""
import argparse
from collections import Counter,defaultdict
from contextlib import closing, contextmanager
from datetime import date,datetime,timezone
import fcntl
import hashlib
from html import escape
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
import numpy as np

from . import catalog, intake

CODE = Path(__file__).resolve().parent
ROOT = Path.home()/".local/share/quant-monitor/gold/GOLD-01"
GRID = ROOT.parent/"data/XAUUSD.npz"
FILES = ("engine.py","signals.py","catalog.py","next_batch.py","variants.py","wave_trend.py","wave_alloc.py","after_wave.py","wave_controls.py","astra_wave.py","astra_followup.py","adaptive_program.py","wave_after_astra.py","wave_execution_delay.py","wave_next_research.py","wave_after_331.py","weekly_evidence.py","run_job.py","protocollo.json")
SERVICE = "quant-monitor-gold.service"
STAMP = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
SCHEMA = """
CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY, freeze TEXT NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS cards(card TEXT PRIMARY KEY, family TEXT, title TEXT, definition TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, alias TEXT NOT NULL,card TEXT NOT NULL,family TEXT NOT NULL,
 priority INTEGER, version TEXT,config TEXT NOT NULL,status TEXT NOT NULL,attempts INTEGER DEFAULT 0,
 reason TEXT,next_step TEXT,ready_at REAL DEFAULT 0,updated TEXT,artifact TEXT,batch INTEGER);
CREATE INDEX IF NOT EXISTS work ON jobs(status,priority);
CREATE TABLE IF NOT EXISTS runs(job TEXT,attempt INTEGER,batch INTEGER,started TEXT,ended TEXT,pid INTEGER,
 status TEXT,log TEXT,info TEXT, PRIMARY KEY(job,attempt));
CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY,start TEXT,epoch REAL,finished TEXT);
CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v TEXT);
"""

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)

def hash_path(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def hash_obj(o):
    return hashlib.sha256(canonical(o).encode()).hexdigest()

def atomic(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False) as f:
        json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)

def connect(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(root/"queue.sqlite3",timeout=20)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    db.executescript(intake.SCHEMA)
    return db

def state(db,k,default=""):
    row=db.execute("SELECT v FROM state WHERE k=?",(k,)).fetchone()
    return row[0] if row else default

def set_state(db,**kwargs):
    db.executemany("INSERT OR REPLACE INTO state VALUES (?,?)",[(k,str(v)) for k,v in kwargs.items()])

@contextmanager
def lock(root,name):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/name).open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def freeze_inputs(grid):
    inputs={str(grid):hash_path(grid)}
    manifest=grid.with_name("manifest.json")
    m=json.loads(manifest.read_text())
    if inputs[str(grid)]!=m["npz_sha256"]: raise ValueError("Digest H1 diverso dal manifest")
    for p in [manifest,*[p for paths in catalog.external_files().values() for p in paths if p.is_file()]]:
        inputs[str(p)]=hash_path(p)
    warmup=date(2009,6,1)
    with np.load(grid) as a:
        days=np.unique(a["time"]//86400)
    epoch=date(1970,1,1).toordinal()
    calendar=[date.fromordinal(epoch+int(d)) for d in days]
    eligible=[d for d in calendar if d>=warmup and d.weekday()<5]
    start=eligible[252]
    end=calendar[-1]
    full=list(range(start.year+1,end.year))
    n=Counter((d.year,d.month) for d in eligible)
    missing=[y for y in full if sum(n[y,m] for m in range(1,13))<220 or any(n[y,m]<12 for m in range(1,13))]
    prefix=int(datetime(2013,7,1,tzinfo=timezone.utc).timestamp())
    return dict(grid=str(grid),inputs=inputs,warmup_epoch=int((warmup.toordinal()-epoch)*86400),
                start=str(start),end=str(end),full_years=full,coverage_missing_years=missing,
                prefix_cutoff_epoch=prefix,development_until="2016-12-31",selection_from="2017-01-01",
                independent_historical_test=None, forward="Primo intero anno solare successivo a un congelamento prospettico")

def register(root,grid,refresh=False,program=(),replacements=()):
    with lock(root,"register.lock"),closing(connect(root)) as db:
        frozen=freeze_inputs(grid)
        code={n:hash_path(CODE/n) for n in FILES}
        version=hash_obj([code,frozen,np.__version__])[:20]
        frozen.update(version=version,source_sha256=code,numpy=np.__version__,python=sys.version.split()[0])
        release=root/"versions"/version
        release.parent.mkdir(exist_ok=True)
        if not release.exists():
            with tempfile.TemporaryDirectory(dir=release.parent) as tmp:
                st=Path(tmp)/"release"
                dst=st/"lean/gold"
                dst.mkdir(parents=True)
                for n in FILES: shutil.copyfile(CODE/n,dst/n)
                (st/"lean/__init__.py").touch()
                (dst/"__init__.py").touch()
                atomic(st/"freeze.json",frozen)
                st.rename(release)
        added=0
        with db:
            db.execute("INSERT OR IGNORE INTO versions VALUES (?,?,?)",(version,canonical(frozen),STAMP()))
            for cfg,replacement in replacements:
                db.execute("INSERT OR IGNORE INTO proposal_replacements VALUES(?,?,?)",(cfg["id"],canonical(cfg),replacement))
            for cfg in program:
                encoded=canonical(cfg)
                existing=db.execute("SELECT config FROM proposals WHERE alias=?",(cfg["id"],)).fetchone()
                if existing and existing[0]!=encoded:
                    raise ValueError("Proposta già congelata: "+cfg["id"])
                if existing:
                    continue
                job=hash_obj([cfg,version])[:24]
                atomic(root/"specs"/(job+".json"),dict(id=job,config=cfg,freeze=frozen))
                db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,'prepared',?)",
                           (cfg["id"],job,cfg["research_batch"],version,encoded,STAMP()))
                db.execute("INSERT OR IGNORE INTO cards VALUES(?,?,?,?)",(cfg["card"],cfg["family"],cfg["title"],encoded))
            for card in catalog.cards():
                db.execute("INSERT INTO cards VALUES (?,?,?,?) ON CONFLICT(card) DO UPDATE SET family=excluded.family,title=excluded.title,definition=excluded.definition",
                           (card["card"],card["family"],card["title"],canonical(card)))
            for cfg in catalog.configurations():
                prev=db.execute("SELECT config,status,version FROM jobs WHERE alias=? ORDER BY rowid DESC LIMIT 1",(cfg["id"],)).fetchone()
                if prev and not refresh:
                    if json.loads(prev["config"])!=cfg and prev["status"]!="blocked_data":
                        raise ValueError("ID di configurazione riusato con regola diversa: "+cfg["id"])
                    if prev["status"]!="blocked_data" or cfg["status"]=="blocked_data":
                        continue
                job=hash_obj([cfg,version])[:24]
                result=db.execute("""INSERT OR IGNORE INTO jobs(id,alias,card,family,priority,version,config,status,
                    reason,next_step,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (job,cfg["id"],cfg["card"],cfg["family"],cfg["priority"],version,canonical(cfg),
                     cfg["status"],cfg["reason"],cfg["next_step"],STAMP()))
                added+=result.rowcount
                if cfg["status"]=="pending" and result.rowcount:
                    db.execute("""UPDATE jobs SET status='paused',reason=?,next_step=?,updated=?
                                  WHERE id<>? AND card=? AND status='blocked_data' AND version<>?""",
                       ("Blocco della versione precedente risolto in "+cfg["id"],
                        "Conservare la provenienza e seguire la nuova voce.",STAMP(),job,cfg["card"],version))
            set_state(db,current_version=version,last_registration=STAMP())
        print(f"{version} · {added} voci nuove",flush=True)
        return version

def finish(db,root,job,attempt,batch):
    dest=root/"jobs"/job["id"]
    r=json.loads((dest/"result.json").read_text())
    if r["id"]!=job["id"] or r["source_release"]!=job["version"]:
        raise ValueError("Artefatto estraneo alla voce")
    if not all((dest/(tag+".json.gz")).is_file() for tag in r["scenarios"]):
        raise ValueError("Artefatti di simulazione incompleti")
    nxt=("Conservare lo scarto e passare alla prossima ipotesi." if r["decision"]=="rejected" else
         "Verificare scenari, copertura, parametri adiacenti e replica indipendente.")
    with db:
        db.execute("UPDATE jobs SET status=?,reason=?,next_step=?,artifact=?,updated=?,batch=? WHERE id=?",
            (r["decision"],r["reason"],nxt,str(dest/"result.json"),STAMP(),batch,job["id"]))
        db.execute("UPDATE runs SET ended=?,status=?,info=? WHERE job=? AND attempt=?",
            (STAMP(),r["decision"],r["reason"],job["id"],attempt))

def recover(db,root):
    for row in list(db.execute("SELECT * FROM jobs WHERE status='running'")):
        if (root/"jobs"/row["id"]/"result.json").is_file():
            finish(db,root,row,row["attempts"],row["batch"])
        else:
            with db:
                db.execute("UPDATE runs SET ended=?,status='interrupted',info='Coordinatore interrotto' WHERE job=? AND attempt=?",
                           (STAMP(),row["id"],row["attempts"]))
                # Interruzione del servizio distinta dal numero di errori tecnici.
                db.execute("UPDATE jobs SET status='pending',reason='Ripresa dopo interruzione',updated=? WHERE id=?",
                           (STAMP(),row["id"]))

def choose(db,batch):
    ready=list(db.execute("SELECT * FROM jobs WHERE status='pending' AND ready_at<=? ORDER BY priority,rowid",(time.time(),)))
    if not ready:return None
    tranches={r['job']:r['tranche'] for r in db.execute("SELECT job,tranche FROM proposals WHERE stage='released'")}
    if ready[0]['id'] in tranches:
        first=min(tranches[j['id']] for j in ready if j['id'] in tranches)
        ready=[j for j in ready if tranches.get(j['id'])==first]
    seen={r[0] for r in db.execute("SELECT DISTINCT family FROM jobs WHERE batch=?",(batch,))}
    if len(seen)<4:
        fresh=[j for j in ready if j["family"] not in seen]
        if fresh:return fresh[0]
    return ready[0]

def mark_error(db,job,msg):
    n=db.execute("SELECT count(*) FROM runs WHERE job=? AND status='error'",(job["id"],)).fetchone()[0]+1
    status="failed" if n>=2 else "pending"
    with db:
        db.execute("UPDATE runs SET ended=?,status='error',info=? WHERE job=? AND attempt=?",
                   (STAMP(),msg,job["id"],job["attempts"]+1))
        db.execute("UPDATE jobs SET status=?,reason=?,ready_at=?,updated=? WHERE id=?",
                   (status,msg,time.time()+20,STAMP(),job["id"]))

def execute(db,root,row,batch,halt):
    job=row["id"]; attempt=row["attempts"]+1
    release=root/"versions"/row["version"]
    frozen=json.loads((release/"freeze.json").read_text())
    spec=root/"specs"/(job+".json")
    atomic(spec,dict(id=job,config=json.loads(row["config"]),freeze=frozen))
    logs=root/"logs"
    logs.mkdir(exist_ok=True)
    log=logs/(job+f"-{attempt}.log")
    with db:
        db.execute("UPDATE jobs SET status='running',attempts=?,updated=?,batch=?,reason='' WHERE id=?",(attempt,STAMP(),batch,job))
        db.execute("INSERT INTO runs VALUES(?,?,?,?,NULL,NULL,'running',?,NULL)",(job,attempt,batch,STAMP(),str(log)))
        set_state(db,heartbeat=STAMP(),current=job,health="running")
    print(f"lotto {batch} · {row['alias']} · {job} · tentativo {attempt}",flush=True)
    if (root/"jobs"/job/"result.json").exists():
        finish(db,root,row,attempt,batch)
        return
    proc=None
    try:
        for n,sha in frozen["source_sha256"].items():
            if hash_path(release/"lean/gold"/n)!=sha:raise ValueError("Codice congelato alterato")
        with log.open("a") as stream:
            print(canonical({"event":"start","at":STAMP(),"job":job,"attempt":attempt,"batch":batch,
                "config":row["alias"],"config_sha256":hash_obj(json.loads(row["config"])),
                "version":row["version"],"data_sha256":frozen["inputs"][frozen["grid"]],
                "dates":[frozen["start"],frozen["end"]],"seed":28112026}),file=stream,flush=True)
            cmd=[sys.executable,"-m","lean.gold.run_job",str(spec),str(root/"jobs"/job)]
            env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","PYTHONUNBUFFERED":"1"}
            env.pop("PYTHONPATH",None)
            proc=subprocess.Popen(cmd,cwd=release,stdout=stream,stderr=subprocess.STDOUT,env=env)
            with db:
                db.execute("UPDATE runs SET pid=? WHERE job=? AND attempt=?",(proc.pid,job,attempt))
            live(db,root)
            print(canonical({"event":"worker","at":STAMP(),"pid":proc.pid}),file=stream,flush=True)
            since=time.monotonic()
            last_live=since
            while proc.poll() is None:
                if halt() or time.monotonic()-since>900:
                    proc.terminate()
                    try:proc.wait(5)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                    if halt():return
                    raise TimeoutError("Tempo per configurazione superato (900s)")
                try:proc.wait(timeout=2)
                except subprocess.TimeoutExpired:pass
                with db:
                    set_state(db,heartbeat=STAMP())
                    db.execute("UPDATE jobs SET updated=? WHERE id=?",(STAMP(),job))
                if time.monotonic()-last_live>=10:
                    live(db,root);last_live=time.monotonic()
            if proc.returncode:
                tail=log.read_text(errors="replace").splitlines()
                raise RuntimeError(tail[-1][:450] if tail else f"exit {proc.returncode}")
            finish(db,root,row,attempt,batch)
            result=db.execute("SELECT status,reason,artifact FROM jobs WHERE id=?",(job,)).fetchone()
            print(canonical({"event":"finish","at":STAMP(),**dict(result)}),file=stream,flush=True)
    except Exception as exc:
        with log.open("a") as f:traceback.print_exc(file=f)
        mark_error(db,row,str(exc))
        print("Errore isolato",row["alias"],str(exc),flush=True)
    finally:
        if proc is not None and proc.poll() is None:proc.terminate();proc.wait()

def batch_id(db):
    row=db.execute("SELECT * FROM batches WHERE finished IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    if row:
        count=db.execute("SELECT count(*) FROM runs WHERE batch=?",(row["id"],)).fetchone()[0]
        if count<8 and time.time()-row["epoch"]<3600:return row["id"]
        with db:db.execute("UPDATE batches SET finished=? WHERE id=?",(STAMP(),row["id"]))
    with db:
        return db.execute("INSERT INTO batches(start,epoch) VALUES(?,?)",(STAMP(),time.time())).lastrowid

def snapshot(db):
    return dict(state={r[0]:r[1] for r in db.execute("SELECT * FROM state")},
                counts=dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status")),
                proposals=dict(db.execute("SELECT stage,count(*) FROM proposals GROUP BY stage")),
                refills=db.execute("SELECT count(*) FROM intake_events").fetchone()[0],
                families=db.execute("SELECT count(DISTINCT family) FROM jobs").fetchone()[0],
                cards=db.execute("SELECT count(*) FROM cards").fetchone()[0],
                ready=[dict(r) for r in db.execute("SELECT alias,card,family FROM jobs WHERE status='pending' ORDER BY priority LIMIT 12")],
                recent=[dict(r) for r in db.execute("SELECT alias,status,reason FROM jobs WHERE artifact IS NOT NULL ORDER BY updated DESC LIMIT 3")])

def live(db,root):
    current=state(db,"current")
    active=db.execute("SELECT j.alias,r.pid FROM jobs j JOIN runs r ON r.job=j.id AND r.attempt=j.attempts WHERE j.id=? AND j.status='running'",(current,)).fetchone()
    health=state(db,"health")
    words={"running":"Esecuzione","ready":"Pronto","idle":"In attesa di nuove voci","paused":"In pausa","low_disk":"In attesa di spazio disco","stopped":"Fermo"}
    line=f"{words.get(health,health)} · {active[0]} · processo {active[1]}" if active else words.get(health,health)
    msg=f'{line} · ultimo aggiornamento {state(db,"heartbeat")}.'
    # La pagina si ricarica da file locale: anche Firefox può mostrarla senza server HTTP.
    with tempfile.NamedTemporaryFile("w",dir=root,delete=False) as f:
        f.write('<!doctype html><html lang="it"><meta charset="utf-8"><meta http-equiv="refresh" content="15"><style>body{font:15px system-ui;color:#163a33;background:#f4f8f6;margin:.6em}</style><p>'+escape(msg)+'</p></html>')
    os.replace(f.name,root/"stato.html")


def export_log(db,root):
    """Vista appendibile ricostruita dal registro transazionale, inclusi i tentativi interrotti."""
    versions={r["id"]:json.loads(r["freeze"]) for r in db.execute("SELECT * FROM versions")}
    with tempfile.NamedTemporaryFile("w",dir=root,delete=False) as f:
        for r in db.execute("""SELECT r.*,j.alias,j.version,j.config,j.updated,j.artifact FROM runs r
                            JOIN jobs j ON j.id=r.job ORDER BY r.started,r.job,r.attempt"""):
            item=dict(r)
            ver=versions[item["version"]]
            item.update(config_sha256=hash_obj(json.loads(item.pop("config"))),seed=28112026,
                        data_sha256=ver["inputs"][ver["grid"]],source_sha256=ver["source_sha256"],
                        start_day=ver["start"],end_day=ver["end"])
            f.write(canonical(item)+"\n")
    os.replace(f.name,root/"registro-esecuzioni.jsonl")


def serve(root,once=False,grid=GRID):
    stopped=False
    def stop(*_):
        nonlocal stopped
        stopped=True
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,stop)
    from .dashboard import render
    from .inference import update as update_inference
    with lock(root,"coordinator.lock"),closing(connect(root)) as db:
        recover(db,root)
        with db:set_state(db,coordinator_pid=os.getpid(),heartbeat=STAMP(),current="",health="ready")
        changed=True
        try:
            live(db,root)
            while not stopped:
                paused=state(db,"paused")=="1"
                healthy=shutil.disk_usage(root).free>8*1024**3
                if not paused and healthy:
                    intake.replenish(db,time.time())
                    intake.plan_if_low(db,root,grid)
                has=db.execute("SELECT count(*) FROM jobs WHERE status='pending' AND ready_at<=?",(time.time(),)).fetchone()[0]
                status="paused" if paused else ("low_disk" if not healthy else "idle" if not has else "ready")
                with db:set_state(db,heartbeat=STAMP(),current="",health=status)
                live(db,root)
                if has and not paused and healthy:
                    batch=batch_id(db)
                    j=choose(db,batch)
                    execute(db,root,j,batch,lambda:stopped)
                    with db:set_state(db,current="",health="ready",heartbeat=STAMP())
                    live(db,root)
                    changed=True
                if not paused and not has and not db.execute("SELECT 1 FROM jobs WHERE status IN ('running','pending') LIMIT 1").fetchone():
                    with db:
                        db.execute("UPDATE batches SET finished=? WHERE finished IS NULL",(STAMP(),))
                if changed:
                    intake.analyse(db,root)
                    export_log(db,root)
                    try:
                        update_inference(db,root)
                    except Exception:
                        traceback.print_exc()
                    try:
                        render(db,root)
                    except Exception:
                        traceback.print_exc()
                    changed=False
                if once:break
                if not has or paused or not healthy:
                    for _ in range(15):
                        if stopped:break
                        time.sleep(1)
        finally:
            with db:set_state(db,health="stopped",coordinator_pid="",current="",heartbeat=STAMP())
            live(db,root)
            export_log(db,root)
            render(db,root)

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["register","prepare","serve","once","status","pause","resume","report"])
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--grid",type=Path,default=GRID)
    p.add_argument("--job",help="Mettere in pausa una voce pending o ripristinare una voce in pausa esplicita")
    p.add_argument("--retest-changed",action="store_true",help="Registra versioni distinte con nuovi hash")
    a=p.parse_args();root=a.root.resolve()
    if a.action=="register":register(root,a.grid.resolve(),a.retest_changed)
    elif a.action=="prepare":print(json.dumps(intake.ensure_ready(root,a.grid.resolve())))
    elif a.action in ("serve","once"):serve(root,a.action=="once",a.grid.resolve())
    else:
        with closing(connect(root)) as db:
            if a.action in ("pause","resume"):
                with db:
                    if a.job:
                        needed="pending" if a.action=="pause" else "paused"
                        after="paused" if a.action=="pause" else "pending"
                        rows=list(db.execute("SELECT id,reason FROM jobs WHERE (alias=? OR id=?) AND status=?",(a.job,a.job,needed)))
                        if len(rows)!=1 or (a.action=="resume" and rows[0]["reason"]!="Pausa manuale"):
                            raise ValueError("Nessuna singola voce disponibile per questa transizione")
                        db.execute("UPDATE jobs SET status=?,reason=?,updated=? WHERE id=?",(after,"Pausa manuale" if after=="paused" else "",STAMP(),rows[0]["id"]))
                    else:
                        set_state(db,paused=int(a.action=="pause"))
            if a.action in ("report","pause","resume"):
                from .dashboard import render
                render(db,root)
            print(json.dumps(snapshot(db),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
