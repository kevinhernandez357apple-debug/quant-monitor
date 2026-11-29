"""Frozen native-bar rule weights. No execution on the bar used to compute them."""
from datetime import date
import numpy as np
from lean.swing05.engine import create_signals
from lean.ciclo06.swing_signals import reversion

RULES=('PAC','EMA16','BR40','RETEST5','PULL1','MR60','BLEND','MOM12','EMAVOL','PACVOL','EMA2S')
PARENT={'EMA16':'PAC','BR40':'PAC','RETEST5':'BR40','PULL1':'EMA16','MR60':'PAC','BLEND':'BR40','MOM12':'PAC','EMAVOL':'EMA16','PACVOL':'PAC','EMA2S':'EMA16'}


def signals(bars, timeframe, asset):
    close=bars[:,4]
    inherited=create_signals(bars)
    ema=inherited['EMA16']; br=inherited['BREAK40x20']
    # Rest one bar after breakout. A valid retest trades only after its own closing print.
    ret=np.zeros(len(close));expiry=-1;level=None
    for i in range(40,len(close)):
        upper=bars[i-40:i,2].max()
        if ret[i-1]:
            ret[i]=close[i]>=bars[i-20:i,3].min()
        elif level is not None and i<=expiry and bars[i,3]<=level and close[i]>=level:
            ret[i]=1.;level=None
        elif close[i]>upper and (level is None or i>expiry):
            level=upper;expiry=i+5
    ts=bars[:,0].astype('int64')
    ages=ts.astype('datetime64[s]').astype('datetime64[D]')
    prior=np.array([date(y-1,m,min(d,28 if m==2 and d==29 else d)) for y,m,d in
        ((int(s[:4]),int(s[5:7]),int(s[8:10])) for s in ages.astype(str))],dtype='datetime64[D]')
    look=prior.astype('datetime64[s]').astype('int64') + ts%86400
    ix=np.searchsorted(ts,look,side='right')-1
    mom=np.where(ix>=0,close>close[np.maximum(0,ix)],False).astype(float)
    n=20 if timeframe=='D1' else 120
    returns=np.diff(np.log(close))
    vol=np.zeros(len(close))
    vol[n:]=np.std(np.lib.stride_tricks.sliding_window_view(returns,n),axis=1,ddof=1)*np.sqrt((365 if asset in ('ETH','BTC') else 252)*(1 if timeframe=='D1' else 6))
    # Review the target once per week; sitting through the week is part of the rule.
    risk=np.ones(len(close));last=None;w=0.
    for i,t in enumerate(ages.astype(int)):
        week=(t+3)//7
        if week!=last:
            w=min(1.,.25/vol[i]) if vol[i]>0 else 0.;last=week
        risk[i]=w
    return dict(PAC=np.ones(len(close)),EMA16=ema,BR40=br,RETEST5=ret,PULL1=inherited['PULL1'],
        MR60=reversion(np.log(close)),BLEND=(ema+br)/2,MOM12=mom,EMAVOL=ema*risk,PACVOL=risk,
        EMA2S=inherited['EMA16C2STRENGTH'])
