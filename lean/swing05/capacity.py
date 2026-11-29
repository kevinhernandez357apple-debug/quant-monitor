"""Apply stricter prior-bar participation caps while preserving the identical trading wallet."""
from datetime import datetime,timezone
import json
from pathlib import Path
from lean.multi03.core import save
from .run import COMMON,COVER
from .inputs import OUT,load_market,digest
from .engine import COST,create_signals,book
def run():
    plan=json.loads((OUT/'capacita-protocollo.json').read_bytes())
    assert plan['code']==digest(Path(__file__))
    b,hashes=load_market('ETH','D1')
    assert hashes==plan['data']
    signals=create_signals(b);rows=[]
    for cap in plan['prior_volume_fraction']:
        bars=b.copy();bars[:,5]*=cap/.01
        for l,h in (COMMON,COVER):
            for t,f in COST.items():
                for dep in (0,500):
                    for rule in plan['rules']:
                        m,_,_=book('ETH',bars,signals,rule,l,h,f,dep,2)
                        m['max_current_volume']*=cap/.01
                        rows.append(dict(asset='ETH',timeframe='D1',rule=rule,cost=t,deposit=dep,start=str(l),end=str(h),cap=cap,metrics=m))
    save(OUT/'capacita.json.gz',dict(utc=datetime.now(timezone.utc).isoformat(),prereg_sha256=digest(OUT/'capacita-protocollo.json'),rows=rows))
if __name__=='__main__':run()
