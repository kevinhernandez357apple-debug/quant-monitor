"""Record prior OTC evidence separately from the prospective definition of the new replay."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import gzip,json,subprocess
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-08/OTC'
def load(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)
def sha(path):
    h=sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda:src.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(value,indent=None if path.suffix=='.gz' else 2,allow_nan=False).encode()
    path.write_bytes(gzip.compress(raw,compresslevel=5,mtime=0) if path.suffix=='.gz' else raw)
def prior():
    sources=[ROOT/'risultati/CICLO-06/scalping/conti.json.gz',ROOT/'risultati/CICLO-07/conti.json.gz']
    summary=[]
    for row in load(sources[0]):
        if row['period']!='common' or row['cost']!='base' or row['deposit'] or row['venue']!='HistData':continue
        summary.append(dict(cycle=6,asset=row['asset'],rule=row['rule'],start='2017-01-01',end='2026-09-30',gross=row['gross_mid'],fees=row['fees'],spread=row['spread'],slippage=row['slippage'],net=row['net'],closed=row['n']))
    for row in load(sources[1]):
        if row['lane'] not in ('SCALP-01','INTRADAY-01') or row['venue']!='HistData' or row['cost']!='base' or row['monthly'] or row['initial']!=10000 or row['is_passive']:continue
        summary.append(dict(cycle=7,asset=row['asset'],rule=row['rule'],start=row['start'],end=row['end'],gross=row['gross_mid'],fees=row['fees'],spread=row['spread'],slippage=row['slippage'],net=row['profit_usd'],closed=row['closed']))
    for r in summary:
        if abs(r['gross']-r['fees']-r['spread']-r['slippage']-r['net'])>.00001:raise ValueError(r)
    assert len(summary)==30
    save(OUT/'attribuzione-precedente.json',dict(sources={str(x.relative_to(ROOT)):sha(x) for x in sources},
        usd=10000,flows=0,cost='base',financing_active=0,definition='Matched-volume mechanical midpoint attribution on actual simulated entries/exits. Historical HistData convention in original tests. Reusing old signals in two cycles does not create two independent trials.',rows=summary))
SPECS={
'ORB5':('M5','CONTROL C07: 14:10 decision if second closed 5m midpoint candle close strictly exceeds 14:00–14:05 high or low. Clock exit 14:35.'),
'MOM60':('H1','CONTROL C07: candle 13:00–14:00 UTC, buy upward, sell downward. Entry at 14:00; clock exit 14:55. Bar first and last within five minutes and at least 2 ticks.'),
'RETEST1':('M1','First closed M1 outside range of completed first five 14:00 UTC minutes. Within next five complete minutes test old boundary: range spans boundary and close strictly on breakout side. Cancel at first close back through boundary or gap, no second setup. Latest decision 14:30, clock exit 14:55.'),
'PULL5':('M5','13:00 H1 direction. First 5m bar moves against this direction and second 5m bar closes through high (uptrend) or low (downtrend) of first. Decision 14:10, clock exit 14:40.'),
'REV15':('M15','Opening 15m return r=log(close/open) vs prior 20 complete 14:00–14:15 returns, sample standard deviation. At 14:15 fade when z=(r-mean)/sd >=2 or <=-2. Clock exit 14:50.'),
}
def register():
    OUT.mkdir(parents=True,exist_ok=True)
    p=OUT/'protocollo.json'
    if p.exists():raise FileExistsError(p)
    prior()
    src=next((Path.home()/'Documents').glob('*Algorithmic Trading_ Winning Strategies*'))
    refs=list((ROOT/'risultati/CICLO-07/GOLD-M15-RETEST-01').glob('feed-*.json'))+[ROOT/f'risultati/SCALP-05/receipt-{a}.json' for a in ('EURUSD','XAUUSD')]+[ROOT/'risultati/AUDIT-05/fonti-tick.json',ROOT/'risultati/AUDIT-05/scalp-b.json.gz',ROOT/'risultati/SCALP-05/protocollo.json']
    doc=dict(id='OTC-08-A',utc=datetime.now(timezone.utc).isoformat(),baseline=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        preregistered_before_execution=True,prior_sha=sha(OUT/'attribuzione-precedente.json'),rules=SPECS,
        sources={'book':'E. P. Chan, Algorithmic Trading (2013), ch. 3 Bollinger Bands pp.70–72 (stationary basket vs moving mean), ch. 6 Time Series Momentum pp.133–135 (serial continuation), ch.7 Opening Gap Strategy pp.156–158 (futures gap continuation). Read local original.','original_book_sha256':sha(src),
          'adaptation':'REV15 standardizes opening return across sessions, different product, sampling and timed exit. MOM60 compresses the directional horizon. ORB/RETEST/PULL are project hypotheses for temporary continuation after open-session price discovery, failed breaks and trend resumption; they are not the published opening gap or published Chan parameters.',
          'limits':'Momentum should fail in whipsaw, reversal in persistent news moves. Retests may reduce false positives at the cost of missing fast trends. Costs may dominate small moves. No gap assumption about a 24h OTC market.',
          'quotes':'https://www.histdata.com/f-a-q/ — Generic tick bid/ask, vendor declares fixed EST; zero book depth, stated data limitations. Gold uses previously matched EU correction as primary. Independent native Exness UTC https://www.exness.com/tick-history/'},
        periods={'common':['2020-01-01','2025-12-31'],'development':['2020-01-01','2022-12-31'],'later':['2023-01-01','2025-12-31'],'matched_replica':['2023-01-01','2024-12-31']},
        samples='Every window restarts at stated capital. Independent quote feed on matched dates; periods previously observed are exploratory. No choosing rules on later returns. No 2026 annualization.',
        signal='Both directions, UTC Mon–Fri; trading clock is fixed UTC, not local exchange open. Signals from complete minute bins except historical H1 rule. Strict chronological quotes. All 1m bins leading to requested signal present, buffered duplicate timestamp conservative BBO as upstream. One setup/day, marketable fills. No stop/target, exit at clock. Skip entry if first quote more than 30s after allowed time; exits at next quote even on gap, fail run on unmodeled overnight. Max one position per rule.',
        accounts='USD 100/1000/10000 no flows; separate autonomous books, target gross notional 50% marked capital, floor to integer steps (EUR=1000, XAU=1 ounce). 5% margin, 2.5% maintenance. Check worst observed same-side liquidation price between fills. No inherent fractional lot below minimum. Quotes do not provide size, queue or personal broker executions; assume complete fill for admitted small lot.',
        financing='Parent cost vectors and benchmark convention frozen in linked inputs. EUR per side slip 0.00001/0.00004, fee 0.35/0.70 bp notional; gold slip $0.05/0.20 per oz and fee $0.05/0.10 per oz (base/stress). Latency 1/3s. CFD PAC mark to bid, reserve exit, pay annual debit at NY 17:00, triple Wed; no deposit, cash comparator zero interest. Taxes excluded and all broker terms modeled.',
        reporting='Include market sessions with zero trade, include ISO weeks with zero; record segregated full calendar NAV and intratrade upper drawdown. Active net = signed midpoint move times qty minus spread, fees, modeled slippage, actual overnight financing (expected zero). Round trip statistic is not fill count. No-signal or under-minimum accounts excluded from profitable claims. Stop similarly cost-dominated family and require second-feed and actual small-lot positive performance to advance.',
        input_hashes={str(x.relative_to(ROOT)):sha(x) for x in refs},resources='at most 2 cores, two simultaneous asset jobs; original ticks stay private')
    save(p,doc)
if __name__=='__main__':register()
