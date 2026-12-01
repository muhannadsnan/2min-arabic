#!/usr/bin/env python3
"""An Arabic word (or letter) written big in pencil grey on white paper, one letter in red pencil — for the letters
series (owner 2026-11-19 "go" for Letter 1). The image model can't write, so we draw the text ourselves.

    python3 tools/images/letter_word.py out.png "أنا" --mark 0+2          # colour the letters at index 0 and 2 red
    python3 tools/images/letter_word.py out.png "كتاب" --mark 2
    python3 tools/images/letter_word.py out.png "ا   ـا" --mark all        # everything red (the letter's shapes)
    python3 tools/images/letter_word.py out.png "قهوة|شاي" --mark -,2     # two words side by side ("|"), marks per word

Output: 1216×832 like the pencil pictures, so tools/pencil_frame.py places it in the video the same way.
Marking: the word is shaped as a whole; the marked letter's columns are found by shaping the part after it on its own
(with a tatweel when the letter joins it), so joining letters (ب in بيت) work too (29 Nov).
--board <png>: chalk on a 3D chalkboard (semi-3D videos), the marked letter in red chalk, below --top (the card).
"""
import argparse
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf"
W, H = 1216, 832
GREY, RED = (70, 70, 72), (196, 52, 44)
ZWJ = "‍"
NON_JOIN = set("اأإآدذرزوؤة ")   # letters that never join the NEXT letter


def width(font, s):
    if not s:
        return 0
    b = font.getbbox(s, direction="rtl")
    return b[2] - b[0]


