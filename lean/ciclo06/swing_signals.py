"""Frozen candidate signals. All outputs become known after the corresponding close."""
from collections import deque
import numpy as np
from lean.swing05.engine import create_signals

PARENTS = {
    'BLEND': ('EMA16','BREAK40x20'), 'AGREE':('BLEND',),
    'MRPEER': ('MROWN',), 'MROWN': ('PAC',),
    'EMA16': ('PAC',),'BREAK40x20':('PAC',),'PAC50':('PAC',),
    'EMA50':('EMA16','PAC50'),'BREAK50':('BREAK40x20','PAC50'),
    'BLEND50':('BLEND','EMA50','BREAK50','PAC50'),
}


def reversion(values):
    """Enter on z < -1, exit when z >= 0. Missing paired closes defer the decision."""
    out = np.zeros(len(values))
    history = deque(maxlen=60)
    actual = 0.
    for i,value in enumerate(values):
        if np.isfinite(value):
            history.append(value)
            if len(history)==60:
                z = (value-np.mean(history))/max(np.std(history,ddof=1),1e-14)
                if z < -1.:
                    actual=1.
                elif z>=0.:
                    actual=0.
        out[i]=actual
    return out


def build(bars,peer):
    """The two return-to-mean controls use the exact same set of common sessions."""
    known=create_signals(bars)
    fast,slow=known['EMA16'],known['BREAK40x20']
    close=np.log(bars[:,4])
    ratio=np.full(len(bars),np.nan)
    aligned=np.full(len(bars),np.nan)
    for i,(stamp,log_price) in enumerate(zip(bars[:,0],close)):
        other=peer.get(int(stamp))
        if other:
            ratio[i]=log_price-np.log(other)
            aligned[i]=log_price
    combined=.5*(fast+slow)
    return {'PAC':np.ones(len(bars)), 'PAC50':np.full(len(bars),.5),
            'EMA16':fast,'BREAK40x20':slow,'BLEND':combined,'AGREE':fast*slow,
            'EMA50':.5*fast,'BREAK50':.5*slow,'BLEND50':.5*combined,
            'MRPEER':reversion(ratio),'MROWN':reversion(aligned)}
