"""Verifica offline dei checkpoint GOLD-331 e GOLD-347. Richiede solo Python 3.9+."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import sys


SCENARIOS = tuple(f"{case}-{flow}" for case in ("base", "adverse", "neutral") for flow in (500, 0))
COHORTS = (
    ("GOLD-01", 251), ("GOLD-01-LOTTI-17-20/20261128T131850Z", 32),
    ("GOLD-01-CONTROLLI-21-22", 16), ("GOLD-331", 32), ("GOLD-347", 16),
)
PREVIOUS = "8aa2ada85a7db1a593a790eed39da1784d25093e"
HISTORICAL_CONTROL = "GOLD-01-CONTROLLI-21-22"
FLAGS = ("above", "equal", "below", "passed")


def check(ok, subject):
    if not ok:
        raise ValueError(str(subject))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def object_sha(obj):
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(s.encode()).hexdigest()


def jobset(ids):
    return hashlib.sha256("|".join(sorted(ids)).encode()).hexdigest()


def indexed(records, key):
    answer = {x[key]: x for x in records}
    check(len(answer) == len(records), f"Duplicato nella chiave {key}")
    return answer


def utc(text):
    stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    check(stamp.utcoffset() == timedelta(0), f"Timestamp privo di UTC: {text}")
    return stamp


def verify_files(root, published):
    actual = {f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()} - {"manifest.json"}
    declared = set(published)
    check(actual == declared, f"Inventario {root.name}: assenti {sorted(declared-actual)}, extra {sorted(actual-declared)}")
    for rel, expected in published.items():
        path = root / rel
        check(root in path.resolve().parents and file_sha(path) == expected, f"SHA-256 {root.name}/{rel}")


def economic_flags(case, tag):
    costs, flow = tag.split("-")
    check((case["scenario"], case["monthly"]) == (costs, int(flow)), f"Profilo {tag}")
    strategy = case["strategy"]["summary"]
    delta = strategy["final"] - case["pac"]["summary"]["final"]
    comp = case["comparison"]
    check(math.isfinite(delta) and delta == comp["end_delta_usd"], f"Delta finale {tag}")
    annual = [x for x in comp["annual"] if x["required"]]
    won = [x["year"] for x in annual if x["complete"] and x["excess_pp"] > 1e-9]
    lost = [x["year"] for x in annual if x["complete"] and x["excess_pp"] <= 1e-9]
    missing = [x["year"] for x in annual if not x["complete"]]
    check((won, lost, missing) == (comp["years_won"], comp["years_lost"], comp["years_missing"]), f"Anni {tag}")
    risk = (not strategy["invalid_nav"] and strategy["drawdown"] <= .35 and
            strategy["peak_entry_exposure"] <= 1 + 1e-9 and strategy["margin_closeouts"] == 0)
    check(comp["risk_pass"] is risk, f"Criterio di rischio {tag}")
    passed = bool(annual) and not lost and not missing and risk and (not case["monthly"] or delta > 1e-7)
    check(comp["passed"] is bool(passed), f"Criterio economico {tag}")
    return "above" if delta > 0 else "below" if delta < 0 else "equal", int(passed)


def verify_counts(results, ids, declared):
    check(set(declared) == set(SCENARIOS), "Scenari dei conteggi")
    for tag in SCENARIOS:
        c = Counter()
        for key in ids:
            side, passed = results[key]["flags"][tag]
            c[side] += 1
            c["passed"] += passed
        check(not set(declared[tag]).difference(FLAGS) and
              all(c[k] == declared[tag].get(k, 0) for k in FLAGS), f"Conteggio economico {tag}")


def verify_origin(folder, manifest, rows, results, preregs, freeze):
    ids = set(rows)
    lot = {}
    for tranche in sorted({x["tranche"] for x in rows.values()}):
        docs = load(folder / "registro" / "lotti" / f"lotto-{tranche}.json")
        check(docs["tranche"] == tranche and len(docs["results"]) == 8, f"Lotto {tranche}")
        for item in docs["results"]:
            i = item["id"]
            check(i in ids and i not in lot and item["alias"] == rows[i]["alias"] and rows[i]["tranche"] == tranche,
                  f"Origine lotto {tranche}/{i}")
            lot[i] = utc(docs["utc"])
    check(set(lot) == ids, f"Lotti incompleti {folder.name}")
    pre = {}
    for filename in preregs:
        path = folder / "registro" / filename
        doc = load(path)
        check(filename == f"prereg-{doc['digest'][:16]}.json", f"Digest originale {filename}")
        for cfg in doc["configs"]:
            alias = cfg["id"]
            check(alias not in pre, f"Preregistrazione duplicata {alias}")
            pre[alias] = (doc, cfg)
    check(set(pre) == {v["alias"] for v in rows.values()}, f"Preregistrazioni {folder.name}")
    snapshot = utc(manifest["read_utc"])
    for i, item in rows.items():
        alias = item["alias"]
        s = load(folder / "specs" / (i + ".json"))
        doc, cfg = pre[alias]
        release = item["release"]
        fr = freeze[release]
        check(s["id"] == i and s["config"] == cfg and s["freeze"] == fr and object_sha([cfg, release])[:24] == i,
              f"Identità specifica {i}")
        check(doc["code"] == fr["source_sha256"] and doc["inputs"] == {k: fr[k] for k in doc["inputs"]},
              f"Input/release della preregistrazione {alias}")
        added, started, ended, finished = map(utc, (item["added"], item["run"]["started"],
                                                    item["run"]["ended"], results[i]["finished"]))
        # Il database registra i confini dei run al secondo, result.json usa microsecondi.
        check(utc(doc["utc"]) <= added <= started <= ended <= lot[i] <= snapshot and
              started <= finished < ended + timedelta(seconds=1) and finished <= snapshot,
              f"Sequenza prereg/ammissione/run/lotto/snapshot {i}")
    return pre


def check_gate(repo, folder, manifest, rows, by_alias, results, prereg):
    check(file_sha(repo / "lean/gold/review_347.py") == manifest["runs_sha256"], "SHA sorgente gate 347")
    review = load(folder / "criteri-e-risultati.json")
    plan = load(folder / "registro/piano-27-28.json")
    check(set(SCENARIOS) == set(review["scenario_set"]) and plan["continue_if"] == review["gate_verbatim"], "Gate piano/report")
    check({c["id"] for c in plan["configs"]} == set(prereg), "Alias del piano 27–28")
    trials = indexed(review["configurations"], "job")
    check(set(trials) == set(rows), "Casi pubblicati del gate")
    eligible = {}
    for i, row in rows.items():
        alias = row["alias"]
        evidence, cfg = prereg[alias]
        trial = trials[i]
        parent = by_alias[cfg["paired_control"]]
        check(utc(plan["utc"]) <= utc(evidence["utc"]) and
              evidence["selection"]["rule"] == cfg["next_step"] == review["gate_verbatim"], f"Gate preregistrato {alias}")
        check((trial["alias"], trial["parent"], trial["parent_job"], trial["parameters"]) ==
              (alias, cfg["paired_control"], parent, cfg["params"]), f"Gate identità {alias}")
        child, control = results[i]["metrics"], results[parent]["metrics"]
        checks = {}
        for tag in ("base-500", "base-0"):
            checks["dd_" + tag] = child[tag]["dd"] <= .35
            checks["wins_" + tag] = child[tag]["wins"] >= control[tag]["wins"]
        checks["worst_base_500"] = child["base-500"]["worst"] - control["base-500"]["worst"] >= 1.
        for tag in ("adverse-500", "neutral-500"):
            checks["worst_" + tag] = child[tag]["worst"] >= control[tag]["worst"] - 1.
        checks["friction_base_500"] = child["base-500"]["cost"] <= 1.10 * control["base-500"]["cost"] + .01
        expect = {"criteria": checks, "passed": all(checks.values()), "failed": [k for k, v in checks.items() if not v]}
        check(trial["criteria"] == expect, f"Esito gate {alias}")
        if expect["passed"]:
            eligible.setdefault(cfg["card"], set()).add(alias)
    for family, report in review["families"].items():
        expected_trials = {a for a, (_, cfg) in prereg.items() if cfg["card"] == family}
        check(set(report["trials"]) == expected_trials and set(report["eligible"]) == eligible.get(family, set()),
              f"Verdetto famiglia {family}")
    check(set(review["families"]) == {cfg["card"] for _, cfg in prereg.values()}, "Famiglie del gate")


def verify(repo):
    archive = repo / "risultati"
    a, b = archive / "GOLD-331", archive / "GOLD-347"
    first, second = load(a / "manifest.json"), load(b / "manifest.json")
    verify_files(b, second["files"])
    check(file_sha(a / "manifest.json") == second["base331_sha256"] and second["base331_jobset"] == first["jobset"],
          "Collegamento 331–347")
    check(first["previous_commit"] == second["mandate_reference_commit"] == PREVIOUS, "Commit del mandato")
    all331 = indexed(first["items"], "job")
    add347 = indexed(second["incremental_items"], "job")
    by_alias, results, cohorts, freeze, code = {}, {}, {}, {}, {}
    legacy = archive / HISTORICAL_CONTROL
    legacy_freeze = load(legacy / "freeze.json")
    legacy_cfg = indexed(load(legacy / "registrazione.json")["configs"], "id")
    check(load(legacy / "avvio.json")["campaign"] == load(legacy / "esiti.json")["campagna"] == "GOLD-01",
          "Campagna controlli")
    for cohort, size in COHORTS:
        folder = archive / cohort
        ids = {path.name for path in (folder / "jobs").iterdir()}
        check(len(ids) == size and ids.isdisjoint(results), f"Unicità dei job {cohort}")
        cohorts[cohort] = ids
        for frozen in (folder / "versions").glob("*/freeze.json"):
            f = load(frozen)
            release = frozen.parent.name
            check(f["version"] == release and (release not in freeze or freeze[release] == f), f"Versione {release}")
            freeze[release] = f
            for name, expected in f["source_sha256"].items():
                src = frozen.parent / "lean/gold" / name
                check(file_sha(src) == expected, f"SHA sorgente {release}/{name}")
                if name == "protocollo.json":
                    check(load(src)["campaign"] == "GOLD-01", f"Campagna {release}")
                code[name, expected] = True
        for i in sorted(ids):
            jobfolder = folder / "jobs" / i
            is_new = folder == b
            row = add347[i] if is_new else all331[i]
            alias, release = row["alias"], row["release"]
            check(alias not in by_alias and i == row["job"], f"Alias/job {i}")
            by_alias[alias] = i
            check((b if is_new else repo) / row["directory"] == jobfolder, f"Directory {i}")
            files = row["sha256"] if not is_new else dict(
                {"result.json": row["result_sha256"]}, **{s + ".json.gz": h for s, h in row["ledger_sha256"].items()})
            check(set(files) == {"result.json", *(s + ".json.gz" for s in SCENARIOS)} ==
                  {p.name for p in jobfolder.iterdir()}, f"Inventario job {i}")
            for name, expected in files.items():
                check(file_sha(jobfolder / name) == expected, f"SHA {i}/{name}")
            r = load(jobfolder / "result.json")
            check((r["id"], r["config"], r["source_release"], r["decision"]) ==
                  (i, alias, release, row["stage" if is_new else "status"]), f"Result/alias/release {i}")
            check(set(r["scenarios"]) == set(SCENARIOS), f"Scenari {i}")
            if cohort == HISTORICAL_CONTROL:
                check(release == legacy_freeze["version"] and object_sha([legacy_cfg[alias], release])[:24] == i, f"Registro {i}")
            else:
                sp = load(folder / "specs" / (i + ".json"))
                check((sp["id"], sp["config"]["id"], sp["freeze"]) == (i, alias, freeze[release]), f"Registro {i}")
            flags, metrics = {}, {}
            for s, case in r["scenarios"].items():
                flags[s] = economic_flags(case, s)
                cmp, account = case["comparison"], case["strategy"]["summary"]
                metrics[s] = dict(wins=len(cmp["years_won"]), worst=cmp["worst_excess_pp"], dd=account["drawdown"],
                                  cost=sum(account["costs"][k] for k in ("spread", "commission", "slippage", "spread_stress")))
            results[i] = {"flags": flags, "metrics": metrics, "finished": r["finished"]}
    baseline = set.union(*(cohorts[n] for n, _ in COHORTS[:3]))
    for folder, m, ids, total, added in ((a, first, set(all331), 331, 32), (b, second, set(results), 347, 16)):
        inc = cohorts[folder.name]
        check(ids == baseline | inc and len(ids) == m["total"] == total and len(inc) == m["increment"] == added,
              f"Incremento esatto {folder.name}")
        check(jobset(ids) == m["jobset"] and utc(m["state"]["heartbeat"]) <= utc(m["read_utc"]), f"Set o timestamp {folder.name}")
        check(all(utc(results[x]["finished"]) <= utc(m["read_utc"]) for x in ids), f"Job successivo allo snapshot {folder.name}")
        verify_counts(results, ids, m["scenarios"])
        verify_counts(results, inc, m["incremental_scenarios"])
        baseline = ids
    check(set(add347) == cohorts[b.name] and (first["scenario_count"], first["increment_scenarios"]) == (1986, 192),
          "Numero dei confronti")
    check(utc(first["read_utc"]) < utc(second["read_utc"]), "Ordine snapshot")
    trace = load(a / "registro/origine-job.json")
    trace_rows = indexed(trace["runs"], "job")
    check(set(trace_rows) == cohorts[a.name], "Origine dei 32 job")
    old = {}
    for i, x in trace_rows.items():
        row = all331[i]
        check((x["alias"], x["version"], x["tranche"], x["status"], x["attempt"]) ==
              (row["alias"], row["release"], row["tranche"], row["status"], row["attempts"]), f"Origine {i}")
        old[i] = dict(row, added=x["added"], run=x)
    check(Counter(x["tranche"] for x in old.values()) == {t: 8 for t in range(23, 27)} and
          Counter(x["tranche"] for x in add347.values()) == {27: 8, 28: 8}, "Appartenenza ai lotti 23–28")
    for rec in trace["prereg"]:
        doc = load(a / "registro" / rec["file"])
        check((doc["digest"], doc["utc"]) == (rec["original_digest"], rec["utc"]), "Origine preregistrazione")
    verify_origin(a, first, old, results, [x["file"] for x in trace["prereg"]], freeze)
    pre = verify_origin(b, second, add347, results, [second["prereg"]], freeze)
    f = freeze[second["release"]]
    check({x["release"] for x in add347.values()} == {second["release"]} and f["inputs"][f["grid"]] == second["input_grid_sha256"],
          "Release e digest griglia 347")
    check_gate(repo, b, second, add347, by_alias, results, pre)
    historical_source = a / "registro/release-storiche" / legacy_freeze["version"]
    source_origin = load(historical_source / "origine.json")
    expected = legacy_freeze["source_sha256"]["signals.py"]
    source = historical_source / "signals.py"
    check((source_origin["campagna"], source_origin["release"], source_origin["nome"], source_origin["sha256"],
           source_origin["byte"]) == ("GOLD-01", legacy_freeze["version"], "signals.py", expected, source.stat().st_size)
          and file_sha(source) == expected, "Sorgente storico signals.py")
    code["signals.py", expected] = True
    for name, sha in legacy_freeze["source_sha256"].items():
        check((name, sha) in code, f"SHA storico privo di copia pubblica {name}")
    return {"job": len(results), "ledger_sha256": len(results) * 6, "inventario_347": len(second["files"]),
            "incrementi": [32, 16], "scenari_cumulativi": [1986, 2082], "snapshot_utc": [first["read_utc"], second["read_utc"]],
            "origine_snapshot": "Campo read_utc dal sidecar .utc della copia SQLite usata negli esportatori. "
                                "I timestamp pubblici sono verificati contro registri, run e heartbeat. "
                                "Il repository non attesta indipendentemente l'orologio della macchina.",
            "sorgente_storico_recuperato": {"release": legacy_freeze["version"], "file": "signals.py", "sha256": expected},
            "limiti": {"prereg": "I tre digest originali identificano documenti con percorsi locali. Le copie portabili "
                                 "permettono il confronto integrale dei parametri e degli SHA del codice congelato.",
                       "input_grid": "È verificabile il digest dichiarato. Le quotazioni di ingresso rimangono locali."}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2], help="Radice del repository pubblico")
    try:
        print(json.dumps(verify(parser.parse_args().repo.resolve()), ensure_ascii=False, indent=2))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"Verifica fallita: {exc}", file=sys.stderr)
        sys.exit(1)
