#!/usr/bin/env python3
"""Assemble a finished vertical video from a script, its voiceover (make_audio.py) and its scene images.

    python3 tools/assemble.py videos/002-10-most-useful-phrases.md
        [--audio audio] [--images images] [--out output]

Inputs:
    audio/<video>/voiceover.wav, timeline.json, captions.srt     (from tools/make_audio.py)
    images/<video>/sNN.png   one image per scene, NN = scene number in the script (01, 02, …)
Output:
    output/<video>/<video>.mp4    1080×1920, 30 fps, H.264, AAC, −14 LUFS, captions burned in
    output/<video>/cards/         the rendered text cards (for checking)
    output/<video>/contact.png    one frame per scene (for the quality check)

Per scene: the image with a slow zoom · a text card built from the scene's "🔤 On screen:" line (Arabic with
tashkeel · transliteration · English) · a "DAY N" badge. During every ⏸️ pause a "YOUR TURN" label appears.
English narration is burned in as captions (Arabic lines are already on the card).
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
SLIDE_IN, SLIDE_OUT = 0.3, 0.25   # s: the filmed hello sliding in / out (Shorts, owner 2026-11-20)
# word cards slide in too (owner 2026-11-20: "some from right to left, some from left to right, some have nothing";
# the card swoosh plays either way): a fixed rotation over the scenes that have a card, scene 1 (hook) never;
# a card identical to the previous scene's stays put. prompts.json can force one: {"s": 7, "card_slide": "lr"|"rl"|"none"}
CARD_SLIDE = 0.3
CARD_PATTERN = ("rl", "lr", None)
LONG_VIDEO = re.compile(r"^(w\d|ep\d|s\d\d|sleep)")
FONTS = pathlib.Path("/usr/share/fonts/truetype/noto")
LIBRARY = pathlib.Path(__file__).resolve().parent.parent / "library"   # reusable 3D clips: openers/, loops/, units/
AR_FONT = FONTS / "NotoNaskhArabic-Bold.ttf"
KUFI = FONTS / "NotoKufiArabic-Bold.ttf"   # digits: ٢ with a straight top (owner, 2026-10-06)
LATIN_BOLD = FONTS / "NotoSans-Bold.ttf"
LATIN = FONTS / "NotoSans-Regular.ttf"
LATIN_ITALIC = FONTS / "NotoSans-Italic.ttf"
LATIN_BOLD_ITALIC = FONTS / "NotoSans-BoldItalic.ttf"
# Readable on a phone (Instagram too — owner, 2026-10-06): the thin lines got bigger and a little thicker. Regular
# text gets a 1-px stroke in its own colour (a "semibold" — the system has no Noto Sans SemiBold), the
# transliteration is bold italic, and a long line wraps onto two lines instead of shrinking.
THICK = 1
TEAL, TERRACOTTA, CHARCOAL, CREAM = (31, 95, 91), (192, 99, 58), (51, 51, 51), (255, 246, 233, 255)
HERE = pathlib.Path(__file__).resolve().parent
CLIPS_DIR = HERE.parent / "footage" / "clips"
ARABIC = re.compile(r"[\u0600-\u06FF]")
SCENE = re.compile(r"^### 🎬 (.+?)(?:\s+·\s+[\d:–-]+)?\s*$")
ON_SCREEN = re.compile(r"^🔤 \*\*On screen[^:]*:\*\*\s*(.+)$")


def run(cmd):
    subprocess.run(cmd, check=True)


def clean(text: str) -> str:
    """Drop markdown and characters the fonts can't draw (emoji)."""
    text = text.replace("*", "").replace("`", "")
    text = re.sub(r"_{2,}", "…", text)  # blanks: the Arabic font has no underscore
    text = text.replace("→", ",")      # the bold Latin font has no arrow glyph
    keep = lambda ch: ord(ch) < 0x2190 or 0x0600 <= ord(ch) <= 0x06FF or ch in "—–·’“”…"
    return " ".join("".join(ch for ch in text if keep(ch)).split())


def on_screen_by_scene(script: pathlib.Path):
    texts, current = [], None
    for line in script.read_text(encoding="utf-8").splitlines():
        if SCENE.match(line):
            texts.append(None)
        elif (m := ON_SCREEN.match(line)) and texts and texts[-1] is None:
            texts[-1] = m.group(1)
    return texts


def fit(draw, text, font_path, size, max_w, stroke=0, **kw):
    while size > 20:
        font = ImageFont.truetype(str(font_path), size)
        box = draw.textbbox((0, 0), text, font=font, stroke_width=stroke, **kw)
        if box[2] - box[0] <= max_w:
            return font, box
        size -= 4
    return font, box


def wrap_long(draw, line, max_w):
    """A Latin line that would have to shrink below 85 % of its size is split at the space nearest the middle."""
    txt, font_path, size, color, kw, stroke = line
    font, _ = fit(draw, txt, font_path, size, max_w, stroke, **kw)
    if font.size >= size * 0.85 or " " not in txt or kw:
        return [line]
    mid = len(txt) / 2
    cut = min((i for i, ch in enumerate(txt) if ch == " "), key=lambda i: abs(i - mid))
    return [(txt[:cut], font_path, size, color, kw, stroke), (txt[cut + 1:], font_path, size, color, kw, stroke)]


