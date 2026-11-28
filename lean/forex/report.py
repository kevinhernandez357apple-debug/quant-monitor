"""Build the offline FX-01 report and append its link to the existing private dashboard."""
import argparse
from collections import Counter
import csv
import fcntl
import gzip
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import shutil
import tempfile
from urllib.parse import quote, unquote, urlsplit

CAMPAIGN = Path.home()/".local/share/quant-monitor/forex/FX-01"
DASHBOARD = Path.home()/".local/share/quant-monitor/reports/saldi-operazione-per-operazione-27-novembre-2026.html"
CODE = Path(__file__).resolve().parent
BEGIN = "<!-- quant-monitor-forex:start -->"
END = "<!-- quant-monitor-forex:end -->"
ANCHOR = '<nav aria-label="Scegli un canale">'
TITLES = {"trend":"Trend", "breakout":"Breakout", "reversion":"Ritorno alla media",
          "relative_strength":"Momentum fra valute"}
SCENARIOS = {0:"Senza versamenti successivi", 500:"Con 500 USD al mese"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fmt(value, places=2):
    if value is None:
        return "—"
    return f"{value:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−")


def pct(value):
    return "—" if value is None else fmt(100*value) + "%"


def name(tag):
    family, hours = tag.rsplit("-",1)
    return TITLES[family] + " " + hours


def href(target, root, label):
    link = quote(os.path.relpath(target, root))
    return f'<a href="{escape(link,quote=True)}">{escape(label)}</a>'


def table(heads, rows):
    heading = "".join(f'<th scope="col">{h}</th>' for h in heads)
    body = []
    for row in rows:
        if len(row) != len(heads):
            raise ValueError("numero colonne non coerente")
        cols = [f'<th scope="row">{row[0]}</th>'] + [f'<td>{v}</td>' for v in row[1:]]
        body.append("<tr>"+"".join(cols)+"</tr>")
    return '<div class="scroll"><table><thead><tr>'+heading+'</tr></thead><tbody>'+"".join(body)+'</tbody></table></div>'


def stage_overview(runs, stage, configs, costs):
    rows = []
    for config in ("VT", *configs):
        stem = "VT" if config == "VT" else config+"-"+costs
        lump = runs[f"{stage}/{stem}-0"]
        pac = runs[f"{stage}/{stem}-500"]
        delta = pac["final"] - runs[f"{stage}/VT-500"]["final"]
        rows.append(["VT · PAC globale" if config == "VT" else name(config),
                     fmt(lump["final"]), pct(lump["twr"]), pct(lump["drawdown"]),
                     fmt(pac["final"]), fmt(pac["profit"]), pct(pac["twr"]), fmt(delta)])
    return table(["Strategia","Saldo senza<br>versamenti $","TWR senza<br>versamenti",
                  "Drawdown senza<br>versamenti","Saldo con<br>500 $/mese","Utile netto<br>con 500 $/mese",
                  "TWR con<br>500 $/mese","Differenza vs VT<br>con 500 $/mese"], rows)


def detail(runs, stage, scenario, monthly, configs, root):
    risk, trading = [], []
    for config in ("VT", *configs):
        passive = config == "VT"
        label = "VT · PAC globale" if passive else name(config)
        tag = f"VT-{monthly}" if passive else f"{config}-{scenario}-{monthly}"
        m = runs[f"{stage}/{tag}"]
        docs = href(root/stage/(tag+".csv.gz"),root,"Saldi giornalieri")
        if not passive:
            docs += " · "+href(root/stage/(tag+"-ordini.csv.gz"),root,"Ordini")
        risk.append([label,pct(m["annualized_twr"]),pct(m["xirr"]),pct(m["volatility"]),
                     pct(m["drawdown"]),fmt(m["sharpe"]),fmt(m["sortino"]),
                     "—" if passive else fmt(m.get("trades",0),0),
                     pct(m.get("win_rate")),fmt(m.get("profit_factor")),docs])
        currencies = m.get("peak_currency_abs_equity",{})
        trading.append([label,fmt(m.get("commission",0)),*(("—" if passive else fmt(m.get(k,0))) for k in
            ("spread","slippage","funding","turnover")),pct(m.get("mean_gross_wall_clock")),pct(m.get("peak_gross")),
            "—" if passive else " / ".join(pct(currencies.get(c,0)) for c in ("EUR","GBP","JPY","USD"))])
    return (f'<details><summary>{SCENARIOS[monthly]} · costi {scenario}</summary>'+
            table(["Strategia","TWR annuo","XIRR annuo","Volatilità","Drawdown","Sharpe","Sortino",
                   "Trade chiusi","Vincenti","Profit factor","Scarica CSV.gz"],risk)+
            table(["Strategia","Commissioni /<br>attrito VT $","Spread $","Slippage $","Rollover $",
                   "Turnover $","Esposizione<br>media","Picco lordo","Picchi assoluti sul NAV<br>EUR / GBP / JPY / USD"],trading)+'</details>')


