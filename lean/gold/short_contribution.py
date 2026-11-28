"""Attribuzione indipendente dai registri GOLD per i confronti LF/LS dei lotti 23–26."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3

import numpy as np

from .funding_check import ROOT, checked_package, digest

TAGS = tuple(f"{mode}-{amount}" for mode in ("base", "adverse", "neutral") for amount in (500, 0))
TRADING_COSTS = ("spread", "spread_stress", "commission", "slippage")
SIDES = ("long", "short")
KINDS = ("uncapped_target", "continuous_risk_adjustment", "integer_rounding")


def json_raw(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def save(path, obj):
    data = json_raw(obj)
    path.write_bytes(gzip.compress(data, mtime=0) if path.suffix == ".gz" else data)


def years(ts):
    return ts.astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970


class Timeline:
    """Le rivalutazioni prima degli ordini catturano anche i pesi mantenuti all'apertura."""
    def __init__(self, plan):
        first = np.asarray(plan.first_ticks)
        last = np.asarray(plan.bars["last_tick_utc"])
        resets = np.array([t for t, kind, _, _ in plan.events if kind == 0])
        self.years = list(range(int(years(first[:1])[0]), int(years(last[-1:])[0]) + 1))
        boundaries = np.array([datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() for y in self.years[1:]])
        # A pari timestamp: confine annuale, reset, open, apporto, fill, close.
        streams = (boundaries, resets, first, first, first, last)
        n = sum(map(len, streams))
        t = np.concatenate(streams)
        order = np.lexsort((np.repeat(np.arange(len(streams)), list(map(len, streams))), t))
        indices = np.empty(n, dtype=int)
        indices[order] = np.arange(n)
        _, self.reset, self.open, self.flow, self.fill, self.close = np.split(indices, np.cumsum(list(map(len, streams)))[:-1])
        self.t, self.first, self.resets = t[order], first, resets
        self.seconds = np.diff(self.t, append=self.t[-1])
        self.starts = [0] + list(np.searchsorted(self.t, boundaries, side="left")) + [n]
        mark = np.zeros(n, dtype=int)
        mark[self.open] = self.open
        mark[self.close] = self.close
        last_mark = np.maximum.accumulate(mark)
        self.bid = np.empty(n)
        self.ask = np.empty(n)
        for name, arr in (("bid", self.bid), ("ask", self.ask)):
            arr[self.open] = plan.bars[name + "_open"]
            arr[self.close] = plan.bars[name + "_close"]
            arr[:] = arr[last_mark]
        self.mid = (self.bid + self.ask) / 2
        self.move = np.diff(self.mid, prepend=self.mid[0])
        self.half = (self.ask - self.bid) / 2

    def events(self, epochs, kind):
        source = self.resets if kind == "reset" else self.first
        idx = np.searchsorted(source, epochs)
        if np.any(idx >= len(source)) or not np.array_equal(source[idx], epochs):
            raise ValueError("Timestamp del registro non presente nella griglia: " + kind)
        return getattr(self, kind)[idx]


def holdings_at_marks(held, move):
    """L'inventario precedente riceve il movimento del mark, inversioni comprese."""
    return {name: np.r_[0., cut(held[:-1], 0)] * move
            for name, cut in (("long", np.maximum), ("short", np.minimum))}


def continuous_size(weight, nav, mid, friction, previous):
    """Stesso patrimonio del conto reale. Rimuove soltanto il troncamento a once intere."""
    raw = weight * nav / mid
    old_same = np.maximum(0., np.sign(raw) * previous)
    bound = (nav + 2 * old_same * friction) / (mid + 2 * friction)
    limit = np.maximum(old_same, bound)
    return raw, np.sign(raw) * np.minimum(np.abs(raw), limit)


def forward_values(n, indices, values):
    loc = np.zeros(n, dtype=int)
    loc[indices] = np.arange(1, len(indices) + 1)
    return np.r_[0., values][np.maximum.accumulate(loc)]


def within(error, tolerance, label):
    if abs(error) > tolerance or not np.isfinite(error):
        raise ArithmeticError(f"{label}: discrepanza {error:g}")


