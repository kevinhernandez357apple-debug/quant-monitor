import json
from pathlib import Path
from .history import ROOT
from .parser import collect
from .paths import Prices
from .account import run
from quant_monitor.sources import ROOMS


def main():
    res = {}
    market = Prices()
    for n in ROOMS:
        _, signals, _, _, _ = collect(n)
        p = json.loads((ROOT / "ledger" / f"{n}-asof-managed.json").read_text())
        seen = {}
        ignored = set()
        for s in sorted(signals.values(), key=lambda x: (x["known"], x["id"])):
            fp = (
                s["symbol"],
                s["side"],
                s["lo"],
                s["hi"],
                s["sl"],
                tuple(s["targets"]),
            )
            if fp in seen and s["known"] - seen[fp] < 86400000:
                ignored.add(s["id"])
            else:
                seen[fp] = s["known"]
        alt = run([x for x in p["paths"] if x["id"] not in ignored], market, "exness")
        base = p["account"]["closed"]
        overlap = set(alt["closed"]) & set(map(int, base))
        res[n] = dict(
            native_root_count=len(signals),
            possible_repetitions=len(ignored),
            rule="Sensitivity only: first economically identical root within 24h of currently known levels. Separate native IDs may reflect genuine reentries. Exact retransmission of the same ID is already idempotent.",
            ordinary=p["account"]["summary"],
            grouped=alt["summary"],
            opposite_net_signs_on_common=sum(
                base[str(k)]["net"] * alt["closed"][k]["net"] < 0 for k in overlap
            ),
        )
    Path("risultati/TRADEX-02/ripetizioni.json").write_text(
        json.dumps(res, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
