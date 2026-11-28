"""Replay appaiato G088/G097 e supplemento indipendente ai quattro controlli post-107."""
import argparse
from datetime import date, datetime, timezone
import gzip
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import tempfile

import numpy as np

from .funding_check import ROOT, checked_package, digest
from .run_job import json_bytes

HOUR = 3600
DAY = 86400
G088 = "1e958480a509f0503781bb25"
G097 = "11f6658c4449cbced19f828d"
G009 = "b0a4c82e8ad3e14dd62c9b9b"
POST107 = (
    "111ca8438fff052807bcb53c", "04c14eb1666f408a724adb31",
    "93fafac5f847722a27fde1cd", "741bdc9c623ff2d4ce7710c2",
)
CONTROLS = {
    "G088-CTRL-TELESCOPIC-LF": {
        "source_job": G088, "paired_job": G088, "role": "equivalence_control",
        "rule": "i=185,190,...; log(C[i-5]/C[i-165])>0.032; G088 weekday scheduling, repetitions and expiry.",
    },
    "G097-CTRL-NOH1-LF": {
        "source_job": G097, "paired_job": G009, "role": "ablation_diagnostic",
        "rule": "Frozen G097 daily rule; required number of hourly confirmations 4->0. Same daily rebalance, expiry and 20/10 lookbacks.",
    },
}
FIELDS = ("curve", "trades", "funding", "flows")
ROLES = ("strategy", "pac")


def sha(obj):
    return hashlib.sha256(json_bytes(obj)).hexdigest()