def draw_chart(root, configs):
    # A local PNG embedded below keeps a saved copy of the HTML usable offline.
    import base64
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from datetime import date
    from matplotlib.ticker import FuncFormatter
    fig, ax = plt.subplots(figsize=(9,3.5),layout="constrained")
    palette = ["#13776d","#1a4b6e","#aa7040","#924e84","#637e30","#7b5362","#406f84"]
    for i, tag in enumerate([*(c+"-base-0" for c in configs),"VT-0"]):
        with gzip.open(root/"validazione"/(tag+".csv.gz"),"rt") as f:
            rows = list(csv.DictReader(f))
        dates = [date.fromisoformat(r["date"]) for r in rows]
        amounts = [float(r["equity"]) for r in rows]
        is_vt = tag == "VT-0"
        ax.plot(dates,amounts,label="VT" if is_vt else name(configs[i]),linewidth=2.2 if is_vt else 1.0,
                color="#13161a" if is_vt else palette[i],zorder=3 if is_vt else 2)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:fmt(v,0)))
    ax.set_ylabel("Saldo (USD)")
    ax.set_axisbelow(True)
    ax.grid(axis="y",color="#d8dfdd",linewidth=.65)
    for side in ("top","right","left"):
        ax.spines[side].set_visible(False)
    ax.legend(ncols=4,loc="upper center",bbox_to_anchor=(.5,-.16),fontsize=8,frameon=False)
    content=io.BytesIO()
    fig.savefig(content,format="png",dpi=135,bbox_inches="tight",facecolor="white",metadata={"Software":"Quant Monitor"})
    plt.close(fig)
    return '<img class="chart" alt="Evoluzione dei saldi giornalieri dei sette conti forex e di VT sul periodo di validazione, capitale iniziale 10.000 dollari." src="data:image/png;base64,'+base64.b64encode(content.getvalue()).decode()+'">'


STYLE = """*{box-sizing:border-box}body{margin:0;background:#f5f6f3;color:#202b29;font:16px/1.5 system-ui,sans-serif}main{max-width:1260px;margin:auto;padding:28px 32px 64px}header,section{margin:0 0 24px;padding:24px 28px;background:white;border:1px solid #d5ded8;border-radius:10px}h1,h2,h3,p{margin:0 0 12px}h1{font-size:clamp(28px,4vw,43px);line-height:1.13;letter-spacing:-.03em}h2{font-size:25px}h3{font-size:18px;margin-top:18px}a{color:#005d58}nav{display:flex;gap:22px;flex-wrap:wrap;margin:8px 0 20px}strong{font-weight:670}.scroll{overflow:auto;margin:10px 0 18px}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th,td{padding:8px 9px;text-align:right;border-bottom:1px solid #e5e8e5;white-space:nowrap}thead th{font-weight:650;background:#edf2ef}th:first-child{text-align:left}tbody th{font-weight:550}tbody tr:hover{background:#f5f8f5}.meta,figcaption,small{color:#47554f;font-size:14px}.chart{display:block;max-width:100%;height:auto;margin:auto}figure{margin:0}summary{cursor:pointer;font-weight:600;padding:11px 0;color:#005d58}details{border-top:1px solid #e0e8e3}ul{padding-left:21px}.links{line-height:2}footer{font-size:14px}a:focus,summary:focus{outline:2px solid #0e7768}@media(max-width:680px){main{padding:12px}header,section{padding:18px 12px}th,td{padding:7px}nav{gap:12px}}"""


