#!/usr/bin/env python3
"""Fill uploaded short Shorts by themselves (owner 1 Dec 2026: "keep Wed 09:00" — the API quota resets at 09:00 Oslo, so
nobody has to be awake): the owner uploads the week's files as drafts (each file name carries its q-number, e.g.
"01 Wed 02 09-00 q04 sh-12 no word for is.mp4" → Studio's draft title); this finds each draft by that q-number in the
week specs (data/short-shorts/*.json), runs `youtube_api.py fill <stem> <id> --publish-at <slot> --apply`, marks the
sheet, and shows one desktop notification. A slot that has already passed is published at once (fill does that).

    ~/.local/share/2min-yt/venv/bin/python tools/short_shorts_fill.py [--apply]

Run by the user timer 2min-shorts-fill.timer (09:02, 12:00, 16:00, 20:00). Re-runs are safe: drafts that already have
a schedule, public videos and marked sheets are skipped.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from youtube_api import yt, my_videos   # noqa: E402


def main():
    apply = "--apply" in sys.argv
    shorts = {}
    for f in sorted((ROOT / "data" / "short-shorts").glob("*.json")):
        for s in json.loads(f.read_text(encoding="utf-8"))["shorts"]:
            shorts[s["stem"].split("-")[0]] = s
    done, failed = [], []
    try:
        videos = my_videos(yt("arabic"))
    except Exception as e:   # the day's API quota is used up: a pause, not a failure (no failure e-mails)
        if "quotaExceeded" in str(e):
            print("::warning::YouTube API quota used up for today — the next run after the 09:00 reset fills the drafts")
            return
        raise
    for v in videos:
        st = v["status"]
        if st["privacyStatus"] != "private" or st.get("publishAt"):
            continue                                   # only unscheduled drafts
        m = re.search(r"\b(q\d\d[a-z]?)\b", v["snippet"]["title"])
        if not m or m.group(1) not in shorts:
            continue
        s = shorts[m.group(1)]
        sheet = ROOT / "videos" / f"{s['stem']}-upload.md"
        if "Uploaded + filled by Claude" in sheet.read_text(encoding="utf-8"):
            continue
        cmd = [sys.executable, str(ROOT / "tools" / "youtube_api.py"), "fill", "--publish-at", s["slot"]] + \
              (["--apply"] if apply else []) + ["--", s["stem"], v["id"]]   # "--": ids may start with "-"
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        print(f"== {m.group(1)} {v['id']} → {s['slot']}\n{r.stdout[-700:]}{r.stderr[-500:]}")
        if r.returncode != 0:
            failed.append(m.group(1)); continue
        if apply:   # read back: on 2 Dec the tags of one fresh upload didn't stick (0 tags) — re-apply them once
            yy = yt("arabic")
            got = yy.videos().list(part="snippet", id=v["id"]).execute()["items"][0]["snippet"]
            want = [t.strip() for t in re.search(r"## Tags\n\n```\n(.+?)\n```", sheet.read_text(encoding="utf-8"), re.S).group(1).split(",")]
            if not got.get("tags") and want:
                got["tags"] = want; got.pop("thumbnails", None); got.pop("localized", None)
                yy.videos().update(part="snippet", body={"id": v["id"], "snippet": got}).execute()
                print(f"  tags were missing — re-applied {len(want)}")
        if apply:
            text = sheet.read_text(encoding="utf-8")
            text = re.sub(r"(\*\*Thumbnail:\*\*[^\n]*\n)", lambda mm: mm.group(1) + f"> ✅ **Uploaded + filled by Claude** — video id `{v['id']}` "
                          f"(auto-fill, scheduled {s['slot']} Oslo)\n", text, count=1)
            sheet.write_text(text, encoding="utf-8")
        done.append(m.group(1))
    print(f"filled: {done or '—'} · failed: {failed or '—'}")
    if apply and (done or failed):
        os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")
        msg = f"{len(done)} Shorts filled + scheduled" + (f" · {len(failed)} failed: {', '.join(failed)}" if failed else "")
        try:
            subprocess.run(["notify-send", "2 Minute Arabic", msg], check=False)
        except FileNotFoundError:   # GitHub runner
            pass


if __name__ == "__main__":
    main()
