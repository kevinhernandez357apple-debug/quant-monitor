"""Publish allow-listed aggregate fields from weekly simulated accounts and their checks."""

import argparse
import csv
import json
from pathlib import Path


def summarize(books, checks):
    for version, accounts in books.items():
        for name, book in accounts.items():
            s, c = book["summary"], book["coverage"]
            audit = checks["profiles"][version][name]
            if (
                not audit["account_match"]
                or abs(s["cash_usd"] + s["unrealized_usd"] - s["final_equity_usd"])
                > 1e-7
            ):
                raise ValueError(f"Ledger reconciliation failed for {version}/{name}")
            yield {
                "scenario": version,
                "conto": name,
                "iniziale_usd": s["initial_usd"],
                "idee_modello": c["roots_seen"],
                "idee_in_attesa": c["pending"],
                "sequenza_completa": book["full_week"],
                "aperte": s["open_positions"],
                "chiuse": s["closed"],
                "positive": s["profitable"],
                "negative": s["losses"],
                "ultimo_patrimonio_calcolabile_usd": round(s["final_equity_usd"], 6),
                "utile_realizzato_usd": round(s["cash_usd"] - s["initial_usd"], 6),
                "utile_aperto_usd": round(s["unrealized_usd"], 6),
                "dd_tick_pct": round(s["tick_drawdown"] * 100, 4),
                "chiuse_a_tp1": s["tp1_position_closes"],
                "percorsi_che_toccano_tp1": s["price_paths_tp1"],
                "parziali_eseguiti": s["nonzero_partial_fills"],
                "parziali_sotto_minimo": s["exclusions"].get("partial_below_min", 0),
                "esclusi_rischio_margine_minimo": s["exclusions"].get(
                    "risk_margin_or_minimum", 0
                ),
                "finanziamento_usd": round(s["carry_usd"], 6),
                "stop_allargati": s["widening"],
                "max_posizioni": s["max_open"],
                "max_sale": s["max_rooms"],
                "differenze_quantita_ammissioni": audit["different_admissions_or_qty"],
                "scarto_saldo_due_motori_usd": audit["final_error"],
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="Contains conti.json and independent-ledgers.json"
    )
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    books = json.loads((args.directory / "conti.json").read_text())
    checks = json.loads((args.directory / "independent-ledgers.json").read_text())
    rows = list(summarize(books, checks))
    with args.csv.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
