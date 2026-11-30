#!/usr/bin/env python3
"""A language version of a Short for Instagram that looks like its own video (owner 2026-10-30): the dubbed voice,
subtitles burned in IN THAT LANGUAGE'S SCRIPT, a big hook line in that language — AND different pictures, because
the near-copy filter compares images (9 x03 dubs that only changed the voice stopped getting views; the first
text-only version still looked like the English Reel, owner 2026-10-30):
  · a cover for the first 2.2 s: another character's close-up (talking) on another background, hook on top;
  · the whole video zoomed and shifted a little differently, colour-shifted, in a coloured frame;
  · the yellow badge replaced by a translated badge in the language's colour.

    $TTS tools/ig_lang_version.py <stem> <lang> [--audio hi] [--hook "…"]      ($TTS: needs numpy + PIL)
        → output/<stem>/ig-<lang>.mp4   (Instagram order: hi, ur, id, tr, ms — owner 2026-10-30)

Needs: output/<stem>/<title>-nocap.mp4 (NO_CAPTIONS=1 python3 tools/assemble.py videos/<stem>.md),
output/<stem>/dub-<audio>.m4a (tools/dub_track.py; ur uses hi, ms uses id), dubs/<stem>.json (the translations).
Only the translated narrator lines are burned in — the Arabic is already on the cards.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "animate"))
from compose_talk import keyed, place  # noqa: E402

FONT = {"hi": "Noto Sans Devanagari", "ur": "Noto Nastaliq Urdu", "fa": "Noto Nastaliq Urdu", "bn": "Noto Sans Bengali"}
AUDIO = {"ur": "hi", "ms": "id"}
SIZE = {"ur": 150, "fa": 150, "hi": 96}
# the big hook line in Naskh for Urdu/Persian: libass draws Nastaliq letters into each other at that size ("عربی گفتگو",
# Day 3, 2026-11-05) — the smaller subtitles stay Nastaliq
HOOK_FONT = {"ur": ("Noto Naskh Arabic", 104), "fa": ("Noto Naskh Arabic", 104)}   # Nastaliq renders small at the Latin size
# the look per language: cover character + background, frame colour (RGB), zoom, horizontal shift (-1…1), hue shift
# no rooftop: its skyline is all minarets (owner 2026-10-28: too many mosques)
LOOK = {
    "hi": dict(char="omar", bg="cafe", color=(234, 108, 22), zoom=1.08, shift=-0.6, hue=6),
    "ur": dict(char="sami", bg="alley", color=(21, 128, 61), zoom=1.10, shift=0.6, hue=-6),
    "id": dict(char="lina", bg="desk", color=(200, 38, 38), zoom=1.09, shift=0.0, hue=8),
    "tr": dict(char="waiter", bg="alley", color=(14, 116, 184), zoom=1.11, shift=-0.3, hue=-8),
    "ms": dict(char="lina", bg="cafe", color=(109, 40, 217), zoom=1.08, shift=0.4, hue=4),
}
# owner 2026-11-05: a NEW look on every trial — "the next Indonesian trial should have a different thumbnail/narrator/
# place, so the audience feels it's a new unseen video". LOOK above = the first trials (Day 12, x03 hi/ur); from now on
# pick_look() rotates character × pose × place × frame colour and remembers every choice in data/ig-looks.json.
CHARS, POSES, PLACES = ("omar", "sami", "lina", "waiter"), ("cB", "cA", "close"), ("cafe", "alley", "desk")
COLORS = [(234, 108, 22), (21, 128, 61), (200, 38, 38), (14, 116, 184), (109, 40, 217), (190, 24, 93),
          (13, 148, 136), (161, 98, 7), (79, 70, 229), (220, 38, 38)]
LOOKS = ROOT / "data" / "ig-looks.json"


def pick_look(stem, lang):
    import fcntl
    with open(LOOKS.with_suffix(".lock"), "w") as lk:   # two builds at once lost a choice (2026-11-05): one at a time
        fcntl.flock(lk, fcntl.LOCK_EX)
        return _pick_look(stem, lang)


def _pick_look(stem, lang):
    import hashlib, random
    hist = json.loads(LOOKS.read_text(encoding="utf-8")) if LOOKS.exists() else []
    old = next((h for h in hist if h["stem"] == stem and h["lang"] == lang), None)
    if old:   # a rebuild keeps its look
        return dict(char=old["char"], pose=old["pose"], bg=old["bg"], color=tuple(old["color"]), zoom=old["zoom"],
                    shift=old["shift"], hue=old["hue"])
    mine = [h for h in hist if h["lang"] == lang]                       # this language's earlier trials, oldest first
    same = [h for h in hist if h["stem"] == stem]                       # the other languages of this video
    rnd = random.Random(int(hashlib.md5(f"{stem}/{lang}".encode()).hexdigest()[:8], 16))
    cands = [(c, p, b, col) for c in CHARS for p in POSES for b in PLACES for col in range(len(COLORS))]
    rnd.shuffle(cands)
    def cost(k):
        c, p, b, col = k; x = 0.0
        for age, h in enumerate(reversed(mine[-4:])):                  # the newest counts most
            w = 1.0 / (age + 1)
            x += w * (4 * (h["char"] == c) + 2 * (h["bg"] == b) + 1.5 * (h.get("pose", "cB") == p) + 1.5 * (tuple(h["color"]) == COLORS[col]))
        for h in same:   # 5 languages, 4 narrators: one repeats — then never in the same pose AND place (a near-twin)
            sc = h["char"] == c
            x += 3 * sc + 1 * (h["bg"] == b) + 2 * (tuple(h["color"]) == COLORS[col]) + 3 * (sc and h.get("pose", "cB") == p) + 3 * (sc and h["bg"] == b)
        return x
    c, p, b, col = min(cands, key=cost)
    look = dict(char=c, pose=p, bg=b, color=COLORS[col], zoom=round(rnd.uniform(1.07, 1.11), 3),
                shift=round(rnd.uniform(-0.6, 0.6), 2), hue=rnd.choice([-8, -6, -4, 4, 6, 8]))
    hist.append(dict(stem=stem, lang=lang, **{k: (list(v) if k == "color" else v) for k, v in look.items()}))
    LOOKS.write_text(json.dumps(hist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return look


BADGE = {"hi": "2 मिनट अरबी", "ur": "دو منٹ عربی", "id": "2 Menit Bahasa Arab", "tr": "2 Dakikada Arapça",
         "ms": "2 Minit Bahasa Arab", "es": "Árabe en 2 minutos", "fr": "L'arabe en 2 minutes"}   # es/fr: test 2026-11-11
DAY = {"hi": "दिन", "ur": "دن", "id": "Hari", "tr": "Gün", "ms": "Hari", "es": "Día", "fr": "Jour"}
BADGE_BOX = (188, 70, 891, 149)   # the yellow badge in the 1080×1920 frame (assemble.py BADGE_Y)
W, H, COVER, FPS = 1080, 1920, 2.2, 30


def ts(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def cover_frames(look, folder):
    """The talking close-up on its own background, 8 mouth changes a second → folder/c%03d.png."""
    bg = Image.open(ROOT / "library" / "backgrounds" / f"{look['bg']}.png").convert("RGB")
    s = max(W / bg.width, H / bg.height)
    bg = bg.resize((round(bg.width * s), round(bg.height * s)), Image.LANCZOS)
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    bg = bg.filter(ImageFilter.GaussianBlur(4))
    mean = np.asarray(bg, dtype=np.float32).reshape(-1, 3).mean(axis=0)
    sets = ROOT / "library" / "sets" / "v2"
    pose = look.get("pose", "cB")
    mouths = [sets / f"{look['char']}_{pose}_talk{i}.png" for i in (1, 3, 2, 5, 4, 2)] + [sets / f"{look['char']}_{pose}.png"]
    h = 0.7232 if pose == "cB" else 0.64   # the closer poses carry the face higher: smaller, so the hook clears it
    pics = {m: place(bg.copy(), keyed(str(m)), 0.5, h, mean) for m in set(mouths)}
    for i in range(int(COVER * FPS)):
        pics[mouths[(i * 8 // FPS) % len(mouths)]].save(folder / f"c{i:03d}.png")


def badge_box(out_dir):
    """The yellow badge's real box: its width depends on the label ("ARABIC VOCAB" is wider than "DAY 8" — v02's
    yellow ends stuck out of the plate, 2026-11-30), its height on the progress stars (assemble.py BADGE_Y)."""
    png = out_dir / "cards" / "badge.png"
    if not png.exists():
        return BADGE_BOX
    bb = Image.open(png).convert("RGBA").split()[3].getbbox()
    prompts = ROOT / "images" / out_dir.name / "prompts.json"
    entries = json.loads(prompts.read_text(encoding="utf-8")) if prompts.exists() else []
    by = 165 if any(isinstance(e, dict) and "stars" in e for e in entries) else 40
    return (bb[0], by + bb[1], bb[2], by + bb[3])


def frame_overlay(look, path, box0=BADGE_BOX):
    """Coloured frame + the badge plate (covers the yellow badge wherever the zoom moved it)."""
    z, ox, oy = look["zoom"], crop_x(look), 0
    x0, y0, x1, y1 = box0
    box = (x0 * z - ox - 26, y0 * z - oy - 14, x1 * z - ox + 26, y1 * z - oy + 14)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W - 1, H - 1), outline=look["color"] + (255,), width=16)
    d.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=look["color"] + (255,), outline=(255, 255, 255, 255), width=5)
    im.save(path)
    return box


def crop_x(look):
    spare = W * look["zoom"] - W
    return round(spare / 2 * (1 + look["shift"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stem"); ap.add_argument("lang")
    ap.add_argument("--audio"); ap.add_argument("--hook", help="hook line in that language (default: the first sentence)")
    ap.add_argument("--char", help="force the cover character (sami/omar/waiter — the narrator is a man's voice)")
    ap.add_argument("--sub-margin", type=int, default=540, help="subtitle bottom margin in px (lower = nearer the bottom; "
                    "330 when a scene has a seated/low face — 021, x05, 2026-11-30)")
    ap.add_argument("--sub-size", type=int, help="subtitle font size (Urdu default 150 is tall: 2 lines reach faces)")
    ap.add_argument("--low", default="", help="time ranges 'a-b,c-d' (s) of close-ups: subtitles at the very bottom, smaller "
                    "(027 waiter close-up, 2026-11-30); scenes marked \"captions\": \"high\" in prompts.json are added by themselves")
    ap.add_argument("--above", default="", help="'a-b:y' (s, px from the top): subtitles hang from y, smaller — for a close-up whose "
                    "face fills the lower half while the Subscribe bar takes the bottom (v04 outro, 2026-11-30)")
    ap.add_argument("--variant", default="", help="a second version with a NEW look (e.g. 'fb' for the Facebook Page) → ig-<lang>-<variant>.mp4")
    a = ap.parse_args()
    out_dir = ROOT / "output" / a.stem
    nocap = next(out_dir.glob("*-nocap.mp4"))
    audio = out_dir / f"dub-{a.audio or AUDIO.get(a.lang, a.lang)}.m4a"
    spec = json.loads((ROOT / "dubs" / f"{a.stem}.json").read_text(encoding="utf-8"))
    subprocess.run(["python3", str(ROOT / "tools" / "dub_subs.py"), f"dubs/{a.stem}.json", a.lang], cwd=ROOT, check=True,
                   capture_output=True)
    srt = (out_dir / f"subs-{a.lang}.srt").read_text(encoding="utf-8")
    cues = re.findall(r"\d+\n([\d:,]+) --> ([\d:,]+)\n(.*?)(?:\n\n|\Z)", srt, re.S)
    sec = lambda s: sum(float(x) * m for x, m in zip(s.replace(",", ".").split(":"), (3600, 60, 1)))
    arabic = re.compile(r"[ء-ي][ً-ْ]")   # Arabic WITH tashkeel = a lesson line (already on a card)
    # the hook = the caption's headline (before " — "), 1–2 lines: the whole first sentence ran to 5 lines and covered
    # the face on the closer poses (owner 2026-11-05)
    capf = ROOT / "output" / "ig-trial" / f"captions-{a.stem.split('-')[0]}-v2.json"
    head = next((c["caption"].splitlines()[0] for c in json.loads(capf.read_text(encoding="utf-8")) if c["lang"] == a.lang), None) if capf.exists() else None
    if head:   # drop a trailing emoji (symbols only — Devanagari/Urdu vowel marks are not \w, so no regex here)
        import unicodedata
        head = head.split(" — ")[0].rstrip()
        while head and unicodedata.category(head[-1]) in ("So", "Sk", "Cf", "Zs"):
            head = head[:-1].rstrip()
    hook = a.hook or head or re.split(r"(?<=[.!?۔।])\s", spec[a.lang]["1"])[0]
    if a.lang in ("ur", "fa"):   # the Nastaliq font has no Western digits ("3" vanished, Day 8) and bends straight quotes
        hook = re.sub(r'"([^"]*)"', r"«\1»", hook).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    look = pick_look(a.stem + (f"#{a.variant}" if a.variant else ""), a.lang)
    if a.char: look = dict(look, char=a.char)
    font, size = FONT.get(a.lang, "Noto Sans"), a.sub_size or SIZE.get(a.lang, 84)

    tag = a.lang + (("-" + a.variant.rstrip("0123456789")) if a.variant else "")   # fb4 → ig-hi-fb.mp4
    work = out_dir / f"ig-{tag}-look"; work.mkdir(exist_ok=True)
    cover_frames(look, work)
    box = frame_overlay(look, work / "frame.png", badge_box(out_dir))
    day = re.match(r"(\d{3})-", a.stem)
    num = str(int(day.group(1))) if day else ""
    if a.lang in ("ur", "fa"):   # Latin digits inside right-to-left text came out as "212": use Eastern digits
        num = num.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    badge = BADGE[a.lang] + (f" · {DAY[a.lang]} {num}" if day else "")
    bx, by = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    # the hook starts under the plate: with progress stars the plate sits ~125 px lower and the hook ran over it (x07, 021)
    hook_y = max(250, int(box[3]) + 40)
    if a.lang in ("ur", "fa"):   # right-to-left marks per line: «…» and a trailing "!" came out flipped (x05, 2026-11-30)
        hook = "\\N".join("\u200f" + part + "\u200f" for part in hook.split("\\N"))
    ass = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
        "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,90,90,{a.sub_margin},1",
        f"Style: SubLow,{font},{int(size * 0.85)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,60,60,45,1",
        f"Style: Hook,{HOOK_FONT.get(a.lang, (font, int(size * 1.3)))[0]},{HOOK_FONT.get(a.lang, (font, int(size * 1.3)))[1]},&H0000C8F6,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,10,5,8,70,70,{hook_y},1",
        f"Style: Badge,{font},{int(size * 0.8)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 1,{ts(0)},{ts(COVER)},Hook,,0,0,0,,{hook}",
        f"Dialogue: 2,{ts(0)},{ts(9999)},Badge,,0,0,0,,{{\\pos({bx:.0f},{by:.0f})}}{badge}",
    ]
    low = [tuple(map(float, r.split("-"))) for r in a.low.split(",") if r]
    above = [(*map(float, r.split(":")[0].split("-")), int(r.split(":")[1])) for r in a.above.split(",") if r]
    tl = ROOT / "audio" / a.stem / "timeline.json"; pj = ROOT / "images" / a.stem / "prompts.json"
    if tl.exists() and pj.exists():   # close-ups the English version already knows (captions above the head there)
        marks = {p["s"]: p for p in json.loads(pj.read_text(encoding="utf-8")) if isinstance(p, dict) and "s" in p}
        low += [(sc["start"], sc["end"]) for i, sc in enumerate(json.loads(tl.read_text())["scenes"], 1)
                if marks.get(i, {}).get("captions") == "high"]
    for i, (s, e, txt) in enumerate(cues):
        if arabic.search(txt) or sec(s) < COVER:
            continue
        if i + 1 < len(cues):   # never two cues at once: the hello clip's welcome line ran 0.13 s into the next one and the
            e = ts(min(sec(e), sec(cues[i + 1][0]) - 0.04)).replace(".", ",")   # two stacked up (021, 2026-11-30)
        line = txt.replace(chr(10), ' ')
        if a.lang in ("ur", "fa"):   # the channel name in Latin inside Nastaliq came out huge, glued and in the wrong
            line = line.replace("2 Minute Arabic", BADGE[a.lang])   # place (021, 30 Nov) → the badge's own wording
        if a.lang in ("ur", "fa"):   # right-to-left marks at both ends: "(مع السلامة)" at the end came out as "(… ! (…" (v02, 2026-11-30)
            line = "\u200f" + line + "\u200f"
        mid = (sec(s) + sec(e)) / 2
        style = "SubLow" if any(x <= mid <= y for x, y in low) else "Sub"
        hang = next((y for x0, x1, y in above if x0 <= mid <= x1), None)
        pos = f"{{\\an8\\pos(540,{hang})\\fs{int(size * 0.8)}}}" if hang is not None else ""
        ass.append(f"Dialogue: 0,{ts(sec(s))},{ts(sec(e))},{style},,0,0,0,,{pos}{line}")
    af = out_dir / f"ig-{tag}.ass"; af.write_text("\n".join(ass) + "\n", encoding="utf-8")
    z = look["zoom"]
    vf = (f"[0:v]scale={round(W * z / 2) * 2}:{round(H * z / 2) * 2},crop={W}:{H}:{crop_x(look)}:0,"
          f"hue=h={look['hue']}:s=1.08[v];"
          f"[v][2:v]overlay=0:0:eof_action=pass[c];[c][3:v]overlay=0:0,"
          f"ass={af}:fontsdir=/usr/share/fonts/truetype/noto[out]")
    out = out_dir / f"ig-{tag}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(nocap), "-i", str(audio),
                    "-framerate", str(FPS), "-i", str(work / "c%03d.png"), "-loop", "1", "-i", str(work / "frame.png"),
                    "-filter_complex", vf, "-map", "[out]", "-map", "1:a", "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)], check=True)
    print(f"{out}  (hook: {hook} · badge: {badge})")


if __name__ == "__main__":
    main()