def build(root):
    state = read_json(root/"checkpoint.json")
    summary = read_json(root/"summary.json")
    freeze = read_json(root/"freeze.json")
    prefix = read_json(root/"prefix.json")
    configs = state["completed"]
    if not state.get("finished") or len(configs) != state["configurations"] or not state["prefix_checked"]:
        raise ValueError("ricerca ancora incompleta")
    if state["holdout"] != "riservato":
        raise ValueError("questa relazione copre solo ricerca e validazione")
    runs = summary["runs"]
    split = freeze["split"]
    valid = split["validazione"]
    sealed = split["holdout"]
    decisions = summary["inference"]
    counts = Counter(v["decision"] for v in decisions.values())
    if set(decisions) != set(configs) or set(prefix["matching_fills"]) != {c.replace("-H","-") for c in configs}:
        raise ValueError("protocolli, esiti e verifiche discordanti")
    count_better = sum(runs[f"validazione/{c}-base-0"]["twr"] > runs["validazione/VT-0"]["twr"] for c in configs)
    vt = runs["validazione/VT-0"]
    desc = (f'{count_better} strategie su {len(configs)} hanno superato VT in validazione con 10.000 USD iniziali e costi base. '
            f'VT ha chiuso a {fmt(vt["final"])} USD ({pct(vt["twr"])}), con un drawdown del {pct(vt["drawdown"])}.')
    sections = [f'<header><h1>Il forex a confronto con il PAC globale</h1><p><strong>{desc}</strong></p>'
                f'<p class="meta">EUR/USD, GBP/USD e USD/JPY · {valid[0]} – {valid[1]} · risultati di validazione prima delle imposte</p></header>',
                '<nav aria-label="Contenuti della relazione"><a href="#validazione">Validazione</a><a href="#evidenza">Confronto statistico</a><a href="#sviluppo">Sviluppo</a><a href="#dati">Dati e verifiche</a></nav>']
    for stage in ("validazione","sviluppo"):
        st = split[stage]
        vt_flows = runs[f"{stage}/VT-500"]["contributed"]
        sections.append(f'<section id="{stage}"><h2>{stage.capitalize()}</h2><p>{st[0]} – {st[1]} · {fmt(st[2],0)} sedute. '
                        f'Il capitale versato è 10.000 USD nel primo conto e {fmt(vt_flows)} USD nel secondo. '
                        'Ogni fase apre conti nuovi. Il TWR misura il rendimento depurato dai versamenti.</p>')
        if stage=="validazione":
            sections.append('<figure>'+draw_chart(root,configs)+'<figcaption>Saldo giornaliero con 10.000 USD iniziali, senza nuovi versamenti e con i costi base.</figcaption></figure>')
        sections.append('<h3>Confronto a parità di capitale</h3>'+stage_overview(runs,stage,configs,"base")+
                        '<details><summary>Stesso confronto con costi avversi</summary>'+stage_overview(runs,stage,configs,"avverso")+'</details>'+
                        '<h3>Rischio, costi e operazioni</h3><p class="meta">La volatilità è annualizzata su 252 sedute. Il drawdown usa chiusure giornaliere. '
                        'Lo spread è già nei prezzi di esecuzione. Il turnover somma i nozionali comprati e venduti. Le caselle vuote indicano valori non applicabili o non stimabili.</p>')
        for sc in ("base","avverso"):
            for monthly in SCENARIOS:
                sections.append(detail(runs,stage,sc,monthly,configs,root))
        sections.append('</section>')
        if stage == "validazione":
            rows=[]
            for c in configs:
                b = decisions[c]["bootstrap"]
                fx = runs[f"validazione/{c}-base-0"]
                ci = b["marginal_95_annual_log"] if b else (None,None)
                rows.append([name(c),fmt(fx["final"]-vt["final"]),fmt(100*(fx["twr"]-vt["twr"])),
                             pct(b["annual_log_edge"]) if b else "—",
                             pct(ci[0])+" / "+pct(ci[1]),pct(252*b["simultaneous_lower"]) if b else "—",
                             escape(decisions[c]["decision"])])
            sections.append('<section id="evidenza"><h2>Quanto è incerta la differenza rispetto a VT?</h2>'
                            '<p>Le prime due colonne misurano la differenza cumulata del conto senza nuovi versamenti. Le altre tre usano la differenza media dei rendimenti log giornalieri moltiplicata per 252. '
                            'Il limite inferiore simultaneo al 95% tiene conto dei sette confronti. Gli intervalli marginali al 95% descrivono i singoli confronti.</p>'+
                            table(["Strategia","Differenza finale $","Differenza TWR<br>(punti %)","Eccesso log<br>annuo","Intervallo marginale<br>log annuo 95%","Limite simultaneo<br>log annuo 95%","Esito"],rows)+
                            '<p class="meta">Bootstrap circolare con blocchi sincronizzati di 20 sedute e 1.999 repliche. La stima può sottovalutare dipendenze più lunghe di un blocco.</p></section>')
    fx = Path(freeze["inputs"]["fx"])
    vtm = Path(freeze["inputs"]["vt"]).parent/"vt.manifest.json"
    pool = [(root/"freeze.json","Partizioni e impronte dei dati"),(root/"prefix.json","Verifica sul prefisso"),
            (root/"summary.json","Tutti i risultati JSON"),(root/"checkpoint.json","Registro delle configurazioni"),(fx/"quality-monthly.json","Qualità delle quote forex"),
            (vtm,"Provenienza di VT"), (CODE/"protocollo.json","Regole e criteri congelati"),
            (CODE/"Dati.md","Copertura e buchi nelle quotazioni"),(CODE/"Letture.md","Capitoli e controlli adottati")]
    status = " · ".join(f'{v} {k}' for k,v in counts.items())
    sections.append(f'<section id="dati"><h2>Dati e verifiche</h2><p>{len(configs)} configurazioni · {state["run_count"]} simulazioni forex · '
                    f'esiti in validazione: {escape(status)}. Nel controllo su {prefix["sessions"]} sedute, fino al {prefix["end"]}, saldi e ordini coincidono sul prefisso. '
                    f'Il test finale è riservato dal {sealed[0]} al {sealed[1]} ({sealed[2]} sedute).</p>'
                    '<p>Le quotazioni HistData bid e ask sono aggregate a un’ora e, dove richiesto, a quattro ore. Ogni coppia può impegnare il 30% dello stesso conto, con tetto lordo del 90% in apertura. '
                    'L’ingresso è previsto alle 08 UTC e l’uscita dalle 16 UTC alla prima apertura oraria disponibile. Le lacune nei prezzi possono ritardare l’esecuzione. Il costo base per lato è 0,15 pip più 30 USD per milione, '
                    'quello avverso è 0,50 pip più 60 USD per milione. Il finanziamento si stima solo se la posizione supera il rollover.</p>'
                    '<p>VT è il Vanguard Total World Stock ETF in USD. La serie incorpora le spese correnti del fondo e reinveste le distribuzioni alla data ex-dividendo. '
                    'Si assume un attrito di un punto base sugli acquisti di quote frazionarie. Il riferimento storico è FTSE All-World fino al 18 dicembre 2011, poi FTSE Global All Cap. '
                    'Nel conto con versamenti, i 500 USD entrano dopo il rendimento della prima seduta del mese successivo.</p>'
                    '<p>Dati VT al '+escape(read_json(vtm)["source_as_of"])+', <a href="https://etfiq.com/funds/vt">ETFIQ</a>. Data powered by <a href="https://www.tiingo.com/">Tiingo.com</a>. '
                    '<a href="https://etfiq.com/license/">Licenza ETFIQ</a> · <a href="https://fund-docs.vanguard.com/F3141.pdf">Scheda Vanguard</a> · '
                    '<a href="https://www.histdata.com/download-free-forex-data/">Archivio HistData</a>.</p><p class="links">'+
                    ' · '.join(href(p,root,l) for p,l in pool)+'</p></section>')
    doc='<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Forex e PAC globale · Quant Monitor FX-01</title><style>'+STYLE+'</style></head><body><main>'+"".join(sections)+'</main></body></html>\n'
    return doc, desc


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets, self.identifiers, self.tables = [], [], 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag=="a" and "href" in d: self.targets.append(d["href"])
        if "id" in d: self.identifiers.append(d["id"])
        if tag=="table": self.tables += 1


