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
        return ImageFont.truetype(F_URD, int(size * 1.0)), {"direction": "rtl", "language": "ur"}
    if lang == "Farsi":   # Naskh, the everyday print style in Iran/Afghanistan (Urdu keeps Nastaliq)
        return ImageFont.truetype(F_AR, int(size * 1.15)), {"direction": "rtl", "language": "fa"}
    return ImageFont.truetype(F_BOLD, size), {}


def merge_rows(rows):
    """Owner 4 Dec: "when the word is pronounced identically, like paani, just merge the two" (Hindi + Urdu, same
    romanization → one row with both scripts) and "same when indonesian/malay have identical spelling" — more room."""
    by = {r[0]: r for r in rows}
    out, skip = [], set()
    for r in rows:
        lang = r[0]
        if lang in skip:
            continue
        h, u = by.get("Hindi"), by.get("Urdu")
        i, m = by.get("Indonesian"), by.get("Malay")
        if lang in ("Hindi", "Urdu") and h and u and h[2].strip().lower() == u[2].strip().lower():
            out.append(["Hindi · Urdu", [("Hindi", h[1]), ("Urdu", u[1])], h[2], h[3] or u[3]]); skip |= {"Hindi", "Urdu"}
        elif lang in ("Indonesian", "Malay") and i and m and i[1].strip().lower() == m[1].strip().lower():
            out.append(["Indonesian · Malay", [("Indonesian", i[1])], i[2], i[3] or m[3]]); skip |= {"Indonesian", "Malay"}
        else:
            out.append([lang, [(lang, r[1])], r[2], r[3]])
    return out


WORD_X = 0.40   # the word column (merged labels like "Indonesian · Malay" need the room)


def row(img, x0, y, W, rh, ws, lang, words, roman, from_ar, k):
    """One table row on a shared baseline: language name(s) (dim) · the word(s) (yellow when it came from Arabic) ·
    romanization. words = [(script language, text), …] (a merged Hindi · Urdu row has both scripts).
    rh = row pitch, ws = the word's font size (labels ≤ 0.70 ws, romanization 0.73 ws)."""
    pad = int(rh * 0.6)
    h = int(rh) + 2 * pad
    base = pad + rh * 0.5 + ws * 0.36            # the x-height sits in the middle of the row
    masks = {c: Image.new("L", (W, h), 0) for c in ("lab", "word", "rom")}
    ls = int(ws * 0.70)
    while ls > 10 and ImageFont.truetype(F_REG, ls).getlength(lang) > W * (WORD_X - 0.06 - 0.025):
        ls -= 1                                  # a long merged label shrinks to fit its column
    ImageDraw.Draw(masks["lab"]).text((W * 0.06, base), lang, font=ImageFont.truetype(F_REG, ls), fill=255, anchor="ls")
    x = W * WORD_X
    for n, (script, word) in enumerate(words):
        f, kw = word_font(script, int(ws))
        wb = base + (ws * 0.10 if script == "Urdu" else 0)   # Nastaliq sits a little lower
        d = ImageDraw.Draw(masks["word"])
        d.text((x, wb), word, font=f, fill=255, anchor="ls", **kw)
        _, _, r, _ = f.getbbox(word, anchor="ls", **kw)       # ink width: Nastaliq's textlength is too short
        x += max(r, d.textlength(word, font=f, **kw)) + W * (0.03 if n < len(words) - 1 else 0.035)
    if roman:
        ImageDraw.Draw(masks["rom"]).text((x, base), roman, font=ImageFont.truetype(F_ITAL, int(ws * 0.73)), fill=255, anchor="ls")
    color = YELLOW if from_ar else WHITE
    for c, col in (("lab", DIM), ("word", color), ("rom", color if from_ar else DIM)):
        if masks[c].getbbox():
            put(img, masks[c], x0, y - pad, col, seed=11 + 7 * k + len(c), blur=0.8)


def urdu_room(words, ws):
    """Extra room around a row with Urdu: Nastaliq's tall ک strokes and long ی tails reached the next rows (4 Dec)."""
    return ws * 0.5 if any(s == "Urdu" for s, _ in words) else 0


