"""Congela i tick HistData XAU/USD in H1 UTC. Invocare con la venv di Quant Monitor."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import UTC, date, datetime, timedelta
import fcntl
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zoneinfo import ZoneInfo

from lean.forex.fxdata import HEADER, REDUCER, compile_reducer, reduce_month, iso, sha
from quant_monitor.common import STATE
from quant_monitor.lean_quotes import month_arg, months

NY = ZoneInfo("America/New_York")
HOUR = timedelta(hours=1)
CUTOFF = datetime(2026, 11, 28, 0, 0, tzinfo=UTC)
FIRST = date(2009,3,1)
LAST = date(2026,11,1)


def expected(at):
    """Ora UTC contenente almeno una parte della sessione nominale metalli OANDA BVI."""
    local = at.astimezone(NY)
    if local.weekday() == 5 or (local.weekday()==4 and local.hour>=17) or (local.weekday()==6 and local.hour<18):
        return False
    return local.hour != 17


def reuse_local(root, period, previous):
    name = f"DAT_ASCII_XAUUSD_T_{period:%Y%m}.zip"
    target = root/"archives"/name
    if target.exists() or list((STATE/"market-downloads").glob(name[:-4]+"*.zip")):
        return
    for folder in previous:
        source = folder/f"hist_{period:%Y_%m}.zip"
        if source.is_file():
            # The normalized archive name is confirmed by reduce_month via the internal member.
            with NamedTemporaryFile(dir=target.parent,delete=False) as out:
                tmp=Path(out.name)
                try:
                    with source.open("rb") as f: shutil.copyfileobj(f,out)
                    out.flush()
                    os.replace(tmp,target)
                finally: tmp.unlink(missing_ok=True)
            return


def assemble(root, output, periods, inputs, as_of):
    with TemporaryDirectory(dir=output.parent) as tmp:
        dest = Path(tmp)/"data"
        dest.mkdir()
        frozen = dest/"XAUUSD.csv.gz"
        first = last = None
        sources = []
        yearly = {}
        month_stats = {}
        # This static UTC lower bound avoids counting prior years as missing.
        begin = datetime(periods[0].year, periods[0].month, 1, tzinfo=UTC)
        for p in periods:
            month_stats[p.strftime("%Y-%m")] = dict(regular_hours=0,observed_regular_hours=0,
                    hours=0,positive_open_spread=0,rejected_minutes=0,ticks=0,days=set())
        with frozen.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb",mtime=0) as gz, \
                io.TextIOWrapper(gz,encoding="ascii",newline="") as fp:
            writer = csv.writer(fp,lineterminator="\n")
            writer.writerow(HEADER)
            for period, (source, info) in zip(periods,inputs,strict=True):
                sources.append(info)
                with source.open() as fold:
                    contents = list(csv.reader(fold))
                for i,r in enumerate(contents):
                    t=datetime.fromisoformat(r[0])
                    if t+HOUR > as_of: continue
                    # Last observed fragment of an ongoing specific source month: if last tick
                    # precedes minute 59 there is no evidence that this final H1 was complete.
                    closing=datetime.fromisoformat(r[10])
                    if period==as_of.astimezone(ZoneInfo("Etc/GMT+5")).date().replace(day=1) and i==len(contents)-1 and closing < t+timedelta(minutes=59):
                        continue
                    if last is not None and t<=last: raise ValueError(f"Duplicate or reversed H1 at {t}")
                    first=first or t
                    last=t
                    prices=list(map(float,r[1:9]))
                    bo,bh,bl,bc,ao,ah,al,ac=prices
                    if not (0<bl<=min(bo,bc)<=max(bo,bc)<=bh and 0<al<=min(ao,ac)<=max(ao,ac)<=ah and all(prices[j]<=prices[j+4] for j in range(4))):
                        raise ValueError(f"OHLC invalid {r[0]}")
                    first_tick=datetime.fromisoformat(r[9])
                    if not t<=first_tick<=closing<t+HOUR: raise ValueError(f"Tick bounds {r[0]}")
                    m=month_stats[t.strftime("%Y-%m")]
                    m["hours"]+=1
                    m["observed_regular_hours"]+=int(expected(t))
                    m["positive_open_spread"]+=int(ao>bo)
                    m["rejected_minutes"]+=int(r[13])
                    m["ticks"]+=int(r[11])
                    m["days"].add(t.date().isoformat())
                    writer.writerow(r)
        if first is None: raise ValueError("Empty snapshot")
        t=begin
        while t<last+HOUR:
            m=month_stats[t.strftime("%Y-%m")]
            m["regular_hours"]+=int(expected(t))
            t+=HOUR
        for key,m in month_stats.items():
            m["days"]=len(m["days"])
            y=yearly.setdefault(key[:4],{k:0 for k in m})
            for k,v in m.items(): y[k]+=v
        for y in [*yearly.values(),*month_stats.values()]:
            y["nominal_session_coverage"]=y["observed_regular_hours"]/max(1,y["regular_hours"])
        # Numerical grid writer uses system NumPy while the downloader uses project's venv.
        subprocess.run(["/usr/bin/python3",str(Path(__file__).with_name("grid.py")),str(frozen),str(dest/"XAUUSD.npz")],check=True)
        prop=Path.home()/".local/opt/quant-monitor-lean/source/Data/symbol-properties/symbol-properties-database.csv"
        line=next(l.strip() for l in prop.read_text().splitlines() if l.startswith("oanda,XAUUSD,cfd,"))
        manifest=dict(version="GOLD-H1-1",symbol="XAUUSD",provider="HistData paired indicative XAU/USD OTC quotes",
                unit="USD per troy ounce",mapping="Research CFD simulation using LEAN OANDA XAUUSD instrument parameters and HistData quote feed",
                provider_url="https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/xauusd",
                source_guide="https://www.histdata.com/f-a-q/",license="Local personal backtesting from publicly offered downloads; no redistribution licence assumed.",
                contract_row=line,contract_file_sha256=sha(prop),source_clock="UTC-05:00, fixed",
                regular_calendar="Hours intersecting Sunday–Friday 18:05–16:59 America/New_York. Holidays not removed; indicator of coverage, not a broker fill promise.",
                schema_csv=HEADER,time_convention="time = start UTC. Signals based on OHLC are available at time+3600. First/last opening/closing quotes are actual first/last simultaneous ticks kept within that hour. NPZ timestamps UTC epoch seconds; first/last have millisecond resolution.",
                freshness="Last incomplete monthly source H1 with final tick before minute 59 is excluded. Interior lulls are preserved without imputation.",
                source_first_catalog_month=str(periods[0]),requested_last_month=str(periods[-1]),as_of_utc=iso(as_of),
                first_start_utc=iso(first),last_start_utc=iso(last),last_bar_end_utc=iso(last+HOUR),
                first_utc=iso(first),last_utc=iso(last+HOUR),hour_count=sum(y["hours"] for y in yearly.values()),
                ticks=sum(m["ticks"] for m in sources),yearly=yearly,monthly=month_stats,sources=sources,
                csv_sha256=sha(frozen),npz_sha256=sha(dest/"XAUUSD.npz"),
                converter_sha256=sha(Path(__file__)),grid_writer_sha256=sha(Path(__file__).with_name("grid.py")),
                cpp_sha256=sha(REDUCER))
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        dest.rename(output)
        return manifest


def build(args):
    if not args.as_of.tzinfo: raise ValueError("as-of richiede UTC/offset")
    root=args.root
    for d in (root,root/"archives",root/"shards"): d.mkdir(exist_ok=True,parents=True,mode=0o700)
    output=args.output or root/"data"
    if output.exists(): raise FileExistsError(f"Snapshot esistente {output}; usare un output nuovo")
    periods=list(months(args.first,args.last))
    binary=compile_reducer(root/"shards")
    def job(p):
        reuse_local(root,p,args.extra_archive)
        return reduce_month(root,"XAUUSD",p,binary,args.download)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results=[]
        for p,result in zip(periods,pool.map(job,periods),strict=True):
            print(p,result[1]["ticks"],flush=True)
            results.append(result)
    info=assemble(root,output,periods,results,args.as_of)
    print(f"{output}: {info['hour_count']} H1, {info['first_start_utc']} - {info['last_bar_end_utc']}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=STATE/"gold")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--first",type=month_arg,default=FIRST)
    parser.add_argument("--last",type=month_arg,default=LAST)
    parser.add_argument("--as-of",type=datetime.fromisoformat,default=CUTOFF)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=4)
    parser.add_argument("--extra-archive",type=Path,action="append",default=[])
    parser.add_argument("--download",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    args.root.mkdir(exist_ok=True,parents=True)
    with (args.root/".data.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        build(args)
