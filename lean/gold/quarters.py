"""Build the optional M15 grid from frozen raw ZIPs and reconcile every H1 from it."""
import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

import numpy as np

PRICES = [s+"_"+c for s in ("bid","ask") for c in ("open","high","low","close")]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def month_rows(root, binary, record):
    month=record["month"]
    name=f"DAT_ASCII_XAUUSD_T_{month}"
    files=[p for d in (root/"archives",root.parent/"market-downloads") for p in d.glob(name+"*.zip")]
    archive=next((p for p in files if sha(p)==record["zip_sha256"]),None)
    if archive is None: raise ValueError("Missing frozen archive "+month)
    first=datetime.strptime(month,"%Y%m").replace(tzinfo=timezone(timedelta(hours=-5)))
    days=calendar.monthrange(first.year,first.month)[1]
    member=name+".csv"
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryFile() as result, z.open(member) as reader:
        digest=hashlib.sha256()
        with subprocess.Popen([str(binary),month,str(days)],stdin=subprocess.PIPE,stderr=subprocess.PIPE,stdout=result) as proc:
            with proc.stdin as pipe:
                while chunk:=reader.read(1<<20):
                    digest.update(chunk)
                    pipe.write(chunk)
            log=proc.stderr.read().decode()
            if proc.wait() or int(log.split()[0])!=record["ticks"]: raise ValueError(f"{month}: {log}")
        if digest.hexdigest()!=record["csv_sha256"]: raise ValueError("Raw CSV digest mismatch "+month)
        result.seek(0)
        raw=result.read()
        if not raw: return np.empty((0,14))
        rows=np.loadtxt(io.BytesIO(raw),delimiter=",",ndmin=2)
    rows[:,0]=first.timestamp()+900*rows[:,0]
    rows[:,9]=rows[:,0]+rows[:,9]/1000
    rows[:,10]=rows[:,0]+rows[:,10]/1000
    return rows


def reconcile(source, values):
    groups=values[:,0].astype("i8")//3600*3600
    ids=np.r_[0,np.flatnonzero(np.diff(groups))+1]
    ends=np.r_[ids[1:]-1,len(groups)-1]
    with np.load(source,allow_pickle=False) as h:
        if not np.array_equal(groups[ids],h["time"]): raise ValueError("H1 timestamp discrepancy")
        for i,key in enumerate(PRICES,1):
            v=values[:,i]
            field=key.split("_")[1]
            if field=="open": found=v[ids]
            elif field=="close": found=v[ends]
            elif field=="high": found=np.maximum.reduceat(v,ids)
            else: found=np.minimum.reduceat(v,ids)
            if not np.array_equal(h[key],found): raise ValueError(f"H1 price discrepancy {key}")
        for j,key in ((9,"first_tick_utc"),(10,"last_tick_utc")):
            if not np.allclose(h[key],values[ids if j==9 else ends,j],rtol=0,atol=0.000001):
                raise ValueError(f"H1 timestamp mismatch {key}")
        for j,key in ((11,"ticks"),(12,"minutes_present")):
            if not np.array_equal(h[key],np.add.reduceat(values[:,j],ids)):
                raise ValueError(f"H1 count mismatch {key}")
    return len(ids)


def build(root,output,workers):
    snapshot=root/"data"
    input_manifest=snapshot/"manifest.json"
    h=json.loads(input_manifest.read_text())
    if sha(snapshot/"XAUUSD.npz")!=h["npz_sha256"]: raise ValueError("Input H1 changed")
    cpp=Path(__file__).parents[1]/"forex/histdata_hours.cpp"
    patch=Path(__file__).with_name("histdata_resolution.patch").resolve()
    if sha(cpp)!=h["cpp_sha256"]: raise ValueError("Tick parser changed from H1 run")
    if output.exists(): raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        work=Path(temporary)
        patched=work/"quarters.cpp"
        subprocess.run(["patch","--batch","--fuzz=0","-i",str(patch),"--output="+str(patched),str(cpp.resolve())],check=True)
        binary=work/"reduce"
        subprocess.run(["g++","-std=c++17","-O3",str(patched),"-o",str(binary)],check=True)
        chunks=[]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for idx,block in enumerate(pool.map(lambda r:month_rows(root,binary,r),h["sources"]),1):
                chunks.append(block)
                if idx%24==0: print(idx,"archives",flush=True)
        values=np.concatenate(chunks)
        cutoff=datetime.fromisoformat(h["last_bar_end_utc"]).timestamp()
        values=values[values[:,0]+900<=cutoff]
        checks=reconcile(snapshot/"XAUUSD.npz",values)
        names=["time",*PRICES,"first_tick_utc","last_tick_utc","ticks","minutes_present","minutes_rejected"]
        data={k:values[:,i].astype("i8" if i in (0,11,12,13) else "f8") for i,k in enumerate(names)}
        dest=work/"data";dest.mkdir()
        np.savez_compressed(dest/"XAUUSD.npz",**data)
        meta=dict(version="GOLD-M15-1",source_h1_manifest_sha256=sha(input_manifest),
                  utc_epoch_units="Unix seconds, first_tick_utc / last_tick_utc have millisecond precision",
                  names=names,rows=len(values),checked_h1=checks,source_zip_count=len(h["sources"]),
                  first=datetime.fromtimestamp(values[0,0],timezone.utc).isoformat(),
                  end_exclusive=datetime.fromtimestamp(values[-1,0]+900,timezone.utc).isoformat(),
                  intrabar="Simultaneous paired open/close and individual side extrema. No sequence between extrema inferred.",
                  initial_quality="Use same eligible-history clock and funding model as H1. Elapsed years prior to 2009-06 are sparse.",
                  source_cpp_sha256=sha(cpp),patch_sha256=sha(patch),builder_sha256=sha(Path(__file__)),
                  npz_sha256=sha(dest/"XAUUSD.npz"))
        (dest/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n")
        dest.rename(output)
        print(output,checks,"H1 matched",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/".local/share/quant-monitor/gold")
    p.add_argument("--output",type=Path)
    p.add_argument("--workers",type=int,choices=(1,2,3,4),default=2)
    args=p.parse_args()
    os.umask(0o077)
    with (args.root/".quarters.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        build(args.root,args.output or args.root/"data-m15",args.workers)
