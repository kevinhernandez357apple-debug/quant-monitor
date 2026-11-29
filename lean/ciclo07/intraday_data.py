"""Pin venue-native spot trade bars and primary OTC quote manifests."""
import json
from pathlib import Path
from lean.ciclo06.eth_audit_data import digest
from lean.ciclo07.swing_data import btc_minute

ROOT=Path(__file__).resolve().parents[2]; STORE=Path.home()/'.local/share/quant-monitor'
PUBLIC=ROOT/'risultati/CICLO-07/INTRADAY-01'
CACHE=STORE/'ciclo07/intraday'
M1={'BTC':STORE/'ciclo07/swing/XBTUSD_1.csv','ETH':STORE/'ciclo06/eth/ETHUSD_1.csv'}


def acquire():
    CACHE.mkdir(mode=0o700,parents=True,exist_ok=True)
    p,btc=btc_minute()
    eth=json.loads((ROOT/'risultati/CICLO-06/eth/fonti.json').read_bytes())
    if digest(p)!=btc['sha256'] or digest(M1['ETH'])!=eth['sha256']:raise ValueError('OHLCVT input changed')
    rec=dict(BTC=btc,ETH=eth)
    for a in ('XAUUSD','EURUSD'):
        receipt=ROOT/f'risultati/SCALP-05/receipt-{a}.json'
        rec[a]=dict(quote_sessions_sha256=digest(receipt),source='HistData bid/ask millisecond quotes at 14 UTC',
                    qa_span=['2020-01-01','2025-12-31'])
    out=PUBLIC/'fonti.json'
    if out.exists() and json.loads(out.read_text())!=rec:raise ValueError('Frozen inputs differ')
    out.write_text(json.dumps(rec,indent=2)+'\n')


if __name__=='__main__':acquire()


def exness_hours(asset):
    import subprocess
    import numpy as np
    from lean.audit05.scalp_data import cached_exness
    from lean.scalp05.paths import read
    boxes=read(ROOT/'risultati/AUDIT-05/fonti-tick.json')+read(ROOT/'risultati/AUDIT-05/scalp-b.json.gz')['warmup']
    receipts=[r for r in boxes if r['venue']=='Exness' and r['symbol']==asset]
    decoder=Path(__file__).with_name('intraday_exness.cpp')
    cache=CACHE/('exness-'+asset+'-'+digest(decoder)[:12]+'.npy')
    if not cache.exists():
        exe=CACHE/('decoder-'+digest(decoder)[:12])
        if not exe.exists():subprocess.run(['c++','-O3',str(decoder),'-o',str(exe)],check=True)
        frames=[]
        for rec in sorted(receipts,key=lambda r:r['month']):
            p,_=cached_exness(asset,rec['month'])
            if digest(p)!=rec['input_sha256']:raise ValueError('Exness source changed')
            with subprocess.Popen(['unzip','-p',str(p)],stdout=subprocess.PIPE) as z:
                raw=subprocess.check_output([str(exe)],stdin=z.stdout);z.stdout.close()
                if z.wait():raise ValueError('Incomplete Exness archive')
            from io import BytesIO
            frames.append(np.loadtxt(BytesIO(raw),delimiter=','))
        np.save(cache,np.vstack(frames))
    values=np.load(cache,mmap_mode='r')
    names=['time','first_tick_utc','last_tick_utc','bid_open','ask_open','bid_close','ask_close','bid_low','bid_high','ticks']
    return dict(zip(names,values.T))
