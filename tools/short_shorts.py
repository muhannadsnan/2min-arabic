#!/usr/bin/env python3
"""Short Shorts (owner 2026-12-01): build a week of 10–20 s Shorts from one JSON spec — the scripts, pictures, chalk
boards, prompts.json and upload sheets — ready for make_audio → (talk_scenes) → assemble → final_check.

    python3 tools/short_shorts.py data/short-shorts/2026-12-07.json [--only q05,q06] [--sheets-only]

Spec: {"week": "...", "shorts": [ {...}, ... ]}. Each short:
  stem, slot ("2026-12-07 13:00", Oslo), format, title, thumb [line1, line2, arabic], search "…", desc "…",
  items [[translit, meaning, arabic]], tags [...], pinned "…", existing (true = script already made: sheet only),
  scenes [{name, img, card [ar, tr, en] | null, says [[speaker, text]], pause s | null, captions, hook {…},
          strip [[language, sentence], …] (the card in 3 more languages at the bottom; [..] = red)}],
  cards "wide" (sentence Shorts: full-width card, Arabic the biggest line — owner 4 Dec),
  sfx [[scene, name]], band (hook band end for two-shots)
img: {"file": path, "shift": f} · {"board": word} · {"sweep": word} · {"mark": [word, "4+5"]} · {"pair": "a|b"}
     · {"talk": bg-name} (two-shot Sami + Lina) · {"same": n}
Card transliterations are written in the old style and simplified here (tools/simple_translit.py, owner 29 Nov);
the Arabic on cards and boards has no vowel marks (owner 1 Dec: "simplicity for complete beginners").
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from simple_translit import simplify, mark_ain   # noqa: E402

BOARD = ROOT / "images" / "l02-baa" / "board.png"
FULL_COURSE = "Learn Arabic for Beginners: Full Course from Zero (28 Minutes) | Episode 1"
FULL_COURSE_URL = "https://youtu.be/IA1Pz7onW8g"
PLAYLIST = "Arabic in 10 Seconds"
TWO_SHOT = [{"who": "sami", "set": "sami_side_free", "x": 0.27, "h": 0.66},
            {"who": "lina", "set": "lina_side", "x": 0.73, "h": 0.66}]
LRI, PDI = "⁧", "⁩"
LEARNER_AR = ["تعليم اللغة العربية لغير الناطقين بها", "تعليم عربي للاجانب"]
NICHE = ["learn arabic", "arabic for beginners", "arabic shorts", "shorts"]


def tr(ar, t):
    return simplify(mark_ain(ar, t))


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def build_scene_images(stem, scenes, img_dir):
    pre = stem.split("-")[0]
    prompts = []
    for k, sc in enumerate(scenes, 1):
        img, e = sc["img"], {"s": k}
        out = img_dir / f"s{k:02d}.png"
        if "file" in img:
            shutil.copy(ROOT / img["file"], out)
            e["shift"] = img.get("shift", 0)
            if not img.get("shift"):
                e["noshift"] = True
        elif "board" in img:
            run(sys.executable, ROOT / "tools/images/read_sweep.py", BOARD, img["board"], "--still", out)
            e.update({"shift": 0, "noshift": True, "motion": "still"})
        elif "sweep" in img:
            run(sys.executable, ROOT / "tools/images/read_sweep.py", BOARD, img["sweep"], "--lit", out,
                "--clip", ROOT / "library/sets/scenes" / f"{pre}-s{k:02d}.mp4", "--seconds", "0.8")
            e.update({"clip": f"sets/scenes/{pre}-s{k:02d}", "clip_mode": "once", "hold": 0, "shift": 0, "noshift": True,
                      "motion": "still"})
        elif "mark" in img:
            run(sys.executable, ROOT / "tools/images/letter_word.py", out, img["mark"][0], "--mark", img["mark"][1], "--board", BOARD)
            e.update({"shift": 0, "noshift": True, "motion": "still"})
        elif "pair" in img:
            run(sys.executable, ROOT / "tools/images/letter_word.py", out, img["pair"], "--board", BOARD)
            e.update({"shift": 0, "noshift": True, "motion": "still"})
        elif "table" in img:   # word + English + 7-language table (owner 4 Dec: "arabic words in famous languages")
            run(sys.executable, ROOT / "tools/images/word_table.py", BOARD, out, json.dumps(img["table"], ensure_ascii=False))
            e.update({"shift": 0, "noshift": True, "motion": "still",
                      "turn_y": 1575,      # YOUR TURN under the board: at 1400 it hid "yellow = from Arabic" (4 Dec)
                      "captions_mv": 1565})   # captions on the wall above the board → the whole board for the table
        elif "talk" in img:
            e.update({"clip": f"sets/scenes/{pre}-s{k:02d}", "clip_mode": "loop", "shift": 0, "noshift": True,
                      "talk": {"bg": f"library/backgrounds/{img['talk']}.png", "layers": TWO_SHOT}})
        elif "same" in img:   # inherit the repeated scene's shift (assemble merges its options) — q20's horse jumped
            e.update({"same": img["same"]})
        e["captions"] = sc.get("captions") or ("card" if sc.get("card") else "top")
        if sc.get("hook"):
            e["hook"] = {**sc["hook"], "seconds": 1.5}
        if sc.get("strip"):   # the card's sentence in 3 more languages, at the bottom (owner 4 Dec)
            e["strip"] = sc["strip"]
        prompts.append(e)
    for e in prompts:   # assemble merges a "same" scene's picture options but not its label/caption heights
        if "same" in e:
            src = prompts[e["same"] - 1]
            e.update({k: src[k] for k in ("turn_y", "captions_mv") if k in src})
    return prompts


def script_text(s):
    rows = [("Format", f"Short Short — {s['format']} (owner 1 Dec 2026: 10–20 s, no intro, no outro, it loops)"),
            ("Target length", s.get("length", "~12 s")),
            ("Words", " · ".join(i[2] for i in s["items"])),
            ("Voices", "narrator = owner's clone (English only) · Arabic = the owner (and Koki as Lina) → **AI label: No**"),
            ("Look", "semi-3D (pictures from earlier videos, the reading-series chalkboard, or Sami & Lina two-shots)"),
            ("Real search", s.get("search", "")),
            ("YouTube title", "`" + s["title"].replace("|", "\\|") + "`"),
            ("Thumbnail text", f"\"{s['thumb'][0]}\" / \"{s['thumb'][1]}\"" + (f" + {s['thumb'][2]}" if s['thumb'][2] else "")),
            ("Ends", "on the last answer (loops)"),
            ("Recording", "reused (reuse_recordings.py) — no new recording")]
    out = [f"# {s['title'].split(' | ')[0]}", "", "| | |", "|---|---|"] + [f"| **{a}** | {b} |" for a, b in rows] + ["", "---", ""]
    for k, sc in enumerate(s["scenes"], 1):
        out.append(f"### 🎬 Scene {k} — {sc['name']}\n")
        img = sc["img"]
        desc = img.get("file") or img.get("board") or img.get("sweep") or (img["table"]["ar"] + " + 7-language table" if "table" in img else "") or (img.get("mark") or [""])[0] or img.get("pair") or \
            (f"Sami and Lina, {img['talk']}" if "talk" in img else f"same as scene {img.get('same')}")
        out.append(f"🖼️ **Image:** {desc}")
        if sc.get("card"):
            ar, t, en = sc["card"]
            out.append(f"🔤 **On screen:** {ar} · *{tr(ar, t)}* · {en}")
        out.append("")
        for sp, text in sc.get("says", []):
            out.append(f"```say:{sp}\n{text}\n```")
        if sc.get("pause"):
            out.append(f"⏸️ **Pause {sc['pause']}s** · keep")
        out.append("")
    return "\n".join(out)


def sheet_text(s, slug):
    # light fill (owner 2026-12-01: "do we really need all the long setup?"): a Short's description is barely seen and
    # its links aren't clickable → hook + the words + 3 hashtags; ~10 tags; no caption file (burned in)
    items = "\n".join(f"{tr(a, t)} — {m} — {LRI}{a}{PDI}" for t, m, a in s["items"])   # same simple spelling as the cards (owner 29 Nov)
    desc = f"{s['desc']}\n\n{items}\n\nFull course from zero: see the related video 👆\n\n#learnarabic #arabicforbeginners #2minutearabic"
    tags = (s["tags"][:7] + [LEARNER_AR[0], "learn arabic", "arabic for beginners"])[:10]
    day = s["slot"]
    md = f"""# Short Short · Upload sheet — {s['stem']}