def atomic_json(path, obj, compressed=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json_bytes(obj)
    if compressed:
        data = gzip.compress(data, compresslevel=6, mtime=0)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def same(close, original, tolerance=2e-6):
    if not math.isclose(close, original, abs_tol=tolerance, rel_tol=2e-12):
        raise ArithmeticError(f"Valori diversi: {close!r} e {original!r}")


def momentum_orders(bars, daily_view):
    """G088-01 expressed solely through two closing prices; no fitting or features."""
    ts, _, days, _, _, _, close = daily_view(bars)
    weekdays = ts[(ts // DAY + 3) % 7 < 5]
    orders = {}
    for i in range(185, len(days), 5):
        target = float(np.log(close[i - 5] / close[i - 165]) > 0.032)
        decision = int(days[i] + 1) * DAY
        earliest = decision
        while (earliest // DAY + 3) % 7 >= 5:
            earliest += DAY
        index = np.searchsorted(weekdays, earliest)
        if index == len(weekdays):
            continue
        bar = int(weekdays[index])
        if target and bar >= earliest + 72 * HOUR:
            continue
        order = dict(target=target, style="target", decision_time=decision)
        if target:
            order["valid_until"] = earliest + 72 * HOUR - 0.001
        orders[bar] = order
    return orders


def identity_errors(close):
    indices = np.arange(185, len(close), 5)
    direct = np.log(close[indices-5] / close[indices-165]) / 32
    origins = indices[:, None] - 165 + np.arange(32)[None, :] * 5
    mean = np.mean(np.log(close[origins+5] / close[origins]), axis=1)
    return dict(reviews=len(indices), max_absolute_error=float(np.max(abs(direct-mean))),
                threshold_disagreements=int(np.count_nonzero((mean > .001) != (direct > .001))),
                closest_distance_to_threshold=float(np.min(abs(direct-.001))))


def fingerprints(left, right):
    return dict(equal=left == right, control_sha256=sha(left), reference_sha256=sha(right))


def object_pairs(d):
    return sorted((int(k), v) for k, v in d.items())


def comparison_fields(account, reference, cash_positions, ref_cash_positions):
    """Flow amount/time are economic inputs; before-deposit wealth is a separate output."""
    fields = {name: fingerprints(account[name], reference[name]) for name in FIELDS}
    fields["contributions"] = fingerprints([x[:2] for x in account["flows"]], [x[:2] for x in reference["flows"]])
    for key in ("qty", "position", "commission", "fill"):
        fields[key] = fingerprints([[t["fill_time"], t[key]] for t in account["trades"]],
                                   [[t["fill_time"], t[key]] for t in reference["trades"]])
    fields["cost_totals"] = fingerprints(account["summary"]["costs"], reference["summary"]["costs"])
    fields["cash_position_eod"] = fingerprints(cash_positions, ref_cash_positions)
    return fields


def independent_schedule(plan, orders):
    """Resolve collisions, expiry and strict order eligibility with the actual two time axes."""
    result = {}
    rejected = 0
    for hour, order in sorted(orders.items()):
        if not plan.start*DAY <= hour < (plan.end+1)*DAY:
            continue
        decision = float(order.get("decision_time", hour))
        k = max(int(np.searchsorted(plan.hours, hour)), int(np.searchsorted(plan.first_ticks, decision, side="right")))
        if k >= len(plan.hours) or plan.first_ticks[k] > order.get("valid_until", math.inf):
            rejected += 1
            continue
        rejected += k in result
        result[k] = (decision, float(order["target"]), order.get("style", "target"), order.get("stop_distance"))
    return result, rejected


def transitions(assigned):
    path = []
    last = None
    for k, (_, target, style, stop) in sorted(assigned.items()):
        if (target, style, stop) != last:
            path.append((k, target, style, stop))
        last = target, style, stop
    return path


def audit_account(account, plan, assigned, scenario, role, runner, engine):
    """Rebuild cash and marked NAV on every day directly from actual chronological cash movements."""
    arr = plan.bars
    cash, position, units = 10000., 0, 10000.
    peak, dd = 1., 0.
    max_nav_error, max_unit_error, max_cash_error = 0., 0., 0.
    entry_peak, minimum_lag = 0., math.inf
    costs = engine.SCENARIOS[scenario]
    timeline = [(r[0], 0, r) for r in account["funding"]]
    timeline.extend((r[0], 1, r) for r in account["flows"])
    timeline.extend((r["fill_time"], 2, r) for r in account["trades"])
    timeline.sort(key=lambda r: (r[0], r[1]))
    cursor, states = 0, []
    def mark(bid, ask):
        return cash + position*(bid if position >= 0 else ask) - abs(position)*(
            costs.commission + costs.slippage + costs.spread_markup*(ask-bid)/2)
    for day, nav_reported, flow_reported, unit_reported in account["curve"]:
        next_day = (date.fromisoformat(day) - date(1970, 1, 1)).days*DAY + DAY
        flows = 0.
        while cursor < len(timeline) and timeline[cursor][0] < next_day:
            t, kind, r = timeline[cursor]
            cursor += 1
            if kind == 0:
                if position != r[1]:
                    raise ArithmeticError("Posizione al rollover differente")
                cash -= r[-1]
                continue
            k = int(np.searchsorted(plan.first_ticks, t))
            if k >= len(plan.hours) or plan.first_ticks[k] != t:
                raise ArithmeticError("Flusso o fill estraneo alle aperture H1")
            bid, ask = float(arr["bid_open"][k]), float(arr["ask_open"][k])
            if kind == 1:
                if k not in plan.month_first or k == 0:
                    raise ArithmeticError("Flusso fuori dal calendario mensile")
                previous = mark(bid, ask)
                same(previous, r[2])
                units += r[1] / (previous / units)
                cash += r[1]
                flows += r[1]
                continue
            same(bid, r["bid"]); same(ask, r["ask"])
            same(r["fill"], ask if r["qty"] > 0 else bid)
            if role == "strategy":
                if r["reason"] in ("target", "new_cash"):
                    if k not in assigned or assigned[k][0] != r["decision_time"]:
                        raise ArithmeticError("Fill su opportunità diversa dalla richiesta")
                    minimum_lag = min(minimum_lag, t - r["decision_time"])
            elif k not in plan.month_first:
                raise ArithmeticError("Fill del PAC fuori dal calendario")
            old = position
            position += r["qty"]
            if position != r["position"] or not r["qty"]:
                raise ArithmeticError("Quantità non riconciliata")
            half = (ask - bid) / 2
            same(r["commission"], abs(r["qty"]) * costs.commission)
            same(r["slippage"], abs(r["qty"]) * costs.slippage)
            same(r["spread_stress"], abs(r["qty"]) * costs.spread_markup * half)
            cash -= r["qty"]*r["fill"] + r["commission"] + r["slippage"] + r["spread_stress"]
            same(mark(bid, ask), r["nav"])
            if abs(position) > abs(old) or old*position < 0:
                entry_peak = max(entry_peak, abs(position)*(bid+ask)/2/r["nav"])
        j = int(np.searchsorted(arr["last_tick_utc"], next_day, side="left"))-1
        bid, ask = float(arr["bid_close"][j]), float(arr["ask_close"][j])
        nav = mark(bid, ask)
        unit = nav/units
        max_nav_error = max(max_nav_error, abs(nav_reported-nav))
        max_unit_error = max(max_unit_error, abs(unit_reported-unit))
        same(nav, nav_reported); same(unit, unit_reported, 1e-9); same(flows, flow_reported)
        peak = max(peak, unit)
        dd = max(dd, 1-unit/peak)
        states.append((day, cash, position))
    if cursor != len(timeline) or entry_peak > 1+1e-9:
        raise ArithmeticError("Movimenti mancanti o esposizione eccessiva all'ingresso")
    same(cash, account["summary"]["residual_cash"])
    same(dd, account["summary"]["drawdown"], 1e-9)
    max_cash_error = abs(cash-account["summary"]["residual_cash"])
    final_reconciled = runner.reconcile(account, scenario)
    native = engine.audit_account(account, plan, scenario)
    return dict(days=len(states), fills=len(account["trades"]), rollovers=native["checked_resets"],
                deposits=len(account["flows"]), max_abs_eod_nav_error_usd=max_nav_error,
                max_abs_eod_unit_error=max_unit_error, final_cash_abs_error_usd=max_cash_error,
                reconciled_final_nav_abs_error_usd=final_reconciled, unitized_eod_drawdown=dd,
                max_increased_entry_exposure=entry_peak,
                min_discretionary_signal_to_fill_s=minimum_lag if minimum_lag < math.inf else None), states


def archived_book(directory, tag, summary):
    with gzip.open(directory/(tag+".json.gz"), "rt") as f:
        ledger = json.load(f)
    return {role: {**summary["scenarios"][tag][role], **ledger[role]} for role in ROLES}


class FrozenStudy:
    def __init__(self, root):
        self.root = root
        self.inputs = {}
        self.grid_key = None
        self.plan = None

    def load(self, job):
        path = self.root/"specs"/(job+".json")
        spec = json.loads(path.read_text())
        freeze = spec["freeze"]
        dest = self.root/"jobs"/job
        data = json.loads((dest/"result.json").read_text())
        if job != spec["id"] or (data["id"], data["config"], data["source_release"]) != (job, spec["config"]["id"], freeze["version"]):
            raise ValueError("Congelamento estraneo alla prova")
        release = self.root/"versions"/freeze["version"]
        if json.loads((release/"freeze.json").read_text()) != freeze:
            raise ValueError("Freeze.json differente dalla specifica")
        for file, expected in freeze["inputs"].items():
            if file not in self.inputs:
                self.inputs[file] = digest(Path(file))
            if self.inputs[file] != expected:
                raise ValueError("Input diverso dal congelamento: "+file)
        runner, engine = checked_package(release, freeze)
        grid_key = (freeze["inputs"][freeze["grid"]], freeze["warmup_epoch"], freeze["start"], freeze["end"],
                    freeze["source_sha256"]["engine.py"])
        if self.grid_key is None:
            self.grid_key = grid_key
            with np.load(freeze["grid"], allow_pickle=False) as snapshot:
                mask = snapshot["time"] >= freeze["warmup_epoch"]
                self.bars = {k: snapshot[k][mask] for k in snapshot.files}
            self.plan = engine.prepare(self.bars, freeze["start"], freeze["end"])
        if self.grid_key != grid_key:
            raise ValueError("Griglia, intervallo o motore diversi fra prove appaiate")
        orders = runner.build_orders(self.bars, spec["config"])
        if sha(object_pairs(orders)) != data["signal_digest"]:
            raise ArithmeticError("Segnali diversi dall'archivio: "+job)
        return spec, data, runner, engine, orders

    def audit_archived(self, job):
        spec, result, runner, engine, orders = self.load(job)
        assigned, rejected = independent_schedule(self.plan, orders)
        if (assigned, rejected) != engine._assign_orders(self.plan, orders):
            raise ArithmeticError("Calendario delle esecuzioni differente")
        scenarios = {}
        artifact = self.root/"jobs"/job
        for tag in result["scenarios"]:
            scenario = tag.split("-")[0]
            accounts = archived_book(artifact, tag, result)
            if [x[:2] for x in accounts["strategy"]["flows"]] != [x[:2] for x in accounts["pac"]["flows"]]:
                raise ArithmeticError("Flussi fra i due conti incoerenti")
            scenarios[tag] = {
                "ledger_sha256": digest(artifact/(tag+".json.gz")),
                **{role: audit_account(accounts[role], self.plan, assigned, scenario, role, runner, engine)[0]
                   for role in ROLES},
            }
        return dict(config=result["config"], job=job, release=spec["freeze"]["version"], scenarios=scenarios,
                    signal_sha256=result["signal_digest"], result_sha256=digest(artifact/"result.json"),
                    spec_sha256=digest(self.root/"specs"/(job+".json")), requested=len(orders),
                    opportunities=len(assigned), unfilled_requests=rejected)

    def run_control(self, alias, rule, dest):
        source_job, ref_job = rule["source_job"], rule["paired_job"]
        spec, original, runner, engine, parent_orders = self.load(source_job)
        ref_spec, ref_result, _, _, ref_orders = self.load(ref_job)
        namespace = runner.__package__
        frozen_signals = importlib.import_module(namespace+".signals")
        ident = None
        if alias == "G088-CTRL-TELESCOPIC-LF":
            def build(grid):
                return momentum_orders(grid, frozen_signals.daily_view)
            ident = identity_errors(frozen_signals.daily_view(self.bars)[-1])
            if ident["threshold_disagreements"]:
                raise ArithmeticError("Segnali ai due lati della soglia discordanti")
        else:
            frozen_after_wave = importlib.import_module(namespace+".after_wave")
            def build(grid):
                return frozen_after_wave._daily(grid, "G097", dict(spec["config"]["params"], hours=0))
        orders = build(self.bars)
        if alias == "G088-CTRL-TELESCOPIC-LF" and orders != parent_orders:
            raise ArithmeticError("La regola telescopica cambia almeno un ordine grezzo")
        cut = spec["freeze"]["prefix_cutoff_epoch"]
        mask = self.bars["time"]+HOUR <= cut
        prefix = build({k:v[mask] for k,v in self.bars.items()})
        if {t:o for t,o in orders.items() if t<cut} != {t:o for t,o in prefix.items() if t<cut}:
            raise ArithmeticError("Il prefisso differisce dai segnali sullo storico completo")
        plan = self.plan
        assigned, rejected = independent_schedule(plan, orders)
        reference, ref_rejected = independent_schedule(plan, ref_orders)
        if (assigned, rejected) != engine._assign_orders(plan, orders):
            raise ArithmeticError("Risoluzione indipendente degli ordini diversa")
        requested = fingerprints(object_pairs(orders), object_pairs(ref_orders))
        actual = fingerprints(object_pairs(assigned), object_pairs(reference))
        trace = fingerprints(transitions(assigned), transitions(reference))
        cal = dict(control_requests=len(orders), paired_requests=len(ref_orders), requested=requested, assigned=actual,
                   control_opportunities=len(assigned), paired_opportunities=len(reference),
                   control_unfilled_requests=rejected, paired_unfilled_requests=ref_rejected,
                   transitions=trace, control_transitions=len(transitions(assigned)), paired_transitions=len(transitions(reference)),
                   only_control_opportunities=len(assigned.keys()-reference.keys()),
                   only_paired_opportunities=len(reference.keys()-assigned.keys()))
        artifact = self.root/"jobs"/ref_job
        freeze = spec["freeze"]
        rows, summary = {}, {}
        for tag in ref_result["scenarios"]:
            scenario, monthly = tag.split("-")
            case = engine.evaluate(self.bars, orders, freeze["start"], freeze["end"], freeze["full_years"],
                                   monthly=int(monthly), scenario=scenario, plan=plan)
            ref_accounts = archived_book(artifact, tag, ref_result)
            ledger = {role: {key:case[role][key] for key in FIELDS} for role in ROLES}
            atomic_json(dest/alias/(tag+".json.gz"), ledger, compressed=True)
            sides = {}
            for role in ROLES:
                a, b = case[role], ref_accounts[role]
                metrics, states = audit_account(a, plan, assigned, scenario, role, runner, engine)
                _, ref_states = audit_account(b, plan, reference, scenario, role, runner, engine)
                fields = comparison_fields(a, b, states, ref_states)
                sides[role] = dict(audit=metrics, fields=fields,
                                   all_fields_equal=all(f["equal"] for f in fields.values()),
                                   end_nav_difference_usd=a["summary"]["final"]-b["summary"]["final"],
                                   control_fills=len(a["trades"]), reference_fills=len(b["trades"]))
            rows[tag] = dict(accounts=sides, control_ledger_sha256=digest(dest/alias/(tag+".json.gz")),
                             reference_ledger_sha256=digest(artifact/(tag+".json.gz")))
            summary[tag] = {**{k:case[k] for k in ("comparison","monthly","scenario")},
                            **{role:{k:v for k,v in case[role].items() if k not in FIELDS} for role in ROLES}}
        same_books = all(side["all_fields_equal"] for row in rows.values() for side in row["accounts"].values())
        classification = ("equivalence_control" if alias.startswith("G088") and same_books and requested["equal"]
                          else "economic_duplicate_on_six_observed_scenarios" if same_books else "distinct_economic_path_diagnostic")
        if alias.startswith("G088") and classification != "equivalence_control":
            raise ArithmeticError("Equivalenza di G088 fallita")
        out = dict(config=alias, role=rule["role"], independent_hypotheses=0, paired_job=ref_job,
                   reference_config=ref_result["config"], control_parent=original["config"], source_job=source_job,
                   source_release=freeze["version"], reference_release=ref_spec["freeze"]["version"],
                   grid_sha256=self.grid_key[0], engine_sha256=self.grid_key[-1],
                   paired_result_sha256=digest(artifact/"result.json"), identity=ident, prefix_cutoff_epoch=cut,
                   requested_signal_sha256=sha(object_pairs(orders)), schedule=cal, classification=classification,
                   controls=rows, scenarios=summary, start=freeze["start"], end=freeze["end"])
        atomic_json(dest/alias/"result.json", out)
        return dict(config=alias, classification=classification, schedule=cal, identity=ident,
                    source_release=freeze["version"], paired_job=ref_job, result_sha256=digest(dest/alias/"result.json"),
                    sensitivity={tag:dict(
                        differences=[k for k,f in row["accounts"]["strategy"]["fields"].items() if not f["equal"]],
                        final_vs_paired_usd=row["accounts"]["strategy"]["end_nav_difference_usd"],
                        final_vs_pac_usd=summary[tag]["comparison"]["end_delta_usd"],
                        years_lost=summary[tag]["comparison"]["years_lost"],
                        control_fills=row["accounts"]["strategy"]["control_fills"],
                        reference_fills=row["accounts"]["strategy"]["reference_fills"])
                                 for tag,row in rows.items()})


def execute(root):
    dest = root/"verifiche/astra-controlli"
    dest.mkdir(parents=True, exist_ok=True)
    prereg = dest/"prereg.json"
    code_hash = digest(Path(__file__))
    declaration = dict(controls=CONTROLS, historical_ablations=list(POST107), scopes=["base","adverse","neutral"],
                       monthly_usd=[500,0], independent_hypotheses=0, cutoff="Pre-specified controls from Astra Pro",
                       rule="Deduplicate only when complete fills, positions, cash, NAV, financing and flows match in both accounts in all six scenarios.")
    if prereg.exists():
        if json.loads(prereg.read_text())["declaration"] != declaration:
            raise ValueError("Dichiarazione precedente diversa")
    else:
        atomic_json(prereg, dict(created_utc=datetime.now(timezone.utc).isoformat(), implementation_sha256=code_hash,
                                 declaration=declaration, source_spec_sha256={j:digest(root/"specs"/(j+".json")) for j in (G088,G097,G009,*POST107)}))
    study = FrozenStudy(root)
    before = root/"verifiche/audit-post107.json"
    old_digest = digest(before)
    historical = []
    for job in POST107:
        historical.append(study.audit_archived(job))
        print("Audited", historical[-1]["config"], flush=True)
    controls = []
    for alias, definition in CONTROLS.items():
        controls.append(study.run_control(alias, definition, dest))
        print(alias, controls[-1]["classification"], flush=True)
    if digest(before) != old_digest:
        raise RuntimeError("Audit post107 alterato durante la verifica")
    audit = dict(created_utc=datetime.now(timezone.utc).isoformat(), implementation_sha256=code_hash,
                 prereg_sha256=digest(prereg), previous_audit_sha256=old_digest,
                 scope="Six scenarios for each of four pre-existing ablations and two new controls: 36 paired cases, 72 accounts. First eligible H1, signed fills, fees, financing, cash, holdings, daily liquidatable NAV and unitized EOD drawdown.",
                 limitations="Historical daily endpoint drawdown, no intrabar drawdown or independent provider. Replay uses each source's archived engine. No broker historical financing beyond the fixed scenarios. Reconciliation of executed fills alone does not verify unobserved intrabar paths.",
                 counts=dict(previous_audit_configurations=28, additional_historical_controls=4,
                             new_diagnostics=2, independent_hypotheses_added=0, paired_cases_audited=36),
                 existing_controls=historical, new_controls=controls)
    atomic_json(dest/"audit-supplemento.json", audit)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    execute(parser.parse_args().root)
