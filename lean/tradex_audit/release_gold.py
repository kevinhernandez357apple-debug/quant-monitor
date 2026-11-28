"""Export only completed simulation ledgers, verify against the scheduler receipt."""

from pathlib import Path
import json, shutil
from lean.gold.astra_export import safe_data, digest


def export(root, out):
    turn = root.parent / "turni-scheduler/20261128T181354Z"
    out.mkdir(parents=True, exist_ok=True)
    receipt = json.loads((turn / "esiti-verificati.json").read_text())[0]
    assert receipt["state"] == "outcomes_verified" and len(receipt["jobs"]) == 16
    manifest = {}
    for job in receipt["jobs"]:
        assert len(job["ledgers_sha256"]) == 6
        entries = {
            "result.json": job["result_sha256"],
            **{s + ".json.gz": v for s, v in job["ledgers_sha256"].items()},
        }
        for name, h in entries.items():
            rel = Path("jobs") / job["job"] / name
            raw = (root / rel).read_bytes()
            assert digest(raw) == h
            safe_data(name, raw)
            p = out / rel
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(raw)
            manifest[str(rel)] = h
    for name in ("bilancio-lotti.json", "piano.json"):
        shutil.copyfile(turn / name, out / name)
    (out / "manifest.json").write_text(
        json.dumps(
            dict(
                release=receipt["jobs"][0]["release"],
                receipt=receipt["receipt"],
                sha256=manifest,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    export(
        Path.home() / ".local/share/quant-monitor/gold/GOLD-01",
        Path("risultati/GOLD-363"),
    )
