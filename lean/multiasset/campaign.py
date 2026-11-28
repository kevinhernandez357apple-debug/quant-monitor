"""Ricerca locale MULTI-01. Il timer genera e registra ipotesi da aggregati di sviluppo."""
import argparse
import copy
import csv
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import design

POLICY = Path(__file__).with_name("policy.json")
BUDGET_TOLERANCE = 500


def read(path):
    return json.loads(path.read_bytes())


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(path, **fields):
    """Ogni evento mantiene la sua prima registrazione UTC, anche dopo un riavvio."""
    if path.exists():
        saved = read(path)
        if fields != {k: v for k, v in saved.items() if k != "utc"}:
            raise ValueError(f"Evento immutabile discordante: {path.name}")
        return saved
    entry = dict(utc=design.utc(), **fields)
    design.atomic_create(path, (json.dumps(entry, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())
    return entry


def system_origin():
    unit = "quant-monitor-multiasset"
    invocation = os.environ.get("INVOCATION_ID", "")
    if not invocation or f"{unit}.service" not in Path("/proc/self/cgroup").read_text():
        return {"origin": "interactive"}
    proc = subprocess.run(["systemctl", "--user", "show", f"{unit}.timer", "-p", "LastTriggerUSec",
                           "--value"], capture_output=True, text=True, check=True)
    # Invocation ID and journal permit a separate check of the actual systemd start.
    return {"origin": "systemd-service", "unit": unit + ".service",
            "invocation": invocation, "timer_last_trigger": proc.stdout.strip()}


def snapshot(root, daily):
    dest = root / "data-snapshot"
    daily = daily.resolve(strict=True)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp) / "daily"
            stage.mkdir()
            for asset in design.ASSETS:
                shutil.copyfile(daily / f"{asset}.csv", stage / f"{asset}.csv")
            stage.rename(dest)
    hashes = {a: file_hash(dest / f"{a}.csv") for a in design.ASSETS}
    record(root / "receipts/data.json", sha256=hashes)
    return dest


def signature(c):
    fields = {k: c[k] for k in ("asset", "method", "params")}
    for k, default in (("confirm_days", 1), ("weight_cap", 1.0), ("rebalance_band", 0.0)):
        fields[k] = c.get(k, default)
    return design.digest(fields)


def training(row):
    """Le decisioni non ricevono campi full, annuali di test o rendimenti 2026."""
    basis = {}
    for tariff in ("base", "stress"):
        window = row["scenarios"][tariff]["train"]
        account = window["strategy"]
        basis[tariff] = dict(fees=account["fees"], orders=account["orders"], dd=abs(account["max_dd"]),
                             delta_own=window["delta_own"], delta_global=window["delta_global"])
    return basis


def passed(question, new, old):
    for cost in ("base", "stress"):
        child, parent = new[cost], old[cost]
        if child["delta_own"] < parent["delta_own"] - BUDGET_TOLERANCE:
            return False
        if question == "turnover" and child["fees"] > 0.9 * parent["fees"]:
            return False
        if question == "risk" and child["dd"] > parent["dd"] - 0.03:
            return False
    return True


def new_variant(c, question, policy):
    child = copy.deepcopy(c)
    if question == "turnover":
        if c["method"] in ("vol_budget", "consensus"):
            child["rebalance_band"] = policy["turnover"]["weight_band"]
        else:
            child["confirm_days"] = policy["turnover"]["confirmation_sessions"]
    else:
        child["weight_cap"] = policy["risk"]["weight_cap"]
    return child


def review(batch, known, registry, evidence, policy):
    tested = {signature(c) for c in known.values()}
    specs, reasons, used = [], [], set()
    next_batch = batch + policy["initial_batches"]
    for q in ("turnover", "risk"):
        candidates = []
        excluded = []
        for cfg in sorted((c for c in known.values() if c["batch"] == batch), key=lambda c: c["id"]):
            cid = cfg["id"]
            train = evidence[cid]
            parent_info = registry.get(cid)
            if parent_info:
                if parent_info["generation"] >= policy["generation_limit"] or parent_info["question"] == q:
                    continue
                if not passed(parent_info["question"], train, evidence[parent_info["parent"]]):
                    excluded.append(cid)
                    continue
            m = train["base"]
            if q == "turnover" and (m["fees"] < policy[q]["min_cost_usd"] or m["orders"] < policy[q]["min_orders"]):
                continue
            if q == "risk" and m["dd"] < policy[q]["min_drawdown"]:
                continue
            child = new_variant(cfg, q, policy)
            if signature(child) in tested:
                continue
            metric = m["fees"] if q == "turnover" else m["dd"]
            candidates.append((cid in used, -metric, cid, child))
        if not candidates:
            reasons.append(dict(question=q, decision="closed", failed_continuation=excluded,
                                reason="Griglia esaurita oppure evidenza di sviluppo sotto le soglie preregistrate."))
            continue
        _, _, parent, child = min(candidates)
        used.add(parent)
        child.update(id=f"M{next_batch:02d}-{q}-{parent}", batch=next_batch)
        generation = registry.get(parent, {}).get("generation", 0) + 1
        proposal = dict(question=q, decision="preregister", parent=parent, child=child["id"], generation=generation,
                        evidence=evidence[parent], criterion=policy[q]["continuation"], hypothesis=policy[q]["question"])
        reasons.append(proposal)
        specs.append(child)
        tested.add(signature(child))
    return specs, reasons


def run_batch(folder, specification, number, data):
    subprocess.run([sys.executable, "-m", "lean.multiasset.engine", "--design", str(specification),
                    "--batch", str(number), "--data", str(data), "--out", str(folder)], check=True)


def execute(root, daily, source, policy):
    frozen = snapshot(root, daily)
    initial = root / "prereg/effective-96-v2.json"
    first = design.read_design(initial)
    registry, known, evidence = {}, {}, {}
    plans = {b: initial for b in range(1, policy["initial_batches"] + 1)}
    input_hash = file_hash(root / "receipts/data.json")
    while plans:
        batch = min(plans)
        path = plans.pop(batch)
        d = design.read_design(path)
        configs = [c for c in d["configs"] if c["batch"] == batch]
        if not configs:
            raise ValueError(f"Lotto {batch} vuoto")
        known.update((c["id"],c) for c in configs)
        dispatch = root / f"receipts/{batch:03d}-dispatch.json"
        out = root / f"batches/{batch:03d}.json"
        if not dispatch.exists():
            record(dispatch, **source, batch=batch, design_sha=d["sha256"], dataset_receipt=input_hash,
                   ids=sorted(c["id"] for c in configs))
        event = read(dispatch)
        if (event["design_sha"], event["dataset_receipt"]) != (d["sha256"], input_hash):
            raise ValueError("Preregistrazione o feed diversi dallo storico del job")
        if not out.exists():
            run_batch(root, path, batch, frozen)
        result = read(out)
        if (result["design_sha256"] != d["sha256"] or
                result["sha256"] != design.digest({k:v for k,v in result.items() if k != "sha256"}) or
                any(file_hash(frozen / f"{a}.csv") != digest for a,digest in result["input_sha256"].items())):
            raise ValueError(f"Risultato o dati non riconciliati nel lotto {batch}")
        if sorted(r["id"] for r in result["configs"]) != event["ids"]:
            raise ValueError(f"Esiti incompleti per il lotto {batch}")
        evidence.update((r["id"], training(r)) for r in result["configs"])
        finished = root / f"receipts/{batch:03d}-completed.json"
        record(finished, batch=batch, result_sha256=file_hash(out), dispatch_sha256=file_hash(dispatch))
        specs, reasons = review(batch, known, registry, evidence, policy)
        item = root / f"reviews/{batch:03d}.json"
        if not item.exists():
            record(item, **source, source_batch=batch, parent_result_sha256=file_hash(out), reasons=reasons,
                   policy_sha256=file_hash(root / "prereg/policy.json"))
        if read(item)["reasons"] != reasons or read(item)["parent_result_sha256"] != file_hash(out):
            raise ValueError(f"Revisione non riproducibile per lotto {batch}")
        if specs:
            next_batch = specs[0]["batch"]
            path = root / f"prereg/after-{batch:03d}.json"
            design.freeze(path, specs, first["protocol"],
                          {"source_batch": batch, "review_sha256": file_hash(item), "source": read(item)["origin"]})
            for info in reasons:
                if info["decision"] == "preregister":
                    registry[info["child"]] = info
            plans[next_batch] = path
    return first, known, evidence


def monitor_selection(known, evidence):
    chosen, why = [], []
    for asset in design.ASSETS:
        ranks = []
        for cid, cfg in known.items():
            if cfg["asset"] != asset:
                continue
            train = evidence[cid]
            weakest = min(m[k] for m in train.values() for k in ("delta_own", "delta_global"))
            accepted = weakest > 0.000001 and train["base"]["dd"] <= 0.35
            ranks.append((not accepted, -weakest, cid))
        diagnostic, score, cid = min(ranks)
        cfg = copy.deepcopy(known[cid])
        cfg["batch"] = 1
        chosen.append(cfg)
        why.append(dict(id=cid, asset=asset, diagnostic=diagnostic, worst_train_delta=-score))
    return chosen, why


def last_common(daily):
    common = None
    for asset in design.ASSETS:
        with (daily / f"{asset}.csv").open(newline="") as handle:
            dates = {row["date"] for row in csv.DictReader(handle)}
        common = dates if common is None else common & dates
    if not common:
        raise ValueError("I mercati non hanno una data comune")
    return sorted(common)


def live_vintage(root, daily):
    """Append only newly delivered observations; ignore later revisions to known closes."""
    dest = root / "live-vintages"
    dest.mkdir(exist_ok=True)
    previous = (dest / "current").resolve() if (dest/"current").exists() else root/"data-snapshot"
    daily = daily.resolve(strict=True)
    now = datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp)/"new"
        stage.mkdir()
        additions = {}
        for asset in design.ASSETS:
            name = asset+".csv"
            with (previous/name).open() as base, (daily/name).open() as fresh:
                old = list(csv.reader(base))
                latest = csv.reader(fresh)
                if next(latest) != old[0]:
                    raise ValueError("Formato diverso nella nuova versione dei prezzi")
                end = old[-1][0]
                rows = [r for r in latest if end < r[0] < now.date().isoformat()]
            additions[asset] = {"count":len(rows), "through":rows[-1][0] if rows else end}
            with (stage/name).open("w",newline="") as stream:
                writer = csv.writer(stream,lineterminator="\n")
                writer.writerows(old)
                writer.writerows(rows)
        if not any(x["count"] for x in additions.values()):
            return previous
        hashes = {a:file_hash(stage/(a+".csv")) for a in design.ASSETS}
        key = design.digest(hashes)[:24]
        version = dest/key
        if not version.exists():
            stage.rename(version)
        record(root/"monitor/vintages"/(key+".json"), observations=additions, sha256=hashes)
        link = Path(tmp)/"link"
        link.symlink_to(version)
        os.replace(link, dest/"current")
    return version