def account(clock, assigned, account_data, archived, costs, initial):
    """Ricostruzione su tutti i primi/ultimi tick osservati e su ogni rollover."""
    if archived["summary"]["invalid_nav"] or archived["summary"]["margin_closeouts"]:
        raise ValueError("Il confronto richiede revisione per NAV non positivo o chiusura al margine")
    n = len(clock.t)
    trades = account_data["trades"]
    idx = clock.events(np.array([x["fill_time"] for x in trades]), "fill")
    flow_idx = clock.events(np.array([x[0] for x in account_data["flows"]]), "flow")
    funding_idx = clock.events(np.array([x[0] for x in account_data["funding"]]), "reset")
    cash_events = np.zeros(n)
    qty_events = np.zeros(n)
    accrued = {side: np.zeros(n) for side in SIDES}
    q = np.array([x["qty"] for x in trades])
    qty_events[idx] = q
    qty = np.cumsum(qty_events)
    previous = qty[idx] - q
    short_filled = abs(np.minimum(qty[idx], 0.) - np.minimum(previous, 0.))
    short_share = short_filled / abs(q)
    short_cost = {k: short_share * np.array([tr[k] for tr in trades]) for k in TRADING_COSTS}
    if not all(qty[i] == tr["position"] and tr["reason"] == "target" for i, tr in zip(idx, trades, strict=True)):
        raise ValueError("Target/inventario non compatibile con l'attribuzione")
    amounts = np.array([x[5] for x in account_data["funding"]])
    units = np.array([x[1] for x in account_data["funding"]])
    if not np.array_equal(qty[funding_idx], units):
        raise ValueError("Inventario al rollover incoerente")
    for side, mask in (("long", units > 0), ("short", units < 0)):
        accrued[side][funding_idx[mask]] = amounts[mask]
    cash_events[funding_idx] -= amounts
    cash_events[flow_idx] += np.array([x[1] for x in account_data["flows"]])
    friction = clock.half * (1 + costs.spread_markup) + costs.slippage + costs.commission
    cash_events[idx] -= q * clock.mid[idx] + np.abs(q) * friction[idx]
    cash = initial + np.cumsum(cash_events)
    reserve = np.abs(qty) * friction
    nav = cash + qty * clock.mid - reserve
    if nav.min() <= 0:
        raise ValueError("Valorizzazione non positiva a un evento")
    signed = qty * clock.mid / nav
    reference_entry = np.array([tr["nav"] for tr in trades])
    err = float(np.max(abs(nav[idx] - reference_entry), initial=0.))
    # La posizione teorica si ricalcola anche quando le once troncate non cambiano.
    reviews = np.array(sorted(assigned), dtype=int)
    if any(assigned[i][2] != "target" or assigned[i][3] is not None for i in reviews):
        raise ValueError("Regola estranea a questi lotti")
    before, after = clock.flow[reviews], clock.fill[reviews]
    weights = np.array([assigned[i][1] for i in reviews])
    cap = np.max(-weights, initial=0.)
    raw, feasible = continuous_size(weights, nav[before], clock.mid[before], friction[before], qty[before])
    if not np.array_equal(np.trunc(feasible), qty[after]):
        raise ValueError("Il target frazionario ammissibile troncato non riproduce le once del registro")
    ideal = forward_values(n, after, raw)
    fractional = forward_values(n, after, feasible)
    raw_pnl = holdings_at_marks(ideal, clock.move)
    feasible_pnl = holdings_at_marks(fractional, clock.move)
    actual_pnl = holdings_at_marks(qty, clock.move)
    abs_exposure = np.abs(signed)
    increasing = (qty[idx] * previous < 0) | (abs(qty[idx]) > abs(previous))
    short_entries = idx[increasing & (qty[idx] < 0)]
    all_entries = idx[increasing]
    held_short = qty < 0
    def period(lo, hi, core, full):
        nonlocal err
        s = slice(lo, hi)
        total_time = clock.seconds[s].sum()
        short_time = clock.seconds[s][held_short[s]].sum()
        ending_nav = nav[hi-1]
        r = dict(twr=core["twr"], drawdown=core["drawdown"], nav=float(ending_nav), cash=float(cash[hi-1]),
                 oz_end=float(qty[hi-1]), turnover=core["turnover"], fills=core["executions"],
                 costs=core["costs"], profit=core["profit"], exposure=core["exposure"],
                 seconds=float(total_time), seconds_short=float(short_time), reserve_end=float(reserve[hi-1]),
                 reserve_change=float(reserve[hi-1] - (reserve[lo-1] if lo else 0.)))
        measured_exposure = np.sum(abs_exposure[s] * clock.seconds[s]) / total_time
        within(measured_exposure - core["exposure"], 2e-10, "esposizione GOLD")
        for name, these in (("entry", all_entries), ("short_entry", short_entries)):
            selected = these[(these>=lo) & (these<hi)]
            r[name + "_count"] = len(selected)
            r[name + "_max"] = float(abs_exposure[selected].max()) if len(selected) else None
            r[name + "_mean"] = float(abs_exposure[selected].mean()) if len(selected) else None
        r.update(peak_observed=float(abs_exposure[s].max()), peak_short_observed=float(np.maximum(-signed[s], 0).max()),
                 short_exposure_mean=float(np.sum(np.maximum(-signed[s], 0) * clock.seconds[s]) / total_time),
                 short_exposure_conditional=float(np.sum(np.maximum(-signed[s], 0) * clock.seconds[s]) / short_time) if short_time else None,
                 long_oz_mean=float(np.sum(np.maximum(qty[s], 0) * clock.seconds[s]) / total_time),
                 short_oz_mean=float(np.sum(np.maximum(-qty[s], 0) * clock.seconds[s]) / total_time))
        over = (-signed[s] > cap + 1e-9) & held_short[s]
        r["share_short_seconds_above_target_cap"] = float(clock.seconds[s][over].sum()/short_time) if short_time else None
        trade_slice = slice(np.searchsorted(idx, lo), np.searchsorted(idx, hi))
        r["trading_cost_short"] = {k: float(values[trade_slice].sum()) for k, values in short_cost.items()}
        r["trading_cost_long"] = {k: float(core["costs"][k] - r["trading_cost_short"][k]) for k in TRADING_COSTS}
        for side in SIDES:
            factors = (raw_pnl[side][s], feasible_pnl[side][s] - raw_pnl[side][s],
                       actual_pnl[side][s] - feasible_pnl[side][s])
            for kind, factor in zip(KINDS, factors, strict=True):
                r[kind + "_" + side] = float(factor.sum())
            r["gross_" + side] = float(actual_pnl[side][s].sum())
            r["funding_" + side] = float(accrued[side][s].sum())
        residuals = [r["gross_long"] + r["gross_short"] - core["gross_market_pnl"],
                     r["funding_long"] + r["funding_short"] - core["costs"]["funding"],
                     r["reserve_change"] - core["liquidation_reserve" if full else "liquidation_reserve_change"],
                     r["nav"] - core["final" if full else "end_nav"]]
        if full:
            residuals += [r["cash"] - core["residual_cash"]]
            within((r["entry_max"] or 0.) - core["peak_entry_exposure"], 2e-10, "leva di ingresso")
        err = max(err, *map(abs, residuals))
        return r
    output = {"total": period(0, n, archived["summary"], True)}
    for y, lo, hi in zip(clock.years, clock.starts[:-1], clock.starts[1:], strict=True):
        output[str(y)] = period(lo, hi, archived["annual"][str(y)], False)
    within(err, 1e-5, "NAV/eseguiti/P&L/riserva/cassa")
    return output, err


