"""Freeze rule definitions, evidence, source fingerprints and execution conventions."""
from datetime import datetime,timezone
from pathlib import Path
import json
from lean.multi03.core import file_for
from lean.swing05.inputs import digest,load_market,STORE
from lean.multi04.independent_qqq import instruments
from lean.audit05.venues import bitstamp
from lean.ciclo06.swing_signals import PARENTS

OUT=Path(__file__).resolve().parents[2]/'risultati/CICLO-06/swing'


def inputs():
    bars,_,metadata=instruments()
    hashes={'QQQ': metadata['inputs'], 'SPY': digest(STORE/'multi03/source-blobs/etf-SPY-yahoo.raw'),
            'VT':digest(file_for('GLOBAL'))}
    for a in ('ETH','BTC'):
        hashes['Kraken/'+a]=load_market(a,'D1')[1]
        _,evidence=bitstamp(a)
        hashes['Bitstamp/'+a]=evidence['files']
    return hashes


def main():
    p=OUT/'protocollo.json'
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(dict(id='SWING-06',parent='d3cae13126918d859d894b14dc41bf3465f6fffb',
        registered=datetime.now(timezone.utc).isoformat(),files=inputs(),rules_sha=digest(Path(__file__).with_name('swing_signals.py')),
        families={
            'BLEND':'At each daily close, arithmetic mean of binary EMA16/64 (first-price EMA seed, warm 64) and stateful prior-high40/prior-low20 breakout (strict above/below, warm 41). Parents are the two independent rules.',
            'AGREE':'Logical intersection of the two binary signals, compared to BLEND. Tests confirmation at cost of later participation.',
            'MRPEER':'Long when aligned log own/peer ratio z-score falls below -1, exit at 0 or above. 60 synchronous daily closes, including latest, sample SD. Cash otherwise. Peer ETH/BTC reciprocal, QQQ/SPY. No hedge, leverage or claim of cointegration. Expected to fail under sustained relative underperformance.',
            'MROWN':'Exactly same lookback, entries and exits on log price of own asset, matched peer sessions. Isolates substitution of ratio for outright price.',
            'BLEND50':'Half the uncapped weight of the blend. Direct controls EMA50, BREAK50 and constant PAC50. All rebalance at signal changes and external contributions; QQQ reinvests paid dividends. Weights drift between scheduled changes.'},
        parents=PARENTS,product={'ETH/BTC':'USD long/cash spot Kraken and Bitstamp; floors/minimums and pre-trade cap per SWING-05.',
                                'QQQ':'US listed QQQ ETF, whole shares. Signals and fills on unadjusted Yahoo daily prints. Payable issuer distributions included in net equity; USD gross dividends before personal tax. Peer SPY unadjusted close. Post-split evaluation.'},
        chronology='Bars must have 126 or more prior valid closes for regime attribution. QQQ last completed close is eligible next opening print. Crypto uses first print two native indices after decision as in SWING-05. Delay scenario adds one more native bar. First sample outside warmup. No common intrabar path assumed.',
        lookbacks='Rolling three/five-year windows of unit returns link the historical portfolio without restarting; separate fresh starts 2017, 2018, 2020. For 2017 vs 2020 do separate fresh accounts. Foreign exchange and personal taxes excluded, no cash yield. Replayed accounts are historical research.',
        scenarios={'Kraken':{'starts':[2017,2018,2020],'participation':[.01,.0001],'tariffs':['base','stress'],'flows':[0,500]},
                    'Bitstamp':{'starts':[2018,2020],'participation':[.01,.0001],'tariffs':['base','stress'],'flows':[0,500]},
                    'QQQ':{'starts':[2017,2018,2020],'tariffs':['base','stress'],'flows':[0,500]},'end':'2026-09-30','delay':'Base fee, no contributions, 2017 and 2020. No regime forecasts in trade rules.'},
        historical_regime='At start of calendar day use most recent close strictly prior to that day and its change against 126 prior native bars. >10% bull, <-10% bear, else sideways. Compound all portfolio daily factors in each group, return per observed day and annualized conditional (non-contiguous).',
        sources={'Carver2023':'Advanced Futures Trading Strategies, strategy nine Multiple trend following rules and strategy twenty-one on breakout. Combined continuous weighted forecasts across momentum speeds/futures are simplified here to equal, binary long-only EMA and breakout weights. Hysteretic consensus and constant-half controls are our adaptations.',
                 'Chan2013':'Algorithmic Trading, Chapter 3 Implementing Mean Reversion Strategies, example 3.2 pp. 71–72. Chan forms a unit portfolio with a hedge ratio and enters on a Bollinger deviation ±1, exits at the mean. We test only the long asset, fixed log-relative coefficient 1, 60 synchronized observations; means/risks and costs of the original portfolio need not transfer.'},
        review='Primary 2017 and secondary 2020 fixed starts, positive net excess vs own, VT, both parent sleeves; assess both cost tiers, separate validation venue, 35% close DD, full-year wins, bull/bear/sideways, daily and open OHLC DD bounds. Count 3 assets x 5 candidate rules = 15 asset-rule runs, plus 18 controls (PAC, PAC50, EMA16, BREAK40x20, EMA50, BREAK50). 2 candidate families and distinct sizing/consensus variants. Fixed one worker; no unobserved historical holdout. Preserve positives and negatives.',
        cost={'crypto':'0.50% or 1.05% all-in per side including assumed market impact; reserve liquidation fee at each mark. Trade volume prior native bar 1% plus strict 0.01%, retry. AUDIT05 minimum .01 ETH/.001 BTC, 8 decimals. Spread top, volume at first price and actual tiers not observed.','QQQ':'0.03%+$1 or 0.06%+$2 each side, whole shares, liquidation reserve. ETF internal operating costs embedded.','VT':'existing GLOBAL total-return synthetic account and base/stress tariffs; same initial USD and monthly calendar.'}
        ),indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':main()