def word_img(word, mark, size):
    """The word in white on black (L mask) + a mask of the marked letters. Each marked letter is drawn ALONE in its
    contextual shape (zero-width joiners on its joined sides) and found inside the word by sliding it along the same
    baseline — the exact glyph turns red, not a strip of columns (owner 29 Nov: in حليب the strip caught the ي too)."""
    font = ImageFont.truetype(FONT, size)
    asc, desc = font.getmetrics()
    pad = size // 4
    ww = width(font, word)
    im = Image.new("L", (ww + 2 * pad + size, asc + desc + 2 * pad), 0)
    base = pad + asc
    ImageDraw.Draw(im).text((pad, base), word, font=font, fill=255, direction="rtl", anchor="ls")
    red = Image.new("L", im.size, 0)
    if mark == "all":
        red = im.copy()
    elif mark is not None:
        for i in mark:
            joined = i > 0 and word[i - 1] not in NON_JOIN                          # joined to the letter before it
            nxt = i < len(word) - 1 and word[i + 1] not in " ؟?!.،,…" and word[i] not in NON_JOIN   # joined to the letter after it
            # (owner 2026-12-01: the final ن of "تسكنين؟" stayed white — a question mark doesn't join, so it is a final form)
            glyph = (ZWJ if joined else "") + word[i] + (ZWJ if nxt else "")
            g = Image.new("L", im.size, 0)
            ImageDraw.Draw(g).text((pad, base), glyph, font=font, fill=255, direction="rtl", anchor="ls")
            gb = g.getbbox()
            if not gb:
                continue
            g = g.crop((gb[0], 0, gb[2], im.height)); gw = g.width
            # expected place: the part after the letter sits on its left
            suffix = word[i + 1:]
            sw = (width(font, ZWJ + suffix) if nxt else width(font, suffix)) if suffix else 0
            exp = pad + sw
            best, bx = -1, exp
            for x in range(max(0, exp - gw), min(im.width - gw, exp + gw) + 1):
                ov = ImageChops.multiply(im.crop((x, 0, x + gw, im.height)), g)
                sc = sum(ov.histogram()[k] * k for k in range(256))
                if sc > best:
                    best, bx = sc, x
            m = Image.new("L", im.size, 0); m.paste(g, (bx, 0))
            red = ImageChops.lighter(red, ImageChops.multiply(im, m.filter(ImageFilter.MaxFilter(3))))
    bb = im.getbbox()                     # trim the spare width (the glyph search needs it, the layout doesn't)
    box = (max(0, bb[0] - pad // 2), 0, min(im.width, bb[2] + pad // 2), im.height)
    return im.crop(box), red.crop(box)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("text"); ap.add_argument("--mark", default="")
    ap.add_argument("--size", type=int, default=0)
    ap.add_argument("--board", help="3D chalkboard picture (semi-3D videos, owner 27 Nov): chalk on the board instead of pencil on paper")
    ap.add_argument("--top", type=float, default=0.40, help="board mode: the text stays below this fraction of the picture height (the card's bottom + air; pictures are 768×1344, the card ends at ~0.375)")
    a = ap.parse_args()
    words = a.text.split("|"); marks = (a.mark.split(",") + [""] * len(words))[:len(words)]
    size = a.size or (420 if max(len(w) for w in words) <= 2 else 300 if len(words) == 1 else 220)
    imgs = [word_img(w, None if m in ("", "-") else ("all" if m == "all" else [int(v) for v in m.split("+")]), size) for w, m in zip(words, marks)]
    gap = size // 4 if len(words) > 2 else size // 3   # tighter: the items carry their own side padding
    tw = sum(i[0].width for i in imgs) + gap * (len(imgs) - 1); th = max(i[0].height for i in imgs)
    ink = Image.new("L", (tw, th), 0); red = Image.new("L", (tw, th), 0); x = tw
    for im, rd in imgs:                       # first word on the right (reading order)
        x -= im.width; y = (th - im.height) // 2
        ink.paste(im, (x, y)); red.paste(rd, (x, y)); x -= gap
    if a.board:
        import sys, pathlib
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from digits import board_box
        board = Image.open(a.board).convert("RGB")
        bx0, by0, bx1, by1 = board_box(board)
        bb = ink.getbbox()                                             # fit the ink itself, not the font's line box
        ink, red = ink.crop(bb), red.crop(bb); tw, th = ink.size
        ty0, ty1 = max(by0 + 20, int(board.height * a.top)), by1 - 30  # under the card, inside the board
        s = min((bx1 - bx0) * 0.78 / tw, (ty1 - ty0) * 0.62 / th)
        ink = ink.resize((int(tw * s), int(th * s)), Image.LANCZOS); red = red.resize(ink.size, Image.LANCZOS)
        rnd = random.Random(7)                # chalk grain, like digits.py
        grain = Image.new("L", ink.size); grain.putdata([rnd.randint(150, 255) for _ in range(ink.width * ink.height)])
        grain = grain.filter(ImageFilter.GaussianBlur(0.6))
        ink = ImageChops.multiply(ink.filter(ImageFilter.GaussianBlur(1.4)), grain)
        red = ImageChops.multiply(red.filter(ImageFilter.GaussianBlur(1.4)), grain)
        ox, oy = bx0 + ((bx1 - bx0) - ink.width) // 2, ty0 + ((ty1 - ty0) - ink.height) // 2
        board.paste(Image.new("RGB", ink.size, (244, 242, 232)), (ox, oy), ink)
        board.paste(Image.new("RGB", ink.size, (232, 88, 76)), (ox, oy), red)
        board.save(a.out)
        return
    s = min(1.0, (W * 0.86) / tw, (H * 0.8) / th)
    ink = ink.resize((int(tw * s), int(th * s)), Image.LANCZOS); red = red.resize(ink.size, Image.LANCZOS)
    rnd = random.Random(7)                    # pencil grain: a little noise in the strokes, soft edges
    grain = Image.effect_noise(ink.size, 60).point(lambda v: 255 - max(0, v - 128) // 2)
    ink = ImageChops.multiply(ink, grain).filter(ImageFilter.GaussianBlur(0.8))
    red = ImageChops.multiply(red, grain).filter(ImageFilter.GaussianBlur(0.8))
    paper = Image.new("RGB", (W, H), (255, 255, 255))
    ox, oy = (W - ink.width) // 2, (H - ink.height) // 2
    paper.paste(Image.new("RGB", ink.size, GREY), (ox, oy), ink)
    paper.paste(Image.new("RGB", ink.size, RED), (ox, oy), red)
    paper.save(a.out)


if __name__ == "__main__":
    main()
