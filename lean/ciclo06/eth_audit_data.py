"""Acquire only ETH/USD minute bars from the official split archive, plus selected trades."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import zipfile
import hashlib
from lean.multi02 import kraken_data as source

PUBLIC=Path(__file__).resolve().parents[2]/'risultati/CICLO-06/eth'
CACHE=Path.home()/'.local/share/quant-monitor/ciclo06/eth'
LEGACY=source.ROOT


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


class StreamArchive(source.Archive):
    def read(self,size=-1):
        if size>=32_000_000:
            rest=size
            chunks=[]
            while rest:
                part=super().read(min(rest,16_000_000))
                if not part:break
                chunks.append(part)
                rest-=len(part)
            return b''.join(chunks)
        return super().read(size)


def run():
    CACHE.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=CACHE/'ETHUSD_1.csv'
    manifest=LEGACY/source.SUMS
    official=LEGACY/'receipt.json'
    if digest(manifest)!=json.loads(official.read_text())['sha256'][source.SUMS]:
        raise ValueError('Manifest mismatch')
    frozen=PUBLIC/'fonti.json'
    original=json.loads(frozen.read_text()) if frozen.exists() else {}
    if original and path.exists():
        sources={'sha256':path,'manifest_sha256':manifest,'daily_sha256':LEGACY/'ETHUSD_1440.csv',
                 'hourly_sha256':LEGACY/'ETHUSD_60.csv'}
        if any(digest(file)!=original[field] for field,file in sources.items()):
            raise ValueError('Frozen source drift; keep the original input receipt')
        return
    read=StreamArchive(manifest.read_bytes())
    with zipfile.ZipFile(read) as archive:
        member=archive.getinfo(path.name)
        if not path.exists():
            temp=path.with_suffix('.partial')
            with archive.open(member) as fh, temp.open('wb') as output:
                shutil.copyfileobj(fh,output,length=8_000_000)
            if temp.stat().st_size!=member.file_size:raise ValueError('Short minute member')
            temp.replace(path)
    rec=dict(member=path.name,sha256=digest(path),zip_crc32=f'{member.CRC:08x}',bytes=path.stat().st_size,
             manifest_url=source.CDN+source.SUMS,manifest_sha256=digest(manifest),
             daily_sha256=digest(LEGACY/'ETHUSD_1440.csv'),hourly_sha256=digest(LEGACY/'ETHUSD_60.csv'),
             redistribution='Only study summaries, source URLs and hashes are public.')
    if original and rec!=original:raise ValueError('Redownload differs from existing receipt')
    if not original:frozen.write_text(json.dumps(rec,indent=2)+'\n')


if __name__=='__main__':
    run()
