"""Provenienza locale di un piano GOLD formulato nel turno pianificato di Codex."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from . import coordinator, intake

AUTOMATION = 'ricerca-continua-gold-quant-monitor'
PREFIX = re.compile(r'^\s*<heartbeat>\s*<automation_id>([^<>]+)</automation_id>\s*<current_time_iso>([^<>]+)</current_time_iso>')
ORIGIN = 'codex_scheduled_heartbeat'
SCENARIOS = {f'{s}-{n}' for s in ('base','adverse','neutral') for n in (500,0)}


def utc():
    return datetime.now(timezone.utc).isoformat()


def parse(value):
    ts = datetime.fromisoformat(value)
    if ts.tzinfo is None:
        raise ValueError('Timestamp privo di fuso')
    return ts.timestamp()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def reader(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('BEGIN')
    return db


def authenticated(home, thread_id, idea=None, configs=()):
    """Lo scheduler e il rollout host sono aperti in sola lettura, senza esportare il prompt."""
    with closing(reader(home/'sqlite/codex.db')) as db:
        row = db.execute('SELECT kind,target_thread_id,last_run_at FROM automations WHERE id=?',(AUTOMATION,)).fetchone()
    if not row or row['kind'] != 'heartbeat' or not thread_id or row['target_thread_id'] != thread_id or not row['last_run_at']:
        raise ValueError('Il processo non appartiene al thread di destinazione di un trigger registrato')
    indices = sorted(home.glob('state_[0-9]*.sqlite'),key=lambda p:int(p.stem.split('_')[1]),reverse=True)
    path = None
    for index in indices:
        with closing(reader(index)) as db:
            item = db.execute('SELECT rollout_path FROM threads WHERE id=?',(thread_id,)).fetchone()
        if item:
            path = Path(item['rollout_path']).resolve()
            break
    if not path or not path.is_relative_to((home/'sessions').resolve()):
        raise ValueError('Rollout del thread attivo non disponibile sul Debian')
    current, delivery, authored = None, None, None
    formulations = {}
    with path.open('rb') as log:
        for line in log:
            # Alcuni rollout raggiungono centinaia di MB. Ignorare le voci irrilevanti in streaming.
            if not any(k in line for k in (b'task_started',b'task_complete',b'turn_aborted',b'automation_update',b'custom_tool_call',b'function_call',b'user_message')):
                continue
            if not line.endswith(b'\n'):  # Solo record host committati nel JSONL
                continue
            event=json.loads(line); p=event.get('payload',{}); typ=p.get('type')
            if event['type']=='event_msg':
                if typ=='task_started':
                    current,delivery,authored=None,None,None
                    formulations.clear()
                    a=p.get('turn_attribution') or {}
                    turn=p.get('turn_id')
                    if (turn and a.get('turn_trigger')=='automation_heartbeat_scheduled' and
                        a.get('root_turn_id')==a.get('turn_id')==p.get('root_turn_id')==turn and a.get('parent_turn_id') is None):
                        current=(turn,event['timestamp'])
                elif current and typ in ('task_complete','turn_aborted','user_message'):
                    if not p.get('turn_id') or p['turn_id']==current[0]:
                        current,delivery,authored=None,None,None
                continue
            if event['type']!='response_item' or not current:
                continue
            if typ=='function_call_output' and p.get('name')=='automation_update' and p.get('namespace')=='codex_app' and not p.get('call_id'):
                content=p.get('output','')
                match=PREFIX.match(content) if isinstance(content,str) else None
                metadata=p.get('internal_chat_message_metadata_passthrough') or {}
                if match and match[1]==AUTOMATION and content.rstrip().endswith('</heartbeat>') and metadata.get('turn_id')==current[0]:
                    delivery=(match[2],event['timestamp'],sha(line))
            elif delivery and idea and typ in ('function_call','custom_tool_call') and p.get('name') in ('exec','exec_command','apply_patch'):
                arg=p.get('input') or p.get('arguments')
                if isinstance(arg,str) and idea in arg and (p.get('internal_chat_message_metadata_passthrough') or {}).get('turn_id',current[0])==current[0]:
                    if 'lean.gold.scheduled_intake' in arg and 'submit' in arg and p.get('name') in ('exec','exec_command'):
                        authored=sha(line)
                    elif not authored:
                        for cfg in configs:
                            marker = f"GOLD_FORMULATED {cfg['id']} | {cfg['paired_control']} | {cfg['hypothesis']}"
                            if marker in arg:
                                formulations[cfg['id']]=sha(line)
    if not current or not delivery:
        raise ValueError('Il turno corrente non contiene una consegna heartbeat autentica e aperta')
    scheduled,delivered,event_sha=delivery
    # last_run_at è in millisecondi. Gli orologi di scheduler e consegna sono distinti:
    # sul record osservato il divario è 313 ms. Escludere correlazioni temporali ambigue.
    trigger=row['last_run_at']/1000
    if (abs(trigger-parse(scheduled))>30 or abs(parse(scheduled)-parse(current[1]))>30 or
        not (0<=parse(delivered)-parse(current[1])<=30 and parse(scheduled)<=parse(delivered)+1)):
        raise ValueError('Il trigger dello scheduler non corrisponde alla consegna del turno')
    if idea and not authored:
        raise ValueError('L’idea va riportata letteralmente nel comando submit emesso dal turno pianificato')
    if set(formulations)!={cfg['id'] for cfg in configs}:
        raise ValueError('Manca la formulazione precedente alla consegna del piano per uno o più alias')
    return dict(origin=ORIGIN,automation=AUTOMATION,trigger_utc=datetime.fromtimestamp(trigger,timezone.utc).isoformat(),
                heartbeat_utc=scheduled,task_started_utc=current[1],delivered_utc=delivered,
                turn_sha256=sha(current[0].encode()),delivery_record_sha256=event_sha,submission_call_sha256=authored,
                formulation_calls_sha256=formulations)


def validate(document, idea):
    if not isinstance(document,dict) or not isinstance(idea,str) or not idea.strip() or '\n' in idea or document.get('idea')!=idea:
        raise ValueError('Serve una domanda economica specifica identica nel comando e nel piano')
    configs=document.get('configs')
    if not isinstance(configs,list) or not configs:
        raise ValueError('Il piano deve contenere almeno una configurazione')
    required={'id','card','family','research_kind','research_group','research_batch','params','paired_control','hypothesis',
              'entry','exit','sizing','calendar','next_step','priority','reason','title','direction',
              'rule','costs','criterion','data','controls','timeframe','dependencies','status'}
    for c in configs:
        if not isinstance(c,dict) or required-c.keys() or not isinstance(c['params'],dict):
            raise ValueError('Specifiche economiche o operative incomplete')
        if (not isinstance(c['id'],str) or not re.fullmatch(r'[A-Za-z0-9_-]+',c['id']) or
            not isinstance(c['research_batch'],int) or isinstance(c['research_batch'],bool) or c['research_batch']<1):
            raise ValueError('ID o numero di lotto non valido')
        if any(not isinstance(c[k],str) or not c[k].strip() for k in ('hypothesis','entry','exit','sizing','calendar','next_step','paired_control')):
            raise ValueError('Regola, controllo o criterio di prosecuzione assente')
    if len({c['id'] for c in configs}) != len(configs):
        raise ValueError('Alias duplicato nel documento')
    return configs


def origin_directory(root):
    return root/'verifiche/astra/origini-scheduler'


def prereg_for(root, receipt):
    found=[]
    for path in (root/'verifiche/astra').glob('prereg-????????????????.json'):
        doc=json.loads(path.read_text())
        if doc.get('selection')!=receipt['selection']:
            continue
        if (coordinator.hash_obj({k:v for k,v in doc.items() if k not in ('digest','utc')})!=doc.get('digest')
            or path.stem!='prereg-'+doc['digest'][:16]):
            raise ValueError('Digest preregistrazione incompatibile')
        found.append((path,doc))
    if len(found)>1:raise ValueError('Più preregistrazioni rivendicano la medesima origine')
    return found[0] if found else (None,None)


def receipt_status(root, folder):
    rec=json.loads((folder/'receipt.json').read_text())
    raw=(folder/'proposal.json').read_bytes()
    proof=rec['origin']
    key=coordinator.hash_obj([AUTOMATION,proof['trigger_utc'],proof['turn_sha256']])[:24]
    selection=dict(origin=ORIGIN,receipt=key,proposal_sha256=sha(raw),delivery_sha256=proof['delivery_record_sha256'])
    if (sha(raw)!=rec['proposal_sha256'] or folder.name!=rec['key'] or rec['key']!=key or rec['selection']!=selection or
        not proof.get('submission_call_sha256') or parse(rec['first_seen_utc'])<parse(proof['delivered_utc'])):
        raise ValueError('Ricevuta o prima copia del piano modificate')
    cfgs=validate(json.loads(raw),rec['idea'])
    if set(proof['formulation_calls_sha256'])!={c['id'] for c in cfgs}:
        raise ValueError('La ricevuta non collega tutte le ipotesi al turno')
    path,prereg=prereg_for(root,rec)
    result=dict(receipt=rec['key'],state='origin_recorded',origin=rec['origin'],idea=rec['idea'],first_seen_utc=rec['first_seen_utc'],
                checked_utc=utc(),proposal_sha256=rec['proposal_sha256'],prereg=None,jobs=[])
    if not prereg:
        return result
    selected={c['id']:c for c in prereg['configs']}
    submitted={c['id']:c for c in prereg['submitted']}
    aliases=[c['id'] for c in cfgs]
    if any(submitted.get(c['id'])!=c for c in cfgs) or int(parse(prereg['utc']))<int(parse(rec['first_seen_utc'])):
        raise ValueError('Le specifiche o le date differiscono dalla proposta originaria')
    result['prereg']=dict(file=path.name,digest=prereg['digest'],file_sha256=coordinator.hash_path(path),utc=prereg['utc'])
    with closing(reader(root/'queue.sqlite3')) as db:
        for alias in aliases:
            effective=prereg.get('replacements',{}).get(alias,alias)
            row=db.execute("""SELECT p.job,p.version,p.stage,p.config,p.added,j.status,j.artifact,j.config AS job_config,j.version AS job_version FROM proposals p
                              LEFT JOIN jobs j ON j.id=p.job WHERE p.alias=?""",(effective,)).fetchone()
            if row is None:
                result['jobs'].append(dict(alias=alias,effective=effective,state='awaiting_registration'))
                continue
            c=json.loads(row['config']); job=row['job']
            if (selected.get(effective)!=c or coordinator.hash_obj([c,row['version']])[:24]!=job or parse(row['added'])<parse(prereg['utc'])):
                raise ValueError('La coda non corrisponde al codice e ai parametri preregistrati')
            specification = root/'specs'/(job+'.json')
            spec = json.loads(specification.read_text())
            if spec['id'] != job or spec['config'] != c or spec['freeze']['version'] != row['version']:
                raise ValueError('Specifica locale incompatibile con la proposta')
            freeze=spec['freeze']
            release_record=root/'versions'/row['version']/'freeze.json'
            registered=db.execute('SELECT freeze FROM versions WHERE id=?',(row['version'],)).fetchone()
            if (not registered or json.loads(registered['freeze'])!=freeze or json.loads(release_record.read_text())!=freeze
                or freeze['source_sha256']!=prereg['code'] or any(freeze.get(k)!=v for k,v in prereg['inputs'].items())
                or coordinator.hash_obj([prereg['code'],prereg['inputs'],freeze['numpy']])[:20]!=row['version']):
                raise ValueError('La release registrata non riproduce gli hash della preregistrazione')
            if row['status'] and (json.loads(row['job_config']) != c or row['job_version'] != row['version']):
                raise ValueError('Il job punta a specifiche o versione diverse dalla proposta')
            events=[dict(utc=e['utc'],before=e['before_count'],added=e['added'],after=e['after_count'])
                    for e in db.execute('SELECT * FROM intake_events WHERE tranche=?',(c['research_batch'],)) if effective in json.loads(e['aliases'])]
            if (row['stage']=='released')!=(len(events)==1) or len(events)>1:
                raise ValueError('Manca un evento di ammissione univoco')
            runs=[dict(d) for d in db.execute('SELECT attempt,started,ended,status FROM runs WHERE job=? ORDER BY attempt',(job,))]
            if events and (parse(events[0]['utc'])<parse(row['added']) or any(parse(d['started'])<parse(events[0]['utc']) for d in runs)):
                raise ValueError('Ordine temporale di ammissione/esecuzione incompatibile')
            entry=dict(alias=alias,effective=effective,job=job,release=row['version'],freeze_sha256=coordinator.hash_path(release_record),spec_sha256=coordinator.hash_path(specification),state=row['status'] or row['stage'],
                       added=row['added'],intake_events=events,runs=runs)
            if row['status'] in ('completed','rejected'):
                file=root/'jobs'/job/'result.json'
                if (Path(row['artifact'] or '').resolve()!=file.resolve() or not runs or not runs[-1]['ended'] or
                    parse(runs[-1]['ended'])<parse(runs[-1]['started']) or runs[-1]['status']!=row['status']):
                    raise ValueError('Job terminale privo di esito e tentativo corrispondenti')
                economic=json.loads(file.read_text())
                if ((economic.get('id'),economic.get('config'),economic.get('source_release'))!=(job,effective,row['version']) or
                    set(economic['scenarios'])!=SCENARIOS or economic['decision']!=row['status']):
                    raise ValueError('Esito non associabile alla proposta')
                entry.update(result_sha256=coordinator.hash_path(file),result=f'jobs/{job}/result.json',decision=economic['decision'],
                             ledgers_sha256={s:coordinator.hash_path(file.parent/(s+'.json.gz')) for s in sorted(SCENARIOS)})
            result['jobs'].append(entry)
    all_done=all(j.get('result_sha256') for j in result['jobs'])
    result['state']='outcomes_verified' if all_done else 'preregistered'
    return result


def submit(root, grid, proposal, idea, home, thread_id):
    with coordinator.lock(root,'scheduled-intake.lock'):
        raw=proposal.read_bytes()
        cfgs=validate(json.loads(raw),idea)
        proof=authenticated(home,thread_id,idea,cfgs)
        key=coordinator.hash_obj([AUTOMATION,proof['trigger_utc'],proof['turn_sha256']])[:24]
        folder=origin_directory(root)/key
        receipt_file=folder/'receipt.json'
        target=folder/'proposal.json'
        digest=sha(raw)
        if receipt_file.exists():
            rec=json.loads(receipt_file.read_text())
            if rec['proposal_sha256']!=digest:raise ValueError('Trigger già consumato per un altro piano')
        else:
            if proposal.stat().st_mtime+1e-6<parse(proof['delivered_utc']):
                raise ValueError('La proposta sul disco è precedente alla consegna')
            intended={c['id'] for c in cfgs}
            for receipt in origin_directory(root).glob('*/receipt.json'):
                previous_receipt=json.loads(receipt.read_text())
                previous=(receipt.parent/'proposal.json').read_bytes()
                if sha(previous)!=previous_receipt['proposal_sha256']:
                    raise ValueError('La prima copia di una ricevuta precedente è cambiata')
                if digest==sha(previous) or intended & {c['id'] for c in json.loads(previous)['configs']}:
                    raise ValueError('Una ricevuta precedente contiene già il piano o uno degli alias')
            with closing(reader(root/'queue.sqlite3')) as db:
                for c in cfgs:
                    alias=c['id']
                    if db.execute("SELECT 1 FROM proposals WHERE alias=? UNION ALL SELECT 1 FROM jobs WHERE alias=? UNION ALL SELECT 1 FROM proposal_replacements WHERE original=?",(alias,alias,alias)).fetchone():
                        raise ValueError('Alias già registrato da una preparazione precedente: '+alias)
                    if db.execute("SELECT 1 FROM proposals WHERE tranche=?",(c['research_batch'],)).fetchone():
                        raise ValueError('Lotto di ricerca già assegnato: assegnare un lotto nuovo')
            # Scarta piani nominalmente non ammessi che risultavano già dichiarati localmente prima del trigger.
            for old in (root/'verifiche/astra').glob('*.json'):
                if old.stat().st_mtime>=parse(proof['delivered_utc']) or not old.name.startswith(('piano-','prereg-','prossimo-lotto-')):
                    continue
                prev=json.loads(old.read_text())
                if intended & {c['id'] for c in prev.get('configs',[]) if isinstance(c,dict) and 'id' in c}:
                    raise ValueError('Un alias del piano era già dichiarato prima del trigger')
            folder.mkdir(parents=True,exist_ok=True)
            if target.exists() and sha(target.read_bytes())!=digest:raise ValueError('Prima scrittura in conflitto')
            if not target.exists():
                # Scrittura atomica che preserva esattamente i byte ricevuti, inclusa la formattazione JSON.
                with tempfile.NamedTemporaryFile(dir=folder,delete=False) as temp:
                    temp.write(raw);temp.flush();os.fsync(temp.fileno())
                os.replace(temp.name,target)
            selection=dict(origin=ORIGIN,receipt=key,proposal_sha256=digest,delivery_sha256=proof['delivery_record_sha256'])
            rec=dict(key=key,origin=proof,idea=idea,proposal_sha256=digest,first_seen_utc=datetime.fromtimestamp(target.stat().st_mtime,timezone.utc).isoformat(),selection=selection)
            coordinator.atomic(receipt_file,rec)
        if sha(target.read_bytes())!=rec['proposal_sha256']:raise ValueError('Prima copia modificata')
        prior=receipt_status(root,folder)
        if prior['prereg'] and all(j['state']!='awaiting_registration' for j in prior['jobs']):
            return prior
        # Una nuova verifica impedisce l'ammissione da un turno interattivo subentrato dopo la prima scrittura.
        check=authenticated(home,thread_id,idea,cfgs)
        if (check['turn_sha256'],check['delivery_record_sha256'])!=(proof['turn_sha256'],proof['delivery_record_sha256']):
            raise ValueError('Il turno è cambiato durante la preparazione')
        intake.ensure_ready(root,grid,extra=cfgs,selection=rec['selection'])
        result=receipt_status(root,folder)
        if not result['prereg']:raise ValueError('Il coordinatore non ha registrato la proposta con questa origine')
        return result


def finalize(folder, row):
    if row['state'] != 'outcomes_verified':
        return
    destination = folder/'catena-verificata.json'
    if destination.exists():
        original=json.loads(destination.read_text())
        if {**original,'checked_utc':row['checked_utc']} != row:
            raise ValueError('Esiti o prove modificati dopo la prima chiusura della catena')
        return
    coordinator.atomic(destination,row)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('identify','submit','status','finalize'))
    parser.add_argument('--root',type=Path,default=coordinator.ROOT)
    parser.add_argument('--grid',type=Path,default=coordinator.GRID)
    parser.add_argument('--proposal',type=Path);parser.add_argument('--idea')
    parser.add_argument('--receipt')
    a=parser.parse_args();home=Path.home()/'.codex';thread_id=os.getenv('CODEX_THREAD_ID');root=a.root.resolve()
    if a.action=='identify':
        result=authenticated(home,thread_id)
    elif a.action=='submit':
        if not a.proposal or not a.idea:parser.error('submit richiede --proposal e --idea')
        result=submit(root,a.grid.resolve(),a.proposal,a.idea,home,thread_id)
    else:
        if a.receipt and not re.fullmatch('[0-9a-f]{24}',a.receipt):parser.error('Ricevuta non valida')
        folders=[origin_directory(root)/a.receipt] if a.receipt else sorted(f.parent for f in origin_directory(root).glob('*/receipt.json'))
        result=[]
        for folder in folders:
            row=receipt_status(root,folder)
            if a.action=='finalize':
                finalize(folder,row)
            result.append(row)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