def verify_html(html, folder):
    parser=Links()
    parser.feed(html)
    if len(set(parser.identifiers)) != len(parser.identifiers):
        raise ValueError("identificativo HTML duplicato")
    for link in parser.targets:
        parts=urlsplit(link)
        if parts.scheme in ("http","https"):continue
        if parts.path and not (folder/unquote(parts.path)).is_file():
            raise FileNotFoundError(link)
        if not parts.path and parts.fragment not in parser.identifiers:
            raise ValueError(link)
    return parser


def atomic_replace(path, content):
    if path.exists() and path.read_bytes()==content:
        return
    mode=path.stat().st_mode & 0o777 if path.exists() else 0o600
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(content);f.flush();os.fsync(f.fileno());tmp.chmod(mode)
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def insert(dashboard, root, brief):
    target=root/"relazione.html"
    block=(BEGIN+'<section id="quant-monitor-forex"><h2>Forex e PAC azionario globale</h2><p>'+brief+'</p><p>'+
           href(target,dashboard.parent,"Apri risultati, costi e operazioni delle sette strategie")+'</p></section>'+END)
    verify_html(block,dashboard.parent)
    old=dashboard.read_bytes()
    text=old.decode("utf-8")
    if text.count(ANCHOR)!=1 or text.count(BEGIN)!=text.count(END) or text.count(BEGIN)>1:
        raise ValueError("struttura della dashboard inattesa")
    if BEGIN in text:
        a=text.index(BEGIN);b=text.index(END,a)+len(END)
        revised=text[:a]+block+text[b:]
    else:
        revised=text.replace(ANCHOR,block+'\n'+ANCHOR,1)
    new=revised.encode("utf-8")
    if old==new: return
    backup=root/("dashboard-prima-"+hashlib.sha256(old).hexdigest()+".html")
    if not backup.exists():
        atomic_replace(backup,old)
    # Restore into an isolated folder before touching the active dashboard.
    with tempfile.TemporaryDirectory(dir=root) as d:
        restored=Path(d)/dashboard.name
        shutil.copyfile(backup,restored)
        if hashlib.sha256(restored.read_bytes()).digest()!=hashlib.sha256(old).digest():
            raise ValueError("ripristino di prova non corrispondente")
    if dashboard.read_bytes()!=old:
        raise ValueError("dashboard modificata contemporaneamente, ripetere")
    atomic_replace(dashboard,new)
    if dashboard.read_bytes()!=new:
        raise OSError("dashboard incompleta dopo la scrittura")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=CAMPAIGN)
    parser.add_argument("--dashboard",type=Path,default=DASHBOARD)
    args=parser.parse_args()
    root=args.run.resolve()
    with (root/".report.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        html,brief=build(root)
        doc=verify_html(html,root)
        if doc.tables!=21 or not {"sviluppo","validazione","evidenza","dati"}<=set(doc.identifiers):
            raise ValueError("sezioni o tabelle mancanti")
        target=root/"relazione.html"
        atomic_replace(target,html.encode("utf-8"))
        insert(args.dashboard.resolve(),root,brief)
    print(f"{target} · {doc.tables} tabelle · {len(doc.targets)} collegamenti")


if __name__=="__main__":
    main()
