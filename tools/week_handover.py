#!/usr/bin/env python3
"""Copy checked short Shorts into ~/Downloads/to confirm/week-N/ in posting order, named so the auto-fill can find them:
"NN Day DD HH-MM qNN sh-LEN name.mp4" (Studio keeps the file name as the draft title; tools/short_shorts_fill.py reads qNN).

    python3 tools/week_handover.py data/short-shorts/2026-12-07.json week-1 q10 q11 …   (only the listed, checked ones)
"""
import datetime as dt, json, pathlib, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
spec, folder, want = sys.argv[1], sys.argv[2], set(sys.argv[3:])
W = pathlib.Path.home() / "Downloads" / "to confirm" / folder; W.mkdir(parents=True, exist_ok=True)
k = 0
# posting order = slot order (slots move: on 4 Dec the skits went to Thu/Fri and kept their old numbers)
for s in sorted(json.loads(pathlib.Path(spec).read_text(encoding="utf-8"))["shorts"], key=lambda s: s["slot"]):
    q = s["stem"].split("-")[0]
    if "Uploaded + filled by Claude" in (ROOT / "videos" / f"{s['stem']}-upload.md").read_text(encoding="utf-8"):
        continue                         # already on YouTube (e.g. Reading Challenge 1)
    k += 1
    if q not in want:
        continue
    mp4 = next(p for p in sorted((ROOT / "output" / s["stem"]).glob("*.mp4")) if "-lift" not in p.name)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                               capture_output=True, text=True).stdout)
    d = dt.datetime.strptime(s["slot"], "%Y-%m-%d %H:%M")
    name = " ".join(s["stem"].split("-")[1:]).replace(" 01", "").replace(" 02", " 2").replace(" 03", " 3").replace(" 04", " 4")
    dst = W / f"{k:02d} {d:%a %d %H-%M} {q} sh-{round(dur)} {name}.mp4"
    shutil.copy(mp4, dst)
    thumb = ROOT / "data" / "short-shorts" / "thumbs" / f"{s['stem']}.jpg"
    if not thumb.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.6", "-i", str(mp4), "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "5", str(thumb)], check=True)
    print(dst.name)
