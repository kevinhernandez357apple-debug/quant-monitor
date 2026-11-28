"""Browsable, monthly audit and exploratory diagnostics without redistributing market histories."""

import gzip, json, sys
from pathlib import Path
import numpy as np
from .design import save


def package(out):
    raw = json.loads((out / "rotation.json").read_text())
    docs = out / "mesi"
    docs.mkdir(exist_ok=True)
    summary = {}
    illustration = None
    for k, b in raw["cases"].items():
        filename = k.replace("/", "_") + ".json.gz"
        monthly = {a: v["monthly"] for a, v in b.items()}
        (docs / filename).write_bytes(
            gzip.compress(json.dumps(monthly, separators=(",", ":")).encode(), mtime=0)
        )
        row = {a: {x: z for x, z in v.items() if x != "monthly"} for a, v in b.items()}
        b0 = b["rotation"]["account"]["end_nav"]
        diagnostics = {
            a: b0 - v["account"]["end_nav"] for a, v in b.items() if a != "rotation"
        }
        summary[k] = dict(
            books=row, delta_rotation_usd=diagnostics, monthly="mesi/" + filename
        )
        if k == "2023/frozen/base-500":
            illustration = monthly
    save(
        out / "rotazione-sintesi.json",
        dict(source=raw["source"], source_overlap=raw["source_overlap"], cases=summary),
    )
    lines = [
        "# Pesi effettivi e attribuzione mensile della rotazione",
        "",
        "Caso base con 500 USD al mese, 2023–2025. Pesi a fine mese sul patrimonio lordo. P&L di prezzo cumulato in USD. La tabella usa i dati congelati. Gli altri 23 scenari comprendono le sei serie mensili complete in [mesi](mesi/).",
        "",
        "| Mese | VT | Oro | Liquidità | NAV USD | P&L VT | P&L oro |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for d, v in illustration["rotation"].items():
        lines.append(
            f"| {d[:7]} | {v['weights'][0]:.1%} | {v['weights'][1]:.1%} | {v['cash_weight']:.1%} | {v['nav']:.2f} | {v['asset_pnl'][0]:.2f} | {v['asset_pnl'][1]:.2f} |"
        )
    (out / "pesi.md").write_text("\n".join(lines) + "\n")

    def returns(rows):
        old = 10000.0
        contrib = 0.0
        out = []
        for v in rows.values():
            flow = v["deposit_to_date"] - contrib
            out.append(np.log(v["nav"] / (old + flow)))
            old = v["nav"]
            contrib = v["deposit_to_date"]
        return np.asarray(out)

    audits = []
    rng = np.random.default_rng(1483)
    for other in ("flows50", "gold", "matched_weight"):
        diff = returns(illustration["rotation"]) - returns(illustration[other])
        n = len(diff)
        for length in (6, 12):
            blocks = rng.integers(0, n, (10000, (n + length - 1) // length))
            idx = ((blocks[:, :, None] + np.arange(length)) % n).reshape(10000, -1)[
                :, :n
            ]
            means = diff[idx].mean(1)
            p = (1 + sum(means - diff.mean() >= diff.mean())) / (len(means) + 1)
            audits.append(
                dict(
                    benchmark=other,
                    block_months=length,
                    n_months=n,
                    mean_monthly_log_excess=float(diff.mean()),
                    one_sided_centered_p=float(p),
                    bonferroni_min_525=min(1.0, float(p) * 525),
                )
            )
    save(
        out / "inferenza.json",
        dict(
            type="Diagnostic chosen after seeing outcomes. Circular block bootstrap centered on null; small n, repeated periods, no unobserved test data.",
            count="347 GOLD + 118 MULTI-01 + 52 MULTI-02 + one previous scheduled research + 7 current runs including SMA and ETH = 525 counted configurations. Sensitivities, candidate adaptive screening, and unknown private trials add multiplicity.",
            tests=audits,
        ),
    )


if __name__ == "__main__":
    package(Path(sys.argv[1]))
