"""Timestamped swing setups. Price features use completed native observations only."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

DAY = 86400
FAMILIES = ('TREND', 'BREAK', 'PULL')
RULES = ('PAC', 'CASH', 'CLOCK3', 'CLOCK7') + tuple(f'{f}{h}' for f in FAMILIES for h in (3, 7))


def features(bars, tf):
    mult = {'H4': 6, 'D1': 1}[tf]
    c = bars[:, 4]
    def ema(span):
        out = np.empty(len(c)); out[0] = c[0]
        alpha = 2 / (span + 1)
        for i in range(1,len(c)):
            out[i] = out[i-1] + alpha * (c[i]-out[i-1])
        out[:span-1] = np.nan
        return out
    def trailing(span, operation, lag=0):
        out = np.full(len(c), np.nan)
        data = c[:-lag] if lag else c
        if len(data) >= span:
            out[span-1+lag:] = operation(sliding_window_view(data,span),axis=1)
        return out
    fast, slow = [ema(n*mult) for n in (8,32)]
    trend = fast > slow
    above = c > trailing(20*mult,np.max,1)
    mu = trailing(5*mult,np.mean)
    sigma = trailing(5*mult,lambda x,axis:np.std(x,axis=axis,ddof=1))
    z = np.divide(c-mu,sigma,out=np.full(len(c),np.nan),where=sigma>0)
    pull = (z < -1.) & trend
    def edge(x): return x & ~np.r_[False,x[:-1]]
    return {
        'TREND': (edge(trend) & np.r_[False,np.isfinite(slow[:-1])], ~trend),
        'BREAK': (edge(above), c < trailing(5*mult,np.min,1)),
        'PULL': (edge(pull), (z >= 0.) | ~trend)}


def target(bars, tf, rule, start, end, fts):
    n = len(bars)
    if rule in ('PAC', 'CASH'):
        return np.full(n, float(rule == 'PAC'))
    t = bars[:, 0].astype('int64')
    # Anchor the fortnight clock on Monday 1970-01-05 00:00 UTC.
    fortnight = (t // DAY - 4) // 14
    family, horizon = rule[:-1], int(rule[-1])
    left, right = np.searchsorted(t, [start, end])
    if left < 32 * (6 if tf == 'H4' else 1) + 2:
        raise ValueError('Insufficient indicator history')
    enter, leave = fts.get(family, (None, None))
    weights = np.zeros(n)
    entry = None
    for i in range(left, right):
        prev = i - 1
        if entry is not None:
            age = (t[i] - entry) / DAY
            invalid = family != 'CLOCK' and leave[prev]
            if age >= horizon or (age >= 1 and invalid):
                entry = None
        elif (fortnight[i] != fortnight[prev]) if family == 'CLOCK' else enter[prev]:
            entry = t[i]
        weights[i] = float(entry is not None)
    return weights
