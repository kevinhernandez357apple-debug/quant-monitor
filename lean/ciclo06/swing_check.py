"""Separate rolling-window reconstruction of signals on each enrolled asset/feed."""
import numpy as np
from hashlib import sha256
from lean.audit05.swing import signal
from lean.multi03.core import save
from .swing_run import crypto,equities,build,OUT


def standardized_path(relative,aligned):
    """Indexed last entry / last exit avoid the state machine used by the primary rule."""
    observed=np.flatnonzero(aligned)
    values=relative[observed]
    recent=np.lib.stride_tricks.sliding_window_view(values,60)
    centered=recent[:,-1]-recent.mean(axis=1)
    sd=np.maximum(recent.std(axis=1,ddof=1),1e-14)
    obs=observed[59:]
    enters=obs[centered < -sd];exits=obs[centered>=0]
    days=np.arange(len(aligned))
    ei=np.searchsorted(enters,days,side='right')-1
    xi=np.searchsorted(exits,days,side='right')-1
    last_entry=np.r_[-1,enters][ei+1]
    last_exit=np.r_[-1,exits][xi+1]
    return (last_entry>last_exit).astype(float)


def main():
    rows=[]
    for venue,a in [('US','QQQ')]+[(v,a) for v in ('Bitstamp','Kraken') for a in ('ETH','BTC')]:
        if a=='QQQ':
            _,_,_,b,p=equities()
        else:
            b=crypto(venue,a);r=crypto(venue,'BTC' if a=='ETH' else 'ETH')
            p=dict(zip(r[:,0],r[:,4]))
        actual=build(b,p)
        peer=np.array([p.get(int(d),np.nan) for d in b[:,0]])
        ok=np.isfinite(peer)
        ref=signal(b);ema=np.array(ref['EMA16']);br=np.array(ref['BREAK40x20'])
        m1=standardized_path(np.log(b[:,4]),ok)
        m2=standardized_path(np.log(b[:,4])-np.log(peer),ok)
        independent=dict(PAC=np.ones(len(b)),PAC50=np.full(len(b),.5),EMA16=ema,BREAK40x20=br,
            EMA50=ema/2,BREAK50=br/2,BLEND=(ema+br)/2,BLEND50=(ema+br)/4,AGREE=np.minimum(ema,br),
            MROWN=m1,MRPEER=m2)
        for rule,rebuild in independent.items():
            if not np.array_equal(rebuild,actual[rule]):raise ValueError(('Signal mismatch',venue,a,rule))
            rows.append(dict(venue=venue,asset=a,rule=rule,bars=len(b),unequal=0,
                weights_sha=sha256(rebuild.astype('<f8').tobytes()).hexdigest()))
    save(OUT/'verifica-pesi.json',dict(results=rows,shared='Both implementations read the same daily OHLC / peer observations for this reconciliation; Bitstamp is a separate exchange for the same assets.'))
    print(len(rows),sum(r['bars'] for r in rows))

if __name__=='__main__':main()
