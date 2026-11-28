"""Report locale GOLD e sezione nella dashboard di Quant Monitor."""
from collections import Counter
import fcntl
from functools import lru_cache
import gzip
import hashlib
from html import escape
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
from urllib.parse import quote

from lean.forex.report import atomic_replace, fmt, href

CODE = Path(__file__).resolve().parent
HOME = Path.home()/".local/share/quant-monitor"
MAIN = HOME/"reports/saldi-operazione-per-operazione-27-novembre-2026.html"
REAL = HOME/"gold/GOLD-01"
BEGIN = "<!-- quant-monitor-gold:start -->"
END = "<!-- quant-monitor-gold:end -->"
ANCHOR = '<nav aria-label="Scegli un canale">'
STATUS = {"pending":"In coda","running":"In esecuzione","completed":"Valutata","rejected":"Scartata",
          "failed":"Errore tecnico","blocked_data":"Dati mancanti","paused":"In pausa"}
SCENARIO = {"base":"Base","adverse":"Avverso","neutral":"Funding zero"}
CSS = """*{box-sizing:border-box}body{background:#f5f6f4;color:#1c292b;font:15px/1.55 system-ui,sans-serif;margin:0}main{max-width:1240px;margin:auto;padding:28px 18px 70px}section,header{background:#fff;border:1px solid #d8e0de;border-radius:10px;padding:20px 24px;margin:14px 0}h1,h2,h3{line-height:1.2}h1{font-size:2.25rem;margin:.15em 0 .35em}h2{font-size:1.5rem;margin:.05em 0 .65em}h3{font-size:1.05rem}a{color:#006756}nav a{display:inline-block;margin:3px 18px 0 0}p{margin:.4em 0 .8em}.scroll{overflow:auto;max-height:36em}table{font-variant-numeric:tabular-nums;border-collapse:collapse;width:100%;font-size:.875rem}td,th{padding:6px 9px;text-align:left;border-bottom:1px solid #dde5e1;vertical-align:top}th{background:#edf3f0;position:sticky;top:0}tr:nth-child(2n){background:#f9fbfa}code,pre{font:13px/1.55 ui-monospace,monospace}pre{overflow-x:auto;background:#eff3ef;padding:12px}details{margin:11px 0}summary{cursor:pointer;font-weight:600;color:#175a52}iframe{border:0;width:100%;height:110px}canvas{width:100%;height:275px;display:block}.legend{font-size:.85rem}.legend span{margin-right:1.3em}.muted{color:#4b6463}select{font:inherit}footer{font-size:.85rem;color:#4b6463}@media(max-width:600px){main{padding:10px}section,header{padding:14px}h1{font-size:1.65rem}}"""


def pct(x):
    return "—" if x is None else fmt(100*x)+"%"


def yrs(values):
    return ", ".join(map(str,values)) or "—"


def table(names,rows):
    s="<tr>"+"".join(f'<th scope="col">{v}</th>' for v in names)+"</tr>"
    body="".join("<tr>"+"".join(f"<td>{c}</td>" for c in row)+"</tr>" for row in rows)
    return '<div class="scroll"><table><thead>'+s+'</thead><tbody>'+body+"</tbody></table></div>"


