"""Examine member-visible media privately. Attachments and OCR never enter public reports."""

import asyncio, json, os, subprocess
from pathlib import Path
from quant_monitor.common import credentials, personal, initialize
from quant_monitor.history_study import member_room
from .history import ROOT


async def main():
    initialize()
    dest = ROOT / "media"
    dest.mkdir(mode=0o700, exist_ok=True)
    c = personal(credentials(), receive_updates=False)
    await c.connect()
    results = []
    try:
        for f in sorted((ROOT / "storico").glob("*.jsonl")):
            rows = [json.loads(x) for x in f.open()]
            ids = [x["id"] for x in rows if x["media"] == "MessageMediaPhoto"]
            if not ids:
                continue
            channel, _ = await member_room(c, f.stem)
            msgs = await c.get_messages(channel, ids=ids)
            for m in msgs:
                if not m or not m.photo:
                    continue
                path = dest / f"{f.stem}-{m.id}.jpg"
                if not path.exists():
                    await c.download_media(m, file=str(path), thumb=-1)
                if path.is_file():
                    prefix = Path(os.environ.get("QM_OCR_PREFIX", "/usr"))
                    env = {
                        **os.environ,
                        "LD_LIBRARY_PATH": str(prefix / "lib/x86_64-linux-gnu"),
                        "TESSDATA_PREFIX": str(
                            prefix / "share/tesseract-ocr/5/tessdata"
                        ),
                    }
                    run = subprocess.run(
                        [
                            str(prefix / "bin/tesseract"),
                            str(path),
                            "stdout",
                            "--psm",
                            "11",
                        ],
                        env=env,
                        capture_output=True,
                        text=True,
                    )
                    results.append(
                        dict(
                            room=f.stem,
                            id=m.id,
                            reply=m.reply_to_msg_id,
                            ocr=run.stdout,
                            status=run.returncode,
                        )
                    )
    finally:
        await c.disconnect()
    (dest / "ocr.json").write_text(json.dumps(results, ensure_ascii=False))
    print("immagini:", len(results))


if __name__ == "__main__":
    asyncio.run(main())
