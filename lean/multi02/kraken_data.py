"""Recupera in locale le sole componenti ETH/USD dello ZIP pubblico frazionato di Kraken."""
from bisect import bisect_right
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import zipfile

import requests

ROOT = Path.home()/".local/share/quant-monitor/multiasset/eth-kraken-02"
CDN = "https://assets.kraken.com/marketing/institutions/"
SUMS = "OHLCVT_Full_PARTS_SHA256SUMS.txt"
PAIR = "https://api.kraken.com/0/public/AssetPairs?pair=ETHUSD"
OHLC = "https://api.kraken.com/0/public/OHLC?pair=ETHUSD&interval=1440"
FEES = "https://www.kraken.com/pro/fees"


def http(url, **kwargs):
    response = requests.get(url, timeout=60, **kwargs)
    response.raise_for_status()
    return response


class Archive(io.RawIOBase):
    """File ZIP64 logico. Un Range verifica sia la posizione dei byte sia la dimensione."""
    def __init__(self, manifest):
        self.position = 0
        self.urls, self.ends = [], []
        for row in manifest.splitlines():
            checksum, filename = row.decode().split()
            if not re.fullmatch(r'[a-f0-9]{64}',checksum) or filename != f"Kraken_OHLCVT_Full.zip.part{len(self.urls):02}":
                raise ValueError("Inventario delle parti inatteso")
            url=CDN+filename
            res=http(url,headers={"Range":"bytes=0-0"},stream=True)
            with res:
                span=res.headers.get("Content-Range","")
                if res.status_code != 206 or not re.fullmatch(r"bytes 0-0/[0-9]+",span):
                    raise ValueError(f"Il server non accetta Range: {url}")
                size=int(span.rsplit("/",1)[1])
            self.urls.append(url)
            self.ends.append((self.ends[-1] if self.ends else 0)+size)

    def seekable(self):
        return True

    def seek(self, pos, whence=0):
        self.position = (0,self.position,self.ends[-1])[whence]+pos
        if self.position<0:
            raise OSError("offset negativo")
        return self.position

    def tell(self):
        return self.position

    def read(self,size=-1):
        stop=self.ends[-1] if size<0 else min(self.position+size,self.ends[-1])
        if stop-self.position>40_000_000:
            raise ValueError("Richiesta superiore al limite di lettura per questa coppia")
        blocks=[]
        while self.position<stop:
            i=bisect_right(self.ends,self.position)
            start=self.ends[i-1] if i else 0
            lo,hi=self.position-start,min(self.ends[i],stop)-start-1
            r=http(self.urls[i],headers={"Range":f"bytes={lo}-{hi}"},stream=True)
            with r:
                if r.status_code!=206 or r.headers.get("Content-Range")!=f"bytes {lo}-{hi}/{self.ends[i]-start}":
                    raise ValueError("Il server ha restituito un intervallo inatteso")
                block=r.content
            if len(block)!=hi-lo+1:
                raise ValueError("Intervallo incompleto")
            blocks.append(block)
            self.position+=len(block)
        return b''.join(blocks)


def acquire(root):
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    man=root/"receipt.json"
    if man.exists():
        receipt=json.loads(man.read_text())
        for name, digest in receipt["sha256"].items():
            if sha256((root/name).read_bytes()).hexdigest()!=digest:
                raise ValueError(f"Impronta non valida: {name}")
        return receipt
    docs={SUMS:http(CDN+SUMS).content}
    reader=Archive(docs[SUMS])
    crc={}
    with zipfile.ZipFile(reader) as zf:
        for name in ("ETHUSD_1440.csv","ETHUSD_60.csv"):
            ent=zf.getinfo(name)
            docs[name]=zf.read(ent)
            crc[name]=f"{ent.CRC:08x}"
    docs["assetpairs.json"]=http(PAIR).content
    docs["recent.json"]=http(OHLC).content
    docs["fees.html"]=http(FEES).content
    receipt={"source":"Kraken","utc":datetime.now(timezone.utc).isoformat(),
             "url_manifest":CDN+SUMS,"url_pair":PAIR,"url_recent":OHLC,"url_fees":FEES,
             "crc32_zip_members":crc,"size_parts":[b-a for a,b in zip([0]+reader.ends[:-1],reader.ends)],
             "sha256":{k:sha256(v).hexdigest() for k,v in docs.items()}}
    for name,b in docs.items():
        (root/name).write_bytes(b)
    tmp=root/"receipt.tmp"
    tmp.write_text(json.dumps(receipt,indent=2)+"\n")
    os.replace(tmp,man)
    return receipt


if __name__=="__main__":
    print(json.dumps(acquire(ROOT),indent=2))
