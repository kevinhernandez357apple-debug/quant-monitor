"""Matrice storica delle regole e confronto per lotti, dai registri immutabili GOLD."""
from collections import Counter, defaultdict
from contextlib import closing
from html import escape
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .coordinator import ROOT, atomic, hash_path


# Ciascuna sufficienza riguarda soltanto la domanda esplorativa indicata.
# La copertura è giudicata al checkpoint originale, prima dei risultati successivi.
COVERED = {
    "G001": "Con o senza banda sulla medesima SMA100.",
    "G002": "Tre coppie di medie e separazione delle direzioni sulla 20/100.",
    "G003": "Segno del momentum su 20, 60 e 120 sedute.",
    "G009": "Tre canali giornalieri, direzione e aggregazione H4.",
    "G013": "Minimo del range su quattro o sette sedute.",
    "G017": "Due combinazioni finestra/soglia e confronto specifico con uscita trailing; finestra e soglia cambiano insieme nella seconda combinazione.",
    "G019": "Stesso RSI con e senza filtro di trend.",
    "G025": "Tre durate del range londinese e confronto direzionale a 60 minuti.",
    "G038": "Due frequenze sullo stesso indicatore di efficienza.",
    "G067": "Tutti e quattro i pesi fissi 25%, 50%, 75%, 100%.",
    "G068": "Tre obiettivi di volatilità con limite di esposizione comune.",
    "G070": "Due pesi del nucleo a parità di regola tattica.",
}
LIMITED = {"G026":"Coperti 60 e 120 minuti e la direzione a 60 minuti; manca il confronto a 30 minuti.",
           "G027":"Separate le direzioni, senza confronto fra definizioni alternative del range asiatico."}
CSS = """body{font:16px system-ui,sans-serif;color:#172b36;margin:2rem auto;max-width:96%;line-height:1.45} h1,h2{color:#123d43}table{border-collapse:collapse;margin:1em 0 2em;width:100%}th,td{border-bottom:1px solid #d2dedd;padding:.45em;text-align:left;vertical-align:top}th{background:#e6efed}details{margin:.4em 0}summary{cursor:pointer} .scroll{overflow-x:auto}.num{white-space:nowrap}"""


def fmt(value, digits=2):
    if value is None:
        return '—'
    return f'{value:,.{digits}f}'.translate(str.maketrans(',.','.,'))


def table(headers, rows):
    head=''.join('<th>'+escape(str(v))+'</th>' for v in headers)
    body=''.join('<tr>'+''.join('<td>'+str(v)+'</td>' for v in row)+'</tr>' for row in rows)
    return '<div class="scroll"><table><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table></div>'


def write_html(path, title, body):
    html=f'<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{CSS}</style><main><h1>{escape(title)}</h1>{body}</main></html>'
    with NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as f:
        f.write(html)
    Path(f.name).replace(path)


def metric(sc):
    c=sc['comparison']
    a=sc['strategy']['summary']
    p=sc['pac']['summary']
    return dict(won=c['years_won'],lost=c['years_lost'],missing=c['years_missing'],worst_pp=c['worst_excess_pp'],
                delta=c['end_delta_usd'],risk=c['risk_pass'],passed=c['passed'],strategy=a,pac=p,
                annual=[{k:y[k] for k in ('year','required','complete','strategy_twr','pac_twr','excess_pp')} for y in c['annual']])


def row(job):
    cfg=json.loads(job['config'])
    raw=json.loads(Path(job['artifact']).read_text())
    return dict(alias=job['alias'],card=job['card'],version=job['version'],job=job['id'],family=job['family'],
                config=cfg,source=job['artifact'],sha256=hash_path(job['artifact']),status=job['status'],
                coverage=raw['unverified_years'],signal=raw['signal_digest'],reason=raw['reason'],
                cases={k:metric(v) for k,v in raw['scenarios'].items()})


def diagnosis(card, count):
    if count==0:
        return "Bloccata", "Manca la fonte datata necessaria per una prova."
    if count==1:
        return "Una prova", "Sola configurazione iniziale. Costi e versamenti sono sensibilità comuni."
    if card in COVERED:
        return "Confronto iniziale coperto",COVERED[card]
    return "Parziale",LIMITED[card]


def coverage(root=ROOT):
    dest=root/'verifiche'
    path=dest/'copertura-107.json'
    if path.exists():
        return json.loads(path.read_text())
    with closing(sqlite3.connect((root/'queue.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        jobs=list(db.execute('SELECT * FROM jobs WHERE artifact IS NOT NULL ORDER BY alias'))
        cards=list(db.execute('SELECT * FROM cards ORDER BY card'))
        blocked=dict(db.execute("SELECT card,reason FROM jobs WHERE status='blocked_data'"))
    if len(jobs)!=107 or len(cards)!=82:
        raise ValueError("Creare il checkpoint soltanto sul registro originale di 107 prove e 82 schede")
    counts=Counter(j['card'] for j in jobs)
    rows=[row(j) for j in jobs]
    summary=[]
    for j in cards:
        state,scope=diagnosis(j['card'],counts[j['card']])
        summary.append(dict(card=j['card'],family=j['family'],title=j['title'],n=counts[j['card']],state=state,
                            note=blocked.get(j['card'],scope)))
    data=dict(checkpoint=107,cards=summary,configs=rows)
    str_table=table(['Famiglia','Scheda','Ipotesi','Prove','Copertura','Ambito'],[
        (r['family'],r['card'],escape(r['title']),r['n'],r['state'],escape(r['note'])) for r in summary])
    details=[]
    for r in rows:
        cfg=r['config']; m=r['cases']['base-500']; a=m['strategy']
        cases=table(['Scenario e apporto','Saldo USD','PAC USD','Anni vinti','Peggior Δ pp','DD %'],[
            [k,fmt(c['strategy']['final']),fmt(c['pac']['final']),len(c['won']),fmt(c['worst_pp']),fmt(c['strategy']['drawdown']*100)] for k,c in r['cases'].items()])
        sizing=cfg['sizing'] if cfg.get('variant') or cfg['card'] in ('G017','G035') or cfg['sizing'].find('per G017')<0 else 'Contratti interi, esposizione massima 1×. Il target specifico è indicato nella regola.'
        details.append((r['family'],r['alias'],cfg['timeframe'],cfg['direction'],escape(json.dumps(cfg['params'])),f'<details><summary>{escape(cfg["title"])}</summary><p>{escape(cfg["rule"])}</p><p>{escape(sizing)}</p><p>{escape(", ".join(cfg["dependencies"]))}</p></details>',
                        f'{len(m["won"])}/15',fmt(m['delta']),fmt(a['drawdown']*100),f'<details><summary>6 confronti</summary>{cases}</details>'))
    html='<p>Registro congelato prima del lotto seguente. La sufficienza riguarda la domanda esplicita riportata su ciascuna riga. La promozione richiede tutte le verifiche del protocollo.</p>'+str_table+table(['Famiglia','Configurazione','Barra','Direzione','Parametri','Ingresso, uscita, sizing e dati','Anni vinti','Δ saldo USD','DD %','Costi e flussi'],details)
    write_html(dest/'copertura-107.html','Copertura al checkpoint di 107 configurazioni',html)
    atomic(path,data)
    return data


if __name__=='__main__':
    coverage()