def render_card(text: str, path: pathlib.Path, all_bold: bool = False, wide: bool = False):
    """A cream rounded card: Arabic (big) / transliteration (italic) / English — or plain title lines.
    all_bold: every line bold (convention for scene 1, the card that names today's subject — owner, 2026-10-02).
    wide (short Shorts' sentence card, owner 4 Dec): full width, the Arabic stays the biggest line (a long sentence wraps
    onto two lines instead of shrinking below the transliteration — q13's Arabic was the smallest line), the
    transliteration smaller and not bold, the English unchanged (the next biggest after the Arabic)."""
    parts = [clean(p) for p in text.split(" · ") if clean(p)]
    img = Image.new("RGBA", (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = []  # (text, font_path, size, color, kw, stroke)
    margin = 24 if wide else 60
    if parts and ARABIC.search(parts[0]) and not re.search(r"[A-Za-z]", parts[0]):
        arabic = parts[0].replace("…", "").strip()  # the Arabic font has no ellipsis: show the word only
        digits = all("٠" <= ch <= "٩" for ch in arabic)   # a digit card (x04): big, straight Kufi digits
        ar_kw = {"direction": "rtl", "language": "ar"}
        if wide and not digits and " " in arabic and fit(d, arabic, AR_FONT, 120, W - 2 * margin - 80, 0, **ar_kw)[0].size < 96:
            mid = len(arabic) / 2   # the first words (logical order) go on the first line
            cut = min((k for k, ch in enumerate(arabic) if ch == " "), key=lambda k: abs(k - mid))
            lines += [(arabic[:cut], AR_FONT, 104, TEAL, ar_kw, 0), (arabic[cut + 1:], AR_FONT, 104, TEAL, ar_kw, 0)]
        else:
            lines.append((arabic, KUFI if digits else AR_FONT, 150 if digits else (120 if wide else 130), TEAL, ar_kw, 0))
        rest = parts[1:]
        if rest:
            lines.append((rest[0], LATIN_ITALIC if wide else LATIN_BOLD_ITALIC, 50 if wide else 66, TERRACOTTA, {},
                          THICK if wide else 0))
        for extra in rest[1:]:
            if extra.startswith(("NEW", "Your answer", "Syrian dialect", "Standard Arabic")):   # highlights stand out
                lines.append((extra, LATIN_BOLD, 56, TERRACOTTA if extra.startswith(("NEW", "Syrian")) else TEAL, {}, 0))
            else:
                lines.append((extra, LATIN, 60, CHARCOAL, {}, THICK))
    else:
        for i, p in enumerate(parts):
            if all_bold:   # scene 1: every line the same — bold, same size, same colour
                lines.append((p, LATIN_BOLD, 70, TEAL, {}, 0))
            else:
                lines.append((p, LATIN_BOLD if i == 0 else LATIN, 76 if i == 0 else 60, TEAL if i == 0 else CHARCOAL, {},
                              0 if i == 0 else THICK))
    max_w = W - 2 * margin - 80
    if not all_bold:   # scene 1 stays one line (owner, 2026-10-02): it shrinks instead
        lines = [part for line in lines for part in wrap_long(d, line, max_w)]
    y, drawn = 50 if not wide else 40, []
    for k, (txt, font_path, size, color, kw, stroke) in enumerate(lines):
        font, box = fit(d, txt, font_path, size, max_w, stroke, **kw)
        if wide and k and lines[k - 1][1] == font_path and lines[k - 1][3] == color:   # 2nd line of the same block
            y -= 18 if kw else 14
        drawn.append((txt, font, box, color, kw, y, stroke))
        y += (box[3] - box[1]) + (24 if wide else 34)
    height = y + (6 if wide else 16)
    card = Image.new("RGBA", (W, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((margin, 10, W - margin, height - 10), radius=40, fill=CREAM)
    for txt, font, box, color, kw, ty, stroke in drawn:
        d.text(((W - (box[2] - box[0])) / 2 - box[0], ty - box[1]), txt, font=font, fill=color,
               stroke_width=stroke, stroke_fill=color, **kw)
    card.save(path)
    return height


STRIP_BOTTOM = 1620   # the language strip ends above the Shorts title overlay; text stays left of the buttons column
STRIP_RIGHT = 930
RED = (240, 110, 95)


def render_strip(rows, path: pathlib.Path):
    """The card's sentence in 3 more languages (owner 4 Dec: "a full width table at the bottom, even if covering a tiny
    area from the image"): a dark band, per row a small language label over the sentence. [..] in a sentence = red,
    like the red ending on the board (Hindi/Urdu rehte → rehti)."""
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lab_f = ImageFont.truetype(str(LATIN_BOLD), 22)
    x0, max_w, items, y = 46, STRIP_RIGHT - 46, [], 18
    for label, text in rows:
        plain = text.replace("[", "").replace("]", "")
        size = 44
        while size > 33 and probe.textlength(plain, font=ImageFont.truetype(str(LATIN_BOLD), size)) > max_w:
            size -= 2
        font = ImageFont.truetype(str(LATIN_BOLD), size)
        parts = [text]
        if probe.textlength(plain, font=font) > max_w and " " in text:   # still too long at 34 px: two lines
            mid = len(text) / 2
            cut = min((k for k, ch in enumerate(text) if ch == " "), key=lambda k: abs(k - mid))
            parts = [text[:cut], text[cut + 1:]]
            size = 40
            while size > 34 and max(probe.textlength(p.replace("[", "").replace("]", ""), font=ImageFont.truetype(str(LATIN_BOLD), size)) for p in parts) > max_w:
                size -= 2
            font = ImageFont.truetype(str(LATIN_BOLD), size)
        items.append((label.upper(), y, parts, font))
        y += 26 + len(parts) * (font.size + 10) + 10
    height = y + 6
    img = Image.new("RGBA", (W, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((20, 0, W - 20, height), radius=30, fill=(18, 48, 46, 222))
    for label, ly, parts, font in items:
        d.text((x0, ly), label, font=lab_f, fill=(150, 205, 195))
        ty = ly + 26
        for part in parts:
            x, red = x0, False
            for chunk in re.split(r"(\[|\])", part):
                if chunk in ("[", "]"):
                    red = chunk == "["
                    continue
                d.text((x, ty), chunk, font=font, fill=RED if red else (255, 255, 255))
                x += d.textlength(chunk, font=font)
            ty += font.size + 10
    img.save(path)
    return height


def shifted(src: pathlib.Path, frac: float, out: pathlib.Path) -> pathlib.Path:
    """Move a scene picture down by frac of its height; the gap on top is the top edge stretched and blurred."""
    from PIL import ImageFilter
    im = Image.open(src).convert("RGB")
    w, h = im.size
    dy = int(h * frac)
    top = im.crop((0, 0, w, max(4, h // 40))).resize((w, dy)).filter(ImageFilter.GaussianBlur(18))
    canvas = Image.new("RGB", (w, h))
    canvas.paste(top, (0, 0))
    canvas.paste(im.crop((0, 0, w, h - dy)), (0, dy))
    canvas.save(out)
    return out


def title_slug(script: pathlib.Path) -> str:
    """The script header's YouTube title, before ' | ', as a file name: '10-ways-to-say-hello-in-arabic-…'."""
    m = re.search(r"\*\*YouTube title\*\*\s*\|\s*`(.+?)`\s*\|", script.read_text(encoding="utf-8"))
    if not m:
        return ""
    benefit = m.group(1).replace("\\|", "|").split(" | ")[0]
    import unicodedata   # "Café" → "cafe", not "caf" (v01 lost its é, 2026-10-07)
    benefit = unicodedata.normalize("NFKD", benefit).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", benefit.lower()).strip("-")


def clip_fit(src: str, shift, out: str) -> str:
    """Filter: a library clip scaled to the frame; with "shift" (e.g. 0.18) moved down so the face sits below the
    card — the gap on top is the clip's own top edge, stretched and blurred (like shifted() for stills)."""
    base = f"[{src}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
    if not shift:
        return f"{base}[{out}]"
    dy = int(H * float(shift)) // 2 * 2
    return (f"{base},split[{out}a][{out}b];[{out}a]crop={W}:{max(4, H // 40)}:0:0,scale={W}:{dy},boxblur=18[{out}t];"
            f"[{out}b]crop={W}:{H - dy}:0:0[{out}m];[{out}t][{out}m]vstack,setsar=1[{out}]")


def render_badge(day: str, path: pathlib.Path):
    img = Image.new("RGBA", (W, 130), (0, 0, 0, 0))
    if not day:   # short Shorts: an empty (transparent) badge keeps the overlay chain unchanged
        img.save(path); return
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(LATIN_BOLD), 46)
    label = f"2 MINUTE ARABIC  ·  {day}"
    box = d.textbbox((0, 0), label, font=font)
    w = box[2] - box[0] + 80
    x = (W - w) // 2
    d.rounded_rectangle((x, 30, x + w, 110), radius=40, fill=(255, 200, 0, 245))
    d.text((x + 40 - box[0], 70 - (box[3] + box[1]) / 2), label, font=font, fill=(25, 25, 25))
    img.save(path)


def render_your_turn(path: pathlib.Path):
    img = Image.new("RGBA", (W, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(LATIN_BOLD), 70)
    label = "YOUR TURN — SAY IT!"
    box = d.textbbox((0, 0), label, font=font)
    w = box[2] - box[0] + 100
    x = (W - w) // 2
    d.rounded_rectangle((x, 20, x + w, 150), radius=65, fill=(31, 95, 91, 240))
    d.text((x + 50 - box[0], 85 - (box[3] + box[1]) / 2), label, font=font, fill=(255, 255, 255))
    img.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=pathlib.Path)
    ap.add_argument("--audio", type=pathlib.Path, default=pathlib.Path("audio"))
    ap.add_argument("--images", type=pathlib.Path, default=pathlib.Path("images"))
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("output"))
    args = ap.parse_args()

    stem = args.script.stem
    if stem[:3].isdigit():
        n = int(stem[:3])   # Month 2 on (owner 27 Nov: a series again for returning viewers): MONTH 2 · DAY 3, not DAY 33
        badge_label = f"DAY {n}" if n <= 30 else f"MONTH {(n - 1) // 30 + 1} · DAY {(n - 1) % 30 + 1}"
    elif stem.startswith("x"):   # extras outside the day count: x01-…, x02-…
        badge_label = "ARABIC EXTRAS"
    elif stem.startswith("ep"):   # monthly Episode (docs/21): no day numbers anywhere
        badge_label = f"EPISODE {int(stem[2:4])}"
    elif stem.startswith("l") and stem[1:3].isdigit():   # letters series: l01-alif … (owner "go" 2026-11-19)
        badge_label = f"LETTER {int(stem[1:3])}"
    elif stem.startswith("v"):   # vocabulary Shorts: v01-cafe, v02-street … (owner, 2026-10-05)
        badge_label = "ARABIC VOCAB"
    elif stem.startswith("q") and stem[1:3].isdigit():   # short Shorts q01-… (owner 2026-12-01: 10–20 s, no intro/outro):
        badge_label = ""                                  # no badge — the hook and the title carry the series
    else:   # part compilations: w01 = Part 1 (Days 1-5), w02 = Part 2 (Days 6-10) …
        k = int(stem[1:3])
        badge_label = f"PART {k} · DAYS {5 * k - 4}–{5 * k}"
    audio_dir, img_dir, out_dir = args.audio / stem, args.images / stem, args.out / stem
    tl = json.loads((audio_dir / "timeline.json").read_text(encoding="utf-8"))
    screens = on_screen_by_scene(args.script)
    if len(screens) != len(tl["scenes"]):
        sys.exit(f"scene count mismatch: script {len(screens)} vs timeline {len(tl['scenes'])}")
    (out_dir / "cards").mkdir(parents=True, exist_ok=True)
    seg_dir = out_dir / "segments"
    shutil.rmtree(seg_dir, ignore_errors=True)
    seg_dir.mkdir()

    badge, turn = out_dir / "cards" / "badge.png", out_dir / "cards" / "your-turn.png"
    render_badge(badge_label, badge)
    render_your_turn(turn)

    # 1. one video segment per scene: image + slow zoom + badge + card
    concat, contact = [], []
    card_bottom = {}   # scene → y of its card's lower edge (the YOUR TURN label sits right under it)
    strip_top = {}     # scene → y of its language strip's upper edge
    prompts = img_dir / "prompts.json"
    entries = json.loads(prompts.read_text(encoding="utf-8")) if prompts.exists() else []
    # progress stars need a row at the top: badge and cards move down by TOP (owner, 2026-10-17)
    TOP = 175 if any(isinstance(e, dict) and "stars" in e for e in entries) else 0
    # owner 2026-10-29: badge + card sit tight under the stars (55 px higher) so the scene gets more room; pictures
    # move down only 120 px instead of 175
    BADGE_Y, CARD_Y, PIC_TOP = (165, 290, 120) if TOP else (40, 170, 0)
    opts = {p["s"]: p for p in entries if "s" in p}
    if TOP:   # the cards sit TOP px lower → every picture moves down as much, so faces and chalk stay below the card
        for o in opts.values():
            if (not o.get("asset") or o.get("shift")) and not o.get("noshift"):   # noshift: close-ups placed exactly
                o["shift"] = round(o.get("shift", 0) + PIC_TOP / H, 3)
    # 3D videos (Day 6+, owner 2026-10-05): only the opener moves; every other scene is a clear still picture and
    # consecutive scenes cross-fade softly (XF s). Older flat videos keep the slow zoom and hard cuts.
    style3d = any(p.get("style") == "3d" for p in entries)
    wide_cards = any(p.get("cards") == "wide" for p in entries)   # short Shorts' sentence card (owner 4 Dec)
    XF = 0.3 if style3d else 0.0
    xf_frames = round(XF * FPS)
    n_scenes = len(tl["scenes"])
    n_cards = 0   # card-slide rotation counter
    _stars = next((e["stars"] for e in entries if isinstance(e, dict) and "stars" in e), None)
    chime_times = ([max(0.5, tl["scenes"][s_ - 1]["end"] - 0.35) for s_ in _stars]
                   if _stars and (HERE.parent / "assets" / "stars" / "pop.mov").exists() else [])
    for i, scene in enumerate(tl["scenes"], 1):
        frames = round(scene["end"] * FPS) - round(scene["start"] * FPS)
        extra = xf_frames if i < n_scenes else 0   # each segment runs XF longer: the next one fades in over it
        o = opts.get(i, {})
        image = img_dir / f"s{i:02d}.png"
        if "same" in o:   # "same" links win over any leftover file from an older numbering
            image = img_dir / f"s{o['same']:02d}.png"
            o = {**opts.get(o["same"], {}), **o}
        clip = LIBRARY / f"{o['clip']}{'-loop' if o.get('clip_mode') == 'loop' else ''}.mp4" if "clip" in o else None
        if clip is not None and not clip.exists():
            sys.exit(f"missing library clip {clip}")
        if clip is None and not image.exists():
            sys.exit(f"missing image {image}")
        if o.get("shift") and clip is None:   # "shift": 0.2 → picture moved down 20 % so faces sit below the card
            image = shifted(image, o["shift"], seg_dir / f"s{i:02d}-shifted.png")
        overlays = ["-i", str(badge)]
        fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
        if clip is not None and o.get("clip_mode", "once") == "once":
            # owner's rule (2026-10-01): the opener plays once, its final pose holds 1 s, then the scene's own picture
            # takes over with the usual slow zoom — no long freeze, no extra waving
            joined = seg_dir / f"s{i:02d}-clip.mp4"
            hold = float(o.get("hold", 1.0))
            n_clip = round((float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                                  "csv=p=0", str(clip)], capture_output=True, text=True).stdout) + hold) * FPS)
            rest = frames - n_clip
            if not image.exists() and rest > FPS // 2:   # no scene picture: continue from the opener's last frame
                image = seg_dir / f"s{i:02d}-lastframe.png"
                run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.1", "-i", str(LIBRARY / f"{o['clip']}.mp4"),
                     "-update", "1", "-frames:v", "1", str(image)])
                if o.get("shift"):   # match the shifted opener exactly, so the hand-over is seamless
                    image = shifted(image, o["shift"], seg_dir / f"s{i:02d}-lastframe-shifted.png")
            elif image.exists() and o.get("shift"):   # the scene's own still (opener v4) moves down exactly like the clip
                image = shifted(image, o["shift"], seg_dir / f"s{i:02d}-shifted.png")
            if image.exists() and rest > FPS // 2:
                # opener v4 (hold 0): the still IS the clip's last frame, sharper — no zoom, or the hand-over jumps
                rest_chain = (f"[1:v]{fit}[b]" if (style3d or float(o.get("hold", 1.0)) == 0) else
                              f"[1:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                              f"zoompan=z='1+0.05*on/{rest}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={rest}:s={W}x{H}:fps={FPS},"
                              f"setsar=1[b]")
                run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-loop", "1", "-i", str(image), "-filter_complex",
                     f"{clip_fit('0:v', o.get('shift'), 'c0')};[c0]"
                     f"tpad=stop_mode=clone:stop_duration={hold}[a];"
                     f"{rest_chain};[a][b]concat=n=2:v=1[v]", "-map", "[v]", "-frames:v", str(frames + extra), "-c:v", "libx264",
                     "-crf", "16", "-pix_fmt", "yuv420p", str(joined)])
                clip = joined
        elif clip is not None and o.get("clip_mode") == "tail" and (LIBRARY / f"{o['clip']}-tail.mp4").exists():
            # optional: entrance, then its eased tail pendulum repeated
            joined = seg_dir / f"s{i:02d}-clip.mp4"
            reps = max(1, int(frames / FPS / 1.6) + 1)
            run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-stream_loop", str(reps), "-i",
                 str(LIBRARY / f"{o['clip']}-tail.mp4"), "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]",
                 "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(joined)])
            clip = joined
        if clip is not None:
            # library clip: "once" (default) = opener + 1-s hold (+ the scene picture); "loop" repeats it
            src = (["-stream_loop", "-1"] if o.get("clip_mode") == "loop" else []) + ["-i", str(clip)]
            chain = f"[0:v]{fit},tpad=stop_mode=clone:stop_duration=600[bg];[bg][1:v]overlay=0:{BADGE_Y}[b1]"
        elif o.get("motion", "still" if style3d else "zoom") in ("still", "fade"):
            # still picture (no zoom); "fade" adds a slow fade in and out (for photo-only scenes)
            src = ["-loop", "1", "-i", str(image)]
            fade = (f",fade=t=in:st=0:d=0.5,fade=t=out:st={max(frames / FPS - 0.5, 0):.2f}:d=0.5"
                    if o.get("motion") == "fade" and not style3d else "")   # 3D: the cross-fade does this
            chain = f"[0:v]{fit}{fade}[bg];[bg][1:v]overlay=0:{BADGE_Y}[b1]"
        else:
            src = ["-loop", "1", "-i", str(image)]
            chain = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                     f"zoompan=z='1+0.05*on/{max(frames, 1)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                     f":d={frames}:s={W}x{H}:fps={FPS},setsar=1[bg];[bg][1:v]overlay=0:{BADGE_Y}[b1]")
        last = "b1"
        if screens[i - 1]:
            card = out_dir / "cards" / f"s{i:02d}.png"
            render_card(screens[i - 1], card, all_bold=(i == 1) and not wide_cards, wide=wide_cards)
            card_bottom[i] = CARD_Y + Image.open(card).getbbox()[3]
            overlays += ["-i", str(card)]
            hook_s = float(o.get("hook", {}).get("seconds", 1.5)) if (i == 1 and o.get("hook")) else 0
            slide = None
            # a card slides only when it gets the swoosh (owner 2026-11-20: "without the sound no transition, they stay
            # together") — the swoosh is left out right after a star chime (sound effects below use the same test)
            swoosh = not any(-0.1 < scene["start"] - c < 0.8 for c in chime_times) and not (stem.startswith("q") and stem[1:3].isdigit())
            if i > 1 and swoosh and not LONG_VIDEO.match(stem) and screens[i - 1] != screens[i - 2]:
                slide = CARD_PATTERN[n_cards % len(CARD_PATTERN)]
                n_cards += 1
            if o.get("card_slide") and i > 1 and swoosh:
                slide = None if o["card_slide"] == "none" else o["card_slide"]
            cx = "0"
            if slide:   # ease-out: fast in, gentle stop
                sign = "" if slide == "rl" else "-"
                # with the 0.3-s cross-fade the old card is still fading out at the scene start → wait for it,
                # otherwise both cards overlap (20 Nov frames, Day 32 + Letter 1)
                cx = (f"'if(lt(t,{XF}),{sign}{W},if(lt(t,{XF + CARD_SLIDE}),"
                      f"{sign}{W}*pow(1-(t-{XF})/{CARD_SLIDE},2),0))'")
            chain += f";[b1][2:v]overlay=x={cx}:y={CARD_Y}" + (f":enable='gte(t,{hook_s:.2f})'" if hook_s else "") + "[b2]"
            last = "b2"
            # the card's sentence in 3 more languages at the bottom (short Shorts, owner 4 Dec) — this scene's own
            # "strip" only: a "same" scene without a card must not inherit it
            if opts.get(i, {}).get("strip"):
                strip = out_dir / "cards" / f"s{i:02d}-strip.png"
                sh = render_strip(opts[i]["strip"], strip)
                strip_top[i] = STRIP_BOTTOM - sh
                overlays += ["-i", str(strip)]
                chain += (f";[b2][3:v]overlay=x=0:y={STRIP_BOTTOM - sh}"
                          + (f":enable='gte(t,{hook_s:.2f})'" if hook_s else "") + "[b3]")
                last = "b3"
        seg = seg_dir / f"s{i:02d}.mp4"
        run(["ffmpeg", "-v", "error", "-y", *src, *overlays, "-filter_complex", chain,
             "-map", f"[{last}]", "-frames:v", str(frames + extra), "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)])
        concat.append(f"file '{seg.resolve()}'")
        print(f"  scene {i:02d}  {frames / FPS:5.1f}s  {scene['name']}")
    (seg_dir / "list.txt").write_text("\n".join(concat) + "\n")
    used = sorted({o["clip"] for o in opts.values() if "clip" in o})
    idx_file = LIBRARY / "index.json"
    if used and idx_file.exists() and args.out.resolve() == (LIBRARY.parent / "output").resolve():   # rotation log
        idx = json.loads(idx_file.read_text(encoding="utf-8"))
        for u in idx:
            if u["name"] in used and stem not in u["used_in"]:
                u["used_in"].append(stem)
        idx_file.write_text(json.dumps(idx, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    video_only = out_dir / "video-only.mp4"
    if XF:   # soft cross-fade into every scene, starting exactly at the scene's start (timing unchanged)
        segs = [ln.split("'")[1] for ln in concat]
        ins = sum((["-i", s_] for s_ in segs), [])
        chain = ";".join(f"[{k}:v]settb=AVTB,fps={FPS},setsar=1[i{k}]" for k in range(len(segs)))
        prev = "i0"
        for k in range(1, len(segs)):
            off = round(tl["scenes"][k]["start"] * FPS) / FPS
            chain += f";[{prev}][i{k}]xfade=transition=fade:duration={XF}:offset={off:.4f}[x{k}]"
            prev = f"x{k}"
        total = round(tl["scenes"][-1]["end"] * FPS)
        run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", chain, "-map", f"[{prev}]", "-frames:v", str(total),
             "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), str(video_only)])
    else:
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(seg_dir / "list.txt"), "-c", "copy",
             str(video_only)])

    # 2. captions: English narration + filmed-clip captions (Arabic lesson lines are on the cards)
    def srt_time(x):
        ms = round(x * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    items = [(c["start"], c["end"], c["text"]) for c in tl["clips"] if c["speaker"].startswith("narrator")]
    items += [(v["start"], v["end"], v["caption"]) for v in tl.get("videos", []) if v["caption"]]
    items.sort()
    en_srt, ass = out_dir / "captions-en.srt", out_dir / "captions.ass"
    en_srt.write_text("\n".join(f"{k}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n" for k, (a, b, txt) in enumerate(items, 1)),
                      encoding="utf-8")
    # scenes marked "captions": "high" in prompts.json (a close-up whose face fills the lower half) get captions above the head
    high = ",".join(f"{s['start']:.2f}-{s['end']:.2f}" for i, s in enumerate(tl["scenes"], 1) if opts.get(i, {}).get("captions") == "high")
    top = ",".join(f"{s['start']:.2f}-{s['end']:.2f}" for i, s in enumerate(tl["scenes"], 1) if opts.get(i, {}).get("captions") == "top")
    # "captions": "card" (2026-11-19, Days 31–33: 3–4 line cards): right under THIS scene's card, whatever its height
    at = ",".join(f"{s['start']:.2f}-{s['end']:.2f}:{1920 - (card_bottom[i] + 135)}" for i, s in enumerate(tl["scenes"], 1)
                  if opts.get(i, {}).get("captions") == "card" and i in card_bottom)
    # filmed clips (hello / goodbye) always keep the normal low position, on the chest — the owner's face fills the
    # upper half (owner 2026-11-20: the goodbye caption sat on his face in a "captions": "card" outro scene)
    filmed = ",".join(f"{v['start']:.2f}-{v['end']:.2f}:540" for v in tl.get("videos", []) if v.get("caption"))
    # "captions_mv" (short Shorts' word tables, 4 Dec): a fixed height, e.g. on the wall above the chalkboard
    mv = ",".join(f"{s['start']:.2f}-{s['end']:.2f}:{opts[i]['captions_mv']}" for i, s in enumerate(tl["scenes"], 1)
                  if opts.get(i, {}).get("captions_mv"))
    at = ",".join(x for x in (filmed, mv, at) if x)
    # captions start when the hook ends (short Shorts with a wide card, 5 Dec: under the tall card the first chunk
    # peeked out of the hook band's soft lower edge — q19 "Guess Sami's"); the hook words carry the first 1.5 s
    h1 = opts.get(1, {}).get("hook") if wide_cards else None
    cap_from = [f"from={float(h1.get('seconds', 1.5)):.2f}"] if h1 else []
    run([sys.executable, str(HERE / "captions" / "srt_to_burnin_ass.py"), str(en_srt), str(ass)] + ([f"high={high}"] if high else []) + ([f"top={top}"] if top else []) + ([f"at={at}"] if at else []) + cap_from)

    # 3. final: YOUR TURN during pauses, captions, voiceover at -14 LUFS (mono measured -17 → dual-mono -14)
    enable = "+".join(f"between(t,{p['start']:.2f},{p['end']:.2f})" for p in tl["pauses"]) or "0"
    voice = audio_dir / "voiceover.wav"
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(voice), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    measured = float(re.search(r"I:\s+(-?[\d.]+) LUFS", out[out.rfind("Summary:"):]).group(1))
    gain = -17.0 - measured
    final = out_dir / f"{title_slug(args.script) or stem}.mp4"   # owner (2026-10-01): one final file, named after its title
    inputs = ["-i", str(video_only), "-i", str(turn), "-i", str(voice)]
    # YOUR TURN right under the white card, so the eye catches both at once (owner, 2026-10-28); 1400 without a card
    def turn_y(p):
        sc = next((k for k, s in enumerate(tl["scenes"], 1) if s["start"] <= p["start"] + 0.01 < s["end"]), None)
        if opts.get(sc, {}).get("turn_y"):   # per scene (short Shorts' word tables: under the board, 4 Dec)
            return opts[sc]["turn_y"]
        if sc in strip_top and opts.get(sc, {}).get("talk"):   # skits: a tall wide card puts the label on the heads
            return strip_top[sc] - 160                          # (q13, 5 Dec) → right above the strip, on the chests
        return card_bottom[sc] - 12 if sc in card_bottom else 1400
    turns = [(p, turn_y(p)) for p in tl["pauses"]]
    if turns:
        vchain = f"[1:v]split={len(turns)}" + "".join(f"[yt{k}]" for k in range(len(turns)))
        prev = "0:v"
        for k, (p, y) in enumerate(turns):
            vchain += (f";[{prev}][yt{k}]overlay=0:{y}:enable='between(t,{p['start']:.2f},{p['end']:.2f})'"
                       + ("[v0]" if k == len(turns) - 1 else f"[yo{k}]"))
            prev = f"yo{k}"
    else:
        vchain = "[0:v][1:v]overlay=0:1400:enable='0'[v0]"
    achain = f"[2:a]volume={gain:.2f}dB,aformat=channel_layouts=mono[vo]"
    mix, last = ["[vo]"], "v0"
    for k, v in enumerate(tl.get("videos", [])):   # filmed clips: full screen with their own sound
        idx = 3 + k
        inputs += ["-i", str(CLIPS_DIR / f"{v['name']}.mp4")]
        # the hello clip slides in from the right and out to the left — every Short (owner 2026-11-20: "great!")
        s0, s1 = v["start"], v["end"]
        xpos = (f"'if(lt(t,{s0 + SLIDE_IN:.3f}),{W}*(1-(t-{s0:.3f})/{SLIDE_IN}),"
                f"if(gt(t,{s1 - SLIDE_OUT:.3f}),-{W}*(t-{s1 - SLIDE_OUT:.3f})/{SLIDE_OUT},0))'"
                if not LONG_VIDEO.match(stem) and v["name"] == "hello" else
                # the goodbye slides in the same way but never out: the video ends on its last frame (loop)
                f"'if(lt(t,{s0 + SLIDE_IN:.3f}),{W}*(1-(t-{s0:.3f})/{SLIDE_IN}),0)'"
                if not LONG_VIDEO.match(stem) and v["name"] == "goodbye" else "0")
        vchain += (f";[{idx}:v]fps={FPS},scale={W}:{H},setsar=1,setpts=PTS-STARTPTS+{v['start']:.3f}/TB[c{k}];"
                   f"[{last}][c{k}]overlay=x={xpos}:y=0:eof_action=pass:enable='between(t,{s0:.3f},{s1:.3f})'[v{k + 1}]")
        last = f"v{k + 1}"
        delay = round(v["start"] * 1000)
        achain += f";[{idx}:a]aformat=channel_layouts=mono,adelay={delay}:all=1[ca{k}]"
        mix.append(f"[ca{k}]")
    # our own animated SUBSCRIBE + bell (tools/make_subscribe.py), shown while the narrator asks to subscribe
    # (not at the very end), with a click on each button and a bell "ding"
    # LIKE + SUBSCRIBE + bell (owner 2026-11-20: "use the new subscribe-like-bell animation… so we have the like
    # effect"; tools/make_like_subscribe.py) — the older SUBSCRIBE-only one stays as a fallback
    sub_mov = HERE.parent / "assets" / "like-subscribe.mov"
    click, ding = HERE.parent / "assets" / "click.wav", HERE.parent / "assets" / "ding.wav"
    sys.path.insert(0, str(HERE))
    if sub_mov.exists():
        from make_like_subscribe import CLICK_TIMES, DING_TIME, DUR
    else:
        sub_mov = HERE.parent / "assets" / "subscribe.mov"
        from make_subscribe import CLICK_TIMES, DING_TIME, DUR
    # short Shorts (q stems, owner 1 Dec 2026): no LIKE+SUBSCRIBE animation — in a 10–12 s loop it covered ~40 % of the
    # video and its clicks landed on the Arabic words; the top channels don't use one. {"subscribe": true} brings it back.
    no_sub = stem.startswith("q") and not any(isinstance(e, dict) and e.get("subscribe") for e in entries)
    if sub_mov.exists() and click.exists() and ding.exists() and not no_sub:
        ask = next((c for c in tl["clips"] if c["speaker"].startswith("narrator") and "subscribe" in c["text"].lower()),
                   None)
        start = max(ask["start"] - 0.5, 0.0) if ask else max(tl["duration"] - DUR, 0.0)
        # no goodbye clip after it (Letters, Extras): start early enough that the bell rings before the video ends
        start = max(0.0, min(start, tl["duration"] - DING_TIME - 0.6))
        end = min(start + DUR, tl["duration"])
        idx = 3 + len(tl.get("videos", []))
        inputs += ["-i", str(sub_mov)]   # at chest height (y 1500): the outro is a talking close-up now — 930 covered the face (2026-11-02)
        vchain += (f";[{idx}:v]format=rgba,setpts=PTS-STARTPTS+{start:.3f}/TB[sub];"
                   f"[{last}][sub]overlay=0:1500:eof_action=pass:enable='between(t,{start:.3f},{end:.3f})'[vs]")
        last = "vs"
        sounds = [(click, ct, 0.5) for ct in CLICK_TIMES] + [(ding, DING_TIME, 0.35)]
        for j, (wav, at, vol) in enumerate(sounds):
            inputs += ["-i", str(wav)]
            achain += (f";[{idx + 1 + j}:a]volume={vol},aformat=channel_layouts=mono,"
                       f"adelay={round((start + at) * 1000)}:all=1[sx{j}]")
            mix.append(f"[sx{j}]")
    # progress stars (owner, 2026-10-17): 3 grey stars under the badge; each turns gold with a pop + soft chime at the
    # end of its milestone scene. prompts.json {"stars": [s1, s2, s3]} = scene numbers (a third of the lesson each,
    # snapped to a real milestone: words learned, the story/game done, "Your turn" done).
    star_scenes = next((e["stars"] for e in entries if isinstance(e, dict) and "stars" in e), None)
    star_dir = HERE.parent / "assets" / "stars"
    if star_scenes and (star_dir / "pop.mov").exists():
        size, gap, sy = 150, 205, 20   # grey size; gold grows to GOLD_K × size once earned
        GOLD_K = 1.23
        bx0, by0, bx1, by1 = map(int, (star_dir / "bbox.txt").read_text().split())   # gold/grey = this crop of the 160-px canvas
        k = size * GOLD_K / (bx1 - bx0); pop_px = int(320 * k); gsz = int(size * GOLD_K); gdx = (gsz - size) // 2
        pdx, pdy = int((bx0 + 80) * k) + gdx, int((by0 + 80) * k) + gdx   # pop canvas = 320 (star centred, +80)
        xs = [W // 2 + (i - (len(star_scenes) - 1) / 2) * gap - size // 2 for i in range(len(star_scenes))]
        times = [max(0.5, tl["scenes"][s - 1]["end"] - 0.35) for s in star_scenes]
        base = inputs.count("-i")   # index of the next input
        inputs += ["-loop", "1", "-i", str(star_dir / "grey.png"), "-loop", "1", "-i", str(star_dir / "gold.png")]
        gi, oi = base, base + 1
        # a soft dark fade at the top: the stars sit ON the picture, not on a band (owner, 2026-10-17)
        fi = inputs.count("-i"); inputs += ["-loop", "1", "-i", str(star_dir / "top-fade.png")]
        vchain += f";[{last}][{fi}:v]overlay=0:0:shortest=1[tf]"; last = "tf"
        vchain += f";[{gi}:v]scale={size}:-1,format=rgba,split={len(xs)}" + "".join(f"[g{i}]" for i in range(len(xs)))
        vchain += f";[{oi}:v]scale={gsz}:-1,format=rgba,split={len(xs)}" + "".join(f"[o{i}]" for i in range(len(xs)))
        for i, (x, ts) in enumerate(zip(xs, times)):
            vchain += (f";[{last}][g{i}]overlay={x:.0f}:{sy}:shortest=1:enable='lt(t,{ts + 0.38:.2f})'[sg{i}]"
                       f";[sg{i}][o{i}]overlay={x - gdx:.0f}:{max(0, sy - gdx)}:shortest=1:enable='gte(t,{ts + 0.38:.2f})'[so{i}]")
            last = f"so{i}"
            pidx = inputs.count("-i"); inputs += ["-i", str(star_dir / "pop.mov")]
            vchain += (f";[{pidx}:v]scale={pop_px}:{pop_px},format=rgba,setpts=PTS-STARTPTS+{ts:.3f}/TB[pp{i}]"
                       f";[{last}][pp{i}]overlay={x - pdx:.0f}:{sy - pdy:.0f}:eof_action=pass:enable='between(t,{ts:.2f},{ts + 0.4:.2f})'[sp{i}]")
            last = f"sp{i}"
            cidx = inputs.count("-i"); inputs += ["-i", str(star_dir / "chime.wav")]
            achain += f";[{cidx}:a]volume=0.8,aformat=channel_layouts=mono,adelay={round(ts * 1000)}:all=1[ch{i}]"
            mix.append(f"[ch{i}]")
        print(f"  stars at {', '.join(f'{x:.1f}s' for x in times)} (scenes {star_scenes})")
    # sound effects (owner, 2026-10-28; our own, tools/make_sfx.py): a whoosh as the hook card leaves · an airy swoosh
    # when a word card appears (not right after a star chime) · a pop as the YOUR TURN label appears, then tick-tock
    # through the ⏸️ pause · per-scene extras from
    # prompts.json {"sfx": [[scene, "boing"], …]} (boing = a funny twist, sparkle = an "aha"). {"sfx": false} = none.
    sfx_dir = HERE.parent / "assets" / "sfx"
    extra = next((e["sfx"] for e in entries if isinstance(e, dict) and "sfx" in e and "s" not in e), [])
    if extra is not False and sfx_dir.exists():
        chimes = times if star_scenes and (star_dir / "pop.mov").exists() else []
        hook1 = opts.get(1, {}).get("hook")
        cues = [("whoosh", float(hook1.get("seconds", 1.5)) - 0.2, 0.55)] if hook1 else []
        for i, sc in enumerate(tl["scenes"][1:], 2):
            if stem.startswith("q") and stem[1:3].isdigit():
                break   # short Shorts (owner 2026-12-01: "sound ugliness"): a swoosh on every card covered half of each 0.6-s word
            if (screens[i - 1] and screens[i - 1] != screens[i - 2]   # the same card again = no swoosh (it stays)
                    and not any(-0.1 < sc["start"] - c < 0.8 for c in chimes)):
                cues.append(("card", sc["start"], 0.45))
        quick = stem.startswith("q") and stem[1:3].isdigit()
        for p in tl["pauses"]:
            if quick:   # short Shorts (owner 2026-12-01: "sound twitching every other second"): pauses are half the
                # video there, so no clock at all — one soft pop on a "try it" pause (≥ 1.4 s), silence on 1-s repeats
                if p["end"] - p["start"] >= 1.4:
                    cues.append(("pop", p["start"], 0.3))
                continue
            cues.append(("pop", p["start"], 0.4))
            t = p["start"] + 0.25
            # the clock ticks through the whole YOUR TURN (owner 2026-10-28: "2 complete seconds"; pauses are ≥ 2 s)
            while t < p["end"] - 0.1:
                cues.append(("tick" if len(cues) % 2 else "tock", t, 0.3)); t += 0.5
        for s, name in extra:
            cues.append((name, tl["scenes"][s - 1]["start"] + 0.1, 0.5))
        for j, (name, at, vol) in enumerate(cues):
            sidx = inputs.count("-i"); inputs += ["-i", str(sfx_dir / f"{name}.wav")]
            achain += f";[{sidx}:a]volume={vol},aformat=channel_layouts=mono,adelay={round(at * 1000)}:all=1[fx{j}]"
            mix.append(f"[fx{j}]")
        print(f"  sound effects: {len(cues)} ({', '.join(sorted({c[0] for c in cues}))})")
    hook = opts.get(1, {}).get("hook")   # thumbnail look for the first ~1.5 s (owner, 2026-10-16), over the caption too
    if os.environ.get("NO_CAPTIONS") == "1":   # clean picture for the dubbed language versions (ig_lang_version.py)
        vchain += f";[{last}]null[v]"
        final = final.with_name(final.stem + "-nocap.mp4")
    elif hook:
        sys.path.insert(0, str(HERE))
        from thumbnail import hook_overlay
        hook_png = out_dir / "cards" / "hook.png"
        hook_overlay(hook["line1"], hook["line2"], hook.get("arabic", ""), hook_png, hook.get("pos", "top"), hook.get("band", 980))
        inputs += ["-loop", "1", "-i", str(hook_png)]
        hk_idx = inputs.count("-i") - 1
        hs = float(hook.get("seconds", 1.5))
        vchain += (f";[{last}]subtitles={ass}[vt];[{hk_idx}:v]format=rgba[hk];"
                   f"[vt][hk]overlay=0:0:shortest=1:enable='lt(t,{hs:.2f})'[v]")
    else:
        vchain += f";[{last}]subtitles={ass}[v]"
    if len(mix) > 1:
        achain += f";{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first[m]"
    else:
        achain += ";[vo]anull[m]"
    achain += ";[m]alimiter=limit=0.75:level=false,pan=stereo|c0=c0|c1=c0[a]"
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", vchain + ";" + achain,
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(final)])

    # 3b. the finished mix must reach the -14 LUFS target: a 10-s Short with many pauses, ticks and pops measured -15.2
    #     (q01, 2026-12-01) — lift the whole mix, but never past a -1.2 dB true peak
    try:
        summ = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-af", "ebur128=peak=true", "-f", "null",
                               "-"], capture_output=True, text=True).stderr
        summ = summ[summ.rfind("Summary:"):]
        integ = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
        tpeak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1))
        lift = min(-14.0 - integ, -1.2 - tpeak)
        if integ < -14.5 and lift > 0.2:
            tmp = final.with_name(final.stem + "-lift.mp4")
            run(["ffmpeg", "-v", "error", "-y", "-i", str(final), "-c:v", "copy", "-af", f"volume={lift:.2f}dB", "-c:a", "aac",
                 "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp)])
            tmp.replace(final)
            print(f"loudness {integ:.1f} LUFS → lifted {lift:+.1f} dB")
    except (AttributeError, ValueError):
        pass

    # 4. contact sheet: middle frame of each scene
    thumbs = []
    for i, scene in enumerate(tl["scenes"], 1):
        t = (scene["start"] + scene["end"]) / 2
        png = out_dir / "segments" / f"frame{i:02d}.png"
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1", "-vf", "scale=270:480",
             str(png)])
        thumbs.append(png)
    cols = 6
    sheet = Image.new("RGB", (270 * cols, 480 * ((len(thumbs) + cols - 1) // cols)), "white")
    for k, png in enumerate(thumbs):
        sheet.paste(Image.open(png), ((k % cols) * 270, (k // cols) * 480))
    sheet.save(out_dir / "contact.png")
    video_only.unlink()
    old_name = out_dir / f"{stem}.mp4"
    if final != old_name and old_name.exists():   # no second copy under the working name
        old_name.unlink()
    print(f"done: {final}")


if __name__ == "__main__":
    main()
