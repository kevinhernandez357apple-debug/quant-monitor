"""Acquire FX valuation hours and public instrument constraints, with native receipt hashes."""
from pathlib import Path
import json
import shutil
import zipfile
from urllib.request import urlopen
from lean.ciclo06.eth_audit_data import LEGACY,StreamArchive
from lean.multi02.kraken_data import SUMS
from .crypto_data import PRIVATE,PUBLIC,digest,store


def main():
    PRIVATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    fx=PRIVATE/'usdt-usd-h1.csv';spec={}
    with zipfile.ZipFile(StreamArchive((LEGACY/SUMS).read_bytes())) as archive:
        info=archive.getinfo('USDTUSD_60.csv')
        if not fx.exists():
            tmp=fx.with_suffix('.partial')
            with archive.open(info) as src,tmp.open('wb') as out:shutil.copyfileobj(src,out)
            tmp.replace(fx)
        proof=dict(archive_manifest=digest(LEGACY/SUMS),member=info.filename,
                   source_crc32=f'{info.CRC:08x}',decompressed_bytes=info.file_size,sha256=digest(fx))
    for asset in ('BTC','ETH'):
        pair=asset+'USDT';url='https://api.bybit.com/v5/market/instruments-info?category=spot&symbol='+pair
        dest=PRIVATE/(pair+'-spec.json')
        if not dest.exists():
            with urlopen(url,timeout=12) as response:dest.write_bytes(response.read())
        ins=json.loads(dest.read_bytes())['result']['list'][0]
        spec[asset]=dict(sha256=digest(dest),instrument=ins['symbol'],lotSizeFilter=ins['lotSizeFilter'],
                         priceFilter=ins['priceFilter'],url=url)
    filepath=PUBLIC/'fonte-contratti-fx.json'
    if filepath.exists():
        old=json.loads(filepath.read_bytes())
        if old['fx_kraken']!=proof:raise ValueError('FX input revision')
        for a in spec:
            if spec[a]['lotSizeFilter']!=old['bybit_global'][a]['lotSizeFilter'] or spec[a]['priceFilter']!=old['bybit_global'][a]['priceFilter']:
                raise ValueError('Current Bybit specs changed from frozen study')
    else:
        store(filepath,dict(fx_kraken=proof,bybit_global=spec,spotfee='https://www.bybit.com/en/help-center/article/Bybit-Spot-Fees-Explained'))
    print('Two spot market rule sets,',info.filename,info.file_size,flush=True)


if __name__=='__main__':main()
