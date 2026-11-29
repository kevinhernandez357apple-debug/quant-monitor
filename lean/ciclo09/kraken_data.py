"""Fetch only the frozen free days; validate downloaded gzip streams and hash derived minute anchors."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timezone
import gzip,json,subprocess,time
from pathlib import Path
import requests
import numpy as np
from lean.ciclo09.kraken_plan import OUT,ROOT,PRIVATE,digest
from lean.ciclo08.crypto_data import store
from lean.ciclo08.crypto_engine import MIN

def process(job,exe):
    a,d,url=job['asset'],job['day'],job['url'];path=PRIVATE/f"{a}-{d}.csv.gz";err=None
    for attempt in range(3):
        if path.exists():break
        part=path.with_suffix('.partial')
        try:
            with requests.get(url,timeout=(8,30),stream=True) as resp:
                resp.raise_for_status();size=resp.headers.get('Content-Length')
                if int(size or 0)>140*1024**2:raise ValueError('Frozen per-file allocation exceeded')
                with part.open('wb') as f:
                    for chunk in resp.iter_content(1024*512):
                        f.write(chunk)
                        if f.tell()>140*1024**2:raise ValueError('Excessive file')
                if size and part.stat().st_size!=int(size):raise OSError('Incomplete file')
            part.replace(path);break
        except (ValueError,requests.RequestException,OSError) as ex:
            part.unlink(missing_ok=True);err=str(ex)
            if isinstance(ex,requests.HTTPError) and ex.response.status_code in (401,403,404):break
            time.sleep(1+attempt)
    rec=dict(job)
    if not path.exists():return dict(rec,accepted=False,reason=err)
    rec.update(sha256=digest(path),bytes=path.stat().st_size)
    dest=path.with_suffix('.bbo');symbol=job.get('native_symbol',('XBT' if a=='BTC' else a)+'/USD')
    tmp=dest.with_suffix('.decoding')
    with subprocess.Popen(['gzip','-dc',str(path)],stdout=subprocess.PIPE) as z,tmp.open('wb') as f:
        proc=subprocess.run([str(exe),'Kraken',symbol],stdin=z.stdout,stdout=f,stderr=subprocess.PIPE)
        z.stdout.close();ecode=z.wait()
    if proc.returncode or ecode:
        tmp.unlink(missing_ok=True);return dict(rec,accepted=False,reason=f'Invalid stream/schema/CRC: {proc.stderr.decode()[-160:]}')
    tmp.replace(dest)
    qa=json.loads(proc.stderr);day=int(datetime.fromisoformat(d+'T00:00:00+00:00').timestamp()*1e6)
    grid=np.memmap(dest,dtype='float64',mode='r').reshape(-1,24) if dest.stat().st_size else np.empty((0,24))
    grid=grid[(grid[:,0]>=day)&(grid[:,0]<day+86400e6)]
    if len(grid) and ((np.diff(grid[:,0])<=0).any() or (grid[:,9]<=grid[:,8]).any() or (grid[:,10:12]<=0).any()):
        raise ValueError('Negative size/crossed close or unordered timestamps')
    accepted=len(grid)>=1152
    return dict(rec,accepted=bool(accepted),reason=None if accepted else 'less than 80% of UTC minutes',
            minutes=len(grid),events=int(grid[:,1].sum()),max_empty_minutes=int(max(np.diff(np.r_[day-MIN,grid[:,0],day+86400e6])/MIN-1)),
            first_received_us=int(grid[0,2]) if len(grid) else None,last_received_us=int(grid[-1,3]) if len(grid) else None,
            qa=qa,decoded_sha256=digest(dest),first_at_base_minutes=int((grid[:,12]>0).sum()),first_at_stress_minutes=int((grid[:,18]>0).sum()))
def grid_for(rec):
    path=PRIVATE/f"{rec['asset']}-{rec['day']}.csv.bbo"
    if digest(path)!=rec['decoded_sha256']:raise ValueError('Changed derivative')
    t=int(datetime.fromisoformat(rec['day']+'T00:00:00+00:00').timestamp()*1e6)
    grid=np.zeros((2880,24));grid[:,0]=np.arange(t-1440*MIN,t+1440*MIN,MIN)
    a=np.memmap(path,mode='r',dtype='float64').reshape(-1,24);a=a[(a[:,0]>=t)&(a[:,0]<t+1440*MIN)]
    grid[((a[:,0]-grid[0,0])/MIN).astype(int)]=a
    return grid
def main():
    protocol=json.loads((OUT/'protocollo.json').read_text());PRIVATE.mkdir(mode=0o700,exist_ok=True,parents=True)
    cpp=ROOT/'lean/ciclo08/crypto_decode.cpp';exe=PRIVATE/('decode-'+digest(cpp)[:12])
    if not exe.exists():subprocess.run(['c++','-O3','-std=c++17',str(cpp),'-o',str(exe)],check=True)
    dest=OUT/'fonti.json'
    if dest.exists():
        original=json.loads(dest.read_bytes())
        # A renamed pair's successful replacement lives under the economic symbol.
        # Replaying the original negative receipt must never overwrite that private tape.
        for rec in original:
            if rec['accepted']:
                path=PRIVATE/f"{rec['asset']}-{rec['day']}.csv.gz"
                if not path.exists() or not path.with_suffix('.bbo').exists():process(rec,exe)
                if digest(path)!=rec['sha256'] or digest(path.with_suffix('.bbo'))!=rec['decoded_sha256']:raise ValueError('Original receipt drift')
        print('Verified frozen original retrieval. Run kraken_symbols for the alias amendment.');return
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda j:process(j,exe),protocol['requested']))
    if sum(r.get('bytes',0) for r in results)>3*(1<<30):raise ValueError('Private storage limit')
    dest=OUT/'fonti.json';prior=json.loads(dest.read_text()) if dest.exists() else None
    if prior is not None and prior!=results:raise ValueError('Existing sample changed. Version it separately.')
    store(dest,results);print([(r['day'],r['asset'],r['accepted'],r.get('minutes')) for r in results],flush=True)
if __name__=='__main__':main()
