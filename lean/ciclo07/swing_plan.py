from datetime import datetime,timezone
import json
from pathlib import Path
from .swing_data import OUT,source_receipts,digest,dividends
from .swing_rules import RULES,PARENT


def main():
    fn=OUT/'prereg.json'
    if fn.exists():raise FileExistsError(fn)
    doc=dict(id='SWING-01',created=datetime.now(timezone.utc).isoformat(),base_commit='d54378f212315b6c50ee4b02ddfd456e47d4417d',data=source_receipts(),
        rules_sha=digest(Path(__file__).with_name('swing_rules.py')),product_rules={a:dividends(a)[1] for a in ('QQQ','SPY','VT','GOLD_ETC')},
        periods=[['2020-01-01','2025-12-31'],['2017-01-01','2026-09-30']],initial=[1000,5000,10000,25000],monthly=[0,500],tariff=['base','stress'],cap=[.001,.0025,.01],reference_cap=.0025,
        assets={'ETH,BTC':'USD spot Kraken M1 actual transactions. Signals D1 and H4 aggregated from same minute archive, correct UTC. Risk withdrawal reserve at every mark; no borrowing or futures.',
                'QQQ,SPY,VT':'Daily US-listed ETF, whole shares, unadjusted OHLC, actual ex-date receivables and payable cash. QQQ & SPY use issuer schedules, VT matches Yahoo with two payment histories and missing 2021 event filled from DividendHistory. No share splits across evaluation interval.',
                'GOLD_ETC':'Xetra-Gold 4GLD.DE on XETRA quoted EUR, whole notes (1g gold per note). Prior available ECB fixing for USD-in-EUR at buying/selling, today fixing for end-of-day NAV; no claim of executable FX quotes. Apply 0.36% annual custody on invested asset; separately accumulate/pay liability, forced sale if cash insufficient. USD idle earns zero.'},
        signals={'PAC':'Always long, fresh wallet.', 'EMA16':'EMA16>EMA64, recursive first-price seed, warm64 native bars.', 'BR40':'Long close > previous 40 highs; exit close < previous 20 lows.', 'RETEST5':'After close > prior high40 record its threshold, allow next five completed bars to retest with low <= level, close >= level. Enter after that close; exit when close < prior20 lows. No rearming while valid setup is waiting; replace only after expiry. Causal anti-chasing entry.',
                 'PULL1':'EMA bull plus a one-bar negative log move >1 prior 20-return SD in magnitude; hold to loss of EMA trend.',
                 'MR60':'60-bar trailing log-price mean and sample SD; buy below -1 SD, sell at mean. Long-only; stationary mean not presumed.',
                 'BLEND':'Arithmetic mean of EMA16 and BR40 weights, check both parents.', 'MOM12':'Long if current close > last close at or before same calendar time one year ago. Feb 29 maps to Feb 28. Includes calendar lookback warmup.',
                 'PACVOL,EMAVOL':'Long target min(1, .25 / past annualized realized volatility); estimates use last 20 daily bars or 120 H4, sample log-return SD; target reset first observed bar of each Monday-based week. PACVOL tests pure sizing, EMAVOL multiplies by EMA16. Never lever.',
                 'EMA2S':'Frozen EMA16/64 two close confirmations and 126-native-observation past return strength multiplier 1/.5/.25 above 10%, between +/-10%, below -10% (ETH D1 reference; transfer elsewhere).'},
        parents=PARENT,ids=RULES,chronology='Full-year/128-bar warmup available before starts. Crypto target from just-completed bar enters next slot at >= minute after prior close. Child proposal bounded by last closed contiguous M1 volume, fill may only shrink against realized volume, and attendance/quantity/fees apply. Base close of eligible M1; stress adverse high for buy, low for sell; no bid/ask certification. ETF prior-session signal executed next observed open. Long/cash only. Subscriptions at 1st of each new calendar month, excluding opening date. No forced round-trip at end, reserve liquidation costs. Daily NAV in USD and unitized flow-adjusted risk.',
        economic_sources={'Carver':'Advanced Futures Trading Strategies, strategy 9 Multiple trend following rules averages forecasts; strategy 21 Breakout normalizes range position. We use two binary long/cash signal weights, previous native extremes and a five-bar retest. Strategy 4 Position sizing: volatility-scaled futures exposure adapted as unlevered weekly risk cap.',
                          'Chan':'Algorithmic Trading (2013), ch.3 Example 3.2 pp.71–72, Bollinger band trades on a unit spread, deviations +/-1 to enter, zero to exit; our unhedged 60-bar log-price version tests a temporary dislocation. Ch.6 Interday Momentum Strategies, section Time Series Momentum: compare current versus past market levels; our calendar-year threshold is a fixed transfer.',
                          'hypotheses':'Trend and delayed retest aim to capture sustained moves and avoid temporary spikes; sideways reversals and explosive trends without a retest are failure modes. Mean reversion may benefit bounded markets and fail during persistent losses; sizing may reduce drawdown while sacrificing recoveries.'},
        selection='No fit. 8 product/timeframe cells x 10 named active or sizing rules plus 8 own-passive controls; previously tested rules reused, new venue/size/cap tests do not create independent evidence. Two previously examined starts. Rank within fixed dates against own passive, matched parents, VT, cost and drawdown. Cumulative multiple-test review delegated to coordinator.',
        fees={'crypto':'40bp fee+10bp execution allowance each side base, 80bp+25bp stress, stress also uses adverse minute extreme; current Kraken fee tiers/historical quotes not treated as guaranteed. Conservative minimum .01 ETH/.001 BTC, min order value 0.50 USD and 8 decimals; these minimums exceed official present pair minima .002 ETH/.00006 BTC.',
              'ETF':'Base/stress per side: SPY .02%+$1 / .04%+$2, QQQ and VT .03%+$1 / .06%+$2, Xetra .08%+$4 / .16%+$8 plus additional FX conversion .10%/.25%; mark reserves also deducted. No personal taxes. ETF fees are all-in model, spread is not separately observed.'},
        budget='Up to 3 CPU, two crypto workers and one ETF worker, local-only simulation, no live orders. Full scenarios on primary 2020-25. Full extended account matrix when feasible; all negative/truncated/failed recorded. Raw bars stay private.')
    fn.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':main()
