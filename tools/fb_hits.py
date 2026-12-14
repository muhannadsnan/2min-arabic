#!/usr/bin/env python3
"""One proven Instagram hit a day on the Facebook Page (owner 2026-10-31: "start publishing with the best videos we
have, then the next one"). Every Reel posted to the Page before the Meta app went Live (30 Oct 2026) was only
visible to app roles, so Facebook has never shown our best videos to anyone.

    python3 tools/fb_hits.py [--dry-run]     # GitHub: .github/workflows/facebook-hits.yml, 12:00 Oslo

Takes the first line of data/fb-hits.txt (Instagram media id, best first), downloads that Reel and its caption
through the Instagram API, posts it to the Page and removes the line (the workflow commits the file).
"""
import atexit
import datetime
import pathlib
import shutil
import sys
import tempfile
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import facebook_api as fb    # noqa: E402
import instagram_api as ig   # noqa: E402

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "fb-hits.txt"
ROOT_DONE = LIST.with_name("fb-hits-posted.txt")   # posted ids, best first: the next round when the list ends


def _scratch():
    """A temp folder that is removed when the script exits (bare mkdtemp folders piled up in /tmp, 2026-10-31)."""
    d = tempfile.mkdtemp(); atexit.register(shutil.rmtree, d, True); return d


def main():
    lines = LIST.read_text(encoding="utf-8").splitlines()
    # GitHub starts scheduled runs late or skips them (31 Oct: 5 h late) → the workflow runs several times a day and
    # only the first one posts: "# last posted: YYYY-MM-DD" (Oslo date) in the list
    now = datetime.datetime.now(ZoneInfo('Europe/Oslo'))
    today = f"# last posted: {now:%Y-%m-%d}"
    if now.hour < 11 and "--force" not in sys.argv:   # 8–14 Dec: GitHub's backup runs came 13–15 h late (01:30–05:30 Oslo)
        print(f"too early ({now:%H:%M} Oslo) — the hit posts from 11:00, main trigger 12:00"); return   # and took the day's post
    if today in lines and "--force" not in sys.argv:
        print(f"already posted today ({today[16:]})"); return
    todo = [i for i, l in enumerate(lines) if l.strip() and not l.startswith("#")]
    if not todo:   # the list ran out → start again from the best ones (owner 2026-11-02): Facebook shows them to new people
        lines += [l.split("#")[0].strip() + "  # repeat" for l in (ROOT_DONE.read_text().splitlines() if ROOT_DONE.exists() else [])]
        todo = [i for i, l in enumerate(lines) if l.strip() and not l.startswith("#")]
        if not todo:
            print("fb-hits.txt is empty — nothing to post"); return
        ROOT_DONE.write_text("")
    # Instagram gives no media_url for Reels with Instagram-library music (27 Nov: the "2 minutes a day" Reel failed
    # the run) → mark such a line "# no file:" and take the next one, so one Reel never blocks the daily post
    while True:
        i = todo[0]; mid = lines[i].split()[0]
        if mid.startswith("release:") or "media_url" in ig.call(mid, fields="media_url"):
            break
        print(f"{mid}: Instagram gives no video file (licensed music?) — skipped")
        lines[i] = "# no file: " + lines[i]; todo = todo[1:]
        if not todo:
            LIST.write_text("\n".join(lines) + "\n", encoding="utf-8"); print("nothing postable left"); return
    tmp = pathlib.Path(_scratch()) / "v.mp4"
    if mid.startswith("release:"):
        # a video made only for the Page (owner 2026-11-11: a fresh-look version instead of reposting the same Reel):
        # an encrypted bundle (video.mp4 + caption.txt) in the private-key `fb-extra` release, like the Instagram queues
        import os, subprocess
        name = mid.split(":", 1)[1]; w = tmp.parent
        if "--dry-run" in sys.argv:
            print(f"{name}: (fb-extra bundle)"); print("dry run"); return
        subprocess.run(["gh", "release", "download", "fb-extra", "-p", name, "-D", str(w)], check=True)
        (w / "key").write_text(os.environ["IG_QUEUE_KEY"])
        subprocess.run(f'openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"{w / "key"}" -in "{w / name}" | tar -xf - -C "{w}"',
                       shell=True, check=True)
        (w / "video.mp4").rename(tmp); cap = (w / "caption.txt").read_text(encoding="utf-8").strip()
        print(f"{name}: {cap.splitlines()[0][:80]}")
    else:
        m = ig.call(mid, fields="media_url,caption,timestamp")
        cap = (m.get("caption") or "").strip()
        print(f"{mid}: {cap.splitlines()[0][:80] if cap else ''}")
        if "--dry-run" in sys.argv:
            print("dry run"); return
        urllib.request.urlretrieve(m["media_url"], tmp)
    vid = fb.post_video(tmp, cap)
    print(f"✅ Facebook: {vid} · {len(todo) - 1} hits left")
    with ROOT_DONE.open("a") as f: f.write(mid + "\n")
    del lines[i]
    lines = [l for l in lines if not l.startswith("# last posted:")] + [today]
    LIST.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
