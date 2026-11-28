"""Inserisce le metriche dei run LEAN nella dashboard locale Quant Monitor."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import stat
import tempfile
from urllib.parse import quote

from research import metrics

BEGIN = "<!-- quant-monitor-lean:start -->"
END = "<!-- quant-monitor-lean:end -->"
ANCHOR = '<nav aria-label="Scegli un canale">'
LABELS = {
    "medie_20_100": "Medie a 20 e 100 sedute",
    "impulse_oracle_ricerca": "Impulse + Oracle Ricerca",
    "segnali_quant_monitor": "Replay segnali Quant Monitor",
}


def fmt(value, scale=1):
    return "—" if value is None else f"{value * scale:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def row(summary, dashboard, note):
    manifest = json.loads((summary.parent / "run.json").read_text())
    conf = manifest["parameters"]
    algorithm = Path(manifest["algorithm"]).parent.name
    name = LABELS.get(algorithm, algorithm)
    if conf.get("room"):
        name += " · " + conf["room"]
    if conf.get("fast") and conf.get("slow"):
        name += f" · {conf['fast']}/{conf['slow']}"
    m = metrics(summary)
    href = escape(quote(os.path.relpath(summary, dashboard.parent)), quote=True)
    period = f"{conf.get('start', '?')} – {conf.get('end', '?')}"
    cells = [f'<a href="{href}">{escape(name)}</a>', escape(period), escape(note),
             fmt(m["net_return"], 100), str(m["trades"]), fmt(m["win_rate"], 100),
             fmt(m["profit_factor"]), fmt(m["sharpe"]), fmt(m["drawdown"], 100), fmt(m["fees_usd"])]
    return "<tr>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>"


def update(dashboard, runs):
    original = dashboard.read_text(encoding="utf8")
    if original.count(ANCHOR) != 1 or original.count(BEGIN) != original.count(END) or original.count(BEGIN) > 1:
        raise ValueError("Struttura dashboard non riconosciuta")
    entries, ignored = [], []
    registry = runs / "archived-runs.json"
    archived = set()
    if registry.exists():
        for relative in json.loads(registry.read_text()):
            candidate = (runs / relative).resolve()
            if runs not in candidate.parents:
                raise ValueError("Percorso di archivio esterno ai risultati")
            archived.add(candidate)
    oos = {}
    # A file from an incomplete fold should never be mistaken for a final OOS result.
    walk_dirs = set()
    for walk in sorted(runs.rglob("walk-forward.json")):
        if any(root in walk.parents for root in archived):
            continue
        walk_dirs.add(walk.parent)
        book = json.loads(walk.read_text())
        for index, fold in enumerate(book["folds"], start=1):
            mode = "selezione su training" if fold["reason"] == "training_sharpe" else "parametri fissi, training insufficiente"
            oos[(walk.parent / f"fold-{index:02d}" / "test").resolve()] = f"OOS · {mode}"
    for f in sorted(runs.rglob("QuantMonitor-summary.json")):
        if any(root in f.parents for root in archived):
            continue
        label = oos.get(f.parent.resolve())
        if any(root in f.parents for root in walk_dirs) and label is None:
            continue
        try:
            if not (f.parent / "run.json").exists():
                continue
            if label is None:
                label = "Collaudo tecnico su dati campione" if f.parent.name.startswith("smoke-") else "Backtest"
            entries.append(row(f, dashboard, label))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            ignored.append(f"{f.parent.name}: {type(exc).__name__}")
    if not entries:
        raise ValueError("Nessun report LEAN concluso e leggibile. " + ", ".join(ignored))
    head = ["Strategia", "Periodo simulato", "Valutazione", "Rendimento %", "Trade chiusi",
            "Vincenti %", "Profit factor", "Sharpe", "Drawdown %", "Commissioni USD"]
    block = (BEGIN + '<section id="quant-monitor-lean"><h2>Backtest LEAN su XAU/USD</h2>'
             '<div class="tablewrap"><table><thead><tr>' +
             "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>" +
             "\n".join(entries) + '</tbody></table></div><p class="small">Ogni riga apre il riepilogo LEAN. '
             'Valori vuoti indicano statistiche non stimabili. I periodi OOS sono successivi alla selezione dei parametri. '
             'I saldi dei singoli periodi ripartono dal capitale iniziale. I replay dei canali usano chiusure bid/ask '
             'al minuto e versioni dei segnali disponibili alle rispettive date.</p></section>' + END)
    if BEGIN in original:
        a, b = original.index(BEGIN), original.index(END) + len(END)
        merged = original[:a] + block + original[b:]
    else:
        merged = original.replace(ANCHOR, block + "\n" + ANCHOR, 1)
    if original != merged:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=dashboard.parent, delete=False) as f:
            f.write(merged)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(f.name, stat.S_IMODE(dashboard.stat().st_mode))
        os.replace(f.name, dashboard)
    return len(entries), ignored


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dashboard", type=Path, required=True)
    p.add_argument("--runs", type=Path, required=True)
    args = p.parse_args()
    count, omitted = update(args.dashboard.resolve(), args.runs.resolve())
    print(f"{count} risultati visualizzati. {len(omitted)} risultati non leggibili.", *omitted)
