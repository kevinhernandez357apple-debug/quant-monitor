"""Generate a compact comparison and a static public dashboard from aggregate results."""

import html
from pathlib import Path
import sys
from lean.multi02.run import read


def main(out):
    r = read(out / "rotazione-sintesi.json")
    rows = []
    for f in ("lotto-famiglie.json", "lotto-breadth.json"):
        for q in read(out / f)["rows"]:
            if (
                q["start"] == "2023-01-01"
                and q["tariff"] == "base"
                and q["monthly_usd"] == 500
            ):
                rows.append((q["id"], q))
    rows.append(
        (
            "TV-ETH",
            next(
                x
                for x in read(out / "eth-parita.json")["cases"]
                if x["year"] == 2023 and x["cost"] == "base" and x["monthly"] == 500
            ),
        )
    )

    def num(x):
        return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")

    lines = [
        "# Esperimenti e controlli, 2023–2025",
        "",
        "10.000 USD iniziali e 35 apporti mensili da 500 USD. Capitale versato 27.500 USD. TWR e drawdown escludono i versamenti dal rendimento. Tutte le selezioni storiche sono esplorative.",
        "",
        "| Metodo | Strategia USD | PAC asset USD | VT USD | TWR | DD max | Esposizione media | Commissioni e frizioni addebitate USD | Anni sopra entrambi |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, q in rows:
        a = q["strategy"]
        lines.append(
            f"| {name} | {num(a['end_nav'])} | {num(q['own']['end_nav'])} | {num(q['global_pac']['end_nav'])} | {100 * a['twr']:.2f}% | {100 * a['max_dd']:.2f}% | {100 * a['mean_exposure']:.1f}% | {num(a['fees'] + a['carry'])} | {', '.join(q['annual_wins_both']) or 'nessuno'} |"
        )
    lines += [
        "",
        "Le frizioni coprono gli oneri applicati dal simulatore. Per ETH lo slippage nativo è già nel prezzo di esecuzione. La colonna ETH conserva il dimensionamento originale di una unità; il PAC ETH investe la cassa. I JSON comprendono gli anni individuali, entrambi i calendari, i due flussi e i due tariffari. Il controllo SMA200 e il voto di maggioranza producono lo stesso saldo nel triennio.",
    ]
    (out / "esperimenti.md").write_text("\n".join(lines) + "\n")
    b = r["cases"]["2023/frozen/base-500"]["books"]
    table = "".join(
        f"<tr><td>{n}</td><td>{num(b[k]['account']['end_nav'])}</td><td>{100 * b[k]['account']['twr']:.1f}%</td><td>{100 * b[k]['account']['max_dd']:.1f}%</td></tr>"
        for k, n in [
            ("rotation", "Rotazione"),
            ("VT", "VT"),
            ("gold", "Xetra-Gold"),
            ("flows50", "Metà dei versamenti a ciascuno"),
            ("rebalance50", "Ribilanciamento mensile 50/50"),
        ]
    )
    (out / "dashboard.html").write_text(
        """<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Quant Monitor — Revisione Astra</title><style>body{max-width:62em;margin:3rem auto;padding:0 1rem;font:1rem/1.6 system-ui;color:#142d36}td,th{padding:.48em .8em;text-align:right;border-bottom:1px solid #ddd}td:first-child,th:first-child{text-align:left}a{color:#075d72}li{margin:.4em 0}</style><main><h1>Revisione Astra</h1><p>2023–2025 · capitale versato 27.500 USD · costi base</p><table><tr><th>Metodo</th><th>Saldo USD</th><th>TWR</th><th>Drawdown</th></tr>"""
        + table
        + """</table><h2>Evidenze</h2><ul>"""
        + "".join(
            f'<li><a href="{f}">{html.escape(n)}</a></li>'
            for f, n in [
                ("README.md", "Relazione ad Astra Pro"),
                ("catalogo.json", "Inventario dei 32 script"),
                ("eth-parita.json", "Parità TradingView e conti ETH"),
                ("esperimenti.md", "Nuove famiglie e benchmark"),
                ("pesi.md", "Pesi mensili e attribuzione"),
                ("cambio-intraday.json", "Controllo EUR/USD intraday"),
                ("annaly.json", "Replay Annaly e sensibilità alle scadenze"),
                ("annaly-tp1.json", "Uscita integrale al primo target"),
                ("coda.json", "Coda di esecuzione"),
            ]
        )
        + """</ul></main></html>"""
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
