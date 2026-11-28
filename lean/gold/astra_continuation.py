"""Esporta le sole tranche 17–20 da una transazione SQLite e verifica l'appendice offline."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from functools import lru_cache
import gzip
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from .astra_export import SCENARIOS, compact, digest, relative_text, safe_data, store

BASE = 'risultati/GOLD-01'
COLLECTION = 'risultati/GOLD-01-LOTTI-17-20'
BASE_MANIFEST = '9ae453612925a1b828c7d9793571f3c99825e9f2124033520fe722cbe3c1be71'
BASE_COMMIT = '30d3e939c05a51bed4596ca0fc3fbf8e6723a780'
CONTROL_ID = '1e958480a509f0503781bb25'
TERMINAL = {'rejected', 'completed'}
QUERY = """SELECT p.tranche,p.alias,p.job,p.stage,p.version,p.added,j.status,j.attempts,
                  j.ready_at,j.updated,j.reason,j.artifact FROM proposals p
           LEFT JOIN jobs j ON j.id=p.job WHERE p.tranche BETWEEN 17 AND 20
           ORDER BY p.tranche,p.rowid"""


def read(path):
    return json.loads(path.read_text())


def connection(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('BEGIN')
    return db


def dated(utc):
    return datetime.fromisoformat(utc).strftime('%Y%m%dT%H%M%SZ')


@lru_cache(maxsize=2)
def reference_accounts(path):
    benchmark = read(path / 'result.json')
    ledgers = {}
    for tag in SCENARIOS:
        with gzip.open(path / (tag + '.json.gz'), 'rt') as stream:
            ledgers[tag] = json.load(stream)['pac']
    return benchmark, ledgers


def validate_accounts(folder, reference):
    benchmark, pac_ledgers = reference
    result = read(folder / 'result.json')
    if set(result['scenarios']) != set(SCENARIOS):
        raise ValueError('Mancano scenari per ' + result['id'])
    checks = {}
    for tag, outcome in result['scenarios'].items():
        with gzip.open(folder / (tag + '.json.gz'), 'rt') as stream:
            books = json.load(stream)
        if (set(books) != {'pac', 'strategy'} or outcome['pac'] != benchmark['scenarios'][tag]['pac']
                or books['pac'] != pac_ledgers[tag]):
            raise ValueError('Conto PAC discordante ' + tag)
        largest = 0.0
        for side, ledger in books.items():
            if set(ledger) != {'curve', 'trades', 'funding', 'flows'}:
                raise ValueError('Registro estraneo allo schema')
            account = outcome[side]
            deviations = (account['audit']['nav_difference'], account['summary']['attribution_error'],
                          ledger['curve'][-1][1] - account['summary']['final'])
            largest = max(largest, *(abs(d) for d in deviations))
            if len(ledger['trades']) != account['audit']['checked_fills'] or largest > 0.00001:
                raise ValueError(f'Contabilità non riconciliata {result["id"]} {side} {tag}')
        strategy, pac = books['strategy'], books['pac']
        if [x[:2] for x in strategy['flows']] != [x[:2] for x in pac['flows']] or [(x[0], x[2]) for x in strategy['curve']] != [
                (x[0], x[2]) for x in pac['curve']]:
            raise ValueError('Date o versamenti dei due conti discordanti')
        delta = outcome['strategy']['summary']['final'] - outcome['pac']['summary']['final']
        if abs(delta - outcome['comparison']['end_delta_usd']) > 0.00001:
            raise ValueError('Differenziale saldo discordante')
        checks[tag] = dict(difference=delta, max_account_error_usd=largest,
                           wins=outcome['comparison']['years_won'], passed=outcome['comparison']['passed'])
    return checks


def base_ids(repo):
    base = repo / BASE
    if digest((base / 'manifest-esportazione.json').read_bytes()) != BASE_MANIFEST:
        raise ValueError('Manifest del checkpoint 251 diverso dalla versione richiesta')
    with closing(connection(base / 'queue.sqlite3')) as db:
        ids = {j[0] for j in db.execute("SELECT id FROM jobs WHERE artifact IS NOT NULL AND status IN ('completed','rejected')")}
    if len(ids) != 251:
        raise ValueError('Numero dei job canonici diverso da 251')
    return ids


def verify(repo, folder):
    base = base_ids(repo)
    m = read(folder / 'manifest.json')
    if m['base_manifest_sha256'] != BASE_MANIFEST or m['base_commit'] != BASE_COMMIT:
        raise ValueError('Riferimento alla base incoerente')
    names = set(m['files'])
    if names != {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'manifest.json'}:
        raise ValueError('Inventario file discordante')
    if any(p.is_symlink() for p in folder.rglob('*')):
        raise ValueError('Collegamento simbolico estraneo allo snapshot')
    for name, record in m['files'].items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Percorso esterno nell’appendice')
        data = (folder / path).read_bytes()
        if digest(safe_data(name, data)) != record['sha256'] or len(data) != record['bytes']:
            raise ValueError('Impronta errata ' + name)
    snapshot = read(folder / 'stato.json')
    items = snapshot['proposals']
    aliases = {x['alias'] for x in items}
    job_ids = {x['job'] for x in items}
    if len(job_ids) != len(items) or base & job_ids or len(aliases) != len(items):
        raise ValueError('Proposte sovrapposte al checkpoint o duplicate')
    counts = Counter(j['status'] or j['stage'] for j in items)
    observed = datetime.fromisoformat(snapshot['utc']).timestamp()
    ready = sum(j['status']=='pending' and j['ready_at']<=observed for j in items)
    if counts!=snapshot['counts'] or ready!=snapshot['pending_ready']:
        raise ValueError('La scorta dichiarata differisce dalle proposte eseguibili')
    for event in snapshot['intake_events']:
        if event['added']!=len(event['aliases']) or event['after_count']!=event['before_count']+event['added']:
            raise ValueError('Reintegro non riconciliato')
    registered = {}
    for filename in (folder / 'prereg').glob('prereg-*.json'):
        cfg = read(filename)
        for item in cfg['configs']:
            if item['id'] in registered: raise ValueError('Preregistrazione duplicata')
            registered[item['id']] = (cfg['utc'],item)
    if aliases != set(registered):
        raise ValueError('Preregistrazioni incomplete')
    benchmark = reference_accounts(repo / BASE / 'jobs' / CONTROL_ID)
    cases = {p.parent.name for p in (folder / 'jobs').glob('*/result.json')}
    if cases != {j['job'] for j in items if j['status'] in TERMINAL}:
        raise ValueError('Esiti diversi dallo stato transazionale')
    for version in {j['version'] for j in items}:
        release = folder / 'versions' / version
        freeze = read(release / 'freeze.json')
        for name, signature in freeze['source_sha256'].items():
            if digest((release / 'lean/gold' / name).read_bytes()) != signature:
                raise ValueError('Codice congelato discordante ' + name)
    for row in items:
        job = row['job']
        prereg_time, design = registered[row['alias']]
        starts = [r['started'] for r in snapshot['runs'] if r['job']==job and r['started']]
        if any(datetime.fromisoformat(t)<datetime.fromisoformat(prereg_time) for t in starts):
            raise ValueError('Avvio precedente alla preregistrazione')
        if row['status']=='running' and not any(r['job']==job and r['started'] and not r['ended'] for r in snapshot['runs']):
            raise ValueError('Esecuzione attiva priva di tentativo aperto')
        spec = read(folder / 'specs' / (job + '.json'))
        if spec['id'] != job or spec['config'] != design or spec['freeze']['version'] != row['version']:
            raise ValueError('Identità della specifica incoerente')
        if job not in cases:
            continue
        root = folder / 'jobs' / job
        result = read(root / 'result.json')
        if (result['id'], result['config'], result['source_release'], result['decision']) != (
                job, row['alias'], row['version'], row['status']):
            raise ValueError('Esito non collegato alla versione e allo stato')
        if validate_accounts(root, benchmark) != snapshot['accounts'][job]:
            raise ValueError('Riconciliazione contabile diversa dallo snapshot')
    if snapshot['completed_cumulative'] != len(base) + len(cases):
        raise ValueError('Sono presenti altre campagne concorrenti nel conteggio cumulativo')
    inference = folder / 'analisi/inferenza.json'
    if inference.exists():
        report = read(inference)
        expected = digest('|'.join(sorted(base | cases)).encode())
        if report['completed'] != len(base | cases) or report['jobset'] != expected:
            raise ValueError('Inferenza cumulativa calcolata su ID differenti')
        stats = read(folder/'analisi/32-lotti.json')
        if {row['job'] for row in stats['jobs']}!=cases or len(stats['jobs'])!=len(cases) or stats['checkpoint']!=len(base | cases):
            raise ValueError('Analisi supplementare riferita a un checkpoint differente')
        for row in stats['jobs']:
            job = row['job']
            if row['result_sha256']!=m['files'][f'jobs/{job}/result.json']['sha256']:
                raise ValueError('Impronta supplementare discordante')
            for tag in SCENARIOS:
                data = row['scenarios'][tag]
                checked = snapshot['accounts'][job][tag]
                if abs(data['final_delta_pac_usd']-checked['difference'])>0.00001 or data['passed']!=checked['passed']:
                    raise ValueError('Differenziale o criterio supplementare discordante')
    return dict(files=len(names), proposals=len(items), completed=len(cases), scenarios=6*len(cases),
                utc=snapshot['utc'], directory=folder.name)


def build(repo, source, db, folder, analysis):
    rows = [dict(row) for row in db.execute(QUERY)]
    if not rows:
        raise ValueError('Nessuna delle tranche 17–20 è stata registrata')
    state = dict(db.execute('SELECT k,v FROM state'))
    utc = max(state['heartbeat'], *(r['updated'] or r['added'] for r in rows))
    epoch = datetime.fromisoformat(utc).timestamp()
    aliases = {r['alias'] for r in rows}
    code = Path(__file__).resolve().parents[2]
    records = {}

    def add(name, data, raw=None):
        safe_data(name, data)
        store(folder / name, data)
        records[name] = dict(sha256=digest(data), bytes=len(data))
        if raw is not None:
            records[name]['source_sha256'] = digest(raw)

    def archive(path, name, portable=False):
        raw = path.read_bytes()
        data = relative_text(raw.decode(), source, code).encode() if portable else raw
        add(name, data, raw)

    audit = source / 'verifiche/astra'
    intake = [dict(r) for r in db.execute('SELECT * FROM intake_events WHERE tranche BETWEEN 17 AND 20 ORDER BY id')]
    for item in intake:
        item['aliases'] = json.loads(item['aliases'])
        if set(item['aliases']) - aliases:
            raise ValueError('Rilascio di proposte fuori snapshot')
    reviews = [dict(r) for r in db.execute('SELECT * FROM tranche_reviews WHERE tranche BETWEEN 17 AND 20 ORDER BY tranche')]
    for item in reviews:
        item['review'] = json.loads(item['review'])
        name = f"lotto-{item['tranche']:02d}.json"
        archive(audit / 'lotti' / name, 'lotti/' + name, True)
    for path in audit.glob('prereg-*.json'):
        cfg = read(path)
        ids = {c['id'] for c in cfg['configs']}
        if ids & aliases:
            if ids - aliases:
                raise ValueError('Preregistrazione condivisa con proposte fuori checkpoint')
            archive(path, 'prereg/' + path.name, True)
    for name in ('preparazione-lotti-17-18.json', 'preparazione-lotti-19-20.json'):
        path = audit / name
        if path.exists() and set(read(path)['accepted']) <= aliases:
            archive(path, 'prereg/' + name, True)
    runs = [dict(r) for r in db.execute("""SELECT r.job,r.attempt,r.batch,r.started,r.ended,r.pid,r.status
            FROM runs r JOIN proposals p ON p.job=r.job WHERE p.tranche BETWEEN 17 AND 20 ORDER BY r.started,r.job,r.attempt""")]
    for version in {r['version'] for r in rows}:
        release = source / 'versions' / version
        archive(release / 'freeze.json', 'versions/' + version + '/freeze.json', True)
        for name in read(release / 'freeze.json')['source_sha256']:
            if Path(name).name != name or not name.endswith(('.py', '.json')):
                raise ValueError('Componente del congelamento sconosciuto')
            archive(release / 'lean/gold' / name, f'versions/{version}/lean/gold/{name}')
    benchmark = reference_accounts(repo / BASE / 'jobs' / CONTROL_ID)
    accounts = {}
    for item in rows:
        job = item['job']
        if not re.fullmatch('[a-f0-9]{24}', job):
            raise ValueError('Job ID inatteso')
        archive(source / 'specs' / (job + '.json'), 'specs/' + job + '.json', True)
        artifact = item.pop('artifact')
        if item['status'] not in TERMINAL:
            if artifact:
                raise ValueError('Job pendente con esito assegnato')
            continue
        src = source / 'jobs' / job
        if artifact != str(src / 'result.json'):
            raise ValueError('Riferimento al risultato inatteso')
        for name in ('result.json', *(s + '.json.gz' for s in SCENARIOS)):
            archive(src / name, f'jobs/{job}/{name}')
        accounts[job] = validate_accounts(folder / 'jobs' / job, benchmark)
    counts = dict(Counter(j['status'] or j['stage'] for j in rows))
    ready = sum(j['status']=='pending' and j['ready_at'] <= epoch for j in rows)
    cumulative = db.execute("SELECT COUNT(*) FROM jobs WHERE artifact IS NOT NULL AND status IN ('completed','rejected')").fetchone()[0]
    snapshot = dict(utc=utc, timestamp_basis='Ultima transizione o heartbeat nella transazione SQLite congelata.',
                    service_state={k:state.get(k) for k in ('health','heartbeat','coordinator_pid','current','current_version','preparation')},
                    counts=counts, pending_ready=ready, completed_cumulative=cumulative,
                    missing_tranches=[i for i in range(17,21) if i not in {x['tranche'] for x in rows}],
                    proposals=rows, runs=runs, intake_events=intake, tranche_reviews=reviews, accounts=accounts)
    add('stato.json', compact(snapshot))
    prose = [f'# Tranche 17–20 al {utc}', '',
             f'{len(rows)} proposte preregistrate. {len(accounts)} job hanno prodotto i sei confronti, {counts.get("running",0)} erano in esecuzione e {ready} erano pronti al timestamp registrato. '
             f'Il conteggio cumulativo osservato era {cumulative}, comprese le 251 configurazioni precedenti.',
             '', 'Questi backtest usano lo storico già esaminato, dal 21 maggio 2010 al 13 novembre 2026. '
             'Il caso base aggiunge 500 USD mensili a due conti iniziali da 10.000 USD. Gli anni interi sono 2011–2025.',
             '', '| Tranche | Configurazione | Stato | Differenza base sul PAC USD | Anni vinti |',
             '|---:|---|---|---:|---:|']
    for row in rows:
        job = row['job']
        case = accounts.get(job, {}).get('base-500')
        tag = f"[{row['alias']}](specs/{job}.json)"
        status = f"[{row['status']}](jobs/{job}/result.json)" if case else row['status'] or row['stage']
        prose.append(f"| {row['tranche']} | {tag} | {status} | " +
                     (f"{case['difference']:+.2f} | {len(case['wins'])}/15 |" if case else '— | — |'))
    prose += ['', f"Tranche assenti dal registro all’istante osservato: {snapshot['missing_tranches']}.", '',
              '[Registro e riconciliazioni](stato.json) · [Preregistrazioni](prereg/) · [Versioni congelate](versions/) · [Impronte dei file](manifest.json).',
              '', 'Per ogni esito sono verificati i sei registri, la corrispondenza dei versamenti e delle date dei due conti, il numero degli eseguiti, il saldo finale, lo scarto di attribuzione e la riconciliazione interna del NAV entro 0,00001 USD. '
              'Il PAC di ogni scenario è uguale al conto di riferimento G088 della base, inclusi riepilogo e annualità. Le verifiche accertano coerenza contabile interna. '
              'I dati di mercato e l’effettiva eseguibilità dei prezzi richiedono il feed originale.', '']
    if analysis is not None:
        if len(accounts)!=32 or cumulative!=283:
            raise ValueError('Il supplemento cumulativo si applica solo alle 32 configurazioni concluse')
        for name in ('32-lotti.json','32-lotti.md','inferenza.json'):
            archive(analysis/name,'analisi/'+name,True)
        prose.extend(['## Analisi dei 32 job e inferenza cumulativa','',
                      '[Lotti, parametri e risultati](analisi/32-lotti.md) · [Esiti per scenario in JSON](analisi/32-lotti.json) · '
                      '[Inferenza delle 283 configurazioni](analisi/inferenza.json).',''])
    add('README.md', '\n'.join(prose).encode())
    store(folder / 'manifest.json', compact(dict(utc=utc, base_manifest_sha256=BASE_MANIFEST,
                                                base_commit=BASE_COMMIT, files=records)))
    return utc


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--root', type=Path, default=Path.home()/'.local/share/quant-monitor/gold/GOLD-01')
    ap.add_argument('--queue', type=Path)
    ap.add_argument('--analysis', type=Path, help='Cartella con i tre controlli cumulativi dei 283')
    ap.add_argument('--verify', type=Path, help='Cartella di una istantanea pubblicata')
    args = ap.parse_args()
    repo = args.repo.resolve()
    if args.verify:
        print(json.dumps(verify(repo, args.verify.resolve())))
        return
    root = args.root.resolve()
    collection = repo / COLLECTION
    collection.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=collection) as temp:
        staged = Path(temp) / 'snapshot'
        with closing(connection(args.queue or root / 'queue.sqlite3')) as db:
            utc = build(repo, root, db, staged, args.analysis)
        receipt = verify(repo, staged)
        dest = collection / dated(utc)
        if dest.exists():
            if read(dest / 'manifest.json') != read(staged / 'manifest.json'):
                raise ValueError('Snapshot con lo stesso timestamp e contenuto differente')
            verify(repo, dest)
        else:
            staged.rename(dest)
    folders = sorted(p.name for p in collection.iterdir() if p.is_dir() and re.fullmatch('[0-9]{8}T[0-9]{6}Z',p.name))
    overview = ['# Appendice operativa GOLD-01, tranche 17–20', '',
                'Ogni voce è una lettura transazionale distinta degli stessi job. Le istantanee possono sovrapporsi. '
                'Per l’unione usare gli ID univoci nel campo `proposals[].job`. Il checkpoint precedente conserva 251 configurazioni e 1.506 scenari. '
                '[Checkpoint dei 251](../GOLD-01/README.md)', '']
    for name in folders:
        overview.append(f'- [{name}]({name}/README.md)')
    overview += ['', 'Per verificare una cartella dalla radice del repository, eseguire', '', '```bash',
                 'python3 -S -m lean.gold.astra_continuation --repo . --verify risultati/GOLD-01-LOTTI-17-20/' + dest.name,
                 'python3 -S -m lean.gold.astra_export --repo . --verify-only', '```', '']
    store(collection / 'README.md', '\n'.join(overview).encode())
    print(json.dumps(dict(receipt, directory=dest.name)))

if __name__ == '__main__':
    main()
