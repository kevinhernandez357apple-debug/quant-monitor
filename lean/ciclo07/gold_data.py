"""Ingest original quotes once; raw third-party data stays in a private cache."""
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError,URLError
import calendar,gzip,hashlib,json,subprocess,shutil,zipfile,time,sys

CODE=Path(__file__).resolve().parent
PUBLIC=CODE.parents[1]/'risultati/CICLO-07/GOLD-M15-RETEST-01'
STORE=Path.home()/'.local/share/quant-monitor'
CACHE=STORE/'ciclo07/gold'
RAW=CACHE/'quotes'
STARTS={'HistData':'200903','Exness':'201911'}
ENDS={'HistData':'202611','HistData-EU':'202611','Exness':'202512'}


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def save(path,obj):
    data=json.dumps(obj,allow_nan=False,separators=(',',':')).encode()
    tmp=path.with_suffix('.tmp');tmp.write_bytes(gzip.compress(data,mtime=0) if path.suffix=='.gz' else data+b'\n');tmp.replace(path)


def months(left,right):
    year,month=int(left[:4]),int(left[4:])
    while f'{year:04d}{month:02d}'<=right:
        yield f'{year:04d}{month:02d}'
        month+=1
        if month>12:year+=1;month=1


def source(venue,ym):
    if venue=='HistData':
        f=f'DAT_ASCII_XAUUSD_T_{ym}.zip'
        for folder in ('gold/archives','market-downloads'):
            path=STORE/folder/f
            if path.exists():return path,None
        raise FileNotFoundError(f)
    name=f'Exness_XAUUSD_{ym[:4]}_{ym[4:]}.zip'
    url=f'https://ticks.ex2archive.com/ticks/XAUUSD/{ym[:4]}/{ym[4:]}/{name}'
    existing=STORE/'gold/exness-xauusd/raw'/name
    if existing.exists():return existing,url
    cache=CACHE/'exness';cache.mkdir(parents=True,exist_ok=True,mode=0o700);path=cache/name
    if not path.exists():
        for attempt in range(3):
            try:
                with urlopen(url,timeout=45) as response,path.with_suffix('.partial').open('wb') as out:
                    shutil.copyfileobj(response,out)
                with zipfile.ZipFile(path.with_suffix('.partial')) as z: z.infolist()
                path.with_suffix('.partial').replace(path);break
            except HTTPError as e:
                if e.code in (403,404):raise
                if attempt==2:raise
                time.sleep(2**attempt)
            except (OSError,zipfile.BadZipFile):
                if attempt==2:raise
                time.sleep(2**attempt)
    return path,url


def run(venue):
    RAW.mkdir(parents=True,exist_ok=True,mode=0o700)
    code=CODE/'gold_decode.cpp';binary=CACHE/('decode-'+sha(code)[:16])
    if not binary.exists():
        p=binary.with_suffix('.'+venue);subprocess.run(['g++','-O3','-std=c++17',str(code),'-o',str(p)],check=True);p.replace(binary)
    output=[]
    for month in months(STARTS[venue],ENDS[venue]):
        try:path,url=source(venue,month)
        except (FileNotFoundError,HTTPError,URLError) as exc:
            output.append(dict(month=month,venue=venue,missing=True,error=type(exc).__name__,status=getattr(exc,'code',None)))
            continue
        identity=sha(path); dest=RAW/f'{venue}-{month}-{identity[:12]}-{sha(code)[:8]}.bin'
        meta=dest.with_suffix('.json')
        if not (dest.exists() and meta.exists()):
            with zipfile.ZipFile(path) as z:
                member,=[n for n in z.namelist() if n.lower().endswith('.csv')]
            p=dest.with_suffix('.partial')
            day_start=int(datetime(int(month[:4]),int(month[4:]),1,tzinfo=timezone.utc).timestamp())
            with subprocess.Popen(['unzip','-p',str(path),member],stdout=subprocess.PIPE) as archive:
                ans=subprocess.run([str(binary),venue,str(day_start),str(p)],stdin=archive.stdout,capture_output=True,check=True)
                archive.stdout.close()
                if archive.wait()!=0:raise ValueError('Invalid ZIP')
            result=json.loads(ans.stdout)
            if p.stat().st_size!=result['count']*16:raise ValueError('Invalid binary quote size')
            p.replace(dest)
            save(meta,dict(**result,input_sha256=identity,normalized_sha256=sha(dest)))
        output.append(dict(venue=venue,month=month,url=url,**json.loads(meta.read_text())))
        save(PUBLIC/f'feed-{venue}.json',output)
    save(PUBLIC/f'feed-{venue}.json',output)
    print(venue,len(output),'archives')


if __name__=='__main__':run(sys.argv[1])
