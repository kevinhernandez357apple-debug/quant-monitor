"""Bootstrap appaiato su blocchi mensili dell'eccesso di rendimento sul PAC."""
import argparse
import json
from pathlib import Path
import numpy as np


def inference(data, selection):
    base = {k:v["spot"]["monthly_unit"] for k,v in data["models"].items()}
    months = sorted(base["PAC"])
    if data["end_exclusive"][8:] != "01":
        months = months[:-1]
    def logs(series):
        return np.diff(np.log([1., *[series[m] for m in months]]))
    keys = list(selection['score_per_regola'])
    diffs = np.stack([logs(base[k]) - logs(base['PAC']) for k in keys], axis=1)
    means = diffs.mean(axis=0)
    n, width, reps = len(months), 6, 5000
    rng = np.random.default_rng(20261127)
    starts = rng.integers(n, size=(reps, (n+width-1)//width))
    indices = ((starts[:,:,None]+np.arange(width))%n).reshape(reps,-1)[:,:n]
    # Un unico ricampionamento per tutte le strategie conserva la correlazione fra regole.
    draws = np.stack([diffs[:,j][indices].mean(axis=1) for j in range(len(keys))],axis=1)
    max_null = (draws - means).max(axis=1)
    scale = lambda v: 100*np.expm1(12*v)
    results={}
    for j,k in enumerate(keys):
        lo,hi = np.quantile(scale(draws[:,j]),[.025,.975])
        results[k] = dict(relative_annual_pct=scale(means[j]), lower_pct=lo, upper_pct=hi,
                          p_adjusted=(1+int((max_null>=means[j]).sum()))/(reps+1))
    return dict(n=n,first=months[0], last=months[-1], block=width, reps=reps, seed=20261127,
                selected=selection['scelta'], models=results)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('test','scelta','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    book=inference(json.loads(args.test.read_bytes()), json.loads(args.scelta.read_bytes()))
    args.output.write_text(json.dumps(book, indent=2)+'\n')
