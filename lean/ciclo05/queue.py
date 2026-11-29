"""Idempotent continuation attached to the existing research service. Simulations only."""
import fcntl
import gzip
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from lean.multi03.core import save, sha
from . import relative

PUBLIC = Path(__file__).resolve().parents[2]/'risultati/CICLO-05'
PRIVATE = Path.home()/'.local/share/quant-monitor/campagna05/queue'


def stamp():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)


def freeze(path, obj):
    if path.is_file():
        return read(path)
    save(path,obj)
    return obj


def run():
    PRIVATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (PRIVATE/'service.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        intake=PUBLIC/'prima-esecuzione.json'
        if not intake.is_file():
            return
        trigger=read(intake)
        for name,digest in trigger['evidence'].items():
            if not name.startswith('risultati/') or sha(PUBLIC.parents[1]/name)!=digest:
                raise ValueError('First-lot evidence changed '+name)
        last=PRIVATE/'esito.json'
        policy=PUBLIC/'protocollo.json'
        proposal=PRIVATE/'specifica.json'
        record=freeze(proposal,dict(id='C05-REL-M',registered=stamp(),parent=sha(intake),policy=sha(policy),
            origin=os.environ.get('INVOCATION_ID','interactive'),job_code=sha(Path(relative.__file__)),
            prices=relative.input_set(),ids=['C05-REL-M-'+asset for asset in relative.PEERS],
            trigger=trigger['question'],dimension='Rank own 252-observation performance versus its peer each month instead of vs cash. Position is 0 or 1.',
            source='Chan, Algorithmic Trading, ch. 6, pp. 145–147; equity/futures cross-sectional momentum. Long or cash instead of long/short. Month-start execution using prior synchronized closes. Anticipates a persistent ranking, fails during leadership reversals.',
            controls=['same-market absolute 252 monthly','own passive','VT'],evaluation='net excess versus own and parent base/stress, complete annual comparisons, DD, delay and independent venue. Historical exploration.'))
        if record['parent']!=sha(intake) or record['policy']!=sha(policy) or record['job_code']!=sha(Path(relative.__file__)) or record['prices']!=relative.input_set():
            raise ValueError('Frozen follow-up version mismatch')
        if last.is_file():
            old=read(last)
            if old['proposal']!=sha(proposal) or any(sha(PRIVATE/n)!=h for n,h in old['outputs'].items()):
                raise ValueError('Existing follow-up ledger mismatch')
            run_quarterly(old)
            return
        began=stamp()
        rows,fills,paths=relative.evaluate('monthly')
        outputs={}
        for name,obj in [('conti.json.gz',rows),('eseguiti.json.gz',fills),('curve.json.gz',paths)]:
            save(PRIVATE/name,obj);outputs[name]=sha(PRIVATE/name)
        save(last,dict(id=record['id'],started=began,finished=stamp(),proposal=sha(proposal),
              invocation=os.environ.get('INVOCATION_ID','interactive'),outputs=outputs,
              result_rows=len(rows),verified_accounts=3*len(rows),
              max_unit_nav_discrepancy=max(b['check_unit_error'] for row in rows for b in row['books'].values())))


def run_quarterly(monthly):
    plan_path = PUBLIC / 'prossimo.json'
    if not plan_path.is_file():
        return
    plan = read(plan_path)
    if plan['parent_receipt'] != sha(PRIVATE / 'esito.json'):
        raise ValueError('Quarterly experiment has a different parent')
    folder = PRIVATE / 'quarterly'
    folder.mkdir(exist_ok=True, mode=0o700)
    record = freeze(folder / 'specifica.json', dict(
        plan_sha=sha(plan_path), parent_outputs=monthly['outputs'],
        data=relative.input_set(), code=sha(Path(relative.__file__)), plan=plan))
    if record['plan_sha'] != sha(plan_path) or record['data'] != relative.input_set() or record['code'] != sha(Path(relative.__file__)):
        raise ValueError('Quarterly experiment changed after registration')
    receipt = folder / 'esito.json'
    if receipt.is_file():
        info = read(receipt)
        if info['proposal'] != sha(folder / 'specifica.json') or any(sha(folder / n) != h for n,h in info['outputs'].items()):
            raise ValueError('Quarterly account digest mismatch')
        run_transfer(folder)
        return
    if datetime.now(timezone.utc) < datetime.fromisoformat(plan['earliest_utc']):
        return
    began = stamp()
    rows, fills, curves = relative.evaluate('quarterly')
    outputs = {}
    for name, data in [('conti.json.gz',rows),('eseguiti.json.gz',fills),('curve.json.gz',curves)]:
        save(folder/name,data)
        outputs[name] = sha(folder/name)
    save(receipt, dict(id=plan['id'], started=began, finished=stamp(), outputs=outputs,
                       proposal=sha(folder / 'specifica.json'), invocation=os.environ.get('INVOCATION_ID','interactive'),
                       result_rows=len(rows), verified_accounts=3*len(rows),
                       max_unit_nav_discrepancy=max(b['check_unit_error'] for row in rows for b in row['books'].values())))

    run_transfer(folder)


def run_transfer(quarterly):
    from datetime import timedelta
    from . import etf_pullback
    hypothesis=PUBLIC/'ipotesi-successiva.json'
    if not hypothesis.exists():
        return
    folder=PRIVATE/'etf-pullback'
    folder.mkdir(exist_ok=True,mode=0o700)
    receipt=quarterly/'esito.json'
    done=folder/'esito.json'
    if done.exists():
        if read(done)['outputs']['conti.json.gz']!=sha(folder/'conti.json.gz'):
            raise ValueError('ETF follow-up ledger mismatch')
        return
    def primary_qqq(path):
        subset=read(path/'conti.json.gz')
        row=next(r for r in subset if r['asset']=='NASDAQ100' and r['venue']=='PRIMARY'
                 and r['period']==['2017-01-01','2026-09-30'] and r['cost']=='base' and r['deposit']==0)
        return row['books']['REL']['cagr']
    finished=datetime.fromisoformat(read(receipt)['finished'])
    eligible=(finished.replace(minute=35,second=0,microsecond=0)+timedelta(hours=1)).isoformat()
    plan=freeze(folder/'specifica.json',dict(id='C05-PULL-ETF-1',registered=stamp(),
        source=sha(hypothesis),quarterly=sha(receipt),observed_quarterly_change_pp=100*(primary_qqq(quarterly)-primary_qqq(PRIVATE)),
        prices=etf_pullback.inputs(),code=sha(Path(etf_pullback.__file__)),earliest_utc=eligible))
    if plan['prices']!=etf_pullback.inputs() or plan['code']!=sha(Path(etf_pullback.__file__)) or plan['quarterly']!=sha(receipt) or plan['source']!=sha(hypothesis):
        raise ValueError('ETF follow-up no longer matches its registered inputs')
    if datetime.now(timezone.utc)<datetime.fromisoformat(plan['earliest_utc']):
        return
    began=stamp();cases=etf_pullback.evaluate()
    save(folder/'conti.json.gz',cases)
    save(done,dict(start=began,finished=stamp(),invocation=os.environ.get('INVOCATION_ID','interactive'),
                   accounts=len(cases)*3,proposal=sha(folder/'specifica.json'),
                   outputs={'conti.json.gz':sha(folder/'conti.json.gz')}))


if __name__=='__main__':run()
