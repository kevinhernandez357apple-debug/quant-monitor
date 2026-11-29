"""Export only already-scored daily unit NAVs for joint statistical comparison."""
import json
import gzip
from datetime import date,timedelta
import numpy as np
from lean.audit05.swing import stamp,source,signal
from .eth_audit_matrix import executable,native
from .eth_audit_ledger import RULES,put
from .eth_audit_data import PUBLIC


def run():
    bars=native();d=source('Kraken','ETH')['D1']
    w=signal(d);clocks=np.array([r[0] for r in d]);engine=executable()
    with gzip.open(PUBLIC/'esecuzioni-frazionate.json.gz','rt') as f:books=json.load(f)
    out={}
    for r in books:
        if (r['venue']!='Kraken' or r['resolution_s']!=60 or r['start'] not in ('2017-01-01','2020-01-01') or
            r['cost']!='base' or r['adverse_price'] or r['deposit']):continue
        opening=stamp(r['start']);stop=stamp(r['end'])+86400
        stamps=np.arange(opening,stop,86400)
        wt=np.array(w[r['rule']])[clocks.searchsorted(stamps)-2]
        first=max(0,bars[:,0].searchsorted(opening)-1);last=bars[:,0].searchsorted(stop);chunk=bars[first:last]
        nav=np.empty((len(stamps),12));stats=np.zeros(9)
        if engine(chunk,len(chunk),wt,np.zeros(len(stamps)),opening//86400,len(stamps),r['cap'],.004,.001,False,60,nav,stats):
            raise ValueError('Wallet rejected curve')
        values=nav[:,0];final=values[-1]*10000
        cagr=values[-1]**(365.25/len(values))-1
        dd=np.max(1.-values/np.maximum.accumulate(np.r_[1.,values])[1:])
        if abs(final-r['book']['final'])>1e-5 or abs(cagr-r['book']['cagr'])>1e-11 or abs(dd-r['book']['daily_dd'])>1e-11:
            raise ValueError('Inconsistent curve')
        left=r['start'];name=f"{r['rule']}|{r['cap']}"
        if left not in out:
            start=date.fromisoformat(left)
            out[left]=dict(dates=[str(start+timedelta(days=i)) for i in range(len(stamps))],nav_unit={})
        out[left]['nav_unit'][name]=values.tolist()
    if sum(len(k['nav_unit']) for k in out.values())!=30:raise ValueError('Missing curve')
    put(PUBLIC/'curve.json.gz',dict(units='Flow-adjusted USD NAV / unit; prior first observation = 1.',
                                     filters='Kraken ETH M1, base, close, no flow; cap expressed as fraction of volume.',
                                     windows=out))


if __name__=='__main__':run()
