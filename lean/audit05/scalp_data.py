"""Build a second time-normalized quote stream directly from vendor archives for 14–16 UTC."""
import json,os,subprocess,zipfile
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj
from .venues import STORE,PUBLIC,sha
ROOT=STORE/'audit05'
QDIR=ROOT/'quotes'
def cached_exness(symbol,ym):
    y,m=ym[:4],ym[4:]
    name=f'Exness_{symbol}_{y}_{m}.zip'
    url=f'https://ticks.ex2archive.com/ticks/{symbol}/{y}/{m}/{name}'
    archive=STORE/'gold/exness-xauusd/raw'/name if symbol=='XAUUSD' else ROOT/'exness'/name
    if not archive.exists():
        archive.parent.mkdir(parents=True,exist_ok=True)
        with urlopen(url,timeout=35) as response, archive.with_suffix('.tmp').open('wb') as f:
            copyfileobj(response,f)
        archive.with_suffix('.tmp').replace(archive)
    return archive,url

def compile_tool():
    QDIR.mkdir(mode=0o700,parents=True,exist_ok=True)
    src=Path(__file__).with_name('quotes.cpp');exe=ROOT/('extract-'+sha(src)[:16])
    if not exe.is_file():
        subprocess.run(['g++','-std=c++17','-O2',str(src),'-o',str(exe)],check=True)
    return exe

def extract(exe,filename,venue,symbol,ym):
    identity=sha(filename)
    target=QDIR/f'{venue}-{symbol}-{ym}-{identity[:12]}-{exe.name[-8:]}.ticks'
    stats=target.with_suffix('.json')
    if not target.exists() or not stats.exists():
        with zipfile.ZipFile(filename) as archive:
            entries=[r.filename for r in archive.infolist() if r.filename.lower().endswith('.csv')]
        if len(entries)!=1:raise ValueError(entries)
        with target.with_suffix('.tmp').open('wb') as f:
            reader=subprocess.Popen(['unzip','-p',str(filename),entries[0]],stdout=subprocess.PIPE)
            try:
                proc=subprocess.run([str(exe),venue],stdin=reader.stdout,stdout=f,stderr=subprocess.PIPE,check=True)
            finally:
                reader.stdout.close()
                status=reader.wait()
            if status:raise RuntimeError('Invalid source zip or CRC')
        j=json.loads(proc.stderr)
        if target.with_suffix('.tmp').stat().st_size != j['session_distinct']*24:raise ValueError('Invalid records')
        target.with_suffix('.tmp').replace(target);stats.write_text(json.dumps(j))
    return dict(symbol=symbol,venue=venue,month=ym,input_sha256=identity,stream_sha256=sha(target),**json.loads(stats.read_text()))

def build():
    exe=compile_tool();records=[]
    for year in (2023,2024):
        for month in range(1,13):
            ym=f'{year}{month:02d}'
            for symbol,dir_ in [('XAUUSD','gold'),('EURUSD','forex')]:
                archive=STORE/dir_/'archives'/f'DAT_ASCII_{symbol}_T_{ym}.zip'
                records.append(extract(exe,archive,'HistData',symbol,ym))
                try:
                    archive,url=cached_exness(symbol,ym)
                except OSError as e:
                    records.append(dict(venue='Exness',symbol=symbol,month=ym,error=str(e)));continue
                records.append(dict(url=url,**extract(exe,archive,'Exness',symbol,ym)))
            (PUBLIC/'fonti-tick.json').write_text(json.dumps(records,indent=2)+'\n')
    print('acquired',len(records),'market-months')
if __name__=='__main__':build()