@lru_cache(maxsize=1000)
def load_summary(path, mtime, size):
    obj=json.loads(Path(path).read_text())
    base=obj["scenarios"]["base-500"]
    cmp=base["comparison"]
    pac={tag:[v["pac"]["annual"],v["pac"]["summary"]] for tag,v in obj["scenarios"].items()}
    signature=hashlib.sha256(json.dumps(pac,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    worst=[v["comparison"]["worst_excess_pp"] for v in obj["scenarios"].values()]
    external={symbol:tuple(info["unverified_years"]) for symbol,info in obj.get("external_coverage",{}).items()
              if "unverified_years" in info}
    return dict(benchmark=signature,won=len(cmp["years_won"]),lost=tuple(cmp["years_lost"]),missing=tuple(obj["unverified_years"]),external=external,
                worst=cmp["worst_excess_pp"],delta=cmp["end_delta_usd"],risk=cmp["risk_pass"],
                dd=base["strategy"]["summary"]["drawdown"],turnover=base["strategy"]["summary"]["turnover"],
                costs=sum(base["strategy"]["summary"]["costs"].values()),
                robust=min(worst) if all(x is not None for x in worst) else None,
                scenarios=len(obj["scenarios"]),decision=obj["decision"])


def history(db,root):
    jobs=[dict(r) for r in db.execute("SELECT * FROM jobs ORDER BY priority,rowid")]
    cards={r["card"]:dict(r) for r in db.execute("SELECT * FROM cards")}
    state=dict(db.execute("SELECT k,v FROM state"))
    runs=[dict(r) for r in db.execute("SELECT * FROM runs ORDER BY started DESC, job,attempt")]
    results=[]
    for j in jobs:
        if not j["artifact"]: continue
        path=Path(j["artifact"])
        if path.parent != root/"jobs"/j["id"]: raise ValueError("Percorso risultato inatteso")
        st=path.stat()
        results.append((j,load_summary(str(path),st.st_mtime_ns,st.st_size)))
    return jobs,cards,state,runs,results


def comparison_key(freeze):
    grid=freeze["grid"]
    inputs=freeze["inputs"]
    code=freeze["source_sha256"]
    fields=("warmup_epoch","start","end","full_years","coverage_missing_years",
            "development_until","selection_from","independent_historical_test")
    conditions=[inputs[grid],inputs[str(Path(grid).with_name("manifest.json"))],
                code["engine.py"],code["protocollo.json"],*[freeze[k] for k in fields]]
    return json.dumps(conditions,separators=(",",":"),sort_keys=True)


def comparable_versions(versions,current):
    if current not in versions:
        return set()
    fingerprints={}
    for version,freeze in versions.items():
        try: fingerprints[version]=comparison_key(freeze)
        except (KeyError,TypeError): fingerprints[version]="incompleto-"+version
    return {v for v,key in fingerprints.items() if key==fingerprints[current]}


def ranked(results,version,compatible):
    cohort=[v for v in results if v[0]["version"] in compatible]
    # Anche se il protocollo coincide, verifica i risultati annuali dei PAC in tutti gli scenari.
    source=[v for v in cohort if v[0]["version"]==version] or cohort
    if source:
        benchmark=Counter(v[1]["benchmark"] for v in source).most_common(1)[0][0]
        cohort=[v for v in cohort if v[1]["benchmark"]==benchmark]
    return sorted(cohort,key=lambda p:(not p[1]["missing"],p[1]["won"],p[1]["worst"] if p[1]["worst"] is not None else -math.inf,
                                        p[1]["delta"],-p[1]["dd"]),reverse=True)


def frontier(cohort):
    cohort=[row for row in cohort if not row[1]["missing"] and row[1]["robust"] is not None]
    def attr(row):
        m=row[1]
        return (m["won"],m["worst"],m["delta"],-m["dd"],-m["turnover"],-m["costs"],m["robust"])
    return {row[0]["id"] for row in cohort if not any(
        all(x>=y for x,y in zip(attr(other),attr(row))) and any(x>y for x,y in zip(attr(other),attr(row)))
        for other in cohort)}


@lru_cache(maxsize=3)
def chart_series(path,mtime):
    with gzip.open(path,"rt") as f: data=json.load(f)
    a,b=data["strategy"]["curve"],data["pac"]["curve"]
    if len(a)!=len(b): raise ValueError("Curve asincrone")
    values=[]
    for active,pac in zip(a,b):
        if active[0]!=pac[0] or active[2]!=pac[2]: raise ValueError("Flussi asincroni")
        values.append([active[0],round(active[1],2),round(pac[1],2),round(100*(active[3]-1),5),round(100*(pac[3]-1),5)])
    return values


def chart(path):
    d=chart_series(str(path),path.stat().st_mtime_ns)
    if len(d)<2:return ""
    return """<section><h2>Andamento dei due conti</h2><p class="legend"><span style="color:#007764">━ Strategia</span><span style="color:#94551c">━ PAC oro</span><label>Scala <select id="metric"><option value="1">Patrimonio liquidabile · USD</option><option value="3">TWR cumulato · %</option></select></label></p><canvas id="chart" role="img" aria-label="Confronto giornaliero fra strategia e PAC oro"></canvas><p id="readout" class="muted"></p></section><script>""" + "const points="+json.dumps(d,separators=(",",":"))+""";const c=document.querySelector("#chart"),sel=document.querySelector("#metric"),out=document.querySelector("#readout"),nf=new Intl.NumberFormat("it-IT",{maximumFractionDigits:2});let cur=null;function draw(){const w=c.clientWidth,h=c.clientHeight,ratio=window.devicePixelRatio||1;c.width=w*ratio;c.height=h*ratio;const g=c.getContext("2d");g.scale(ratio,ratio);const i=+sel.value,l=w<550?60:78,r=w-12,t=12,b=h-28,L=points.length;let lo=Infinity,hi=-Infinity;for(const p of points){lo=Math.min(lo,p[i],p[i+1]);hi=Math.max(hi,p[i],p[i+1])}const pad=(hi-lo)*.06||1;lo-=pad;hi+=pad;const x=n=>l+(r-l)*n/(L-1),y=z=>b-(b-t)*(z-lo)/(hi-lo);g.font="12px system-ui";g.fillStyle="#425957";g.textAlign="right";for(let j=0;j<=4;j++){const v=lo+(hi-lo)*j/4,yy=y(v);g.strokeStyle="#dce4df";g.beginPath();g.moveTo(l,yy);g.lineTo(r,yy);g.stroke();g.fillText(nf.format(Math.round(v)),l-6,yy+4)}g.textAlign="center";const marks=w<620?3:6;for(let j=0;j<=marks;j++){const n=Math.round(j*(L-1)/marks);g.fillText(points[n][0].slice(0,7),Math.min(r-24,Math.max(l+20,x(n))),b+19)}for(const [off,color] of [[1,"#94551c"],[0,"#007764"]]){g.lineWidth=1.7;g.strokeStyle=color;g.beginPath();points.forEach((p,n)=>n?g.lineTo(x(n),y(p[i+off])):g.moveTo(x(n),y(p[i+off])));g.stroke()}if(cur!==null){g.strokeStyle="#748481";g.lineWidth=1;g.beginPath();g.moveTo(x(cur),t);g.lineTo(x(cur),b);g.stroke()}const z=points[cur===null?L-1:cur],u=i===1?" USD":"%";out.textContent=z[0]+"   ·   Strategia "+nf.format(z[i])+u+"   ·   PAC "+nf.format(z[i+1])+u;c.onpointermove=e=>{const px=e.clientX-c.getBoundingClientRect().left;cur=Math.min(L-1,Math.max(0,Math.round((px-l)/(r-l)*(L-1))));draw()};}c.onpointerleave=()=>{cur=null;draw()};sel.onchange=draw;window.addEventListener("resize",draw);draw();</script>"""


def detail(path,root):
    result=json.loads(path.read_text())
    base=result["scenarios"]["base-500"];cmp=base["comparison"]
    parts=[chart(path.parent/"base-500.json.gz"),'<section id="anni"><h2>Confronto anno per anno</h2><p>Conto continuo con 10.000 USD iniziali e 500 USD mensili. Differenze in punti percentuali. Gli anni parziali sono riportati separatamente nel giudizio.</p>']
    compact=[]; ledger=[]
    for a in cmp["annual"]:
        y=a["year"];status="Parziale" if not a["required"] else ("Incompleto" if (not a["complete"] or y in result["unverified_years"]) else "Vinto" if a["excess_pp"]>1e-9 else "Perso o pari")
        for symbol,coverage in result.get("external_coverage",{}).items():
            if y in coverage.get("unverified_years",[]):
                status+=" · copertura insufficiente "+escape(symbol)
        compact.append([y,"Sviluppo" if y<=2016 else "Selezione storica",status,pct(a["strategy_twr"]),pct(a["pac_twr"]),fmt(a["excess_pp"]),fmt((a.get("strategy") or {}).get("end_nav")),fmt((a.get("pac") or {}).get("end_nav"))])
        for side,label in (("strategy","Strategia"),("pac","PAC")):
            rec=a.get(side)
            if not rec:continue
            costs=rec["costs"]
            ledger.append([y,label,*[fmt(rec[k]) for k in ("start_nav","end_nav","flows","profit")],pct(rec["drawdown"]),
                           pct(rec["exposure"]),rec["executions"],fmt(sum(costs.values())),fmt(costs["funding"])])
    parts.extend([table(["Anno","Fase","Esito","TWR strategia","TWR PAC","Δ pp","Saldo strategia $","Saldo PAC $"],compact),
                  "<details><summary>Patrimonio, rischio e costi dei due conti per anno</summary>",
                  table(["Anno","Conto","Saldo iniziale $","Saldo finale $","Versato $","Utile netto $","DD","Esp. media","Eseguiti","Costi $","di cui funding $"],ledger),"</details></section>"])
    rows=[]; attributes=[]
    for k,sc in result["scenarios"].items():
        a,p=sc["strategy"]["summary"],sc["pac"]["summary"]; comp=sc["comparison"];scenario,flow=k.split("-")
        rows.append([SCENARIO.get(scenario,escape(scenario)),flow,fmt(a["final"]),fmt(p["final"]),fmt(comp["end_delta_usd"]),
                     len(comp["years_won"]),fmt(comp["worst_excess_pp"]),fmt(comp["funding_savings"]),href(path.parent/(k+".json.gz"),root,"Curve, movimenti e ordini")])
        for side,label in ((a,"Strategia"),(p,"PAC")):
            cc=side["costs"]
            attributes.append([SCENARIO.get(scenario,scenario),flow,label,fmt(side["gross_market_pnl"]),fmt(cc.get("spread")),fmt(cc.get("spread_stress")),fmt(cc.get("commission")),fmt(cc.get("slippage")),fmt(cc.get("funding")),
                               fmt(side["liquidation_reserve"]),pct(side["exposure"]),pct(side["drawdown"]),fmt(side["turnover"]),side["executions"],pct(side["top5_share_of_closed_winners"])])
    parts.extend(['<section><h2>Effetto di finanziamento, attriti e versamenti</h2>',
                  table(["Scenario","USD/mese","Strategia $","PAC $","Δ saldo $","Anni vinti","Peggior Δ pp","Risparmio funding $","Esportazione"],rows),
                  '<details><summary>Attribuzione e concentrazione dei risultati</summary>',
                  table(["Scenario","USD/mese","Conto","P&amp;L oro $","Spread $","Spread extra $","Commissione $","Slippage $","Funding $","Riserva chiusura $","Esp. media","DD","Turnover $","Eseguiti","Quota top 5 vincite"],attributes),
                  '</details><p>Il caso con funding zero misura la sensibilità ai tassi. Il risparmio di funding è la differenza contabile fra gli addebiti dei conti. Lo scenario neutro ricalcola anche le quantità lungo il percorso.</p></section>'])
    return "".join(parts)


def dashboard_link(root):
    if root.resolve()!=REAL or not MAIN.exists():return
    target=root/"report.html"
    block=(BEGIN+'<section id="quant-monitor-gold"><h2>Ricerca su XAU/USD e PAC oro</h2><p>'+
           href(target,MAIN.parent,"Apri stato della coda, risultati annuali, curve e registri degli ordini")+'</p></section>'+END)
    old=MAIN.read_bytes();txt=old.decode()
    if txt.count(BEGIN)!=txt.count(END) or txt.count(BEGIN)>1 or txt.count(ANCHOR)!=1:
        raise ValueError("Struttura della dashboard sconosciuta")
    if BEGIN in txt:
        i=txt.index(BEGIN);j=txt.index(END,i)+len(END)
        new=txt[:i]+block+txt[j:]
    else:new=txt.replace(ANCHOR,block+"\n"+ANCHOR,1)
    if new==txt:return
    backup=root/("dashboard-prima-"+hashlib.sha256(old).hexdigest()+".html")
    atomic_replace(backup,old)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        restored=Path(tmp)/"restore.html";shutil.copyfile(backup,restored)
        if restored.read_bytes()!=old: raise IOError("Backup non ripristinabile")
    if MAIN.read_bytes()!=old:raise IOError("Dashboard cambiata durante aggiornamento")
    atomic_replace(MAIN,new.encode())


def render(db,root):
    root=Path(root).resolve()
    root.mkdir(exist_ok=True,parents=True)
    with (root/"dashboard.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        _render(db,root)


def _render(db,root):
    jobs,cards,state,runs,results=history(db,root)
    version=state.get("current_version","")
    versions={r["id"]:json.loads(r["freeze"]) for r in db.execute("SELECT id,freeze FROM versions")}
    freeze=versions.get(version,{})
    compatible=comparable_versions(versions,version)
    cohort=ranked(results,version,compatible)
    selected={j["id"] for j,_ in cohort}
    archived=[(j,m) for j,m in results if j["id"] not in selected]
    def release_link(v):
        p=root/"versions"/v/"freeze.json"
        return href(p,root,v[:10]) if p.is_file() else escape(v[:10])
    def result_table(items,front):
        rows=[]
        for j,v in items:
            gaps=yrs(v["missing"])
            for symbol,years in sorted(v["external"].items()):
                gaps+="<br>"+escape(symbol)+" · "+(yrs(years) if years else "copertura completa")
            rows.append([href(Path(j["artifact"]),root,j["alias"]),release_link(j["version"]),escape(j["family"]),v["won"],yrs(v["lost"]),gaps,fmt(v["worst"]),fmt(v["delta"]),pct(v["dd"]),"Sì" if v["risk"] else "No","Sì" if j["id"] in front else "—"])
        return table(["Configurazione","Versione","Famiglia","Anni vinti","Persi o pari","Anni non verificati e fonti esterne","Peggior Δ pp","Δ saldo $","Drawdown","Vincolo rischio","Fronte"],rows)
    families={j["family"] for j,_ in results}
    totals=Counter(j["status"] for j in jobs)
    scenarios=sum(m["scenarios"] for _,m in results)
    parts=['<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GOLD-01 · XAU/USD e PAC oro</title><style>'+CSS+'</style><main>',
           '<header><h1>Oro e PAC oro</h1><p>GOLD-01 · Conti USD sullo stesso XAU/USD. Una regola deve battere il PAC in ogni anno completo e rispettare il limite di rischio.</p><nav><a href="#risultati">Risultati</a><a href="#coda">Coda</a><a href="#verifiche">Verifiche</a><a href="#controlli">Comandi</a></nav></header>']
    if (root/"stato.html").exists():
        parts.append('<iframe title="Stato verificato del coordinatore" src="stato.html"></iframe>')
    else:
        parts.append('<section><h2>Stato del coordinatore</h2><p>Ultimo stato registrato: '+escape(state.get("health","in attesa di avvio"))+" · "+escape(state.get("heartbeat","orario non disponibile"))+'</p></section>')
    parts.append('<section id="risultati"><h2>Ricerca storica</h2><p>'+str(len(results))+' configurazioni valutate su '+str(len(jobs))+' registrate, '+str(len(families))+' famiglie provate e '+str(len({j["card"] for j,_ in results}))+' schede eseguite su '+str(len(cards))+'. Simulazioni di strategia/PAC concluse: '+str(scenarios)+'. Tentativi di processo registrati: '+str(len(runs))+'.</p>')
    parts.append('<p class="muted">Registro letto fino a '+escape(max((j['updated'] or '' for j in jobs),default='—'))+'. Il riquadro del coordinatore si aggiorna separatamente.</p>')
    if freeze:
        parts.append('<p>Dal '+escape(freeze["start"])+' al '+escape(freeze["end"])+'. Sviluppo fino al '+escape(freeze["development_until"])+', selezione dal '+escape(freeze["selection_from"])+'. Storico già esaminato in precedenti ricerche. La conferma indipendente richiede osservazioni prospettiche dopo il congelamento di una candidata.</p>')
        parts.append('<p>Versione attiva '+release_link(version)+'. Versioni con condizioni confrontabili: '+', '.join(release_link(v) for v in sorted(compatible))+'. Configurazioni con benchmark verificato: '+str(len(cohort))+'.</p>')
    if cohort:
        top,m=cohort[0];front=frontier(cohort)
        parts.append('<h3>Prima per anni vinti</h3><p><strong>'+escape(top["alias"])+' · '+escape(cards[top["card"]]["title"])+'</strong> (versione '+release_link(top["version"])+') supera il PAC in '+str(m["won"])+' anni completi. Anni persi o pari: '+yrs(m["lost"])+'. Peggior differenza annuale: '+fmt(m["worst"])+' pp. Anni mancanti: '+yrs(m["missing"])+'.</p>')
        parts.append('<p>Le configurazioni condividono quotazioni H1, motore, protocollo, intervallo e contabilità annuale del PAC nei sei scenari. La classifica ordina per copertura, anni vinti, peggior differenza annuale e saldo finale. Il fronte confronta le configurazioni complete anche su drawdown, turnover, costi e peggior differenza nei sei scenari. Per migliorare uno di questi criteri rispetto a una configurazione sul fronte occorre peggiorarne almeno un altro.</p>')
        parts.append(result_table(cohort,front))
        parts.append('</section>'+detail(Path(top["artifact"]),root))
    else:parts.append('<p>In attesa del primo confronto completo a queste condizioni.</p></section>')
    if archived:
        parts.append('<section><h2>Storico con condizioni differenti</h2><p>Questi risultati hanno una sorgente H1, un motore, un protocollo, un periodo oppure un benchmark differente. Ogni riga rimanda al proprio congelamento.</p>'+result_table(archived,set())+'</section>')
    parts.append('<section id="coda"><h2>Coda e registro degli esperimenti</h2><p>'+escape(" · ".join(f"{STATUS.get(k,k)} {n}" for k,n in sorted(totals.items())) or "La coda è vuota.")+'</p>')
    register=root/"registro-esecuzioni.jsonl"
    if register.is_file():
        parts.append("<p>"+href(register,root,"Registro delle esecuzioni (JSONL)")+"</p>")
    rows=[]
    for j in jobs:
        action=href(Path(j["artifact"]),root,"Esito") if j["artifact"] else ""
        if j["artifact"] and (Path(j["artifact"]).parent/"base-500.json.gz").is_file():
            action+=" · "+href(Path(j["artifact"]).parent/"base-500.json.gz",root,"Registro operazioni")
        rows.append([escape(j["alias"]),release_link(j["version"]),escape(cards[j["card"]]["title"]),escape(j["family"]),j["priority"],escape(STATUS.get(j["status"],j["status"])),
                     j["attempts"],escape(j["reason"] or "—"),escape(j["next_step"] or "—"),action])
    parts.extend([table(["ID","Versione","Ipotesi","Famiglia","Priorità","Stato","Tentativi","Motivo","Passo successivo","File"],rows)])
    parts.append('<details><summary>Log, lotti e repliche</summary>'+table(["Job","Lotto","Tentativo","PID","Inizio UTC","Fine UTC","Stato","Log"],[
        [escape(r["job"]),r["batch"],r["attempt"],r["pid"] or "—",escape(r["started"] or ""),escape(r["ended"] or ""),escape(r["status"] or ""),href(Path(r["log"]),root,"Log") if r["log"] and Path(r["log"]).is_file() else "—"] for r in runs])+'</details></section>')
    code=root/"versions"/version/"lean/gold"
    controls=[(code/"protocollo.json","Protocollo attivo"),(code/"catalog.py","Regole attive"),(code/"signals.py","Segnali attivi"),(code/"engine.py","Contabilità e criterio annuale"),
              (CODE/"Dati.md","Qualità dei prezzi e contratto"),(root.parent/"independent-data-check.json","Audit oro"),
              (root.parent/"independent-silver-check.json","Audit oro/argento"),
              (code/"next_batch.py","Regole aggiuntive G077–G082"),(code/"variants.py","Regole direzionali e trailing"),
              (root/"audit-segnali-G077-G082.json","Verifica decisioni G077–G082"),
              (root/"verifiche/sensibilita-finanziamento.json","Sensibilità al solo finanziamento CFD, G074 e G077"),
              (root/"verifiche/copertura-107.html","Matrice di copertura delle prime 107 configurazioni"),
              (root/"verifiche/prereg-lotto-24.json","Preregistrazione del lotto da 24 configurazioni"),
              (root/"verifiche/risultati-lotto-24.html","Lotto da 24 · rendimenti annuali, controlli e stabilità"),
              (root/"verifiche/componenti-lotto-24.html","Combinazioni G092/G093 e conti dei componenti"),
              (root/"verifiche/attribuzione-annuale.csv","Attribuzione annuale e finanziamento simulato 0%, 3%, 5%"),
              (CODE/"Finanziamento.md","Tassi pubblicati, intermediari e copertura"),
              (root/"verifiche/fonti-20261128/oanda-bvi-xauusd.csv","365 date XAU/USD OANDA BVI"),
              (root/"verifiche/fonti-20261128/confronto-quantita-fisse-bvi.json","Oneri OANDA BVI alle quantità storiche congelate"),
              (code/"wave_controls.py","Regole dei controlli diagnostici"),
              (CODE/"Periodi.md","Registro dello storico osservato e della verifica prospettica"),
              (code/"wave_trend.py","Regole G083–G088"),(code/"wave_alloc.py","Regole G089–G094"),
              (code/"after_wave.py","Regole G095–G098"),
              (root/"verifiche/prosecuzione-G095-G098.json","Quattro configurazioni successive"),
              (root/"verifiche/prosecuzione-risultati.html","Esiti della prosecuzione e dei controlli"),
              (root/"verifiche/audit-post107.json","Verifica indipendente degli ordini e del benchmark"),
              (root/"versions"/version/"freeze.json","Congelamento corrente e impronte"),
              (root/"controls/medie_20_100/QuantMonitor-summary.json","Controllo LEAN originale Medie"),
              (root/"controls/impulse_oracle_ricerca/QuantMonitor-summary.json","Controllo LEAN originale Impulse")]
    for p in map(Path,freeze.get("inputs",{})):
        if p.name=="manifest.json":
            controls.append((p,"Manifest "+("H1 XAU/USD" if p==Path(freeze["grid"]).with_name("manifest.json") else p.parent.name)))
    inf=root/"inferenza.json"
    if inf.is_file():
        record=json.loads(inf.read_text())
        ids={r["id"] for r in record.get("strategies",[])}
        controls.append((inf,f"Confronti multipli · {len(ids & selected)} su {len(cohort)} in classifica · {len(ids)} nel file"))
    parts.extend(['<section id="verifiche"><h2>Dati e verifiche</h2><p>Le quotazioni indicative bid/ask derivano da tick HistData. Il feed 2023 presenta lacune. Il costo storico di finanziamento applicato dal broker richiede un’ulteriore verifica. Nel controllo originale Medie le statistiche LEAN misurano il portafoglio dimostrativo da un’oncia. I conti con versamenti e i valori GOLD-01 sono riportati a parte.</p><p>',
                  ' · '.join(href(p,root,label) for p,label in controls if p.is_file()),'</p></section>'])
    parts.append('<section id="controlli"><h2>Comandi sul Debian</h2><p>Dalla cartella principale del progetto. La pausa prende effetto al termine del job corrente.</p><pre>python3 -m lean.gold.coordinator status\npython3 -m lean.gold.coordinator pause\npython3 -m lean.gold.coordinator resume\nsystemctl --user stop quant-monitor-gold.service\nsystemctl --user start quant-monitor-gold.service\njournalctl --user -u quant-monitor-gold.service -n 30</pre></section></main></html>')
    atomic_replace(root/"report.html","".join(parts).encode())
    dashboard_link(root)
