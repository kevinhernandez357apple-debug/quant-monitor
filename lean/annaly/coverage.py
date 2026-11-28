"""Ricontrolla gli ID mancanti e i sei sondaggi con le normali richieste in sola lettura."""

import asyncio
import json

from telethon import errors

from quant_monitor.common import credentials, initialize, personal, private_json

from .census import ROOT, active, now, record


async def main():
    initialize()
    rows = {r["id"]: r for r in (json.loads(s) for s in (ROOT / "posts.jsonl").open())}
    lock = json.loads((ROOT / "census-prereg.json").read_text())
    ids = sorted(set(range(lock["first_id"], lock["last_id"] + 1)) - rows.keys())
    polls = [r["id"] for r in rows.values() if r["media"] == "MessageMediaPoll"]
    c = personal(credentials(), receive_updates=False)
    await c.connect()
    try:
        peer = await active(c)
        found, poll_data = [], []
        for off in range(0, len(ids + polls), 80):
            while True:
                try:
                    page = await c.get_messages(peer, ids=(ids + polls)[off : off + 80])
                    break
                except errors.FloodWaitError as e:
                    await asyncio.sleep(e.seconds + 1)
            for m in page:
                if not m:
                    continue
                if m.id in ids:
                    found.append(record(m))
                if m.id in polls:
                    poll = m.media.poll
                    poll_data.append(
                        dict(
                            id=m.id,
                            question=poll.question.text,
                            answers=[v.text.text for v in poll.answers],
                        )
                    )
        native = await c.get_messages(peer, limit=1)
        private_json(
            ROOT / "coverage.json",
            dict(
                utc=now(),
                id_gap_count=len(ids),
                directly_recovered=found,
                sampled_latest_id=native[0].id,
                native_total=native.total,
                polls=poll_data,
            ),
        )
        print(
            "ID assenti:",
            len(ids),
            "Recuperati:",
            len(found),
            "Sondaggi:",
            len(poll_data),
            "Conteggio server:",
            native.total,
        )
    finally:
        await c.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
