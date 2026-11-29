"""Freeze public HistData inputs and decode fixed UTC sessions into private read-only snapshots."""
from datetime import date,datetime,timezone
import calendar, hashlib, json, os, subprocess, sys
from pathlib import Path
from zipfile import ZipFile

BASE=Path.home()/'.local/share/quant-monitor'
CACHE=BASE/'scalp05'
CODE=Path(__file__).resolve().parent
OUT=CODE.parents[1]/'risultati/SCALP-05'

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def inputs(a):
    sources={}
    for folder in (BASE/'market-downloads',BASE/('gold' if a=='XAUUSD' else 'forex')/'archives'):
        for p in sorted(folder.glob(f'DAT_ASCII_{a}_T_*.zip')):
            key=p.stem[-6:]
            if key.isdecimal():sources[key]=p
    return sources

def build():
    root=CACHE/'ticks';root.mkdir(mode=0o700,exist_ok=True,parents=True)
    program=CACHE/('extract-'+digest(CODE/'extract.cpp')[:12])
    if not program.exists():subprocess.run(['g++','-O3','-std=c++17',str(CODE/'extract.cpp'),'-o',str(program)],check=True)
    plan=json.loads((OUT/'input.json').read_bytes())
    for a,li in plan['assets'].items():
        location=inputs(a)
        for mo,row in sorted(li.items(),reverse=True):
            if mo<"200906" or mo>"202611":continue
            key=a+mo; p=location[mo]; target=root/(key+'.bin');log=root/(key+'.json')
            if log.exists() and target.exists() and json.loads(log.read_bytes())['source']==row['sha256']: continue
            if digest(p)!=row['sha256']:raise ValueError(mo)
            with ZipFile(p) as z:
                names=[s for s in z.namelist() if s.lower().endswith('.csv')]
                if len(names)!=1:raise ValueError(names)
            tmp=target.with_suffix('.tmp')
            dt=datetime.strptime(mo,'%Y%m').replace(tzinfo=timezone.utc)
            with subprocess.Popen(['unzip','-p',str(p),names[0]],stdout=subprocess.PIPE) as pipe:
                r=subprocess.run([str(program),str(tmp),str(int(dt.timestamp()))],stdin=pipe.stdout,stdout=subprocess.PIPE,check=True);pipe.stdout.close()
                if pipe.wait()!=0:raise IOError(p)
            os.replace(tmp,target)
            nums=list(map(int,r.stdout.split()))
            log.write_text(json.dumps(dict(source=row['sha256'],extractor=digest(CODE/'extract.cpp'),counts=nums,session_sha=digest(target))))
        print(a,len(li),flush=True)

def seal():
    assets={}
    for a in ('XAUUSD','EURUSD'):
        assets[a]={m:dict(sha256=digest(p),bytes=p.stat().st_size) for m,p in sorted(inputs(a).items())}
    out=OUT/'input.json'
    with out.open('x') as f:json.dump(dict(utc=datetime.now(timezone.utc).isoformat(),layout='HistData UTC-5, session 14:00-15:00 UTC, same timestamp combined using lowest bid/highest ask, first subsequent quote retained for exit; nonpositive/crossed or backwards discarded',assets=assets),f)
if __name__=='__main__':
    if sys.argv[1]=='seal':seal()
    elif sys.argv[1]=='build':build()