def monitoring(root, daily, first, known, evidence, source):
    specs, why = monitor_selection(known, evidence)
    choice = root / "monitor/selection.json"
    if not choice.exists():
        record(choice, **source, candidates=why, rule="calendar_2026", policy_sha256=file_hash(root/"prereg/policy.json"))
    if read(choice)["candidates"] != why:
        raise ValueError("Selezione modificata")
    start_forward = (datetime.fromisoformat(read(choice)["utc"]).date()+timedelta(days=1)).isoformat()
    history = root / "data-snapshot"
    for tag, data, start, max_end in (("calendar-2026",history,"2026-01-01","2026-11-27"),
                                      ("forward",live_vintage(root,daily),start_forward,(datetime.now(timezone.utc).date()-timedelta(days=1)).isoformat())):
        dates = [d for d in last_common(data) if start <= d <= max_end]
        if not dates:
            continue
        end = dates[-1]
        folder = root / "monitor" / tag / end
        if (folder/"verified.json").exists():
            saved = read(folder/"verified.json")
            if file_hash(folder/"batches/001.json") != saved["result_sha256"]:
                raise ValueError("Riscontro temporale modificato")
            continue
        protocol = copy.deepcopy(first["protocol"])
        protocol.pop("asset_windows", None)
        protocol["windows"] = {k: [start,end] for k in protocol["windows"]}
        p = folder / "plan.json"
        design.freeze(p,specs,protocol,{"selection_sha256":file_hash(choice),"study":tag,"single_restarted_window":True})
        run_batch(folder,p,1,data)
        record(folder/"verified.json",**source,as_of=end,start=start,results=7,
               result_sha256=file_hash(folder/"batches/001.json"),design_sha256=file_hash(p))
    return start_forward


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=design.OUT)
    p.add_argument("--data",type=Path,default=design.INPUT)
    p.add_argument("--refresh",action="store_true",help="Aggiorna i dati dopo il primo ciclo di ricerca")
    args=p.parse_args()
    args.root.mkdir(parents=True,exist_ok=True)
    with (args.root/"campaign.lock").open("a") as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        registered=read(args.root/"prereg/policy.json")
        if registered["source_sha256"] != file_hash(POLICY) or registered["policy"] != read(POLICY):
            raise ValueError("Politica diversa da quella preregistrata")
        if args.refresh and (args.root/"monitor/selection.json").exists():
            subprocess.run([sys.executable,"-m","lean.multiasset.data","refresh"],check=True)
        source=system_origin()
        first,known,evidence=execute(args.root,args.data,source,registered["policy"])
        start=monitoring(args.root,args.data,first,known,evidence,source)
        from .forward_research import run as prospective_research
        latest = args.root/"live-vintages/current"
        prospective_research(args.root, latest.resolve() if latest.exists() else args.root/"data-snapshot")
        from .report import publish_local
        publish_local(args.root)
        print(f"MULTI-01 · {len(known)} configurazioni · 7 regole in osservazione dal {start}",flush=True)


if __name__ == "__main__":
    main()
