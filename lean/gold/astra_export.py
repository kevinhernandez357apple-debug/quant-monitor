"""Aggiorna una copia pubblicabile GOLD-01 già popolata a partire dal checkpoint 139."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import fcntl
import gzip
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

from urllib.parse import quote

from . import dashboard

SCENARIOS = ('base-500','base-0','adverse-500','adverse-0','neutral-500','neutral-0')
LEGACY_COMMIT = '04409ca7421e4d156a7c2285e2a0c9eb37c9550b'
REJECT = re.compile(rb'(?:\b\d{7,11}:[A-Za-z0-9_-]{30,}|(?:gh[pousr]_|github_pat_|sk-proj-)[A-Za-z0-9_/-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://(?:t\.me/\+|chat\.whatsapp\.com/)[\w-]+|/home/[^/\s]+/|/tmp/[^/\s]+/)')

def compact(obj):
    return (json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def safe_data(name, raw):
    plain = gzip.decompress(raw) if str(name).endswith('.gz') else raw
    if REJECT.search(plain):
        raise ValueError(f'Dati non portabili o potenzialmente sensibili in {name}')
    return raw

def store(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and path.read_bytes()==data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name,path)

def relative_text(text, root, code):
    for before,after in ((str(root)+'/',''),(str(code)+'/','progetto/'),
                         (str(root.parent.parent)+'/','stato-locale/'),(str(Path.home())+'/','home-locale/')):
        text=text.replace(before,after)
    return text

def portable_db(db, normalize):
    tables={'versions','cards','jobs','runs','batches','state','proposals','intake_events','tranche_reviews','proposal_replacements'}
    found={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if found-tables:
        raise ValueError(f'Tabelle non revisionate: {sorted(found-tables)}')
    for table in found:
        columns=[c[1] for c in db.execute(f'PRAGMA table_info({table})') if c[2].upper()=='TEXT']
        for row in db.execute(f'SELECT rowid AS export_rowid,* FROM {table}').fetchall():
            changed={c:normalize(row[c]) for c in columns if isinstance(row[c],str) and normalize(row[c])!=row[c]}
            if changed:
                sql=','.join(c+'=?' for c in changed)
                db.execute(f'UPDATE {table} SET {sql} WHERE rowid=?',(*changed.values(),row['export_rowid']))
    db.commit()
    db.execute('PRAGMA journal_mode=DELETE')
    db.execute('VACUUM')
    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
        raise ValueError('SQLite esportato non integro')

def update_index(doc, text):
    old=doc.read_text()
    start='<!-- gold-astra:inizio -->'; end='<!-- gold-astra:fine -->'
    old=re.sub(re.escape(start)+'.*?'+re.escape(end)+r'\n*','',old,flags=re.DOTALL)
    title,rest=old.split('\n',1)
    if doc.name=='README.md' and doc.parent.name=='GOLD-01':
        label='## Checkpoint storico di 139 configurazioni'
    elif doc.name=='GUIDA-ANALISI.md':
        label='## Guida del checkpoint storico di 139 configurazioni'
    else:
        label='## Archivio del checkpoint di 139 configurazioni'
    if label not in rest:
        rest=label+'\n\n'+rest.lstrip()
    else:
        rest=rest.lstrip()
    # I riferimenti in coda alla guida restano fissati al checkpoint che descrivono.
    prefix='' if doc.parent.name=='GOLD-01' else 'risultati/GOLD-01/'
    for name in ('sopra.md','sotto.md','pari.md','inferenza.json','manifest-esportazione.json'):
        rest=rest.replace(']('+prefix+name+')',']('+prefix+'checkpoint-139/'+name+')')
    if prefix:
        rest=rest.replace(']('+prefix+'README.md)',']('+prefix+'checkpoint-139/README.md)')
    if doc.name=='GUIDA-ANALISI.md':
        rest=rest.replace('I valori attesi sono **139**,', 'Usando il commit storico `'+LEGACY_COMMIT+'`, i valori attesi sono **139**,')
    store(doc,(title+'\n\n'+start+'\n'+text+'\n'+end+'\n\n'+rest).encode())

def card_markdown(job, config, result):
    from .checkpoint import fmt
    alias=job['alias']; case=result['scenarios']['base-500']; compare=case['comparison']
    fields=['# '+alias+' · '+config.get('title',job['card']), '',
            f"Famiglia {job['family']}. Tipo `{config.get('research_kind','storica')}`. Gruppo {config.get('research_group','—')}, lotto {config.get('research_batch','—')}.",
            '',config.get('rule',config.get('entry','')), '',
            '**Parametri** `'+json.dumps(config.get('params',{}),ensure_ascii=False,sort_keys=True)+'`',
            '',f"Controllo appaiato: {config.get('paired_control',config.get('controls','—'))}.",
            '', '| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |',
            '|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|']
    for tag in SCENARIOS:
        s=result['scenarios'][tag]; c=s['comparison']; a=s['strategy']['summary']
        fields.append('| '+' | '.join(map(str,[tag,fmt(a['final']),fmt(s['pac']['summary']['final']),fmt(c['end_delta_usd']),
            len(c['years_won']),', '.join(map(str,c['years_lost'])) or '—',fmt(c['worst_excess_pp']),fmt(100*a['drawdown'])+'%',
            a['executions'],fmt(100*a['exposure'])+'%',fmt(a['turnover'])]))+' |')
    fields+=['','| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |',
             '|---|---|---:|---:|---:|']
    for y in compare['annual']:
        fields.append(f"| {y['year']} | {'Intero' if y['complete'] else 'Parziale/incompleto'} | {fmt(100*y['strategy_twr'])}% | {fmt(100*y['pac_twr'])}% | {fmt(y['excess_pp'])} |")
    fields+=['',str(result['reason']),'',f"[Risultato e costi](../jobs/{job['id']}/result.json) · [Sei ledger](../jobs/{job['id']}/) · [Specifica](../specs/{job['id']}.json) · [Codice congelato](../versions/{job['version']}/lean/gold/) · [Indice](../README.md)",'']
    return '\n'.join(fields)

def table_text(rows):
    from .checkpoint import fmt
    lines=['| Configurazione | Tipo | Anni vinti | Saldo strategia USD | Δ sul PAC USD | Peggior Δ annuo pp | Drawdown |',
           '|---|---|---:|---:|---:|---:|---:|']
    for r in sorted(rows,key=lambda x:(-x['delta'],x['alias'])):
        lines.append(f"| [{r['alias']}](strategie/{r['alias']}.md) | {r['kind']} | {r['won']} | {fmt(r['final'])} | {fmt(r['delta'])} | {fmt(r['worst'])} | {fmt(100*r['dd'])}% |")
    return '\n'.join(lines)

def export(repo, root, minimum, scratch, queue):
    public=repo/'risultati/GOLD-01'
    existing=json.loads((public/'manifest-esportazione.json').read_text())
    manifest=existing['files']
    if existing['configurazioni']<139:
        raise ValueError('Serve una copia iniziale già validata dal checkpoint 139.')
    code=Path(__file__).resolve().parents[2]
    normalize=lambda s:relative_text(s,root,code)
    def put(rel,data,original=None,kind='derivato'):
        store(public/rel,safe_data(rel,data))
        manifest[rel]={'sha256':digest(data),'bytes':len(data),'fonte_sha256':digest(original) if original is not None else None,'tipo':kind}
    def archive(path,*,portable=False):
        rel=path.relative_to(root).as_posix()
        raw=path.read_bytes()
        if rel in manifest and manifest[rel]['fonte_sha256']==digest(raw) and (public/rel).is_file():
            if digest((public/rel).read_bytes())!=manifest[rel]['sha256']:raise ValueError(f'Archivio locale corrotto {rel}')
            return
        data=normalize(raw.decode()).encode() if portable else raw
        put(rel,data,raw,'originale' if raw==data else 'copia portabile')
    dbpath=scratch/'queue.sqlite3'
    with closing(sqlite3.connect(queue.as_uri()+'?mode=ro',uri=True)) as live,closing(sqlite3.connect(dbpath)) as db:
        live.backup(db)
        db.row_factory=sqlite3.Row
        all_jobs=[dict(r) for r in db.execute('SELECT * FROM jobs ORDER BY rowid')]
        jobs=[r for r in all_jobs if r['artifact'] and r['status'] in ('completed','rejected')]
        if len(jobs)<existing['configurazioni']:
            raise ValueError('La copia pubblica contiene un checkpoint più recente. Usare una copia separata per rivedere il precedente.')
        if len(jobs)<minimum:
            raise ValueError(f'Solo {len(jobs)} lavori completati, minimo richiesto {minimum}')
        db_tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        proposals=[dict(r) for r in db.execute('SELECT * FROM proposals ORDER BY tranche,rowid')] if 'proposals' in db_tables else []
        if len(set(j['id'] for j in jobs))!=len(jobs):raise ValueError('Duplicati nei job')
        full_ids={j['id'] for j in jobs}
        aliases={j['alias'] for j in jobs}
        stages=dict(db.execute('SELECT k,v FROM state'))
        if not (public/'checkpoint-139').exists():
            base=public/'checkpoint-139'
            for file in ('sopra.md','sotto.md','pari.md','README.md','inferenza.json','manifest-esportazione.json'):
                data=(public/file).read_bytes()
                if file.endswith('.md'):
                    link_fix=lambda m:m[0] if m[1].startswith(('http','#','../')) else '](../'+m[1]+')'
                    data=re.sub(r'\]\(([^)]+)\)',link_fix,data.decode()).encode()
                store(base/file,data)
            # Storico conservato alla profondità originale per i link di dettaglio.
            store(public/'report-139.html',(public/'report.html').read_bytes())
        for historical in (public/'checkpoint-139').glob('*.md'):
            text=historical.read_text()
            for name in ('sopra.md','sotto.md','pari.md','README.md','inferenza.json','manifest-esportazione.json'):
                text=text.replace('](../'+name+')',']('+name+')')
            store(historical,text.encode())
        rows=[]
        for j in jobs:
            cfg=json.loads(j['config']); jid=j['id']; folder=root/'jobs'/jid
            p=folder/'result.json'; raw=json.loads(p.read_text())
            if Path(j['artifact'])!=p or (raw['id'],raw['config'],raw['source_release'])!=(jid,j['alias'],j['version']) or set(raw['scenarios'])!=set(SCENARIOS):
                raise ValueError(f'Specifica/risultati divergenti {jid}')
            for f in [p,*[folder/(n+'.json.gz') for n in SCENARIOS]]:archive(f)
            md=public/'strategie'/(j['alias']+'.md')
            if cfg.get('research_kind') or not md.exists():
                store(md,safe_data(md,card_markdown(j,cfg,raw).encode()))
            sc=raw['scenarios']['base-500']; cmp=sc['comparison']; s=sc['strategy']['summary']
            rows.append(dict(alias=j['alias'],job=jid,card=j['card'],family=j['family'],kind=cfg.get('research_kind','controllo storico' if 'CTRL' in j['alias'] else 'storica'),
                             direction=cfg.get('direction'),timeframe=cfg.get('timeframe'),passed=cmp['passed'], delta=cmp['end_delta_usd'],
                             won=len(cmp['years_won']),lost=cmp['years_lost'],dd=s['drawdown'],final=s['final'],worst=cmp['worst_excess_pp']))
        for jid in sorted(full_ids | {p['job'] for p in proposals}):
            archive(root/'specs'/(jid+'.json'),portable=True)
        for version in {j['version'] for j in jobs}|{p['version'] for p in proposals}:
            release=root/'versions'/version
            archive(release/'freeze.json',portable=True)
            for f in sorted((release/'lean').rglob('*')):
                if f.is_file() and f.suffix in ('.json','.py'): archive(f)
        # Il file inference è calcolato per gli esatti ID osservati nella transazione.
        jobset=digest('|'.join(sorted(full_ids)).encode())
        current=json.loads((root/'inferenza.json').read_text())
        if current['jobset']!=jobset:
            (scratch/'jobs').symlink_to(root/'jobs',target_is_directory=True)
            shutil.copytree(root/'.inferenza-cache',scratch/'.inferenza-cache')
            from . import inference
            inference.update(db,scratch)
            current=json.loads((scratch/'inferenza.json').read_text())
        if current['jobset']!=jobset or current['completed']!=len(jobs):
            raise ValueError('Inferenza asincrona al checkpoint')
        put('inferenza.json',compact(current))
        known_aliases={j['alias'] for j in all_jobs}|{p['alias'] for p in proposals}
        diagnostics={
            'astra':{'automazione-codex.json','ordini-cumulativi.json','baseline-ordini.json','equivalenze-economiche.json',
                     'confronti-appaiati.md','confronti-appaiati.json','G105-riserve-calendari.json','screen-preliminare.json',
                     'prefissi-40-appaiati-riserve.json','prefissi-riserve-G105-aggiuntive.json',
                     'politica-condizionale.json','preparazione-automatica.json','prossimo-lotto-17-18.json'},
            'astra-controlli':{'README.md','prereg.json','audit-supplemento.json'},
            'astra-robustezza':{'README.md','prereg.json','ranking.json','G088-01-LF.json','G104-02-LF.json'}
        }
        for subtree in diagnostics:
            top=root/'verifiche'/subtree
            for p in sorted(top.rglob('*')):
                if not p.is_file() or p.name.startswith('.') or p.suffix not in ('.json','.gz','.md','.csv','.py'):continue
                rel=p.relative_to(top)
                if len(rel.parts)==1:
                    if re.fullmatch('prereg-[0-9a-f]{16}[.]json',p.name):
                        definition=json.loads(p.read_text())
                        if not {c['id'] for c in definition['configs']}<=known_aliases:continue
                    elif p.name not in diagnostics[subtree]:continue
                elif subtree=='astra':
                    if not (rel.parts[0]=='lotti' and re.fullmatch('lotto-[0-9]+[.]json',p.name) or
                            rel.parts[0]=='duplicati-G105' and (p.name in ('audit.json','prereg.json','astra_pairs.py','astra_wave.py') or p.suffix=='.gz')):
                        continue
                elif subtree=='astra-controlli':
                    if rel.parts[0] not in ('G088-CTRL-TELESCOPIC-LF','G097-CTRL-NOH1-LF') or not (p.name=='result.json' or p.suffix=='.gz'):continue
                else: continue
                if p.name=='ordini-cumulativi.json':
                    data=json.loads(p.read_text())
                    if not set(data)<=known_aliases:
                        put(p.relative_to(root).as_posix(),compact({k:v for k,v in data.items() if k in known_aliases}))
                        continue
                if p.name=='preparazione-automatica.json' and not set(json.loads(p.read_text())['accepted'])<=known_aliases:
                    continue
                if p.name=='equivalenze-economiche.json' and json.loads(p.read_text())['completed_job_count']>len(jobs):
                    raise ValueError('Audit delle equivalenze successivo allo snapshot: servono gli artefatti coevi')
                if p.suffix=='.gz':
                    if p.name not in {n+'.json.gz' for n in SCENARIOS} or not ((p.parent/'result.json').is_file() or (p.parent.parent.name=='duplicati-G105' and (p.parent.parent/'prereg.json').is_file())):
                        raise ValueError(f'Archivio diagnostico non revisionato: {p.relative_to(top)}')
                    ledgers=json.loads(gzip.decompress(p.read_bytes()))
                    if set(ledgers)!={'strategy','pac'} or any(set(a)!={'curve','trades','funding','flows'} for a in ledgers.values()):
                        raise ValueError(f'Archivio estraneo al formato dei ledger: {p.name}')
                if p.name.startswith('lotto-') and isinstance((review:=json.loads(p.read_text())),dict):
                    if not {r['alias'] for r in review.get('results',[])} <= aliases: continue
                if p.suffix=='.py' and p.parent.name!='codice': raise ValueError(f'Sorgente non revisionata {p.name}')
                archive(p,portable=p.suffix not in ('.gz','.py'))
        # SQL è l'autorità sulla chiusura dei tentativi. I log dei processi attivi restano locali.
        old_archive=public/'registro-esecuzioni.jsonl'
        oldrows=[json.loads(l) for l in old_archive.read_text().splitlines() if l.strip()]
        already={(x['job'],x['attempt']) for x in oldrows}
        jlookup={j['id']:j for j in all_jobs}
        for run in db.execute('SELECT * FROM runs WHERE ended IS NOT NULL ORDER BY started,job,attempt'):
            j=jlookup[run['job']]
            if (j['id'],run['attempt']) in already:continue
            rec=dict(run);rec.update(alias=j['alias'],version=j['version'],artifact=('jobs/'+j['id']+'/result.json' if j['artifact'] else None))
            if rec['log']:
                log=Path(rec['log'])
                if log.parent!=root/'logs':raise ValueError('Log esterno al deposito GOLD')
                archive(log,portable=True)
            oldrows.append(json.loads(normalize(json.dumps(rec))))
        put('registro-esecuzioni.jsonl',b''.join((json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode() for x in oldrows))
        counts=dict(Counter(j['status'] for j in all_jobs)); pop=len(rows)
        split={'sopra':[r for r in rows if r['delta']>0],'sotto':[r for r in rows if r['delta']<0],'pari':[r for r in rows if r['delta']==0]}
        for category,items in split.items():
            store(public/(category+'.md'),(f'# {category.capitalize()} il PAC · {len(items)} configurazioni\n\n'
                '[Indice GOLD-01](README.md) · [Matrice di copertura](verifiche/astra/matrice-copertura.json)\n\n'
                'Saldo finale base con 500 USD mensili sullo stesso CFD oro, dal 21 maggio 2010 al 13 novembre 2026. Gli anni completi usano il TWR 2011–2025.\n\n'
                +table_text(items)+'\n').encode())
        by_card=defaultdict(list)
        for j in rows: by_card[j['card']].append(j)
        matrix=[]
        for c in db.execute('SELECT * FROM cards ORDER BY card'):
            related=[j for j in all_jobs if j['card']==c['card']]
            matrix.append(dict(card=c['card'],family=c['family'],title=c['title'],definition=json.loads(c['definition']),
                      status_counts=dict(Counter(j['status'] for j in related)),completed=by_card[c['card']]))
        put('verifiche/astra/matrice-copertura.json',compact(json.loads(normalize(json.dumps(matrix)))))
        intakes=[dict(r) for r in db.execute('SELECT * FROM intake_events ORDER BY id')] if 'intake_events' in db_tables else []
        for r in intakes:r['aliases']=json.loads(r['aliases'])
        now=max([row['updated'] for row in all_jobs if row['updated']]+[stages.get('heartbeat','')])
        state=dict(utc=now,worker_state=stages,status_counts=counts,completed=pop,ids_sha256=jobset,
                   scenarios=6*pop,base_annual_pass=sum(r['passed'] for r in rows),
                   base_final_counts={k:len(v) for k,v in split.items()},proposal_stages=dict(Counter(p['stage'] for p in proposals)),
                   attempts={r[0]:r[1] for r in db.execute('SELECT status,COUNT(*) FROM runs GROUP BY status')},
                   repeated_attempts=db.execute('SELECT COUNT(*) FROM runs WHERE attempt>1').fetchone()[0],
                   supplementary={'algebra_controls':2,'economic_duplicates_not_counted':2,'funding_matched_pairs':40,
                                  'robustness_configs':2,'note':'Controlli e sensibilità supplementari sono fuori dal denominatore dei job canonici.'},
                   counted_research_kinds=dict(Counter(r['kind'] for r in rows)),intake_events=intakes,
                   prepared=[dict(id=r['job'],alias=r['alias'],tranche=r['tranche'],version=r['version'],stage=r['stage']) for r in proposals],
                   queue=[dict(id=j['id'],alias=j['alias'],status=j['status'],ready_at=j['ready_at']) for j in all_jobs if j['status'] in ('pending','running')])
        put('verifiche/astra/stato-export.json',compact(state))
        put('stato.html',(f'<html lang="it"><meta charset="utf-8"><p>Snapshot UTC {html.escape(now)}. '
                          f'Stato worker registrato: {html.escape(stages.get("health",""))}. Configurazioni completate: {pop}.</p></html>').encode())
        db.execute('SAVEPOINT render_snapshot')
        db.executemany('UPDATE jobs SET artifact=? WHERE id=?',
                       [(str(public/'jobs'/j['id']/'result.json'),j['id']) for j in jobs])
        db.executemany('UPDATE runs SET log=? WHERE rowid=?',[
            (str(public/'logs'/Path(row['log']).name),row['rowid']) for row in db.execute(
                 'SELECT rowid,log FROM runs WHERE log IS NOT NULL') if row['log']])
        dashboard._render(db,public)
        db.execute('ROLLBACK TO render_snapshot')
        db.execute('RELEASE render_snapshot')
        rendered=(public/'report.html').read_text()
        for match in re.findall(r'href="([^"]+)"',rendered):
            if not match.startswith('..'):continue
            target = None
            for name in ('Dati.md','Finanziamento.md','Periodi.md'):
                if match==quote(os.path.relpath(code/'lean/gold'/name,public)):
                    target='../../lean/gold/'+name
            for sub,local in (('data','dati-H1.json'),('data-m15','dati-M15.json'),('external/xagusd','dati-XAGUSD.json')):
                if match==quote(os.path.relpath(root.parent/sub/'manifest.json',public)):
                    target='provenienza/'+local
            if target:
                rendered=rendered.replace('href="'+match+'"','href="'+target+'"')
        extra='<section><h2>Ricerca Astra</h2><nav>'
        sources=(('sopra.md','Saldo sopra il PAC'),('sotto.md','Saldo sotto il PAC'),('pari.md','Saldo pari'),
                 ('verifiche/astra/matrice-copertura.json','Matrice di copertura'),('verifiche/astra/stato-export.json','Coda congelata'),
                 ('verifiche/astra/confronti-appaiati.md','Confronti appaiati'),('../GOLD-FUNDING-01/README.md','Finanziamento storico'),
                 ('provenienza/independent-data-check.json','Audit oro'),('provenienza/independent-silver-check.json','Audit argento'),
                 ('report-139.html','Dashboard storica al checkpoint 139'))
        extra+=' '.join(f'<a href="{f}">{t}</a>' for f,t in sources)+'</nav></section>'
        put('report.html',rendered.replace('</header>','</header>'+extra,1).encode())
        portable_db(db,normalize)
    put('queue.sqlite3',dbpath.read_bytes(),kind='snapshot transazionale portabile')
    quick=(f"Snapshot UTC **{now}**. **{pop} configurazioni concluse**, {6*pop} scenari. Nello scenario base con versamenti, "
           f"**{len(split['sopra'])}** saldi finali sopra il PAC, **{len(split['sotto'])}** sotto e **{len(split['pari'])}** pari. "
           f"Il criterio economico annuale e di rischio nello scenario base è superato da **{state['base_annual_pass']}** configurazioni.")
    links='[Stato della coda e reintegri]({0}verifiche/astra/stato-export.json) · [Matrice di copertura]({0}verifiche/astra/matrice-copertura.json) · [Inferenza cumulativa]({0}inferenza.json)'
    path='risultati/GOLD-01/'
    def navigation(base):
        return (links.format(base)+' · [Sopra il PAC]('+base+'sopra.md) · [Sotto il PAC]('+base+'sotto.md) · [Pari]('+base+'pari.md)'+
                ' · [Cinque lotti misti e tranche successive]('+base+'verifiche/astra/lotti/) · [Confronto con i controlli]('+base+'verifiche/astra/confronti-appaiati.md)'+
                ' · [Controlli G088 e G097]('+base+'verifiche/astra-controlli/README.md) · [Stress M15 e ritardo]('+base+'verifiche/astra-robustezza/README.md).')
    method=('I due conti partono da 10.000 USD il 21 maggio 2010 e rimangono aperti fino al 13 novembre 2026. '
            'Il confronto sul saldo primario include 500 USD al mese. Gli anni completi di valutazione sono 2011–2025. '
            'Le sei combinazioni di costo e versamento sono esecuzioni della stessa regola. '
            'L’archivio conserva risultati positivi e scarti.')
    funding_url='risultati/GOLD-FUNDING-01/README.md'
    historic='[Checkpoint 139](checkpoint-139/README.md)'
    if (public/'checkpoint-219/README.md').exists():historic+=' · [Checkpoint 219](checkpoint-219/README.md)'
    update_index(public/'README.md',quick+'\n\n'+method+'\n\n'+navigation('')+
                 ' [Finanziamento storico](../GOLD-FUNDING-01/README.md) · [Report HTML](report.html).\n\n'+historic+'.')
    update_index(repo/'README.md','**[Consegne tecniche a ChatGPT / Astra Pro](CONSEGNE-ASTRA.md)**\n\n'+quick+'\n\n'+navigation(path)+'\n\n[Guida ad Astra Pro](GUIDA-ANALISI.md) · '
        '[Campagna storica di finanziamento]('+funding_url+') · [Report interattivo scaricabile]('+path+'report.html).')
    update_index(repo/'GUIDA-ANALISI.md','**[Consegne tecniche a ChatGPT / Astra Pro](CONSEGNE-ASTRA.md)**\n\n'+quick+'\n\n'+method+'\n\n'+navigation(path)+
        '\n\nPer verificare una regola, aprire la scheda dalla classifica, leggere ipotesi e parametri, poi confrontare la tabella annua con `jobs/<id>/result.json`. '
        'I sei file compressi contengono curve giornaliere, ordini, flussi e finanziamento di entrambi i conti. '
        'La matrice include anche le schede bloccate e i job pronti. Il documento sulle coppie identifica il controllo di ciascuna delle 40 configurazioni e le sostituzioni. '
        'La selezione e i controlli di robustezza riutilizzano questo storico. Il [confronto delle equivalenze economiche]('+path+'verifiche/astra/equivalenze-economiche.json) include tutti i 40 casi delle cinque tranche. La [campagna finanziamento]('+funding_url+
        ') riparte dai suoi intervalli coperti e calcola separatamente entrambe le giurisdizioni.\n\n'
        'Ripetendo il conteggio Python nella guida seguente sul checkout attuale, i valori attesi sono **'+str(pop)+'**, **'+str(6*pop)+
        '**, **'+str(len(split['sopra']))+' / '+str(len(split['pari']))+' / '+str(len(split['sotto']))+'** e **'+str(state['base_annual_pass'])+'**.\n\n'
        'Per controllare le impronte nel checkout scaricato: `python3 -m lean.gold.astra_export --repo . --verify-only`. '
        'Il registro operativo originale permette il confronto byte per byte con la modalità di esportazione.')
    funding=root.parent/'GOLD-FUNDING-01'
    external_files={}
    for name in ('prereg.json','report.json','README.md'):
        data=(funding/name).read_bytes()
        store(repo/'risultati/GOLD-FUNDING-01'/name,safe_data(name,data))
        external_files['risultati/GOLD-FUNDING-01/'+name]=digest(data)
    for doc in [*(public/'strategie').glob('*.md'),*(public/(n+'.md') for n in ('sopra','sotto','pari','README'))]:
        put(doc.relative_to(public).as_posix(),doc.read_bytes())
    existing.update(utc=now,configurazioni=pop,confronti=pop*6,files=manifest,jobset_sha256=jobset,derivati_funding=external_files,
                    nota_percorsi='Snapshot SQLite consistente con i path locali portabili. I result.json e i registri gzip dei job sono byte-identici agli originali. Il checkpoint di 139 configurazioni è anche nel commit '+LEGACY_COMMIT+'.')
    store(public/'manifest-esportazione.json',compact(existing))
    return state

def preserve_219(public):
    """Gli esiti per ID sono immutabili e si condividono tra i due checkpoint."""
    folder=public/'checkpoint-219'
    folder.mkdir(exist_ok=True)
    for name in ('manifest-esportazione.json','queue.sqlite3','inferenza.json','registro-esecuzioni.jsonl'):
        store(folder/name,(public/name).read_bytes())
    for name in ('sopra.md','sotto.md','pari.md'):
        doc=(public/name).read_text().replace('](strategie/','](../strategie/').replace('](verifiche/astra/matrice-copertura.json)','](matrice-copertura.json)')
        store(folder/name,doc.encode())
    for name in ('stato-export.json','matrice-copertura.json'):
        store(folder/name,(public/'verifiche/astra'/name).read_bytes())
    state=json.loads((folder/'stato-export.json').read_text())
    store(folder/'README.md',(
        '# Checkpoint di 219 configurazioni\n\n'
        f"Al {state['utc']} risultavano 219 configurazioni concluse, con 1.314 scenari. Il caso base con 500 USD mensili chiude sopra il PAC in 51 casi e sotto in 168. Nessuna regola supera il criterio annuale e di rischio.\n\n"
        '[Sopra](sopra.md) · [Sotto](sotto.md) · [Pari](pari.md) · [Matrice](matrice-copertura.json) · [Coda](stato-export.json) · [Inferenza](inferenza.json) · [Registro](registro-esecuzioni.jsonl).\n\n'
        'Il [manifest](manifest-esportazione.json) conserva le impronte del checkpoint. I registri dei singoli job si trovano in [jobs/](../jobs/), insieme alle esecuzioni successive. '
        'Per ricostruire la selezione esatta leggere i job conclusi in [queue.sqlite3](queue.sqlite3). Gli indici di testa e le verifiche cumulative possono riferirsi al checkpoint successivo.\n'
    ).encode())

def verify(repo, root=None):
    public=repo/'risultati/GOLD-01'
    manifest=json.loads((public/'manifest-esportazione.json').read_text())
    funding=manifest.get('derivati_funding',{})
    for name in ('README.md','prereg.json','report.json'):
        rel='risultati/GOLD-FUNDING-01/'+name
        if digest((repo/rel).read_bytes())!=funding.get(rel): raise ValueError(f'Impronta del finanziamento errata {name}')
    for rel,record in manifest['files'].items():
        path=Path(rel)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError(f'Percorso del manifest esterno {rel}')
        source=(public/path).read_bytes()
        if digest(source)!=record['sha256'] or len(source)!=record['bytes']:
            raise ValueError(f'Impronta errata {rel}')
        if root is not None and path.parts[0]=='jobs' and source!=(root/path).read_bytes():
            raise ValueError(f'Differenza fra risultato locale e archivio {rel}')
    cases={p.parent.name for p in (public/'jobs').glob('*/result.json')}
    state=json.loads((public/'verifiche/astra/stato-export.json').read_text())
    jobset=digest('|'.join(sorted(cases)).encode())
    if state['ids_sha256']!=jobset or manifest['jobset_sha256']!=jobset:
        raise ValueError('Archivio job diverso dal database congelato')
    for job in cases:
        if set(p.name for p in (public/'jobs'/job).iterdir())!={'result.json',*(n+'.json.gz' for n in SCENARIOS)}:
            raise ValueError(f'Scenari inattesi o mancanti {job}')
    with closing(sqlite3.connect((public/'queue.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        registered={j[0] for j in db.execute("SELECT id FROM jobs WHERE artifact IS NOT NULL AND status IN ('completed','rejected')")}
        if cases!=registered or db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Inventario SQLite discordante')
    if json.loads((public/'inferenza.json').read_text())['jobset']!=jobset:raise ValueError('Inferenza discordante')
    return len(manifest['files'])

def staged_export(repo,root,minimum,queue):
    """Allinea la copia di lavoro solo dopo la verifica dell'intero checkpoint."""
    with tempfile.TemporaryDirectory(dir=repo.parent,prefix='.quant-monitor-export-') as temp:
        stage=Path(temp)/'mirror';scratch=Path(temp)/'work';scratch.mkdir()
        for name in ('risultati/GOLD-01','risultati/GOLD-FUNDING-01'):
            if (repo/name).is_dir():shutil.copytree(repo/name,stage/name,copy_function=os.link)
        for name in ('README.md','GUIDA-ANALISI.md'):os.link(repo/name,stage/name)
        previous=json.loads((stage/'risultati/GOLD-01/manifest-esportazione.json').read_text())
        if previous['configurazioni']==219:preserve_219(stage/'risultati/GOLD-01')
        state=export(stage,root,minimum,scratch,queue)
        if state['completed']==219:preserve_219(stage/'risultati/GOLD-01')
        verify(stage,root)
        final='risultati/GOLD-01/manifest-esportazione.json'
        for path in sorted(stage.rglob('*'),key=lambda p:p==stage/final):
            if not path.is_file():continue
            target=repo/path.relative_to(stage)
            if target.exists() and path.samefile(target):continue
            target.parent.mkdir(exist_ok=True,parents=True)
            os.replace(path,target)
    return state

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--root',type=Path)
    parser.add_argument('--min-completed',type=int,default=139)
    parser.add_argument('--verify-only',action='store_true',help='Verifica il manifest del checkout senza usare dati o servizi locali')
    parser.add_argument('--queue',type=Path,help='Snapshot SQLite originale read-only per un checkpoint fissato')
    args=parser.parse_args()
    repo=args.repo.resolve()
    if args.verify_only:
        print(json.dumps({'file_verificati':verify(repo)}));return
    from .funding_check import ROOT
    root=(args.root or ROOT).resolve()
    lockdir=root/'export-snapshots';lockdir.mkdir(exist_ok=True)
    with (lockdir/'export.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=staged_export(repo,root,args.min_completed,(args.queue or root/'queue.sqlite3').resolve())
    print(json.dumps({k:state[k] for k in ('utc','completed','scenarios','ids_sha256','status_counts')},ensure_ascii=False))

if __name__=='__main__':
    main()
