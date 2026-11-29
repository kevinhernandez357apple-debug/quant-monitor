"""Restore the previously verified European summer offset on the original bid/ask history."""
import numpy as np
import json
from .gold_data import RAW,PUBLIC,sha,save
from .gold_signals import Q,files
from lean.gold.clock_transitions import corrected_hour


def run():
    input_rows,paths=files('HistData');out=[];prior=-1
    for row,p in zip(input_rows,paths):
        code=sha(__import__('pathlib').Path(__file__))[:8]
        dest=RAW/f"HistData-EU-{row['month']}-{row['input_sha256'][:12]}-{code}.bin"
        q=np.memmap(p,Q,'r');hours=q['time']//3600000
        cuts=np.r_[0,np.flatnonzero(np.diff(hours))+1,len(hours)]
        if not dest.exists():
            tmp=dest.with_suffix('.partial');data=np.memmap(tmp,Q,'w+',shape=(len(q),));data[:]=q
            for i,j in zip(cuts[:-1],cuts[1:]):
                t=int(hours[i])*3600;delta=(corrected_hour(t,'EU')-t)*1000
                data['time'][i:j]+=delta
            if np.any(np.diff(data['time'])<=0):raise ValueError('Ambiguous or disordered normalized tick')
            data.flush();del data;tmp.replace(dest)
        z=np.memmap(dest,Q,'r')
        if z['time'][0]<=prior:raise ValueError('Overlapping corrected months')
        prior=int(z['time'][-1])
        out.append(dict(row,venue='HistData-EU',start=int(z['time'][0]),end=prior,
                   normalized_sha256=sha(dest),source_normalized_sha256=row['normalized_sha256'],
                   corrected_ticks=int(np.count_nonzero(z['time']!=q['time']))))
    save(PUBLIC/'feed-HistData-EU.json',out)
    print('Corrected months',len(out))


if __name__=='__main__':run()
