"""Controllo campionato attraverso gli anni. Gli archivi M1 e tick restano privati."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import hashlib
import io
import lzma
from pathlib import Path
import struct
import urllib.request
import zipfile

from .clock_transitions import digest, read, save
from .funding_check import ROOT


def decimal_price(value):
    return Decimal(value.decode() if isinstance(value,bytes) else value)


def sample_csv(path, hours):
    groups = {h.strftime('%Y%m%d %H').encode(): [] for h in hours}
    month = hours[0].strftime('%Y%m')
    with zipfile.ZipFile(path) as z, z.open(f'DAT_ASCII_XAUUSD_T_{month}.csv') as inp:
        for row in inp:
            key = row[:11]
            if key in groups:
                stamp,bid,ask,_=row.split(b',')
                ms = int(stamp[11:13])*60000 + int(stamp[13:15])*1000 + int(stamp[15:18])
                groups[key].append((ms,decimal_price(bid),decimal_price(ask)))
    return list(groups.values())


def minute_bars(ticks):
    result=defaultdict(list)
    invalid=set()
    latest=-1
    for ms,bid,ask in ticks:
        minute=ms//60000
        if bid<=0 or ask<bid or ms<latest-1000:
            invalid.add(minute)
        latest=max(latest,ms)
        result[minute].append((ms,bid,ask))
    bars={}
    for m,rows in result.items():
        if m in invalid:
            continue
        ordered=sorted(rows,key=lambda x:x[0])
        prices=[]
        for k in (1,2):
            side=[r[k] for r in ordered]
            prices.extend((side[0],max(side),min(side),side[-1]))
        bars[m]=tuple(prices)
    return bars


def mirror_hour(hour, revision, cache, tree):
    key=hour.strftime('%Y_%m')
    sides=[]
    hashes={}
    for name in ('bid','ask'):
        file=f'xauusd/{name}/m1/xauusd_{name}_m1_{key}.csv'
        if file not in tree:
            return {},{}
        source=cache/file
        if not source.exists():
            u='https://raw.githubusercontent.com/kevingtlin/Market-Data-Lab/'+revision+'/'+file
            with urllib.request.urlopen(u,timeout=45) as response:
                body=response.read()
            source.parent.mkdir(exist_ok=True,parents=True)
            if hashlib.sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()!=tree[file]:
                raise ValueError('Mirror remoto a revisione diversa')
            source.write_bytes(body)
        body=source.read_bytes()
        if hashlib.sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()!=tree[file]:
            raise ValueError('Impronta Git locale diversa dal manifest')
        hashes[name]=dict(git_blob=tree[file],sha256=hashlib.sha256(body).hexdigest())
        start=int(hour.timestamp())*1000
        ref={}
        for row in csv.DictReader(io.StringIO(body.decode())):
            t=int(row['timestamp'])
            if start<=t<start+3600000:
                minute=(t-start)//60000
                if minute in ref or t%60000!=0:
                    raise ValueError('Due etichette per lo stesso minuto')
                ref[minute]=tuple(decimal_price(row[k]) for k in ('open','high','low','close'))
        sides.append(ref)
    return {m:sides[0][m]+sides[1][m] for m in set(sides[0])&set(sides[1])},hashes


def run_sample(hour, gold, archive_hashes, revision, tree):
    cache=gold/'archives/dukascopy-clock'
    stamp=datetime.fromisoformat(hour)
    name=f'DAT_ASCII_XAUUSD_T_{stamp:%Y%m}.zip'
    z=next(p for parent in (gold/'archives',gold.parent/'market-downloads') for p in parent.glob(name[:-4]+'*.zip')
           if digest(p)==archive_hashes[stamp.strftime('%Y%m')])
    hist=sample_csv(z,[stamp-timedelta(hours=h) for h in (5,4)])
    mirror,hashes=mirror_hour(stamp,revision,cache/'source',tree)
    result=dict(zip_sha256=archive_hashes[stamp.strftime('%Y%m')],mirror_side_hashes=hashes,mirror_minutes=len(mirror))
    matches=[]
    for off,rows in zip((5,4),hist,strict=True):
        bars=minute_bars(rows)
        overlaps=set(bars)&set(mirror)
        n=sum(bars[m]==mirror[m] for m in overlaps)
        result[f'raw_minus_{off}']=dict(textual_hour=(stamp-timedelta(hours=off)).strftime('%Y%m%d %H'),
             raw_ticks=len(rows),valid_raw_minutes=len(bars),common_minutes=len(overlaps),all_8_prices_equal=n)
        matches.append(n)
    result['classified_offset']=next((o for i,o in enumerate((-5,-4)) if matches[i]>=40 and matches[1-i]<6),None)
    bi5=cache/(stamp.strftime('%Y-%m-%dT%H')+'.bi5')
    if bi5.is_file():
        duc=Counter((ms,Decimal(bid)/1000,Decimal(ask)/1000) for ms,ask,bid,_,_ in
                    struct.iter_unpack('>IIIff',lzma.decompress(bi5.read_bytes())))
        n=sum(duc.values())
        overlap=[sum((duc & Counter(rows)).values()) for rows in hist]
        result['official_tick_comparison']=dict(bi5_sha256=digest(bi5),duka_ticks=n,matches_minus5_minus4=overlap,
            classified_offset=next((o for i,o in enumerate((-5,-4)) if n and hist[i] and
                overlap[i]/n>=0.8 and overlap[i]/len(hist[i])>=0.8 and overlap[1-i]/n<0.01),None))
    else:
        result['official_tick_comparison']=None
    return hour,result


def main(out,gold):
    protocol=read(out/'prereg-estensione.json')
    rev=read(out/'prereg-estensione-minuti.json')['source_revision']
    hours=protocol['hours']
    import json
    cache=gold/'archives/dukascopy-clock'
    tree_file=cache/('tree-'+rev+'.json')
    if not tree_file.exists():
        url=f'https://api.github.com/repos/kevingtlin/Market-Data-Lab/git/trees/{rev}?recursive=1'
        with urllib.request.urlopen(url,timeout=35) as response:
            tree_file.write_bytes(response.read())
    data=json.loads(tree_file.read_bytes())
    if data['truncated']:
        raise ValueError('Indice del mirror troncato')
    tree={f['path']:f['sha'] for f in data['tree'] if f['type']=='blob'}
    if data['sha']!=rev:
        raise ValueError('Indice pubblicato con revisione differente')
    archives={m['month']:m['zip_sha256'] for m in read(gold/'data/manifest.json')['sources']}
    with ThreadPoolExecutor(max_workers=2) as pool:
        values=dict(pool.map(lambda h:run_sample(h,gold,archives,rev,tree),hours))
    save(out/'estensione.json',dict(protocol_tick_sha256=digest(out/'prereg-estensione.json'),
        protocol_minute_sha256=digest(out/'prereg-estensione-minuti.json'),implementation_sha256=digest(Path(__file__)),
        mirror_revision=rev,observations=values))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--gold',type=Path,default=ROOT.parent)
    a=p.parse_args()
    main(a.out,a.gold)
