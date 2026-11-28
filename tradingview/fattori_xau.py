"""Decisioni mensili su oro in USD, con date di osservazione macro ritardate."""
from bisect import bisect_right
from collections import deque
from datetime import date, datetime, timedelta
from math import log, sqrt
from statistics import pstdev

import numpy as np

from segnali_xau import LONDON


def dated_series(mapping):
    items = sorted((date.fromisoformat(day), float(value)) for day, value in mapping.items())
    return [d for d, _ in items], [v for _, v in items]


def observations(series, decision, lag):
    dates, values = series
    i = bisect_right(dates, decision - timedelta(days=lag)) - 1
    if i < 0:
        return None, None, None
    last = dates[i]
    if i < 63 or (decision - last).days > 10:
        return last, None, None
    return last, values[i], values[i - 63]


def forecast(examples, features):
    """Ridge con intercetta libera e scala stimata sui soli esempi maturi."""
    x = np.asarray([item[0] for item in examples], dtype=float)
    y = np.asarray([item[1] for item in examples], dtype=float)
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-12] = 1.
    z = (x - center) / scale
    beta = np.linalg.solve(z.T @ z + 10. * np.eye(x.shape[1]), z.T @ (y - y.mean()))
    return float(y.mean() + ((np.asarray(features) - center) / scale) @ beta)


def monthly_decisions(bars, macro, lag_days=3):
    """Map M15 opening timestamps to targets observable at a 16:00 London close.

    The input must be in increasing UTC order. No position adjustment is
    implied on other bars. Missing factor histories produce cash targets.
    """
    if lag_days < 1:
        raise ValueError("Il ritardo deve essere di almeno un giorno.")
    fx_series = dated_series(macro["EURUSD"])
    rate_series = dated_series(macro["DFII10"])
    closes = deque(maxlen=127)
    examples = deque(maxlen=60)
    decisions = {}
    prior_day = prior_month = previous_example = None
    for row in bars:
        timestamp, close = row[0], row[4]
        local = datetime.fromtimestamp(timestamp, LONDON)
        if local.weekday() >= 5 or (local.hour, local.minute) != (15, 45):
            continue
        day = local.date()
        if prior_day and (day - prior_day).days > 10:
            closes.clear()
            previous_example = None
        closes.append(close)
        prior_day = day
        month = day.year * 12 + day.month
        if month == prior_month:
            continue
        prior_month = month

        # Il rendimento del mese precedente diventa noto soltanto ora.
        if previous_example is not None:
            origin_month, origin_price, origin_features = previous_example
            if origin_month + 1 == month:
                examples.append((origin_features, log(close / origin_price), day))

        fx_day, fx, old_fx = observations(fx_series, day, lag_days)
        rate_day, rate, old_rate = observations(rate_series, day, lag_days)
        dollar = log(fx / old_fx) if fx is not None else None
        falling_rate = old_rate - rate if rate is not None else None
        gold126 = log(close / closes[0]) if len(closes) == 127 else None
        both = dollar is not None and falling_rate is not None
        agreement = 0
        if both:
            agreement = int(dollar > 0 and falling_rate > 0) - int(dollar < 0 and falling_rate < 0)

        previous_example = None
        prediction = None
        if both and gold126 is not None:
            tail = list(closes)[-22:]
            moves = [log(cur / prev) for prev, cur in zip(tail, tail[1:])]
            features = (log(close / tail[0]), gold126, dollar, falling_rate, pstdev(moves) * sqrt(252.))
            previous_example = (month, close, features)
            if len(examples) >= 36:
                prediction = forecast(examples, features)

        decisions[timestamp] = {
            "FX": int(dollar is not None and dollar > 0),
            "TASSO": int(falling_rate is not None and falling_rate > 0),
            "ACCORDO": agreement,
            "RIDGE": (int(prediction > .005) - int(prediction < -.005)) if prediction is not None else 0,
            "MOM": int(gold126 is not None and gold126 > 0),
            "train_n": len(examples),
            "max_label_date": examples[-1][2].isoformat() if examples else None,
            "fx_date": fx_day.isoformat() if fx_day else None,
            "yield_date": rate_day.isoformat() if rate_day else None,
            "pred": prediction,
        }
    return decisions
