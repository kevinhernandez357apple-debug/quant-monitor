"""Preregistration of the first mixed MULTI-02 cycle, without reading returns."""
import argparse
import json
from pathlib import Path
from lean.multiasset import design as original

DATA = original.OUT / "data-snapshot"
OUT = DATA.parent.parent / "campaign-02" / "core"
ASSETS = original.ASSETS
UNIVERSES = {
    "equities": ["GLOBAL","SP500","NASDAQ100"],
    "equity_crypto": ["GLOBAL","BTC","ETH"],
    "equity_gold": ["GLOBAL","GOLD_ETC"],
    "broad": ["GLOBAL","SP500","NASDAQ100","GOLD_ETC","BTC","ETH"],
}
SOURCES = {
    "trend": {"reference":"Carver, Advanced Futures Trading Strategies (2023), strategy five",
              "original":"Slow long-only filter following a positive trend.",
              "adaptation":"EMA 16/64 or SMA 20/100 of native closes, next native close. No leverage. SMA change is a control, not a novel family."},
    "confirmation":{"reference":"Carver (2023), strategy five; MULTI-01/prereg/after-007.json",
              "original":"Long-only trend filtering; MULTI-01 added confirmation to limit churn.",
              "adaptation":"ETH 16/64 needs three consecutive native signals to accept a new state. Exact parent kept."},
    "risk":{"reference":"Moreira and Muir, Volatility Managed Portfolios, section 2 'Volatility Managed Factors', https://www.nber.org/papers/w22208",
            "original":"Rescale risk by inverse lagged realized variance.",
            "adaptation":"Use fixed 100%, a fixed 65% cap, or a 15% annual risk budget on 63 native past log returns, inverse standard deviation, capped at 100%, five discrete steps. Direction identical in all three. Native annualizers 365.25 crypto, 252 otherwise."},
    "reversal":{"reference":"Chan, Algorithmic Trading (2013), chapter 3 Implementing Mean Reversion Strategies; Carver (2023), strategy twenty-six",
                "original":"Enter on sizeable deviations from a moving reference and exit on normalization.",
                "adaptation":"Long-only daily close below previous 20-observation mean minus 1.75 sample SD; exit at mean. Native next-close entry and exit, no short."},
    "rotation":{"reference":"Asness, Moskowitz & Pedersen, Value and Momentum Everywhere (2013), section I.B Momentum Measures, https://w4.stern.nyu.edu/facdir/lpederse/papers/ValMomEverywhere.pdf",
                "original":"Cross-sectional ranking by trailing 12-month return, skipping the last month.",
                "adaptation":"Rank real investable lines on last common information as of 28 and 364 calendar days before month start; hold the top half (ceiling) in equal weights, tie broken by identifier. No short."},
    "invvol":{"reference":"Carver (2023), strategies four/five; Moreira & Muir, section 2",
              "original":"Equalization of instrument risk and scaling exposure with lagged realized risk.",
              "adaptation":"Inverse volatility of 26 completed weekly log returns, same week endpoints across clocks, normalized sum one, volatility floor 1% annualized. No covariance claimed."},
    "combination":{"reference":"Carver (2023), strategy nine Multiple trend following rules; Asness et al. section I.B",
              "original":"Combine trend signals or rank by past performance.",
              "adaptation":"Top half by relative 12-to-1 momentum, invest selected risk sleeves only if last price exceeds native SMA100. Normalize inverse vol across selected names before applying trend gates; closed sleeves held in cash."},
    "cross_reversal":{"reference":"Chan (2013), chapters 3 and 4 (Mean Reversion of Stocks and ETFs), cross-sectional mean reversion",
               "original":"Allocate on relative short-horizon price weakness with attention to transaction costs.",
               "adaptation":"Monthly buy lower half of trailing 28-calendar-day performers only when their return is negative; equal sleeves, remainder cash; common-account execution."}
}


