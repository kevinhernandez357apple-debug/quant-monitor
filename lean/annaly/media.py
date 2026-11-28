"""Archivia nel deposito privato gli allegati della sola coorte Annaly già fissata."""

import asyncio
import json

from telethon import errors

from quant_monitor.common import credentials, initialize, personal, private_json

from .census import ROOT, active


async def main():
    initialize()
    obs = [json.loads(l) for l in (ROOT / "posts.jsonl").open()]
    # Photos with unlabelled plans first, then the remaining image and video history.
    obs = [
        x for x in obs if x["media"] in ("MessageMediaPhoto", "MessageMediaDocument")
    ]
    obs.sort(key=lambda x: (x["mime"] is not None, bool(x["text"]), x["id"]))
    dst = ROOT / "media"
    dst.mkdir(mode=0o700, exist_ok=True)
    c = personal(credentials(), receive_updates=False)
    await c.connect()
    failures = []
    try:
        e = await active(c)
        for i in range(0, len(obs), 72):
            part = [
                x for x in obs[i : i + 72] if not any(dst.glob(str(x["id"]) + ".*"))
            ]
            if not part:
                continue
            while True:
                try:
                    messages = await c.get_messages(e, ids=[x["id"] for x in part])
                    break
                except errors.FloodWaitError as exc:
                    await asyncio.sleep(exc.seconds + 1)
            limit = asyncio.Semaphore(5)

            async def save(m):
                if not m or not m.media:
                    return
                ext = (
                    ".jpg"
                    if m.photo
                    else ".mp4"
                    if m.document.mime_type == "video/mp4"
                    else ".webm"
                    if m.document.mime_type == "video/webm"
                    else ".tgs"
                )
                path = dst / (str(m.id) + ext)
                async with limit:
                    for attempt in range(3):
                        temp = dst / ("inprogress-" + str(m.id))
                        try:
                            with temp.open("wb") as out:
                                await c.download_media(m, file=out)
                            if not temp.stat().st_size:
                                raise IOError("Allegato vuoto")
                            temp.replace(path)
                            return
                        except errors.FloodWaitError as exc:
                            await asyncio.sleep(exc.seconds + 1)
                        except (TimeoutError, OSError):
                            await asyncio.sleep(2 + attempt)
                    failures.append(m.id)

            await asyncio.gather(*(save(m) for m in messages))
            private_json(
                ROOT / "media-progress.json",
                dict(processed=i + len(part), total=len(obs), failures=failures),
            )
    finally:
        await c.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
