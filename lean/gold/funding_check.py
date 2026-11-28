"""Sensibilità post-selezione dei due job congelati al solo costo annuale long."""
import argparse
from dataclasses import asdict, replace
import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import numpy as np


ROOT = Path.home() / ".local/share/quant-monitor/gold/GOLD-01"
JOBS = ("bc45815a61da06e2bc0bca63", "c8d29f68a4126b3a501121f5")
RATES_PCT = (0, 1, 2, 3, 4, 5)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_package(release, freeze):
    sources = release / "lean/gold"
    for filename, expected in freeze["source_sha256"].items():
        if digest(sources / filename) != expected:
            raise ValueError(f"Sorgente diversa dal congelamento: {filename}")
    if (sources / "__init__.py").read_bytes() != b"":
        raise ValueError("Inizializzatore inatteso nel pacchetto congelato")
    name = "frozen_gold_" + freeze["version"]
    spec = importlib.util.spec_from_file_location(name, sources / "__init__.py",
                                                  submodule_search_locations=[str(sources)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    before = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
        runner = importlib.import_module(name + ".run_job")
        engine = importlib.import_module(name + ".engine")
        if (sources / "next_batch.py").exists():
            importlib.import_module(name + ".next_batch")
        return runner, engine
    finally:
        sys.dont_write_bytecode = before


def metrics(result):
    def account(role):
        summary = result[role]["summary"]
        return {k: summary[k] for k in ("final", "twr", "drawdown", "executions", "costs", "contributed")}
    cmp = result["comparison"]
    return {
        "strategy": account("strategy"), "pac": account("pac"),
        **{k: cmp[k] for k in ("end_delta_usd", "years_won", "years_lost", "years_missing",
                                "worst_excess_pp", "risk_pass", "passed")},
        "annual_excess_pp": {str(row["year"]): row["excess_pp"] for row in cmp["annual"] if row["complete"]}
    }


def check_equal(actual, expected, path=""):
    if isinstance(actual, dict):
        if actual.keys() != expected.keys():
            raise ValueError(f"Campi diversi: {path}")
        for k, v in actual.items():
            check_equal(v, expected[k], path + "/" + k)
    elif isinstance(actual, float):
        if not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-8):
            raise ValueError(f"Riconciliazione fallita: {path} {actual} {expected}")
    elif actual != expected:
        raise ValueError(f"Riconciliazione fallita: {path}")


def one_job(root, job):
    spec_path = root / "specs" / (job + ".json")
    spec = json.loads(spec_path.read_text())
    freeze = spec["freeze"]
    release = root / "versions" / freeze["version"]
    archive_path = root / "jobs" / job / "result.json"
    archived = json.loads(archive_path.read_text())
    if (spec["id"], spec["config"]["id"], freeze["version"]) != (
            archived["id"], archived["config"], archived["source_release"]) or job != spec["id"]:
        raise ValueError("Identità del job diversa tra specifica e risultati")
    if json.loads((release / "freeze.json").read_text()) != freeze:
        raise ValueError("Specifiche del congelamento diverse")
    for path, sha in freeze["inputs"].items():
        if digest(Path(path)) != sha:
            raise ValueError("Input modificato: " + path)
    runner, engine = checked_package(release, freeze)
    with np.load(freeze["grid"], allow_pickle=False) as data:
        usable = data["time"] >= freeze["warmup_epoch"]
        bars = {k: data[k][usable] for k in data.files}
    orders = runner.build_orders(bars, spec["config"])
    raw = runner.json_bytes(sorted((int(k), v) for k, v in orders.items()))
    signal_sha = hashlib.sha256(raw).hexdigest()
    if signal_sha != archived["signal_digest"]:
        raise ValueError("I segnali divergono dall'archivio")
    plan = engine.prepare(bars, freeze["start"], freeze["end"])
    base = engine.SCENARIOS["base"]
    rows = []
    for rate in RATES_PCT:
        name = f"sensibilita-long-{rate}"
        engine.SCENARIOS[name] = replace(base, long_rate=rate / 100)
        try:
            res = engine.evaluate(bars, orders, freeze["start"], freeze["end"], freeze["full_years"],
                                  monthly=500, scenario=name, plan=plan)
        finally:
            del engine.SCENARIOS[name]
        for role in ("strategy", "pac"):
            if any(tr["position"] < 0 for tr in res[role]["trades"]):
                raise ValueError("Segnalata posizione short nel controllo long/flat")
        values = metrics(res)
        if rate in (0, 5):
            tag = "neutral-500" if rate == 0 else "base-500"
            check_equal(values, metrics(archived["scenarios"][tag]))
        rows.append(dict(long_rate_pct=rate, **values))
    # Nessuna interpolazione o ricerca del tasso. Ogni intervallo è delimitato dai soli punti osservati.
    flips = [[a["long_rate_pct"], b["long_rate_pct"]] for a, b in zip(rows, rows[1:])
             if np.sign(a["end_delta_usd"]) != np.sign(b["end_delta_usd"])]
    stress = metrics(archived["scenarios"]["adverse-500"])
    ordinary = next(r for r in rows if r["long_rate_pct"] == 2)
    return {
        "config": archived["config"], "job": job, "release": freeze["version"],
        "signal_sha256": signal_sha, "spec_sha256": digest(spec_path), "original_result_sha256": digest(archive_path),
        "input_sha256": freeze["inputs"][freeze["grid"]], "start": freeze["start"], "end": freeze["end"],
        "required_years": freeze["full_years"], "costs_base": asdict(base),
        "endpoints_verified": {"0": "neutral-500", "5": "base-500"},
        "short_position_observed": False, "sign_flip_intervals_pct": flips, "rows": rows,
        "adverse_original_at_2pct": stress, "costs_adverse_original": asdict(engine.SCENARIOS["adverse"]),
        "adverse_minus_ordinary_at_2pct_delta_usd": stress["end_delta_usd"] - ordinary["end_delta_usd"]
    }


def main(root):
    result = {"method": "Controllo descrittivo post-selezione sullo stesso storico. "
                        "Solo il tasso long cambia, simultaneamente per strategia e PAC. "
                        "Nessun tasso viene selezionato. Gli anni vinti usano TWR; i saldi USD includono i versamenti.",
              "long_rates_pct": list(RATES_PCT), "initial_usd": 10000, "monthly_usd": 500,
              "drawdown_limit": 0.35, "jobs": [one_job(root, job) for job in JOBS]}
    dest = root / "verifiche/sensibilita-finanziamento.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=dest.parent, delete=False, encoding="utf-8") as tmp:
        try:
            json.dump(result, tmp, indent=2, ensure_ascii=False, allow_nan=False)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            Path(tmp.name).unlink(missing_ok=True)
            raise
    os.replace(tmp.name, dest)
    print(dest)
    for result in result["jobs"]:
        print(result["config"], [(r["long_rate_pct"], round(r["end_delta_usd"], 2), len(r["years_won"]))
                                 for r in result["rows"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    main(parser.parse_args().root)
