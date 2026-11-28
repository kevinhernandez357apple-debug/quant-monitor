"""Triage OCR privato. Le stringhe OCR non modificano i prezzi del registro."""

import argparse
import json
import os
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path.home() / ".local/share/quant-monitor/annaly/TELEGRAM-ANNALY-01"


def scan(root, tess, ffmpeg, n, watch):
    out = root / "ocr"
    out.mkdir(exist_ok=True, mode=0o700)
    posts = {r["id"]: r for r in (json.loads(x) for x in (root / "posts.jsonl").open())}
    media = root / "media"
    started = time.monotonic()

    def ocr(path):
        p = out / (path.stem + ".json")
        typ = path.suffix
        try:
            if typ == ".jpg":
                with Image.open(path) as im:
                    im = im.convert("RGB")
                    im.thumbnail((1250, 1250))
                    with tempfile.NamedTemporaryFile(suffix=".png") as pre:
                        im.save(pre.name)
                        t = subprocess.check_output(
                            [tess, pre.name, "stdout", "-l", "eng", "--psm", "11"],
                            stderr=subprocess.DEVNULL,
                            timeout=60,
                        ).decode(errors="replace")
                doc = dict(type="single-image", text=t)
            elif typ in (".mp4", ".webm"):
                with tempfile.TemporaryDirectory() as td:
                    d = Path(td)
                    duration = float(
                        subprocess.check_output(
                            [
                                str(Path(ffmpeg).with_name("ffprobe")),
                                "-v",
                                "error",
                                "-show_entries",
                                "format=duration",
                                "-of",
                                "csv=p=0",
                                str(path),
                            ],
                            stderr=subprocess.DEVNULL,
                            timeout=20,
                        )
                    )
                    frames = []
                    for j, at in enumerate(
                        (duration * 0.1, duration * 0.5, duration * 0.9)
                    ):
                        fn = d / f"{j}.png"
                        subprocess.run(
                            [
                                ffmpeg,
                                "-nostdin",
                                "-loglevel",
                                "error",
                                "-threads",
                                "1",
                                "-ss",
                                str(at),
                                "-i",
                                str(path),
                                "-frames:v",
                                "1",
                                "-vf",
                                "scale=800:-2",
                                str(fn),
                            ],
                            timeout=30,
                            check=False,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        if not fn.exists():
                            # Seek the preceding real video frame when the fractional position is after the last one.
                            pts = subprocess.check_output(
                                [
                                    str(Path(ffmpeg).with_name("ffprobe")),
                                    "-v",
                                    "error",
                                    "-select_streams",
                                    "v:0",
                                    "-show_frames",
                                    "-show_entries",
                                    "frame=best_effort_timestamp_time",
                                    "-of",
                                    "json",
                                    str(path),
                                ],
                                timeout=40,
                            )
                            times = [
                                float(v["best_effort_timestamp_time"])
                                for v in json.loads(pts)["frames"]
                                if "best_effort_timestamp_time" in v
                            ]
                            idx = max(
                                (k for k, ts in enumerate(times) if ts <= at), default=0
                            )
                            at = times[idx]
                            subprocess.run(
                                [
                                    ffmpeg,
                                    "-nostdin",
                                    "-loglevel",
                                    "error",
                                    "-threads",
                                    "1",
                                    "-i",
                                    str(path),
                                    "-frames:v",
                                    "1",
                                    "-vf",
                                    f"select=eq(n\\,{idx}),scale=800:-2",
                                    str(fn),
                                ],
                                timeout=30,
                                check=True,
                                stderr=subprocess.DEVNULL,
                            )
                        text = subprocess.check_output(
                            [tess, str(fn), "stdout", "-l", "eng", "--psm", "11"],
                            stderr=subprocess.DEVNULL,
                            timeout=40,
                        ).decode(errors="replace")
                        frames.append(dict(at=at, text=text))
                    doc = dict(type="video-frames", duration=duration, frames=frames)
            else:
                doc = dict(type="animated-sticker")
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            doc = dict(type="error", error=type(e).__name__)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False))
        tmp.replace(p)

    with ThreadPoolExecutor(n) as pool:
        while True:
            todo = [
                p
                for p in media.iterdir()
                if p.stem.isdigit() and not (out / (p.stem + ".json")).exists()
            ]
            todo.sort(
                key=lambda p: (
                    p.suffix != ".jpg",
                    bool(posts[int(p.stem)]["text"]),
                    int(p.stem),
                )
            )
            if todo:
                list(pool.map(ocr, todo[:100]))
            elif (
                not watch
                or time.monotonic() - started > 1800
                or len(list(out.glob("*.json")))
                >= sum(
                    r["media"] in ("MessageMediaPhoto", "MessageMediaDocument")
                    for r in posts.values()
                )
            ):
                return
            else:
                time.sleep(3)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--tesseract", default="tesseract")
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--watch", action="store_true")
    p.add_argument(
        "--retry-errors",
        action="store_true",
        help="Riprova le letture OCR fallite in un precedente passaggio.",
    )
    a = p.parse_args()
    if a.retry_errors:
        for prior in (a.root / "ocr").glob("*.json"):
            if json.loads(prior.read_text()).get("type") == "error":
                prior.unlink()
    scan(a.root, a.tesseract, a.ffmpeg, a.workers, a.watch)
