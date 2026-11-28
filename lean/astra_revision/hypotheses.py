"""Freeze discovery hypotheses before seeing trading results."""

from pathlib import Path
import sys
from .design import freeze, sha, ROOT


def create(out):
    tv = ROOT / "tradingview-revision"
    source = next((tv / "sources").glob("ETH_Swing*"))
    kr = ROOT / "multiasset/eth-kraken-02/ETHUSD_1440.csv"
    if not (tv / "eth-spec.json").is_file():
        raise FileNotFoundError("Historical private preregistration required")
    freeze(
        out / "ipotesi.json",
        dict(
            common="One parameterization per hypothesis. USD 10000, 0/500 monthly, frozen base/stress, no leverage. Prior native close drives next native close at earliest. Full matched period Jan 2022–Dec 2025 and Jan 2023–Dec 2025. Historical exploratory only. Compare native PAC & VT, TWR/CAGR, years, fees, carry, exposure, DD. No best-variant selection.",
            studies=[
                dict(
                    id="H52-SP",
                    asset="SP500",
                    source="https://www.bauer.uh.edu/tgeorge/papers/gh4-paper.pdf",
                    original="Rank individual stocks by proximity to 52-week high",
                    adaptation="Single ETF long at >=95% of maximum of last 252 native closes, cash otherwise, trade target transitions",
                    reason="Anchoring to past highs may induce continuation",
                ),
                dict(
                    id="HVR-GOLD",
                    asset="GOLD_ETC",
                    source="Ernest Chan, Algorithmic Trading (2013), Mean Reversion of Currencies and Futures; variance ratio as statistical diagnostic",
                    original="Distinguish serial dependence and mean reversion using variance ratios",
                    adaptation="Regime from 63 one-day log returns. If variance of 62 overlapping two-day sums / (2 times daily variance) < 1 and latest five-day log return negative, long; cash otherwise. No fitted parameters.",
                    reason="Transitory dislocations may reverse in an antipersistent regime",
                ),
                dict(
                    id="HVR-FX",
                    asset="EURUSD",
                    source="Same Chan diagnostic as HVR-GOLD",
                    adaptation="Same prescribed rule on EUR/USD long-only spot proxy with original daily financing; same family",
                    reason="Test whether short-horizon bounce transfers to currency market",
                ),
                dict(
                    id="H52-BTC",
                    asset="BTC",
                    source="Same George & Hwang anchor",
                    adaptation="Same .95 threshold but last 365 native daily closes; USD spot long/cash",
                    reason="Test transfer to continuous-market BTC; same family",
                ),
                dict(
                    id="TV-ETH",
                    asset="ETH",
                    source_file_sha256=sha(source),
                    private_spec_sha256=sha(tv / "eth-spec.json"),
                    venue_data_sha256=sha(kr),
                    stage="Platform parity of existing daily long strategy; no publication of personal rules",
                    no_promotion="Historical development period unknown",
                ),
            ],
            queue_next=dict(
                id="BREADTH-VT",
                source="Breadth/adaptation of trend diversification in Carver, Systematic Trading (2015)",
                rule="Each month use last available closes strictly before first day: hold VT if at least two of VT, SP500, NASDAQ100 exceed own trailing 200-native-close SMA; otherwise USD cash. Execute first native close; same costs/cases/benchmarks; panel correlated; compare with VT own 200-day rule for attribution.",
            ),
        ),
    )


if __name__ == "__main__":
    create(Path(sys.argv[1]))