**File to upload:** `output/{s['stem']}/{slug}.mp4` (vertical → **Short**)
**Thumbnail:** Upload file → `data/short-shorts/thumbs/{s['stem']}.jpg`

## Fast way (Claude fills everything)

1. Studio → **Create → Upload** → the week's files (all at once is fine) → in each: **Related video = {FULL_COURSE}** → close (stays private/draft). Nothing else (owner 1 Dec: light fill — no Education settings).
2. Tell Claude "uploaded". Claude fills everything and schedules it (**{day} Oslo**).
3. After it's live (desktop notification): pin the comment.

## Title

```
{s['title']}
```

## Description

```
{desc}
```

## Tags

```
{", ".join(tags)}
```

## Settings

| Setting | Value |
|---|---|
| Playlist | {PLAYLIST} |
| Audience | No, it's not made for kids |
| **AI use** | **No — your own recorded Arabic (and Koki's), your own cloned English voice, and illustrations.** |
| Paid promotion | No |
| Related video | {FULL_COURSE} |
| Category | Education |
| Video + title/description language | English |
| License, embedding, notify subscribers | Standard / ✅ / ✅ |
| Shorts remixing | Allow video and audio remixing |
| Visibility | Schedule: {day} Oslo |

Automatic dubbing stays **OFF** (channel setting). Light fill (owner 1 Dec): no caption tracks — the captions are burned in.

## Pinned comment (after it's live)

```
{s['pinned']}
```
"""
    return md, desc


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("--only", default="")
    ap.add_argument("--sheets-only", action="store_true")
    a = ap.parse_args()
    spec = json.loads(pathlib.Path(a.spec).read_text(encoding="utf-8"))
    only = set(filter(None, a.only.split(",")))
    sys.path.insert(0, str(ROOT / "tools"))
    from assemble import title_slug
    for s in spec["shorts"]:
        if only and s["stem"].split("-")[0] not in only:
            continue
        script = ROOT / "videos" / f"{s['stem']}.md"
        if not s.get("existing") and not a.sheets_only:
            img_dir = ROOT / "images" / s["stem"]; img_dir.mkdir(parents=True, exist_ok=True)
            script.write_text(script_text(s), encoding="utf-8")
            prompts = [{"style": "semi"}] + ([{"sfx": s["sfx"]}] if s.get("sfx") else []) + \
                ([{"cards": s["cards"]}] if s.get("cards") else []) + build_scene_images(s["stem"], s["scenes"], img_dir)
            for e in prompts:
                if e.get("hook") and s.get("band"):
                    e["hook"]["band"] = s["band"]
            (img_dir / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=1), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "tools/reuse_recordings.py"), str(script)], capture_output=True, text=True)
            last = (r.stdout.strip().splitlines() or ["?"])[-1]
            if "0 missing" not in last:
                print(r.stdout)
            print(f"{s['stem']}: {last.split(' → ')[0]}")
        slug = title_slug(script) or s["stem"]
        md, desc = sheet_text(s, slug)
        sheet = ROOT / "videos" / f"{s['stem']}-upload.md"
        done = [l for l in (sheet.read_text(encoding="utf-8").splitlines() if sheet.exists() else []) if "Uploaded + filled by Claude" in l]
        if done:   # never lose the fill mark (ig_refill.py finds Shorts by it)
            md = md.replace(".jpg`\n", ".jpg`\n" + done[0] + "\n", 1)
        sheet.write_text(md, encoding="utf-8")
        (ROOT / "videos" / f"{s['stem']}-description.txt").write_text(desc + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
