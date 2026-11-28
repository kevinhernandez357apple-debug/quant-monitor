import asyncio, json, sqlite3, zlib
import asyncpg
import numpy as np
from quant_monitor.common import db_options
from .history import ROOT
from lean.annaly.quotes import DT


async def build():
    root = ROOT / "markets"
    root.mkdir(exist_ok=True)
    files = sorted((ROOT.parent / "market-downloads").glob("tick-index-v1-*.sqlite"))
    manifest = {}
    wire = np.dtype([("off", ">u2"), ("bid", ">u8"), ("ask", ">u8")])
    for path in files:
        _, _, _, symbol, month, hashcode = path.stem.split("-")
        room = "titan" if symbol != "XAUUSD" else "ninja"
        con = await asyncpg.connect(**db_options("qm_" + room))
        try:
            valid = {
                r[0]
                for r in await con.fetch(
                    "SELECT (extract(epoch FROM at)/60)::bigint FROM histdata_tick_minutes WHERE symbol=$1",
                    symbol,
                )
            }
            assert (
                await con.fetchval(
                    "SELECT count(*) FROM histdata_tick_archives WHERE symbol=$1 AND csv_hash=$2",
                    symbol,
                    hashcode,
                )
                == 1
            )
        finally:
            await con.close()
        dest = root / ("hist-" + symbol + "-" + month + ".ticks")
        size = 0
        with (
            sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db,
            dest.with_suffix(".part").open("wb") as out,
        ):
            from itertools import groupby

            for minute, grp in groupby(
                db.execute("SELECT minute,payload FROM chunks ORDER BY minute,rowid"),
                lambda r: r[0],
            ):
                if minute not in valid:
                    continue
                q = np.frombuffer(
                    b"".join(zlib.decompress(x[1]) for x in grp), dtype=wire
                )
                if not len(q) or np.any(q["ask"] < q["bid"]) or np.any(q["bid"] == 0):
                    continue
                if np.any(q["off"][1:] < q["off"][:-1]):
                    q = q[np.argsort(q["off"], kind="stable")]
                a = np.empty(len(q), DT)
                a["ms"] = int(minute) * 60000 + q["off"].astype("int64")
                for k in ("bid", "ask"):
                    a[k] = q[k].astype(float) / 1e6
                out.write(a.tobytes())
                size += len(q)
        dest.with_suffix(".part").replace(dest)
        manifest[dest.name] = {"csv_sha256": hashcode, "ticks": size}
    (root / "histdata.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    asyncio.run(build())
