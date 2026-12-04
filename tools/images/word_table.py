#!/usr/bin/env python3
"""One Arabic word on the chalkboard with its English meaning and a small 7-language table (owner 2026-12-04: "english
translation the next biggest font right after arabic, and the small table: hindi, urdu, turkish, spanish, french,
indonesian, malay"). Words that came FROM Arabic glow in yellow chalk ("words from Arabic" format); plain translations
stay white. Hindi and Urdu are written in their own scripts with a small romanization, so everyone sees the likeness.

    python3 tools/images/word_table.py BOARD out.png '{"ar": "قهوة", "tr": "qahwa", "en": "coffee",
        "rows": [["Hindi", "कॉफ़ी", "kofi", true], ["Turkish", "kahve", "", true], ...], "only_word": false}'

only_word = the hook picture: just the big Arabic word (the table appears with the owner's voice).
"""
import json
import pathlib
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from digits import board_box  # noqa: E402

N = "/usr/share/fonts/truetype/noto/"
F_AR, F_DEV, F_URD = N + "NotoNaskhArabic-Bold.ttf", N + "NotoSansDevanagari-Bold.ttf", N + "NotoNastaliqUrdu-Bold.ttf"
F_BOLD, F_ITAL, F_REG = N + "NotoSans-Bold.ttf", N + "NotoSans-Italic.ttf", N + "NotoSans-Regular.ttf"
WHITE, YELLOW, DIM = (244, 242, 232), (255, 214, 64), (178, 192, 182)
TOP_FREE = 150   # the narrator captions sit at the top of the board


def mask(text, font, size, rtl=False, lang=None):
    f = ImageFont.truetype(font, size)
    kw = {"direction": "rtl"} if rtl else {}
    if lang:
        kw["language"] = lang
    l, t, r, b = f.getbbox(text, **kw)
    m = Image.new("L", (r - l + 24, b - t + 24), 0)
    ImageDraw.Draw(m).text((12 - l, 12 - t), text, font=f, fill=255, **kw)
    return m.crop(m.getbbox())


def chalk(m, seed, blur=1.0):
    rnd = random.Random(seed)
    grain = Image.new("L", m.size)
    grain.putdata([rnd.randint(165, 255) for _ in range(m.width * m.height)])
    return ImageChops.multiply(m.filter(ImageFilter.GaussianBlur(blur)), grain.filter(ImageFilter.GaussianBlur(0.6)))


def fit(m, maxw, maxh):
    s = min(1.0, maxw / m.width, maxh / m.height)
    return m if s >= 1 else m.resize((max(1, int(m.width * s)), max(1, int(m.height * s))), Image.LANCZOS)


def put(img, m, x, y, color, seed=7, blur=1.0):
    m = chalk(m, seed, blur)
    img.paste(Image.new("RGB", m.size, color), (int(x), int(y)), m)


def word_font(lang, size):
    if lang == "Hindi":
        return ImageFont.truetype(F_DEV, size), {"language": "hi"}
    if lang == "Urdu":
        return ImageFont.truetype(F_URD, int(size * 0.94)), {"direction": "rtl", "language": "ur"}
    return ImageFont.truetype(F_BOLD, size), {}


def row(img, x0, y, W, rh, lang, word, roman, from_ar, k):
    """One table row on a shared baseline: language name (dim) · the word (yellow when it came from Arabic) · romanization."""
    pad = int(rh * 0.45)
    h = int(rh) + 2 * pad
    base = pad + rh * 0.74
    masks = {c: Image.new("L", (W, h), 0) for c in ("lab", "word", "rom")}
    ImageDraw.Draw(masks["lab"]).text((W * 0.07, base), lang, font=ImageFont.truetype(F_REG, int(rh * 0.42)), fill=255, anchor="ls")
    f, kw = word_font(lang, int(rh * 0.60))
    wx = W * 0.38
    wb = base + (rh * 0.07 if lang == "Urdu" else 0)   # Nastaliq's tall strokes reached into the Hindi row (4 Dec)
    ImageDraw.Draw(masks["word"]).text((wx, wb), word, font=f, fill=255, anchor="ls", **kw)
    if roman:
        x2 = wx + ImageDraw.Draw(masks["word"]).textlength(word, font=f, **kw) + W * 0.035
        ImageDraw.Draw(masks["rom"]).text((x2, base), roman, font=ImageFont.truetype(F_ITAL, int(rh * 0.44)), fill=255, anchor="ls")
    color = YELLOW if from_ar else WHITE
    for c, col in (("lab", DIM), ("word", color), ("rom", color if from_ar else DIM)):
        if masks[c].getbbox():
            put(img, masks[c], x0, y - pad, col, seed=11 + 7 * k + len(c), blur=0.8)


def render(board, spec):
    img = Image.open(board).convert("RGB")
    bx0, by0, bx1, by1 = board_box(img)
    W, H, cx = bx1 - bx0, by1 - by0, (bx0 + bx1) / 2
    if spec.get("only_word"):
        ar = fit(mask(spec["ar"], F_AR, int(H * 0.45), rtl=True, lang="ar"), W * 0.78, H * 0.42)
        put(img, ar, cx - ar.width / 2, by0 + H * 0.15 + (H * 0.85 - ar.height) / 2, WHITE, blur=1.3)
        return img
    y = by0 + H * 0.15   # the narrator captions sit in the top ~13 % of the board
    ar = fit(mask(spec["ar"], F_AR, int(H * 0.26), rtl=True, lang="ar"), W * 0.72, H * 0.17)
    put(img, ar, cx - ar.width / 2, y, YELLOW if spec.get("ar_lit") else WHITE, blur=1.2)
    y += ar.height + H * 0.018
    tr = fit(mask(spec["tr"], F_ITAL, int(H * 0.05)), W * 0.8, H * 0.06)
    put(img, tr, cx - tr.width / 2, y, DIM, seed=3, blur=0.8)
    y += tr.height + H * 0.032
    en = fit(mask(spec["en"], F_BOLD, int(H * 0.095)), W * 0.86, H * 0.10)
    put(img, en, cx - en.width / 2, y, WHITE, seed=5, blur=1.0)
    y += en.height + H * 0.03
    line = Image.new("L", (int(W * 0.8), 3), 210)
    put(img, line, cx - line.width / 2, y, DIM, seed=9, blur=0.7)
    y += H * 0.02
    rows = spec["rows"]
    lit = any(r[3] for r in rows)
    bottom = by1 - H * (0.07 if lit else 0.025)
    rh = (bottom - y) / len(rows)
    for k, (lang, word, roman, from_ar) in enumerate(rows):
        row(img, bx0, y + k * rh, W, rh, lang, word, roman, from_ar, k)
    if lit:
        leg = fit(mask("yellow = from Arabic", F_ITAL, int(H * 0.04)), W * 0.6, H * 0.05)
        put(img, leg, bx1 - W * 0.06 - leg.width, by1 - H * 0.06, YELLOW, seed=41, blur=0.8)
    return img


def main():
    board, out, spec = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
    render(board, spec).save(out)


if __name__ == "__main__":
    main()
