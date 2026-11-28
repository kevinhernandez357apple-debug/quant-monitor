"""Riconcilia gli esportati dei due lotti senza aprire prezzi o periodi del test finale."""
import argparse
import csv
import gzip
import json
import math
from pathlib import Path

def rows(path):
    with gzip.open(path, "rt") as f:
        yield from csv.DictReader(f)

def same(a,b):
    if not math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-6):
        raise ValueError(f"Mancata quadratura {a} vs {b}")

def verify(folder):
    report = json.loads((folder/"summary.json").read_text())
    splits = json.loads((folder/"freeze.json").read_text())["split"]
    count = trades = 0
    largest = 0
    for key, m in report["runs"].items():
        stage, name = key.split("/")
        if stage not in ("sviluppo","validazione"):
            raise ValueError("Partizione inattesa")
        curve = list(rows(folder/(key+".csv.gz")))
        calendar = [r["date"] for r in curve]
        if [calendar[0],calendar[-1],len(calendar)] != splits[stage] or calendar != sorted(set(calendar)):
            raise ValueError(f"Calendario non corrispondente: {key}")
        twr = math.prod(1+float(r["return"]) for r in curve)-1
        same(twr,m["twr"])
        same(float(curve[-1]["equity"]),m["final"])
        same(10000+sum(float(r["flow"]) for r in curve),m["contributed"])
        if name.startswith("VT-"):
            continue
        count += 1
        pac = rows(folder/stage/("VT-"+name.rsplit("-",1)[1]+".csv.gz"))
        if any((r["date"],r["flow"]) != (b["date"],b["flow"]) for r,b in zip(curve,pac,strict=True)):
            raise ValueError("Flussi di cassa asincroni")
        ledger = list(rows(folder/(key+"-ordini.csv.gz")))
        net_by_pair = {}
        inventory = {}
        fees = 0
        for r in ledger:
            pair = r["pair"]
            fees += float(r["fee_usd"])
            units = int(r["base_units"])
            if r["action"] == "open":
                if pair in inventory: raise ValueError("Posizione duplicata")
                inventory[pair] = (units,float(r["fill"]),float(r["fee_usd"]))
            else:
                old, entry, entryfee = inventory.pop(pair)
                if old != -units: raise ValueError("Quantita non riconciliate")
                pnl = old*(float(r["fill"])-entry)
                if pair=="USDJPY":
                    pnl /= float(r["ask"] if pnl >= 0 else r["bid"])
                # Il libro ordini include nel netto anche eventuale finanziamento.
                realized = float(r["realized_net_usd"])
                if not m.get("funding"): same(realized,pnl-entryfee-float(r["fee_usd"]))
                net_by_pair[pair] = net_by_pair.get(pair,0)+realized
                trades += 1
        same(len(inventory), m.get("ending_positions",0))
        same(fees, m.get("commission",0))
        for pair, net in net_by_pair.items(): same(net,m["pair_net_usd"][pair])
        if not inventory:
            largest=max(largest,abs(m["profit"]-sum(net_by_pair.values())))
            same(m["profit"],sum(net_by_pair.values()))
    return {"curve_verificate":len(report["runs"]),"simulazioni_fx":count,
            "round_trip_ricalcolati_inclusi_scenari_ripetuti":trades,
            "massima_differenza_quadratura_usd":largest,
            "holdout_letto":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("risultati",type=Path)
    print(json.dumps(verify(p.parse_args().risultati),indent=2))