def paired(a, b):
    def delta(k):
        return a[k] - b[k]
    components = {f"{kind}_{side}": delta(f"{kind}_{side}") for side in SIDES for kind in KINDS}
    components.update({f"net_{k}": b["costs"][k] - a["costs"][k] for k in TRADING_COSTS})
    components.update(net_funding_long=-delta("funding_long"), net_funding_short=-delta("funding_short"),
                      net_reserve=-delta("reserve_change"), cash_interest=0.)
    err = sum(components.values()) - delta("profit")
    within(err, 2e-5, "Contributi ai profitti della coppia")
    by_side = {}
    for side in SIDES:
        costs = {k: b["trading_cost_" + side][k] - a["trading_cost_" + side][k] for k in TRADING_COSTS}
        by_side[side] = dict(trading_cost_contributions=costs, funding=-delta("funding_" + side),
                             gross=delta("gross_" + side),
                             net=delta("gross_" + side) + sum(costs.values()) - delta("funding_" + side))
    within(sum(v["net"] for v in by_side.values()) + components["net_reserve"] - delta("profit"), 2e-5, "P&L per lato")
    return dict(delta_twr_pp=100*delta("twr"), delta_dd_pp=100*delta("drawdown"),
                delta_nav=delta("nav"), delta_profit=delta("profit"),
                delta_gross_short=delta("gross_short"), delta_gross_long=delta("gross_long"),
                delta_long_oz_mean=delta("long_oz_mean"), delta_short_oz_mean=delta("short_oz_mean"),
                delta_cash_end=delta("cash"), delta_exposure_pp=100*delta("exposure"),
                delta_turnover=delta("turnover"), delta_fills=delta("fills"),
                components_usd=components, by_side_usd=by_side, residual_usd=float(err))