def configs():
    single = []
    for asset in ("ETH","BTC","NASDAQ100","SP500","GOLD_ETC"):
        for confirm in ((1,3) if asset=="ETH" else (1,)):
            for risk in ("fixed","cap","vol"):
                cid=f"{asset}-ema-c{confirm}-{risk}"
                single.append(dict(id=cid,kind="single",assets=[asset],method="ema_cross",params={"fast":16,"slow":64},
                                   risk=risk,confirm=confirm,sources=["trend","risk"]+(["confirmation"] if confirm==3 else []),
                                   parent=f"{asset}-ema-c{confirm}-fixed" if risk!="fixed" else ("M15-turnover-ETH-ema_cross-1" if confirm==3 else f"{asset}-ema_cross-1"),
                                   category="paired risk variant" if risk!="fixed" else "replication/control"))
    for method,par,source,category in (("sma",dict(fast=20,slow=100),"trend","moving average control"),
                                      ("reversion",dict(window=20,sigma=1.75),"reversal","mean-reversion variant")):
        for asset in ASSETS:
            single.append(dict(id=f"{asset}-{method}-02",kind="single",assets=[asset],method=method,params=par,
                              risk="fixed",confirm=1,sources=[source],parent=f"MULTI-01/{asset}-{method}-2",category=category))
    multi = []
    for i,method in enumerate(("rotation","invvol","combination","cross_reversal")):
        for u,assets in UNIVERSES.items():
            multi.append(dict(id=f"{u}-{method}",kind="basket",assets=assets,method=method,params={"interval_months":1},
                              sources=[method],category="new pooled-capital family" if u=="equities" else "universe replication",
                              parent=f"{u}-equal-contribution-basket"))
    result=[]
    for b in range(4):
        subset = single[b::4] + [multi[i*4+(i+b)%4] for i in range(4)]
        for c in subset:
            result.append(dict(c,batch=b+1))
    assert len(result)==len({c["id"] for c in result})==48
    return result


def protocol():
    old=original.read_design(original.OUT / "prereg/effective-96-v2.json")["protocol"]
    return {
        "study":"MULTI-02", "sources":SOURCES,"fees":old["fees"],"holding_cost_apr":old["holding_cost_apr"],
        "fx_long_daily_drag_apr":old["fx_long_daily_drag_apr"],"flow_usd":[0,500],"initial_usd":10000,
        "cost_labels":["base","stress"],"fixed_passive_basket":{"GLOBAL":0.5,"SP500":0.3,"NASDAQ100":0.2},
        "benchmarks":"Single asset PAC or equal recurring USD contributions across investable portfolio sleeves; global VT PAC; fixed equity basket with no sales. Same initial capital and external flows. For native years before comparable benchmarks, emit missing benchmarks explicitly.",
        "windows":"Common restarted Jan 2023-Dec 2025. Development 2019-22 or 2022 for ETC. Extended matched from first full calendar year with native warm-up 252 closes and sufficient data for all benchmark lines and 364 calendar days for portfolio signals; optionally separate pre-2019 restarted to Dec 2018. Native-only history from first usable full year even before VT inception. Expanded histories are exploratory, include previously observed years.",
        "causality":"Single assets reuse MULTI-01 next native close. Monthly portfolios form targets at prior end of calendar month, before today's marks. Weights use prior history, weekly as-of marks for vol. Sell lagged quantities first at next own native marks. Once all sale proceeds are known, buy with fixed budgets from next calendar day. With no sales use already available cash. No purchase can use later same-day sale proceeds. Rebalance quarterly only in follow-ups.",
        "account":"Fractional holdings, unlevered USD bank; first calendar day of every month from month two credits all accounts, cash pays zero. Fixed per-order and proportional fees on both sides, prorated annual custody 4GLD and adverse EUR drag. Every daily liquidation NAV includes estimated exit cost. ETFs total return and cryptocurrency reference daily marks are proxies.",
        "metric":"Annual and annualized TWR plus terminal NAV and dated XIRR (ACT/365, deposit start of day, final liquidation close; end-exclusive next midnight). Positive terminal excess over own and global PAC, positive annual TWR excess every complete year, daily unitized DD <=35%. Third fixed-basket excess reported separately.",
        "continuation":"After each initial tranche rank its four pooled rules by train base-500 absolute execution fees; choose the largest, tie by id. Preregister and run its quarterly version as a new paired friction hypothesis. Continue that direction only if both train tariffs cut fees >=20%, keep annualized TWR within 1 pp and DD within +3 pp vs parent, at 500. Select no future test window. All prior viewed history remains exploratory.",
        "data_version":"Frozen MULTI-01 seven-asset daily SHA-256 on read. End date 2025-12-31 for core; no prospective observations are consumed. Pre-2019 economic evaluation capital resets, no leverage, pre-selected surviving lines.",
    }


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,default=OUT)
    a=p.parse_args();d=original.freeze(a.out/"prereg.json",configs(),protocol());print(d["registered_utc"],d["sha256"],len(d["configs"]))
