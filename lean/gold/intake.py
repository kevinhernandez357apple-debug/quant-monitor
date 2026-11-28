"""Registro persistente di proposte congelate, reintegro per lotto e lettura degli esiti."""
import json
from collections import Counter
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
 alias TEXT PRIMARY KEY, job TEXT UNIQUE NOT NULL, tranche INTEGER NOT NULL,
 version TEXT NOT NULL, config TEXT NOT NULL, stage TEXT NOT NULL, added TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS intake_events (
 id INTEGER PRIMARY KEY, utc TEXT NOT NULL, tranche INTEGER NOT NULL, before_count INTEGER NOT NULL,
 added INTEGER NOT NULL, after_count INTEGER NOT NULL, aliases TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tranche_reviews (tranche INTEGER PRIMARY KEY, utc TEXT NOT NULL, review TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS proposal_replacements (original TEXT PRIMARY KEY, config TEXT NOT NULL, replacement TEXT NOT NULL);
"""
LOW_WATER = 16


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def replenish(db, timestamp):
    """Uno scrittore per transazione. Una pausa esplicita prevale anche sul reintegro."""
    rows=[]
    db.execute('BEGIN IMMEDIATE')
    with db:
        paused=db.execute("SELECT v FROM state WHERE k='paused'").fetchone()
        if paused and paused[0]=='1':
            return rows
        ready=db.execute("SELECT count(*) FROM jobs WHERE status='pending' AND ready_at<=?",(timestamp,)).fetchone()[0]
        while ready < LOW_WATER:
            first=db.execute("SELECT min(tranche) FROM proposals WHERE stage='prepared'").fetchone()[0]
            if first is None:
                break
            proposals=db.execute("SELECT * FROM proposals WHERE stage='prepared' AND tranche=? ORDER BY rowid",(first,)).fetchall()
            aliases=[]
            for p in proposals:
                cfg=json.loads(p['config'])
                db.execute("""INSERT INTO jobs(id,alias,card,family,priority,version,config,status,reason,next_step,updated)
                    VALUES(?,?,?,?,?,?,?,'pending',?,?,?)""",
                    (p['job'],p['alias'],cfg['card'],cfg['family'],cfg['priority'],p['version'],p['config'],
                     cfg['reason'],cfg['next_step'],now()))
                db.execute("UPDATE proposals SET stage='released' WHERE alias=?",(p['alias'],))
                aliases.append(p['alias'])
            db.execute("INSERT INTO intake_events(utc,tranche,before_count,added,after_count,aliases) VALUES(?,?,?,?,?,?)",
                       (now(),first,ready,len(aliases),ready+len(aliases),json.dumps(aliases)))
            ready+=len(aliases)
            rows.extend(aliases)
    return rows


def analyse(db,root):
    from .coordinator import atomic
    tranches = db.execute("""SELECT DISTINCT p.tranche FROM proposals p
        LEFT JOIN tranche_reviews r USING(tranche) WHERE r.tranche IS NULL AND p.stage='released'""").fetchall()
    for (tranche,) in tranches:
        jobs=db.execute("""SELECT p.alias,j.id,j.status,j.reason,j.artifact,p.config FROM proposals p
                LEFT JOIN jobs j ON p.job=j.id WHERE p.tranche=? ORDER BY p.rowid""",(tranche,)).fetchall()
        if any(j['status'] not in ('completed','rejected','failed') for j in jobs):
            continue
        results=[]
        for j in jobs:
            cfg=json.loads(j['config'])
            entry=dict(id=j['id'],alias=j['alias'],status=j['status'],reason=j['reason'],kind=cfg['research_kind'],
                       group=cfg['research_group'],paired_control=cfg.get('paired_control'),params=cfg['params'],scenarios={})
            if j['artifact']:
                raw=json.loads((root/'jobs'/j['id']/'result.json').read_text())
                entry.update(release=raw['source_release'],missing=raw['unverified_years'])
                for k,sc in raw['scenarios'].items():
                    c=sc['comparison']; s=sc['strategy']['summary']
                    entry['scenarios'][k]=dict(won=c['years_won'],lost_or_equal=c['years_lost'],worst_pp=c['worst_excess_pp'],
                        annual=[(y['year'],y['excess_pp']) for y in c['annual'] if y['required']],
                        delta=c['end_delta_usd'],final=s['final'],pac=sc['pac']['summary']['final'],drawdown=s['drawdown'],
                        exposure=s['exposure'],turnover=s['turnover'],executions=s['executions'],costs=s['costs'],passed=c['passed'])
            results.append(entry)
        report=dict(tranche=tranche,utc=now(),counts=dict(Counter(x['status'] for x in results)),results=results)
        base=[x for x in results if x['scenarios']]
        candidates=[x['alias'] for x in base if all(x['scenarios'][s+'-500']['passed'] for s in ('base','adverse','neutral')) and not x['missing']]
        report['next_step']=('Congelare una verifica prospettica separata per '+', '.join(candidates) if candidates else
            'Conservare gli scarti, confrontare gli anni negativi con i controlli appaiati e proseguire con il prossimo lotto misto.')
        atomic(root/'verifiche/astra/lotti'/f'lotto-{tranche:02}.json',report)
        with db:
            db.execute("INSERT OR IGNORE INTO tranche_reviews VALUES(?,?,?)",(tranche,report['utc'],json.dumps(report['next_step'])))


def ensure_ready(root,grid,extra=(),selection=None):
    from . import astra_wave, astra_followup
    from .coordinator import atomic, connect, register, hash_obj, hash_path, FILES, CODE, freeze_inputs, lock
    from .order_screen import baseline, screen
    from .signals import build_orders
    from contextlib import closing
    current=astra_wave.configs()+astra_followup.configs()+list(extra)
    auxiliary=[dict(c,research_batch=8,research_group=c.get('research_group',c['card']),
                    research_kind='paired_control',paired_control=c.get('paired_control',c['card']))
               for c in astra_wave.paired_controls()]
    root.mkdir(parents=True,exist_ok=True)
    with lock(root,'prepare.lock'),closing(connect(root)) as db:
        known={r['alias']:json.loads(r['config']) for r in db.execute("SELECT alias,config FROM proposals")}
        known.update({r['original']:json.loads(r['config']) for r in db.execute("SELECT original,config FROM proposal_replacements")})
        for c in current+auxiliary:
            if c['id'] in known and known[c['id']]!=c:
                raise ValueError('Proposta congelata diversa: '+c['id'])
        todo=[c for c in current+auxiliary if c['id'] not in known]
        if not todo:
            return []
        baseline(root)
        reserves=[c for c in astra_wave.reserve_configs() if c['id'] not in known]
        screened=screen(root,todo+reserves,build_orders)
        retained=[]; replacements={}
        for c in todo:
            matches=screened[c['id']]['matching_calendars']
            if matches and c not in auxiliary:
                choices=[x for x in reserves if x['card']==c['card'] and not screened[x['id']]['matching_calendars'] and x['id'] not in replacements.values()]
                if not choices:
                    raise ValueError(f"Preregistrare una sostituzione per {c['id']}, omologo a {matches}")
                selected=dict(choices[0],research_batch=c['research_batch'],priority=c['priority'])
                replacements[c['id']]=selected['id']
                retained.append(selected)
            else:
                retained.append(c)
        identity=dict(configs=retained,screen=screened,submitted=todo,reserves=reserves,replacements=replacements,selection=selection,
                      code={n:hash_path(CODE/n) for n in FILES},inputs=freeze_inputs(grid))
        key=hash_obj(identity)
        evidence=root/'verifiche/astra'/('prereg-'+key[:16]+'.json')
        if not evidence.exists():
            atomic(evidence,dict(identity,utc=now(),digest=key))
        register(root,grid,program=retained,replacements=[(c,replacements[c['id']]) for c in todo if c['id'] in replacements])
        return [c['id'] for c in retained]


def plan_if_low(db,root,grid):
    """Il servizio prepara un nuovo ciclo su risultati reali solo sotto la soglia."""
    import time
    from . import adaptive_program, wave_after_astra
    from .coordinator import state,set_state,atomic
    if not db.execute("SELECT 1 FROM proposals LIMIT 1").fetchone():
        return
    stock=db.execute("""SELECT (SELECT count(*) FROM proposals WHERE stage='prepared')+
                          (SELECT count(*) FROM jobs WHERE status='pending' AND ready_at<=?)""",(time.time(),)).fetchone()[0]
    if stock>=LOW_WATER or time.time()<float(state(db,'prepare_retry_after','0')):
        return
    latest=db.execute("SELECT MAX(tranche) FROM proposals").fetchone()[0]
    try:
        if latest<13:
            proposed,selection=adaptive_program.proposals(db,root)
            record='preparazione-automatica.json'
        elif latest<17:
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=13").fetchone():
                return
            proposed=wave_after_astra.configs()
            selection=dict(rule='Quattro meccanismi H/F/B/E definiti dopo il primo ciclo di conferme.',review=13)
            record='preparazione-lotti-17-18.json'
        elif latest<19:
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=17").fetchone():
                return
            proposed=wave_after_astra.allocation_configs()
            selection=dict(rule='Due nuclei fissi per gli otto genitori del lotto 17, inclusi tutti gli scarti.',review=17)
            record='preparazione-lotti-19-20.json'
        elif latest<21:
            from . import wave_execution_delay
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=18").fetchone():
                return
            proposed=wave_execution_delay.configs()
            selection=dict(rule="Ritardi appaiati di una e due ore sugli otto genitori del lotto 17. PAC e scadenze invariati.",review=18)
            record='preparazione-lotti-21-22.json'
        elif latest<23:
            from . import wave_next_research
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=22").fetchone():
                return
            proposed=wave_next_research.configs()
            selection=dict(rule="Confronti long/flat e long/short su quattro meccanismi in famiglie con poche prove short.",review=22)
            record='preparazione-lotti-23-24.json'
        elif latest<25:
            from . import wave_next_research
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=23").fetchone():
                return
            proposed=wave_next_research.short_cap_configs()
            selection=dict(rule="Due limiti all'esposizione short per gli otto genitori LS. Segnale long e date di riesame invariati.",review=23)
            record='preparazione-lotti-25-26.json'
        elif latest<27:
            if not db.execute("SELECT 1 FROM tranche_reviews WHERE tranche=26").fetchone():
                return
            from . import wave_after_331
            proposed=wave_after_331.configs()
            selection=dict(origin="mandato interattivo successivo al checkpoint 299",rule=wave_after_331.GATE,review=26)
            record='preparazione-lotti-27-28.json'
        else:
            with db:set_state(db,preparation="Sotto soglia. Valutare le griglie 27–28 coi criteri preregistrati e ammettere un nuovo piano motivato.")
            return
        if not proposed:
            return
        accepted=ensure_ready(root,grid,proposed,selection)
        with db:set_state(db,preparation=f"{len(accepted)} varianti preparate a bassa scorta",prepare_retry_after=0)
        atomic(root/'verifiche/astra'/record,
               dict(utc=now(),stock=stock,selection=selection,accepted=accepted))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        with db:set_state(db,preparation=f"Preparazione da riprendere: {exc}",prepare_retry_after=time.time()+300)
