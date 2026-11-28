"""Prepara provini privati per distinguere controlli umani, classificazione OCR e prezzi validati."""

import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .ledger import ROOT, private


def has_trade_words(text):
    return bool(
        re.search(r"take p[r|i]ofi|stop los", text, re.I)
        and re.search(r"\bbuy\b|\bsell\b", text, re.I)
    )


def make_contact(images, base, kind, cols, rows, width, height):
    step = cols * rows
    out = []
    for at in range(0, len(images), step):
        sub = images[at : at + step]
        board = Image.new(
            "RGB",
            (cols * width, ((len(sub) + cols - 1) // cols) * (height + 15)),
            "#eeeeee",
        )
        draw = ImageDraw.Draw(board)
        for j, (key, path) in enumerate(sub):
            with Image.open(path) as im:
                thumb = ImageOps.contain(im.convert("RGB"), (width - 1, height))
                x = (j % cols) * width
                y = (j // cols) * (height + 15)
                board.paste(thumb, (x + (width - thumb.width) // 2, y))
                draw.text((x + 2, y + height), str(key), fill="#111111")
        fn = base / f"{kind}-{at // step:02d}.jpg"
        board.save(fn, quality=81)
        out.append(dict(sheet=fn.name, items=[str(k) for k, p in sub]))
    return out


def run(root, ffmpeg, workers):
    out = root / "review" / "all"
    out.mkdir(exist_ok=True, parents=True)
    frames = out / "frames"
    frames.mkdir(exist_ok=True)
    posts = {z["id"]: z for z in map(json.loads, (root / "posts.jsonl").open())}
    imgs = []
    mov = []
    candidates = []
    for f in sorted((root / "ocr").glob("*.json"), key=lambda x: int(x.stem)):
        doc = json.loads(f.read_text())
        i = int(f.stem)
        if doc["type"] == "single-image":
            f = root / "media" / f"{i}.jpg"
            if posts[i]["text"]:
                imgs.append((i, f))
            if has_trade_words(doc["text"]):
                candidates.append((i, f))
        if doc["type"] == "video-frames":
            v = next((root / "media").glob(f"{i}.*"))
            at = []
            for j, fr in enumerate(doc["frames"]):
                name = frames / f"{i}-{j}.png"
                at.append((f"{i}/{j}", name))
                mov.append((i, j, v, fr["at"], name))
            combined = " ".join(fr["text"] for fr in doc["frames"])
            if has_trade_words(combined):
                # three samples per selected video in the visual pool
                candidates.extend(at)

    def extract(rec):
        _, _, src, t, dst = rec
        if dst.exists():
            return
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostdin",
                "-threads",
                "1",
                "-ss",
                str(t),
                "-i",
                str(src),
                "-frames:v",
                "1",
                "-vf",
                "scale=360:-2",
                "-threads",
                "1",
                str(dst),
            ],
            capture_output=True,
        )
        if not dst.exists():
            # nearest representable end frame
            subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-threads",
                    "1",
                    "-sseof",
                    "-0.12",
                    "-i",
                    str(src),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=360:-2",
                    "-threads",
                    "1",
                    str(dst),
                ],
                check=True,
            )

    with ThreadPoolExecutor(workers) as p:
        list(p.map(extract, mov))
    boards = make_contact(imgs, out, "foto", 7, 10, 90, 74)
    boards += make_contact(
        [(f"{i}/{j}", p) for i, j, v, t, p in mov], out, "video", 7, 10, 90, 74
    )
    boards += make_contact(candidates, out, "candidate", 5, 5, 140, 145)
    private(out / "sheets.json", boards)
    print(
        {
            k: len(v)
            for k, v in [
                ("photos", imgs),
                ("video_frames", mov),
                ("candidates_frames", candidates),
            ]
        },
        flush=True,
    )


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    run(a.root, a.ffmpeg, a.workers)
