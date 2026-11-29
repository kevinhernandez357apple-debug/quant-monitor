"""Verify the distributed packet offline with the Python standard library."""
from hashlib import file_digest
from pathlib import Path
import gzip
import json
import math

REPO=Path(__file__).resolve().parents[2]
BASE=REPO/'risultati/CICLO-05'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def load(path):
    data=path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix=='.gz' else data)


def verify():
    fingerprints=load(BASE/'manifest.json')
    for path,expected in fingerprints['files'].items():
        if digest(REPO/path)!=expected:
            raise ValueError('Fingerprint mismatch: '+path)
    job=load(BASE/'relativa/esito.json')
    if job['proposal']!=digest(BASE/'relativa/specifica.json'):
        raise ValueError('Follow-up plan mismatch')
    for path,expected in job['outputs'].items():
        if digest(BASE/'relativa'/path)!=expected:
            raise ValueError('Monthly output mismatch: '+path)
    if digest(BASE/'relativa/esito.json')!=load(BASE/'prossimo.json')['parent_receipt']:
        raise ValueError('Next job is detached from its parent')
    if load(BASE/'prospettico.json')['source_result_sha']!=digest(REPO/'risultati/SWING-05/conti.json.gz'):
        raise ValueError('ETH observation does not match historical parent')
    ranks=load(BASE/'classifiche.json.gz')
    keys=set()
    for row in ranks:
        key=(row['lane'],row['market'],row['rule'],tuple(row['period']),row['tariff'],row['monthly'])
        if key in keys or not 0<=row['dd']<=1.000001 or row['final'] < -1e-7:
            raise ValueError(('Invalid account',key))
        keys.add(key)
        if row['monthly']==0 and not math.isclose(row['final'],row['capital']*(1+row['twr']),rel_tol=1e-8,abs_tol=1e-5):
            raise ValueError(('Capital versus TWR',key))
        if row['wins']+row['losses']+row['ties']!=row['annual_comparable']:
            raise ValueError(('Annual counts',key))
    extra=BASE/'trimestrale/esito.json'
    if extra.is_file():
        quarterly=load(extra)
        if quarterly['proposal']!=digest(extra.parent/'specifica.json'):
            raise ValueError('Quarterly proposal mismatch')
        for path,expected in quarterly['outputs'].items():
            if digest(extra.parent/path)!=expected:
                raise ValueError('Quarterly output mismatch: '+path)
        if load(BASE/'coda-successiva.json')['quarterly']!=digest(extra):
            raise ValueError('Next ETF proposal detached from quarterly result')
        updated=load(BASE/'classifiche-con-prosecuzione.json.gz')
        if len(updated)<=len(ranks):
            raise ValueError('Quarterly runs are missing in the updated dashboard')
    subset=[r for r in ranks if r['period'][0]=='2017-01-01' and r['monthly']==0 and r['tariff']=='base']
    best=max(subset,key=lambda r:r['net'])
    risk=max((r for r in subset if r['dd']<=.35),key=lambda r:r['net'])
    if (best['market'],best['rule'],risk['market'],risk['rule'])!=('ETH','D1 EMA16C2STRENGTH','QQQ','REL'):
        raise ValueError('Published ranking changed')
    print(f"{len(fingerprints['files'])} verified files, {len(ranks)} accounts, {len(subset)} primary alternatives. "
          f"Best {best['market']} {best['net']:.4%}, within 35% DD {risk['market']} {risk['net']:.4%}.")


if __name__=='__main__':verify()
