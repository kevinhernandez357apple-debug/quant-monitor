"""Check the payload symbol of every published spot L2 message without republishing data."""
from concurrent.futures import ThreadPoolExecutor
from subprocess import Popen,PIPE,run
import json
from .crypto_data import PUBLIC,PRIVATE,store


def verify(rec):
    with Popen(['unzip','-p',str(PRIVATE/rec['name'])],stdout=PIPE) as stream:
        search=run(['grep','-aFc','"s":"'+rec['asset']+'USDT"'],stdin=stream.stdout,stdout=PIPE)
        stream.stdout.close()
        if stream.wait() or search.returncode:raise ValueError(rec['name'])
    count=int(search.stdout)
    if count!=rec['events']:raise ValueError((rec['name'],count,rec['events']))
    return dict(asset=rec['asset'],date=rec['date'],matching_symbol=count,sha256=rec['sha256'])


if __name__=='__main__':
    rows=[x for x in json.loads((PUBLIC/'qualita.json').read_bytes()) if x['venue']=='Bybit']
    # One decompressor so this can share the resource allotment with the summary.
    checked=list(map(verify,rows))
    store(PUBLIC/'audit-simboli.json',dict(files=len(checked),events=sum(r['matching_symbol'] for r in checked),rows=checked))
