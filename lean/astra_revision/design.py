"""Protocol for the fixed Astra controls, before calculation."""

import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path.home() / ".local/share/quant-monitor"
DATA = (
    ROOT
    / "multiasset/data-versions/3386c7aae4423a8ade2abb0ae9af8897d8a9eb04282198e0f409592ad282ea85"
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(p, x):
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile("w", dir=p.parent, encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(
                x,
                f,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
                default=lambda y: y.item(),
            )
            f.write("\n")
            f.flush()
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)


def freeze(file, payload):
    if file.exists():
        doc = json.loads(file.read_text())
        if doc["protocol"] != payload:
            raise ValueError("Protocollo già fissato con contenuto diverso")
        return
    with file.open("x") as f:
        json.dump(
            dict(utc=datetime.now(timezone.utc).isoformat(), protocol=payload),
            f,
            indent=2,
            ensure_ascii=False,
        )


if __name__ == "__main__":
    import sys

    f = Path(sys.argv[1])
    freeze(
        f,
        dict(
            base_commit="10e6de4da84c87b2a56ddb39e43d116a7955b317",
            batch03="33d0049ee5c2020e9888208280415869d81ed046be7ef078e02ae7ff1a768f1d",
            data={
                a: sha(DATA / (a + ".csv"))
                for a in (
                    "GLOBAL",
                    "GOLD_ETC",
                    "NASDAQ100",
                    "SP500",
                    "BTC",
                    "ETH",
                    "EURUSD",
                )
            },
            rotation="Original monthly relative momentum 364 to 28 calendar days. VT, Xetra-Gold, equal buy-only flows, equal monthly rebalance on first calendar day with next native closing executions and original sale-settlement delay. Four cost/flow profiles; 2023–25 and 2022–25 on common history. Record actual month-end weights, price P&L by asset plus costs including terminal liquidation reserve and deposit reconciliation. Switching effect via separate constant historical mean-weight portfolio, ex-post diagnostic only.",
            second_source="Yahoo Finance historical market closes in native currency (VT distributions explicit, 4GLD.DE and EURUSD=X). Whole units both; unfunded buys wait; round down quantity, conventional cash dividends on ex date as pay dates unavailable, daily FX approximation. Compare same frozen signals and independently recomputed signals. Compare source prices/returns on overlapping days. No intraday quote or actual fill inference.",
            annaly="Base and adverse with 0/500. Compare all vs strict no visible edit: exclude an instruction if ANY duplicate source has an edit, omit edited follow-ups from unedited cohort. Entry validity 1/4/8 hours x holding 6/24/48 hours. Retain original sizing, update clock and market costs. Thirds integer and whole lots 0.01, alternate allocate early residues. Observe received original and edits prospectively without adding historical rows as live evidence.",
            search="Use new mixed discovery book controls with a single rule per source and existing prospective selections frozen. Whole pre-2026 historical search remains exploratory. Test families recorded before the P&L. Count all controls/variants separately from independent discoveries.",
        ),
    )
