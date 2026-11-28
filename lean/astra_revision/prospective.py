"""As-of replay. Edits to economic instructions with unknown retraction semantics are censored."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import calendar, hashlib, json, os, sqlite3, subprocess, tempfile, zipfile, shutil, urllib.request, urllib.error
import numpy as np
from lean.annaly import ledger, replay as r
from lean.annaly.quotes import Quotes, DT
from .design import save


def read_versions(root):
    lock = json.loads((root / "census-prereg.json").read_text())
    watermark = lock["last_id"]
    journal = []
    for fn, query, source in [
        ("push.sqlite3", "SELECT payload FROM arrivals ORDER BY seq", "push"),
        (
            "new-observations.sqlite3",
            "SELECT payload FROM versions ORDER BY seq",
            "poll",
        ),
    ]:
        f = root / fn
        if not f.exists():
            continue
        with sqlite3.connect(f) as db:
            for (payload,) in db.execute(query):
                row = json.loads(payload)
                if (
                    row["id"] > watermark
                    or row["edited"]
                    and row["edited"] > lock["utc"]
                ):
                    row["baseline_post"] = row["id"] <= watermark
                    journal.append((row["observed"], source, row))
    return sorted(journal, key=lambda z: (r.ms(z[0]), z[1] != "push"))


def asof(versions):
    signals = {}
    seen = {}
    parents = {}
    cuts = {}
    counts = Counter()
    delays = []
    last_server = {}
    for received, source, row in versions:
        key = row["id"]
        text = ledger.norm(row.get("text") or "")
        identity = (text, row.get("edited"), row.get("media_id"))
        if seen.get(key) == identity:
            continue
        prior = key in seen
        seen[key] = identity
        counts[source] += 1
        delays.append(
            (r.ms(received) - r.ms(row.get("edited") or row["published"])) / 1000
        )
        server = r.ms(row.get("edited") or row["published"])
        if last_server.get(key, -1) > server:
            continue
        last_server[key] = server
        ticket = ledger.build_ticket(row, text)
        if key in signals:
            old = signals[key]
            economic = (
                "side",
                "low",
                "high",
                "stop",
                "target_template_valid",
                "order_type",
            )
            if not ticket or any(old.get(k) != ticket.get(k) for k in economic):
                cuts.setdefault(key, r.ms(received))
            continue
        if ticket:
            if row.get("baseline_post") or (not prior and row.get("edited")):
                # First seen only after a change: no unobserved original is replayable.
                parents[key] = None
                continue
            if key in parents and parents[key] is None:
                continue
            ticket["available"] = received
            signals[key] = ticket
            parents[key] = key
            continue
        parent = parents.get(row.get("reply"))
        if parent is None:
            continue
        parents[key] = parent
        ops = ledger.parse_event(row, text)
        if prior:
            if ops != parents.get(("ops", key), []):
                cuts.setdefault(parent, r.ms(received))
        elif ops:
            signals[parent]["updates"].append(
                dict(id=key, available=received, operations=ops)
            )
        parents["ops", key] = ops
    return signals, cuts, dict(counts), delays


def collection(day, cache, symbol="XAUUSD"):
    f = cache / (str(day) + ".ticks")
    if f.exists():
        return f
    basename = f"Exness_{symbol}_" + day.strftime("%Y_%m_%d")
    url = f"https://ticks.ex2archive.com/ticks/{symbol}/{day:%Y}/{day:%m}/{day:%d}/{basename}.zip"
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        z = Path(tmp) / "day.zip"
        try:
            with urllib.request.urlopen(url, timeout=40) as resp, z.open("wb") as dst:
                shutil.copyfileobj(resp, dst)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404):
                return None
            raise
        reader = cache / "reader"
        if not reader.exists():
            temp = Path(tmp) / "reader"
            subprocess.run(
                [
                    "g++",
                    "-std=c++17",
                    "-O2",
                    str(Path(r.__file__).with_name("quote_reader.cpp")),
                    "-o",
                    temp,
                ],
                check=True,
            )
            temp.replace(reader)
        with zipfile.ZipFile(z) as archive:
            if archive.namelist() != [basename + ".csv"]:
                raise ValueError("wrong quote archive")
            temp = Path(tmp) / "tick"
            start = int(
                datetime(day.year, day.month, 1, tzinfo=timezone.utc).timestamp()
            )
            args = [
                reader,
                day.strftime("%Y-%m"),
                str(start),
                str(calendar.monthrange(day.year, day.month)[1]),
                str(day.day),
            ]
            with (
                archive.open(basename + ".csv") as src,
                temp.open("wb") as dst,
                subprocess.Popen(args, stdin=subprocess.PIPE, stdout=dst, env=dict(os.environ, QM_QUOTE_SYMBOL=symbol)) as proc,
            ):
                with proc.stdin as inp:
                    shutil.copyfileobj(src, inp)
                if proc.wait():
                    raise ValueError("quote validation failed")
        temp.replace(f)
        with z.open("rb") as source:
            save(
                f.with_suffix(".receipt.json"),
                dict(url=url, sha256=hashlib.file_digest(source, "sha256").hexdigest()),
            )
        return f


def evaluate(root):
    journal = read_versions(root)
    tickets, cuts, counts, delays = asof(journal)
    outcomes = {}
    states = Counter()
    cache = root / "prospective-quotes"
    cache.mkdir(mode=0o700, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    for key, t in tickets.items():
        begin = datetime.fromisoformat(t["available"])
        d = begin.date()
        horizon = begin + timedelta(hours=28)
        files = []
        missing = []
        while d <= horizon.date() and d < today:
            f = collection(d, cache)
            if f and f.stat().st_size:
                files.append(f)
            else:
                missing.append(str(d))
            d += timedelta(days=1)
        if files:
            feed = Quotes.__new__(Quotes)
            feed.arrays = {f: np.memmap(f, DT, "r") for f in files}
            cap = min(
                max(int(a[-1]["ms"]) for a in feed.arrays.values()),
                cuts.get(key, 10**16) - 1,
            )
            result = r.path(t, feed, dict(r.COST["base"], latency_s=0), market_end=cap)
            if missing or (
                key in cuts and result["state"] not in ("resolved", "cancelled")
            ):
                result["state"] = "indeterminate_coverage_or_edit"
        else:
            result = {"state": "waiting_for_quotes"}
        states[result["state"]] += 1
        outcomes[key] = result
    save(root / "prospective-model-private.json", outcomes)
    return dict(
        utc=datetime.now(timezone.utc).isoformat(),
        versions=counts,
        tickets=len(tickets),
        states=dict(states),
        censored_edits=len(cuts),
        measured_delay_seconds=dict(
            n=len(delays),
            min=min(delays),
            median=float(np.median(delays)),
            max=max(delays),
        )
        if delays
        else {"n": 0},
        bounds="Telegram timestamps are second-granular. Local receipt is binding; no synthetic 5s added. Polling may miss intermediate versions during disconnects.",
    )


if __name__ == "__main__":
    save(r.ROOT / "prospective-summary.json", evaluate(r.ROOT))
    from .annaly_forward import paired, PRIVATE
    if (PRIVATE / "protocol.json").is_file():
        save(PRIVATE / "prospective-status.json", paired(r.ROOT))
