#!/usr/bin/env python3
"""Frame check sheet for short Shorts: the hook frame, the middle of every scene and the middle of every pause (YOUR TURN
label) in one row per video — look at it before any hand-over (cards/labels/captions never on faces).

    python3 tools/check_sheet.py out.png q05-sami-sleep-skit q06-girls-names-01 …
"""
import json, pathlib, subprocess, sys
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parent.parent
out, stems = sys.argv[1], sys.argv[2:]
rows = []
for stem in stems:
    mp4 = next(p for p in sorted((ROOT / "output" / stem).glob("*.mp4")) if "-lift" not in p.name)
    tl = json.loads((ROOT / "audio" / stem / "timeline.json").read_text(encoding="utf-8"))
    ts = [0.6] + [round((s["start"] + s["end"]) / 2, 2) for s in tl["scenes"]] + [round((p["start"] + p["end"]) / 2, 2) for p in tl["pauses"]]
    ts = sorted(set(ts))[:12]
    tiles = []
    for t in ts:
        f = pathlib.Path("/tmp/claude-1000") / f"cs-{stem}-{t}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", "-vf", "scale=216:384", str(f)], check=True)
        im = Image.open(f).convert("RGB"); ImageDraw.Draw(im).text((4, 4), f"{stem[:3]} {t}s", fill="red"); tiles.append(im)
    row = Image.new("RGB", (216 * 12, 384), "white")
    for k, im in enumerate(tiles): row.paste(im, (216 * k, 0))
    rows.append(row)
sheet = Image.new("RGB", (216 * 12, 384 * len(rows)), "white")
for k, r in enumerate(rows): sheet.paste(r, (0, 384 * k))
sheet.save(out); print(out, len(rows), "rows")
