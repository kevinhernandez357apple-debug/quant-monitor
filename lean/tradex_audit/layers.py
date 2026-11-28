"""Two predetermined zone entries, half the risk budget apiece. No fabricated channel orders."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib, json
from pathlib import Path
from .parser import collect
from .paths import path, Prices, HORIZON
from .account import run
from .history import ROOT

OUT = Path("risultati/TRADEX-02")


def study():
    spec = OUT / "strati-protocollo.json"
    if not spec.exists():
        spec.write_text(
            json.dumps(
                dict(
                    utc=datetime.now(timezone.utc).isoformat(),
                    groups=["APEX", "NINJA"],
                    family="research: split known zone into two separately funded limit orders at published endpoints, half of the ordinary initial risk for each; all qualifying zones with two different endpoints. Both receive linked messages, complete their own TP1. If market already improved fill at executable price provided bracket remains valid. Native identifiability of layers, quantities and average follower fill unknown. Compare against one limit at the near endpoint with the whole budget on the same roots. Accounts deduplicate only the same native ID. Two legs share max portfolio risk.",
                ),
                indent=2,
            )
            + "\n"
        )
    market = Prices()
    results = {}
    changes = []
    for room in ("APEX", "NINJA"):
        _, signals, updates, _, _ = collect(room)
        ups = defaultdict(list)
        for u in updates:
            if u["root"] is not None:
                ups[u["root"]].append(u)
        books = {}
        for pair in (False, True):
            paths = []
            for s in signals.values():
                if s["lo"] == s["hi"]:
                    continue
                ends = [s["hi"], s["lo"]] if s["side"] == 1 else [s["lo"], s["hi"]]
                quotes = market.interval(
                    "exness", s["symbol"], s["known"], s["known"] + HORIZON + 60001
                )
                for leg, px in enumerate(ends if pair else ends[:1]):
                    v = {
                        **s,
                        "id": s["id"] * 10 + leg,
                        "style": "limit",
                        "hi": px,
                        "lo": px,
                    }
                    p = path(v, quotes, ups[s["id"]], "managed", "instruction")
                    p["risk_share"] = 0.5 if pair else 1.0
                    paths.append(p)
            account = run(paths, market, "exness")
            books[pair] = account
            (ROOT / "ledger" / f"{room}-layers-{int(pair)}.json").write_text(
                json.dumps(dict(paths=paths, account=account))
            )
        nets = {}
        for pair, b in books.items():
            pnl = defaultdict(float)
            for k, v in b["closed"].items():
                pnl[k // 10] += v["net"]
            nets[pair] = pnl
        common = nets[True].keys() & nets[False].keys()
        flips = [k for k in sorted(common) if nets[True][k] * nets[False][k] < 0]
        changes.extend(
            dict(channel=room, id=k, before=nets[False][k], after=nets[True][k])
            for k in flips
        )
        results[room] = dict(
            single=books[False]["summary"],
            two=books[True]["summary"],
            both_roots=len(common),
            sign_changes=len(flips),
            roots_two_filled=len({k // 10 for k in books[True]["closed"]}),
        )
    (ROOT / "ledger/layer-sign-changes.json").write_text(json.dumps(changes))
    (OUT / "strati.json").write_text(
        json.dumps(
            dict(
                protocol_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(),
                results=results,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    study()
