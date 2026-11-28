"""Directly extend the already published TP1 diagnostic to the strict, re-sized cohort."""

from pathlib import Path
import sys
from lean.annaly.tp1_check import close_first_target
from .annaly import inputs
from lean.annaly import replay as r
from .design import save


def main(out):
    sets, feed, minutes = inputs()
    result = []
    for tariff in ("base", "adverse"):
        cost = r.COST[tariff]
        for tp in (50, 100):
            paths = [
                close_first_target(r.path(s, feed, cost, tp1=tp))
                for s in sets["unedited"]
            ]
            for dep in (0, 500):
                a, fills = r.account(paths, feed, cost, dep, minutes)
                result.append(dict(cost=tariff, tp1=tp, deposit=dep, account=a))
    save(out, result)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
