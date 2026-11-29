"""Monetary P&L statistics; all economic flows are supplied by the simulated account."""
from datetime import date
from functools import lru_cache
import numpy as np


@lru_cache(maxsize=96)
def _calendar(dates):
    days=tuple(date.fromisoformat(d[:10]) for d in dates)
    if not all(a<b for a,b in zip(days,days[1:])):
        raise ValueError('Days must be strictly increasing')
    keys=[[f'{d.isocalendar().year}-W{d.isocalendar().week:02d}' for d in days],
          [d.strftime('%Y-%m') for d in days]]
    return tuple((np.unique(arr,return_inverse=True)) for arr in keys)


def streak(pnl):
    # A zero day interrupts a streak; ties use the first observed occurrence.
    run=longest=0
    for negative in pnl < -1e-8:
        run=run+1 if negative else 0
        longest=max(longest,run)
    return int(longest)


def summarize(days, nav, flows, initial, eligible, closed_pnl=None):
    dates=tuple(str(d)[:10] for d in days)
    values=np.asarray(nav,dtype=float); additions=np.asarray(flows,dtype=float)
    mask=np.asarray(eligible,dtype=bool)
    if not len(dates) or values.shape!=additions.shape or values.shape!=mask.shape or values.shape!=(len(dates),):
        raise ValueError('Wallet, dates, calendar and deposits have different shapes')
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(additions)):
        raise ValueError('Non-finite balance or deposit')
    periods=_calendar(dates)
    all_days=np.diff(values,prepend=float(initial))-additions
    e=np.flatnonzero(mask)
    if not len(e):raise ValueError('Missing trading calendar')
    changes=np.diff(np.cumsum(all_days)[e],prepend=0.)
    tail=float(all_days[e[-1]+1:].sum())
    pos=changes>1e-8;neg=changes< -1e-8
    ix=int(np.argmin(changes))
    result=dict(days=len(e),positive=int(pos.sum()),negative=int(neg.sum()),zero=int((~(pos|neg)).sum()),
                positive_pct=float(100*pos.mean()),
                avg_win_usd=float(changes[pos].mean()) if pos.any() else None,
                avg_loss_usd=float(changes[neg].mean()) if neg.any() else None,
                mean_day_usd=float(changes.mean()),mean_calendar_day_usd=float(all_days.mean()),
                worst_day_usd=float(changes[ix]),worst_day=dates[e[ix]],max_losing_days=streak(changes),
                pnl_after_last_trading_day_usd=tail,
                net_usd=float(all_days.sum()),mean_closed_trade_usd=None,max_losing_trades=None)
    # USD P&L attributed to its actual ISO week/calendar month, including financing accruals.
    for (names,labels),unit in zip(periods,('week','month')):
        by_period=np.bincount(labels,weights=all_days)
        idx=int(np.argmin(by_period))
        result['worst_'+unit]=str(names[idx])
        result['worst_'+unit+'_usd']=float(by_period[idx])
        result['mean_'+unit+'_usd']=float(by_period.mean())
        result['positive_'+unit+'s']=int((by_period>1e-8).sum())
        result['negative_'+unit+'s']=int((by_period< -1e-8).sum())
        result['zero_'+unit+'s']=int((np.abs(by_period)<=1e-8).sum())
    if closed_pnl is not None:
        trades=np.asarray(closed_pnl,dtype=float)
        if not np.all(np.isfinite(trades)):raise ValueError('Non-finite closed trade')
        result['mean_closed_trade_usd']=float(trades.mean()) if len(trades) else None
        result['max_losing_trades']=streak(trades)
    if not np.isclose(changes.sum()+tail,values[-1]-initial-additions.sum(),rtol=1e-9,atol=1e-5):
        raise ArithmeticError('Daily P&L reconciliation failed')
    return result
