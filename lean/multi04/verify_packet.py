"""Verify the public MULTI-04 release using the Python standard library."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULT = ROOT / "risultati" / "MULTI-04"


def read_compressed(name):
    return json.loads(gzip.decompress((RESULT / name).read_bytes()))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify():
    release = json.loads((RESULT / "versioni.json").read_bytes())
    for path, expected in release["sha256"].items():
        actual = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        require(expected == actual, path)
    matrix = read_compressed("classifiche.json.gz")
    named = {(row["asset"], row["rule"]) for row in matrix["rows"]}
    duplicates = sum(bool(item["same_common"]) for item in matrix["duplicates"].values())
    require(len(matrix["rows"]) == 4 * len(named), "scenario count")
    for lists in matrix["rankings"].values():
        ranked = lists["annualized"]
        require(len(set(ranked)) == len(named) - duplicates == len(ranked), "duplicate in ranking")
    joint = read_compressed("classifiche-periodo-derivati.json.gz")["periods"]
    for name, period in joint.items():
        require(len(period["rows"]) == (len(named) - duplicates + 8) * 4, name)
    print(f"{len(release['sha256'])} SHA-256 verified, {len(named)} named alternatives, "
          f"{len(named)-duplicates} distinct, {len(joint)} matched derivatives periods.")


if __name__ == "__main__":
    verify()
