"""Freeze new event-level Kraken samples and rules, before requesting any of these files."""
from datetime import date,datetime,timezone
from pathlib import Path
import json,subprocess
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-09/KRAKEN'
PRIVATE=Path.home()/'.local/share/quant-monitor/ciclo09/kraken'
DAYS=[date(2026,m,1) for m in range(3,12)]
ASSETS=('BTC','ETH')
RULES=('PAC','PULL60','FADE15','IMB1')
def digest(p):
    from hashlib import file_digest
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()
def url(asset,day):
    ticker='XBT-USD' if asset=='BTC' else 'ETH-USD'
    return f'https://datasets.tardis.dev/v1/kraken/quotes/{day:%Y/%m/%d}/{ticker}.csv.gz'
def register():
    p=OUT/'protocollo.json'
    if p.exists():raise ValueError('Already registered')
    old=ROOT/'risultati/CICLO-08/CRYPTO/protocollo.json'
    rules=json.loads(old.read_text())['rules']
    assert not set(str(d) for d in DAYS)&{'2026-02-01'}
    books=Path.home()/'Documents';book=next(books.glob('*Algorithmic Trading_ Winning Strategies*'))
    spec=dict(id='KRAKEN-09-QUOTE',utc=datetime.now(timezone.utc).isoformat(),head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        freeze='Written before fetching new target files. Historical recordings independently unavailable to C08 sample selection, observed later by researcher, not prospective.',
        requested=[dict(asset=a,day=str(d),url=url(a,d)) for d in DAYS for a in ASSETS],chronological_groups={'early':'March, April, May, June 2026','late':'July, August, September, October, November 2026'},
        universe='Kraken native BTC/USD and ETH/USD spot ONLY; local collector message timestamps, bid/ask and quoted sizes. Two instruments x three active rules; baselines PAC and USD cash. Simulated wallets reset each first day at 00 UTC. Never carry NAV/risk/30-day volume across missing dates or annualize any of them. Same-venue book independent of earlier Bybit products, not an independent distributor for these same dates.',
        rules={r:rules[r] for r in RULES if r!='PAC'},source={
         'mean_reversion':'Chan, Algorithmic Trading 2013 ch.3, Bollinger Bands pp.70–72, consulted locally. Author compares deviation from moving mean against volatility to trade an approximately stationary spread. C08 adaptation: one spot asset, prior 12 log closing prices, 1.5 SD; previously frozen.',
         'pullback':'Chan ch.6 Time Series Momentum pp.133–135, consulted locally. Past own returns as indication of trend. C08 combines positive previous 6h return with a 1h downward pullback; 3h clock and numbers are project rules. Should suffer in sustained reversals.',
         'orderbook':'Gould & Bonart, Queue Imbalance as a One-Tick-Ahead Price Predictor in a Limit Order Book, abstract, https://arxiv.org/abs/1512.03492 . Original cross-sectional NASDAQ one-tick conditional probability used a fitted logistic function. C08 deterministic 4:1 two-minute imbalance plus upward mid-price, five-minute hold, crypto: transfer with no refitting; stale quotes or cancelations can erase edge.',
         'book_sha':digest(book),'C08_protocol':digest(old),'C08_signal_wallet':digest(ROOT/'lean/ciclo08/crypto_engine.py'),'C08_decoder':digest(ROOT/'lean/ciclo08/crypto_decode.cpp')},
        warmup='Primary exact frozen signal on recorded quote minutes only. Cold start: require 2 fresh M1 for IMB1, 13 complete M15 for FADE15 and 8 consecutive complete H1 (7 prior close indices plus current) for PULL60; every minute at least one observation and final quote <=10s at bar close. No assumed first-8h PULL entries. Sensitivity for PULL only: pre-day previous 8 native Kraken trade H1 closing prices if available from official private M1 archive, use only fully closed hours; substitute only for absent previous-day BBO, never fill intraday missing bars. Compare eligible signal agreement using trade vs BBO closing prices on shared intraday H1. A proxy experiment, not equivalent parent. If unavailable label. Prior-day native trade return for regime plus/minus 1%; lack of observation unknown.',
        wallet='Reuse C08 spot Kraken wallet for strict parent. Own fiat spot with no funding, no USD/USDT conversion. Cash zero interest. Fully allocated buy limited to 10% best displayed offer in base or 2% stress; sell with matching participation on best bid; lag 1/3s first native message within 10s, impact extra 1/4bp per side. No queue priority or resting limit. Round units down to Kraken lot decimals, observable current venue min order qty and notional. Taker fee from own trailing 30-day volume on frozen published schedule; zero prior volume on each reset. Closing at last bid less liquidation costs is a mark, not necessarily an executable full liquidation. No taxes. Capital 100/1000/10000; no external flows.',
        input_gate='Try all 18 named gzip samples without account. Validate expected venue/symbol, order, paired positive bid/ask sizes, gzip CRC and file hash, capture timestamps. Need >=80% of all 1440 UTC minutes on that symbol-day; exclude low coverage from equity metrics and report. Matched BTC/ETH comparison only same-date passing gate. No cherry-picking dates or replacement; any uninterrupted extension requires new pre-registration before acquisition.',
        diagnostics='On each complete qualifying buy signal (including when an actual wallet already invested) score observed midpoint change from permitted first executable quote after lag to same after +5, +90 or +180 min respectively, discarding horizon past day or missing quotes. This is fixed-horizon opportunity, not actual FADE exit. Effective two-sided break-even = ask-side modeled purchase including fee divided by bid-side modeled proceeds inclusive fee, normalized by contemporaneous mids. Freeze this diagnostic under entry-level fee initially; ledger uses actual tiers. Report count, gross mean bp, average break-even bp and net both cohorts. Daily separated accounts: gains/losses, drawdown, marked vs realized, deployed inventory, number fills/round trips/week and consecutive losses within day only, best/worst day summary. No contiguous weekly estimates. Qualify cases only if positive adjusted for cash/passive, costs adverse and both cohorts. Reject trivial nontrading/evidence based on a single observation.',
        budget='Two parser workers, 3 GiB private compressed cap, no raw publication and no new continuous service.')
    p.write_text(json.dumps(spec,indent=2)+'\n')
if __name__=='__main__':register()
