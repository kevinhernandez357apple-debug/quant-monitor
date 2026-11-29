"""Decode complete vendor archives independently and keep only executable-quote derivatives."""
from pathlib import Path
from subprocess import Popen,PIPE,run
import json
import sys
import time
import numpy as np
from .crypto_data import PRIVATE,PUBLIC,digest,store,work


def normalize(rec,exe):
    if 'error' in rec:return rec
    src=PRIVATE/rec['name']; name=src.name+'.'+digest(Path(__file__).with_name('crypto_decode.cpp'))[:10]
    dest=PRIVATE/(name+'.bin');note=PRIVATE/(name+'.qa.json')
    if dest.exists() and note.exists():return json.loads(note.read_bytes())
    if digest(src)!=rec['sha256']:raise ValueError(src)
    sym=(rec['asset']+'USDT') if rec['venue']=='Bybit' else ('XBT' if rec['asset']=='BTC' else 'ETH')+'/USD'
    cmd=['unzip','-p',str(src)] if rec['venue']=='Bybit' else ['gzip','-dc',str(src)]
    tmp=dest.with_suffix('.tmp')
    with Popen(cmd,stdout=PIPE) as stream,tmp.open('wb') as out:
        proc=run([str(exe),rec['venue'],sym],stdin=stream.stdout,stdout=out,stderr=PIPE)
        stream.stdout.close()
        if proc.returncode or stream.wait():raise ValueError((src,proc.stderr.decode()[-250:]))
    tmp.replace(dest)
    a=np.memmap(dest,dtype='f8',mode='r').reshape(-1,24) if dest.stat().st_size else np.empty((0,24))
    qa=dict(**json.loads(proc.stderr),**rec,path=dest.name,decoded_sha256=digest(dest),minute_rows=len(a),
            first_us=int(a[0,2]) if len(a) else None,last_us=int(a[-1,3]) if len(a) else None)
    store(note,qa);print(rec['venue'],rec['asset'],rec['date'],len(a),qa['update_gaps'],flush=True);return qa


def run_pipeline():
    code=Path(__file__).with_name('crypto_decode.cpp');exe=PRIVATE/('bin-'+digest(code)[:12])
    if not exe.exists():run(['c++','-O3','-std=c++17',str(code),'-o',str(exe)],check=True)
    # Start normalizing completed days while acquisition continues.
    finished={}
    while True:
        for fp in sorted(PRIVATE.glob('*.gz.json'))+sorted(PRIVATE.glob('*.zip.json')):
            if fp.name not in finished:
                rec=json.loads(fp.read_bytes());finished[fp.name]=normalize(rec,exe)
        if (PUBLIC/'fonti.json').exists():break
        time.sleep(1)
    original=json.loads((PUBLIC/'fonti.json').read_bytes());out=[]
    for x in original:
        if 'name' in x and x['name']+'.json' in finished:out.append(finished[x['name']+'.json'])
        elif 'name' in x:out.append(normalize(x,exe))
        else:out.append(x)
    store(PUBLIC/'qualita.json',out)


if __name__=='__main__':run_pipeline()