def readable_tables(out, accounts, comparisons, audit):
    annual = ["# Confronti annuali LF/LS e limiti di esposizione corta", "",
              "Le celle mostrano la differenza tra i TWR delle due strategie in punti percentuali, "
              "con segno candidato meno riferimento. I due anni estremi sono parziali. Δ NAV indica "
              "il divario finale in USD. Le annualità complete richieste vanno dal 2011 al 2025.", ""]
    for tag in TAGS:
        annual += ["## " + tag, "", "| Candidato | Riferimento | Δ NAV USD | " +
                   " | ".join(str(y) + ("*" if y in (2010, 2026) else "") for y in range(2010, 2027)) + " |",
                   "|---|---|" + "---:|"*18]
        for row in comparisons:
            if row["scenario"] == tag:
                annual.append(f"| {row['candidate']} | {row['reference']} | {row['delta_nav']:+.2f} | " +
                              " | ".join(f"{v:+.2f}" for v in row["annual_twr_delta_pp"].values()) + " |")
        annual += [""]
    (out/"annualita.md").write_text("\n".join(annual))
    weights = ["# Esposizione corta nel caso base con 500 USD mensili", "",
               "Pesi assoluti sulla posizione corta, espressi in percentuale del NAV liquidabile. "
               "Le entrate includono gli incrementi di esposizione. Il tempo sopra cap è espresso "
               "come percentuale del tempo con posizione corta. I picchi osservati utilizzano i "
               "mark previsti dal motore. Tutti gli scenari sono disponibili nel registro dei conti.", "",
               "| Configurazione | Cap richiesto | Ingresso medio | Ingresso massimo | Media sul tempo totale | "
               "Media mentre short | Picco osservato | Tempo short sopra cap |",
               "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for alias in sorted(accounts):
        if alias.endswith("-LF"):
            continue
        row = accounts[alias]["base-500"]["total"]
        fields = [audit[alias]["requested_short_cap"]] + [row[k] for k in
                  ("short_entry_mean", "short_entry_max", "short_exposure_mean", "short_exposure_conditional",
                   "peak_short_observed", "share_short_seconds_above_target_cap")]
        weights.append("| " + alias + " | " + " | ".join("—" if v is None else f"{100*v:.2f}" for v in fields) + " |")
    (out/"esposizione.md").write_text("\n".join(weights)+"\n")


def main(root, out):
    out.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect((root/"queue.sqlite3").resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT p.alias,p.job,p.version,p.config FROM proposals p JOIN jobs j ON j.id=p.job
            WHERE p.tranche BETWEEN 23 AND 26 AND j.artifact IS NOT NULL ORDER BY p.alias""").fetchall()
    if len(rows) != 32 or len({r[2] for r in rows}) != 1:
        raise ValueError("Servono i 32 job della release comune")
    version = rows[0][2]
    release = root/"versions"/version
    freeze = json.loads((release/"freeze.json").read_text())
    for path, sha in freeze["inputs"].items():
        if digest(Path(path)) != sha:
            raise ValueError("Input con impronta diversa dal congelamento")
    runner, engine = checked_package(release, freeze)
    with np.load(freeze["grid"], allow_pickle=False) as f:
        use = f["time"] >= freeze["warmup_epoch"]
        bars = {k: f[k][use] for k in f.files}
    plan = engine.prepare(bars, freeze["start"], freeze["end"])
    clock = Timeline(plan)
    accounts, audit, pairs, max_account = {}, {}, [], 0.
    target_digests, flow_digests = {}, {}
    for alias, job, _, raw_cfg in rows:
        cfg = json.loads(raw_cfg)
        fol = root/"jobs"/job
        res = json.loads((fol/"result.json").read_text())
        if (res["config"], res["id"], res["source_release"]) != (alias, job, version):
            raise ValueError("Identità divergente")
        signals = runner.build_orders(bars, cfg)
        signal_sha = hashlib.sha256(runner.json_bytes(sorted(signals.items()))).hexdigest()
        if signal_sha != res["signal_digest"]:
            raise ValueError("Divergenza calendario richieste " + alias)
        target_digests[alias] = {cap: hashlib.sha256(runner.json_bytes(sorted(
            (k, dict(v, target=max(v["target"], -cap) + 0.)) for k, v in signals.items()))).hexdigest()
            for cap in (0., .25, .5, 1.)}
        scheduled, rejected = engine._assign_orders(plan, signals)
        accounts[alias] = {}
        audit[alias] = dict(job=job, release=version, parameters=cfg["params"], signals_sha256=signal_sha,
                            result_sha256=digest(fol/"result.json"), requested_short_cap=max([-s["target"] for s in signals.values()] + [0.]),
                            tranche=cfg["research_batch"], ledgers={})
        for tag in TAGS:
            raw_file = fol/(tag + ".json.gz")
            ledger = json.loads(gzip.decompress(raw_file.read_bytes()))["strategy"]
            flow_digests[alias, tag] = hashlib.sha256(json_raw([v[:2] for v in ledger["flows"]])).hexdigest()
            sc = res["scenarios"][tag]
            if rejected != sc["strategy"]["summary"]["rejections"]:
                raise ValueError("Conteggio richieste divergente")
            report, err = account(clock, scheduled, ledger, sc["strategy"], engine.SCENARIOS[sc["scenario"]], engine.INITIAL)
            max_account = max(max_account, err)
            for key, vals in report.items():
                pac = sc["pac"]["summary"] if key == "total" else sc["pac"]["annual"][key]
                vals.update(pac_nav=pac.get("final", pac.get("end_nav")), pac_twr=pac["twr"], pac_dd=pac["drawdown"])
            accounts[alias][tag] = report
            audit[alias]["ledgers"][tag] = digest(raw_file)
        if cfg["direction"] == "LS":
            parent = cfg["paired_control"]
            if cfg["research_batch"] < 25:
                pairs.append((alias, parent, "LS_meno_LF"))
            else:
                pairs.append((alias, parent, "cap_meno_LS"))
                lf_num = int(parent.split("-")[1]) - 1
                pairs.append((alias, f"{parent[:4]}-{lf_num:02d}-LF", "cap_meno_LF"))
    contrasts = []
    for candidate, reference, test in pairs:
        richer, clipped = (candidate, reference) if reference.endswith("LF") else (reference, candidate)
        reduced = audit[clipped]["requested_short_cap"]
        if target_digests[clipped][1.] != target_digests[richer][reduced]:
            raise ValueError(f"Una coppia non condivide il calendario, le scadenze o i target previsti: {candidate}, {reference}.")
        for tag in TAGS:
            if flow_digests[candidate, tag] != flow_digests[reference, tag]:
                raise ValueError("Versamenti diversi nella coppia")
            left, right = accounts[candidate][tag], accounts[reference][tag]
            periods = {k: paired(v, right[k]) for k, v in left.items()}
            within(sum(s["delta_profit"] for k,s in periods.items() if k != "total") - periods["total"]["delta_nav"], 2e-5, "ponte tra annualità")
            contrasts.append(dict(candidate=candidate, reference=reference, test=test, scenario=tag, periods=periods))
    short = [dict(candidate=c["candidate"], reference=c["reference"], test=c["test"], scenario=c["scenario"],
                  **c["periods"]["total"],
                  annual_twr_delta_pp={y: round(s["delta_twr_pp"], 6) for y,s in c["periods"].items() if y != "total"})
             for c in contrasts]
    save(out/"conti.json.gz", accounts)
    save(out/"contributi-annuali.json.gz", contrasts)
    save(out/"confronti.json", short)
    max_paired = max(abs(v["residual_usd"]) for c in contrasts for v in c["periods"].values())
    readable_tables(out, accounts, short, audit)
    metadata = dict(program_sha256=digest(Path(__file__)), release=version, source_data_sha256=freeze["inputs"][freeze["grid"]],
                    start=freeze["start"], end=freeze["end"], annual_required=freeze["full_years"], jobs=audit,
                    pairs=dict(Counter(tag for _,_,tag in pairs)), cases=len(contrasts), max_account_error_usd=max_account,
                    max_paired_error_usd=max_paired, outputs={f:digest(out/f) for f in ("conti.json.gz","contributi-annuali.json.gz","confronti.json","annualita.md","esposizione.md")})
    save(out/"manifest.json", metadata)
    print(len(rows), len(contrasts), max_account, max_paired, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.root, args.output)
