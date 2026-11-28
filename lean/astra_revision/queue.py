"""Execute one due, immutable research job per run, under an exclusive advisory lock."""

import argparse, fcntl, json, os, tempfile
from pathlib import Path
from datetime import datetime, timezone
from .design import ROOT, sha, save
from .families import main as run


def tick(release, state):
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = Path(__file__).with_name("jobs.json")
    now = datetime.now(timezone.utc)
    with (state / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        statuses = []
        ran = False
        for job in json.loads(manifest.read_text()):
            dest = state / (job["id"] + ".json")
            if (
                not dest.exists()
                and not ran
                and datetime.fromisoformat(job["not_before"]) <= now
            ):
                with tempfile.TemporaryDirectory(dir=state) as tmp:
                    desttmp = Path(tmp) / dest.name
                    run(release, job["method"], destination=desttmp)
                    os.replace(desttmp, dest)
                ran = True
            statuses.append(
                dict(
                    id=job["id"],
                    state="completed" if dest.exists() else "scheduled",
                    not_before=job["not_before"],
                    sha256=sha(dest) if dest.exists() else None,
                )
            )
        doc = dict(
            observed_utc=now.isoformat(), manifest_sha=sha(manifest), jobs=statuses
        )
        tmp = state / "state.tmp"
        save(tmp, doc)
        tmp.replace(state / "state.json")
    return doc


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("release", type=Path)
    a = p.parse_args()
    tick(a.release, ROOT / "astra-queue")