def layout(W, H, spec, ka, ke, kr):
    """Masks + heights; ka / ke / kr = the Arabic word / English (+ transliteration) / table rows, × the v1 sizes."""
    ar = fit(mask(spec["ar"], F_AR, int(H * 0.26 * ka), rtl=True, lang="ar"), min(W * 0.72 * ka, W * 0.9), H * 0.17 * ka)
    tr = fit(mask(spec["tr"], F_ITAL, int(H * 0.075)), W * 0.85, H * 0.09)          # transliteration: 1.5 × v1
    en = fit(mask(spec["en"], F_BOLD, int(H * 0.095 * ke)), W * 0.9, H * 0.10 * ke)
    blocks = [(ar, H * 0.014), (tr, H * 0.04), (en, H * 0.026)]   # "khabar" touched "news" (4 Dec)
    ws = H * 0.0312 * kr                               # row word size (v1: 0.6 × the row pitch)
    pitch = ws * 1.38
    rows = merge_rows(spec["rows"])
    rows_h = sum(pitch + urdu_room(r[1], ws) for r in rows)
    lit = any(r[3] for r in spec["rows"])
    legend = fit(mask("yellow = from Arabic", F_ITAL, int(H * 0.05)), W * 0.62, H * 0.06) if lit else None
    total = sum(m.height + gap for m, gap in blocks) + 3 + H * 0.022 + rows_h + (legend.height + H * 0.022 if legend else 0)
    return blocks, rows, rows_h, ws, pitch, legend, total


def render(board, spec):
    img = Image.open(board).convert("RGB")
    bx0, by0, bx1, by1 = board_box(img)
    W, H, cx = bx1 - bx0, by1 - by0, (bx0 + bx1) / 2
    if spec.get("only_word"):
        ar = fit(mask(spec["ar"], F_AR, int(H * 0.45), rtl=True, lang="ar"), W * 0.78, H * 0.42)
        put(img, ar, cx - ar.width / 2, by0 + H * 0.15 + (H * 0.85 - ar.height) / 2, WHITE, blur=1.3)
        return img
    # owner 4 Dec (2nd look): "enlarge all the fonts by 50%, there is room at the top, they should fit in the board".
    # The narrator captions moved onto the wall above the board (short_shorts.py captions_mv), so the whole board is
    # free. 1.5 × everything doesn't fit 7 rows, so the small text wins: rows + transliteration + legend 1.5 ×,
    # English up to 1.4 ×, the big Arabic word (already the largest) up to 1.25 × — shrinking the Arabic word first,
    # then English, then the rows, until the block fits; then it is centred vertically.
    avail = H * (1 - 0.03 - 0.025)
    ka, ke, kr = 1.3, 1.5, 1.7   # caps; merged rows (Hindi · Urdu, Indonesian · Malay) leave room → bigger
    while True:
        blocks, rows, rows_h, ws, pitch, legend, total = layout(W, H, spec, ka, ke, kr)
        if total <= avail:
            break
        if ka > 1.0:
            ka -= 0.025
        elif ke > 1.2:
            ke -= 0.025
        elif kr > 1.5:
            kr -= 0.025
        elif ke > 1.15:
            ke -= 0.025
        elif kr > 1.2:
            kr -= 0.025
        else:
            break
    y = by0 + H * 0.03 + (avail - total) / 2
    for n, (m, gap) in enumerate(blocks):
        color = (YELLOW if spec.get("ar_lit") else WHITE) if n == 0 else DIM if n == 1 else WHITE
        put(img, m, cx - m.width / 2, y, color, seed=(7, 3, 5)[n], blur=(1.2, 0.8, 1.0)[n])
        y += m.height + gap
    line = Image.new("L", (int(W * 0.86), 3), 210)
    put(img, line, cx - line.width / 2, y, DIM, seed=9, blur=0.7)
    y += 3 + H * 0.022
    for n, (lang, words, roman, from_ar) in enumerate(rows):
        y += urdu_room(words, ws) * 0.6   # Nastaliq reaches up (ک) and down (ی tails): room on both sides
        row(img, bx0, y, W, pitch, ws, lang, words, roman, from_ar, n)
        y += pitch + urdu_room(words, ws) * 0.4
    if legend:
        put(img, legend, bx1 - W * 0.05 - legend.width, y + H * 0.022, YELLOW, seed=41, blur=0.8)
    print(f"arabic {ka:.2f} · english {ke:.2f} · rows {kr:.2f} × v1", file=sys.stderr)
    return img


def main():
    board, out, spec = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
    render(board, spec).save(out)


if __name__ == "__main__":
    main()
