"""Generate an offline comparison covering all four funding/cost scenarios."""
import json
from pathlib import Path
from .core import OUT

def main():
    base=json.loads((OUT/'classifiche.json').read_text())
    expanded=json.loads((OUT/'classifiche-estese.json').read_text())
    payload=json.dumps(dict(all=expanded['rows'],initial=base['rows'],long=base['maximum']),separators=(',',':'),ensure_ascii=False,allow_nan=False)
    template=Path(__file__).with_name('dashboard-template.html').read_text()
    (OUT/'dashboard.html').write_text(template.replace('__DATA__',payload.replace('<','\\u003c')))

    table=["# Rendimenti sul periodo comune", "",
           "Dal 9 agosto 2016 al 27 novembre 2026. Capitale iniziale 10.000 USD, zero apporti, costi base. W/P/= conta gli anni civili completi sopra, sotto e pari al PAC dello strumento. Per variare costi e versamenti o leggere gli anni singoli aprire la [dashboard](dashboard.html).", "",
           "| Strumento | Regola | TWR netto annuo | DD | PAC proprio annuo | Vantaggio pp | PAC VT annuo | Anni W/P/= | Saldo USD |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    fmt=lambda value: f"{value:,.2f}".replace(",", " ").replace(".", ",")
    rows=[r for r in expanded["rows"] if r["tariff"]=="base" and r["deposit"]==0]
    for r in sorted(rows,key=lambda row:-row["cagr"]):
        wins="/".join(map(str,r["years_above_below_tied_own"]))
        cells=[r["instrument"],r["rule"],fmt(r["cagr"]*100)+"%",fmt(r["dd"]*100)+"%",fmt(r["cagr_own"]*100)+"%",fmt(r["excess_own_pp"]),fmt(r["cagr_vt"]*100)+"%",wins,fmt(r["final"])]
        table.append("| "+" | ".join(cells)+" |")
    (OUT/"confronti.md").write_text("\n".join(table)+"\n")

if __name__=='__main__':
    main()
