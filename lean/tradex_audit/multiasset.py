"""Research adaptation of Donchian trend rules, frozen jointly for four markets."""

from datetime import date
from pathlib import Path
import json, numpy as np
from lean.multi02.portfolio import public_account, holding_apr, END
from lean.multi02.run import Run, read, compare
from lean.multiasset.engine import simulate
from lean.astra_revision.design import DATA, sha


def signal(prices):
    p = np.asarray(prices)
    w = np.zeros(len(p))
    holding = False
    for i in range(80, len(p)):
        if p[i] > max(p[i - 80 : i]):
            holding = True
        elif p[i] < min(p[i - 40 : i]):
            holding = False
        w[i] = float(holding)
    return w


def main():
    out = Path("risultati/TRADEX-02")
    proto = read(out / "protocollo.json")
    assert "80" in proto["multiasset"]["design"]
    r = Run(read(out.parent / "MULTI-02/core/prereg.json")["protocol"], DATA)
    results = []
    for a in ("GLOBAL", "GOLD_ETC", "BTC", "EURUSD"):
        s = r.series[a]
        w = signal(s.prices)
        for k in (len(w) // 2, 4 * len(w) // 5):
            assert np.array_equal(w[:k], signal(s.prices[:k]))
        for tariff in ("base", "stress"):
            for monthly in (0, 500):
                start = date(2023, 1, 1)
                acct = public_account(
                    simulate(
                        s,
                        w,
                        start,
                        END,
                        r.protocol["fees"][tariff][a],
                        10000,
                        monthly,
                        holding_apr=holding_apr(r.protocol, a, tariff),
                    ),
                    start,
                    END,
                    monthly,
                )
                own = r.market.passive((a,), (1,), start, END, tariff, monthly)
                glob = r.market.passive(("GLOBAL",), (1,), start, END, tariff, monthly)
                results.append(
                    dict(
                        asset=a,
                        tariff=tariff,
                        monthly=monthly,
                        **compare(acct, own, glob, None),
                    )
                )
    (out / "multiasset.json").write_text(
        json.dumps(
            dict(
                protocol_sha256=sha(out / "protocollo.json"),
                data_manifest_sha256=sha(DATA / "manifest.json"),
                results=results,
            ),
            indent=2,
        )
        + "\n"
    )
    for x in results:
        if x["tariff"] == "base" and x["monthly"] == 500:
            print(x["asset"], x["delta_usd"])


if __name__ == "__main__":
    main()
