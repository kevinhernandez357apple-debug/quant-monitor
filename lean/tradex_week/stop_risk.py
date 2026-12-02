"""Budget loss at the simulated slipped stop while preserving native order triggers and fills.

The input paths have already determined all executed prices including stop trigger time.
Only the bookkeeping fields used for sizing and aggregate risk are adjusted.
"""

from lean.tradex_audit import account


def run(paths, prices, feed, friction=True, initial=1000.0, **settings):
    budget_paths = []
    for path in paths:
        if "entered" not in path:
            budget_paths.append(path)
            continue
        slip = account.SLIP[path["symbol"]] if friction else 0.0
        correction = path["side"] * slip
        events = [
            dict(event, price=event["price"] - correction)
            if event["kind"] == "set_stop"
            else event
            for event in path["events"]
        ]
        budget_paths.append(dict(path, sl=path["sl"] - correction, events=events))
    return account.run(budget_paths, prices, feed, friction, initial, **settings)
