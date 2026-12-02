"""Append anonymous evidence references to a private per-idea ledger.

Use only with local, authorized materials. The output contains private message text.
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def index_rows(rows):
    by_idea = defaultdict(list)
    for row in rows:
        named = {(link["room"], link["id"]): link for link in row["documented_links"]}
        matches = {(link["room"], link["id"]) for link in row["candidates"]}
        for key in sorted(matches | named.keys()):
            record = {
                "foto": row["photo"],
                "riga": row["row"],
                "contesto": row["source_context"],
                "classificazione_riga": row["attribution"],
                "tipo_legame": named[key]["level"]
                if key in named
                else "sola_compatibilita_prezzo_e_tempo",
                "alternative_entro_4h": len(matches - {key}),
                "altre_corrispondenze_4_8h": len(row["alternative_4h_to_8h"]),
                "ripetizioni_in_foto": row["dedup"],
            }
            if key in named:
                record["nota"] = named[key]["note"]
            by_idea[key].append(record)
    return by_idea


def join(source, evidence, output):
    index = index_rows(evidence["rows"])
    with source.open(newline="") as src, output.open("x", newline="") as dst:
        reader = csv.DictReader(src)
        writer = csv.DictWriter(
            dst, fieldnames=[*reader.fieldnames, "riscontri_whatsapp"]
        )
        writer.writeheader()
        for row in reader:
            matches = index.get((row["sala"], int(row["idea"])), [])
            row["riscontri_whatsapp"] = json.dumps(matches, ensure_ascii=False)
            row["whatsapp"] = (
                "Vedi riscontri_whatsapp e le immagini private collegate."
                if matches
                else "Nessuna riga attribuita con i criteri documentati."
            )
            writer.writerow(row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    join(args.source, json.loads(args.evidence.read_text()), args.output)
