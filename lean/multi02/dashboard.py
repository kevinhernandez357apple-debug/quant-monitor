"""Render the offline MULTI-02 report and optionally link it in the local dashboard."""
import argparse
import fcntl
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

from lean.forex.report import atomic_replace


def render(folder):
    data = json.loads((folder / "core" / "indice.json").read_text())
    rows = data["rows"]
    expected = {"base-0", "base-500", "stress-0", "stress-500"}
    if len({r["id"] for r in rows}) != len(rows) or any(set(r["cases"]) != expected for r in rows):
        raise ValueError("Duplicate strategy ID or missing financing scenario")
    template = Path(__file__).with_name("dashboard.html.in").read_text()
    # Published data are JSON inside a non-executing script element.
    encoded = json.dumps(rows, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    report = folder / "dashboard.html"
    atomic_replace(report, template.replace("/*STRATEGY_ROWS*/", encoded).encode())
    return report


def link_local(report):
    from lean.gold.dashboard import MAIN, REAL, ANCHOR
    begin, end = "<!-- multi02-begin -->", "<!-- multi02-end -->"
    path = escape(quote(os.path.relpath(report.resolve(), MAIN.parent)), quote=True)
    block = (begin + '<section id="multi02"><h2>Ricerca MULTI-02</h2><p><a href="' + path +
             '">Esplora i 52 confronti con i PAC e la verifica ETH su exchange</a></p></section>' + end)
    with (REAL / "dashboard.lock").open("a") as holder:
        fcntl.flock(holder, fcntl.LOCK_EX)
        original = MAIN.read_text()
        if original.count(ANCHOR) != 1 or original.count(begin) != original.count(end) or original.count(begin) > 1:
            raise ValueError("Struttura dashboard generale non riconosciuta")
        if begin in original:
            left, right = original.split(begin)
            output = left + block + right.split(end)[1]
        else:
            output = original.replace(ANCHOR, block + "\n" + ANCHOR, 1)
        if output != original:
            atomic_replace(MAIN, output.encode())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--link-local", action="store_true")
    args = cli.parse_args()
    document = render(args.folder)
    if args.link_local:
        link_local(document)
