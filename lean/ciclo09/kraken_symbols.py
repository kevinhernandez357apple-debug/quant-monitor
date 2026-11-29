"""Venue symbol continuity from Tardis' own catalogue; technical fix pinned before new BTC retrieval."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import requests
from lean.ciclo09.kraken_plan import OUT,ROOT,PRIVATE,digest
from lean.ciclo09.kraken_data import process
from lean.ciclo08.crypto_data import store

def freeze():
    dst=OUT/'protocollo-simboli.json'
    if dst.exists():return json.loads(dst.read_bytes())
    initial=json.loads((OUT/'fonti.json').read_text());missing=[x for x in initial if not x['accepted']]
    url='https://api.tardis.dev/v1/exchanges/kraken';resp=requests.get(url,timeout=12);resp.raise_for_status()
    loc=PRIVATE/'catalogue.json';loc.write_bytes(resp.content);meta=resp.json();names=('XBT-USD','BTC-USD')
    instruments={r['id']:r for r in meta['datasets']['symbols'] if r['id'] in names}
    if set(instruments)!=set(names) or instruments['XBT-USD']['availableTo']!=instruments['BTC-USD']['availableSince']:raise ValueError('No exact spot mapping')
    if any(r['type']!='spot' or 'quotes' not in r['dataTypes'] for r in instruments.values()):raise ValueError('Invalid spot venue')
    requested=[]
    for r in missing:
        if r['asset']!='BTC' or r['day']<instruments['BTC-USD']['availableSince'][:10]:raise ValueError('Unexpected unavailable file')
        requested.append(dict(asset='BTC',day=r['day'],url=r['url'].replace('XBT-USD.csv','BTC-USD.csv'),native_symbol='BTC/USD'))
    doc=dict(utc=datetime.now(timezone.utc).isoformat(),classification='source symbol migration, no change of venue, underlying, USD spot quote, dates, model or gates',prior= digest(OUT/'fonti.json'),
        catalogue_url=url,catalogue_sha256=digest(loc),instruments=instruments,requested=requested,
        historical_server_error='Original XBT-USD returns HTTP 400 from August onwards. Supplier explicitly says archive XBT-USD ends July 10 2026 00:00 UTC. Its BTC-USD spot archive begins at exactly the same timestamp.')
    store(dst,doc);return doc
def main():
    doc=freeze();exe=PRIVATE/('decode-'+digest(ROOT/'lean/ciclo08/crypto_decode.cpp')[:12])
    with ThreadPoolExecutor(2) as t: corrected=list(t.map(lambda j:process(j,exe),doc['requested']))
    by={(r['asset'],r['day']):r for r in corrected}
    orig=json.loads((OUT/'fonti.json').read_bytes())
    final=[by.get((r['asset'],r['day']),r) for r in orig]
    store(OUT/'fonti-complete.json',final);print('Economic coverage',sum(r['accepted'] for r in final),'of',len(final))
if __name__=='__main__':main()
