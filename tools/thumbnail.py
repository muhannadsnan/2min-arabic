#!/usr/bin/env python3
"""Thumbnail from one of the video's own images (never a separately AI-generated picture).

    python3 tools/thumbnail.py <image.png> <out.jpg> --badge "DAY 6" --line1 "YES OR" --line2 "NO?!" --arabic "نَعَمْ"
    python3 tools/thumbnail.py <frame.png> <out.jpg> --wide --badge "DAYS 6–10" --line1 "LEARN" --line2 "ARABIC" \
        --line3 "in 10 minutes" --arabic "مَرْحَبًا"

Vertical (1080×1920, for Shorts) by default; --wide makes 1280×720 with the image on the right (long videos).
Keep lines short (2–3 words each) and check the result at phone size.
"""
import argparse

from PIL import Image, ImageDraw, ImageFont

F = "/usr/share/fonts/truetype/noto/"
BOLD, AR = F + "NotoSans-Bold.ttf", F + "NotoNaskhArabic-Bold.ttf"
YELLOW, WHITE, DARK, TEAL, TERRA = (255, 200, 0), (255, 255, 255), (15, 15, 20), (31, 95, 91), (192, 99, 58)


def fit(d, text, path, size, max_w, **kw):
    while size > 20:
        f = ImageFont.truetype(path, size)
        b = d.textbbox((0, 0), text, font=f, **kw)
        if b[2] - b[0] <= max_w:
            return f
        size -= 4
    return f


def load(a):
    im = Image.open(a.image).convert("RGB")
    if a.crop:   # zoom into the object: "x,y,w,h" as fractions of the image (keeps 9:16 / 16:9 by widening as needed)
        x, y, w, h = map(float, a.crop.split(","))
        W0, H0 = im.size
        im = im.crop((int(x * W0), int(y * H0), int((x + w) * W0), int((y + h) * H0)))
    return im


def vertical(a):
    im = load(a)
    tw, th = 1080, 1890   # cover-fit (no stretching) after an optional crop
    s = max(tw / im.width, th / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)))
    im = im.crop(((im.width - tw) // 2, (im.height - th) // 2, (im.width - tw) // 2 + tw, (im.height - th) // 2 + th))
    bg = Image.new("RGB", (1080, 1920), (245, 230, 210))
    bg.paste(im, (0, 15))
    im, (W, H) = bg, bg.size
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(max(0, (y - H * 0.5) / (H * 0.5)) * 190))
    im.paste(Image.new("RGB", (W, H), (15, 15, 25)), (0, 0), grad.resize((W, H)))
    d = ImageDraw.Draw(im)

    def center(y, t, f, fill, stroke=14, **kw):
        b = d.textbbox((0, 0), t, font=f, stroke_width=stroke, **kw)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y), t, font=f, fill=fill, stroke_width=stroke, stroke_fill=DARK, **kw)

    bf = fit(d, a.badge, BOLD, 78, 700)
    b = d.textbbox((0, 0), a.badge, font=bf)
    bw = b[2] - b[0] + 100
    x0 = (W - bw) // 2
    d.rounded_rectangle((x0, 70, x0 + bw, 190), radius=60, fill=YELLOW)
    d.text((x0 + 50 - b[0], 130 - (b[3] + b[1]) / 2), a.badge, font=bf, fill=(20, 20, 20))
    if a.style == "subject" and a.line3:   # 3 lines (owner 2026-11-11: "understand arabic story - easy questions")
        center(1000, a.line1, fit(d, a.line1, BOLD, 190, 1020), WHITE, stroke=14)
        center(1210, a.line2, fit(d, a.line2, BOLD, 190, 1020), YELLOW, stroke=14)
        center(1420, a.line3, fit(d, a.line3, BOLD, 150, 1020), WHITE, stroke=12)
        if a.arabic:
            center(1680, a.arabic, fit(d, a.arabic, AR, 95, 700, direction="rtl", language="ar"), WHITE, stroke=8,
                   direction="rtl", language="ar")
        return im
    if a.style == "subject":   # packaging rules 2026-10-16: 2 big English lines naming the subject + a SMALL Arabic word
        center(1130, a.line1, fit(d, a.line1, BOLD, 230, 1020), WHITE, stroke=16)
        center(1390, a.line2, fit(d, a.line2, BOLD, 230, 1020), YELLOW, stroke=16)
        if a.arabic:
            center(1680, a.arabic, fit(d, a.arabic, AR, 95, 700, direction="rtl", language="ar"), WHITE, stroke=8,
                   direction="rtl", language="ar")
        return im
    center(1230, a.line1, fit(d, a.line1, BOLD, 170, 1000), WHITE)
    center(1440, a.line2, fit(d, a.line2, BOLD, 170, 1000), YELLOW)
    if a.arabic:
        center(1660, a.arabic, fit(d, a.arabic, AR, 150, 1000, direction="rtl", language="ar"), WHITE, stroke=10,
               direction="rtl", language="ar")
    return im


def hook_overlay(line1, line2, arabic, out, pos="top", band_end=980):
    """The first ~1.5 s of a Short (owner, 2026-10-16): the thumbnail's big subject words + small Arabic word, laid over
    the moving opener (and over the burned-in caption) by assemble.py.
    Owner 2026-11-29: the opener shows the person TALKING, never blocked by the bold words ("it leaves a good
    impression") → the words sit on a dark band at the TOP (over badge/room), the band fades out above the head;
    pos="bottom" = the old bottom band, only for an opener whose person stands high in the frame."""
    W, H = 1080, 1920
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    band = Image.new("L", (1, H))
    for y in range(H):
        f = (y - H * 0.48) / (H * 0.14) if pos == "bottom" else (band_end - y) / 130   # top: solid to band_end-130 (hides the first caption fully), gone at band_end (980 = above the head;
        # q03 two-shot 2026-12-01: heads start at ~860 → band_end 840)
        band.putpixel((0, y), int(min(1, max(0, f)) * (238 if pos == "bottom" else 255)))   # top: fully dark, no ghost caption
    im.paste(Image.new("RGBA", (W, H), (15, 15, 25, 255)), (0, 0), band.resize((W, H)))
    d = ImageDraw.Draw(im)

    def center(y, t, f, fill, stroke=16, **kw):
        b = d.textbbox((0, 0), t, font=f, stroke_width=stroke, **kw)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y), t, font=f, fill=fill, stroke_width=stroke, stroke_fill=DARK, **kw)
    y1, y2, ya = (1130, 1390, 1680) if pos == "bottom" else (110, 350, 620)
    center(y1, line1, fit(d, line1, BOLD, 220, 1020), WHITE)
    center(y2, line2, fit(d, line2, BOLD, 220, 1020), YELLOW)
    if arabic:
        center(ya, arabic, fit(d, arabic, AR, 95, 700, direction="rtl", language="ar"), WHITE, stroke=8,
               direction="rtl", language="ar")
    im.save(out)


def wide(a):
    W, H = 1280, 720
    im = Image.new("RGB", (W, H), (255, 246, 233))
    src = Image.open(a.image).convert("RGB")
    if a.crop:   # zoom into a part of the picture first (x,y,w,h fractions)
        x, y, w, h = map(float, a.crop.split(","))
        src = src.crop((int(x * src.width), int(y * src.height), int((x + w) * src.width), int((y + h) * src.height)))
    if a.fit:    # the whole picture on white paper, like a picture-book page (story pictures: two characters side by side)
        PW = 620; s = min(PW / src.width, (H - 40) / src.height); src = src.resize((int(src.width * s), int(src.height * s)), Image.LANCZOS)
        im.paste((255, 255, 255), (0, 0, W, H)); im.paste(src, (W - PW - 10 + (PW - src.width) // 2, (H - src.height) // 2))   # all paper-white
    else:
        s = H / src.height if src.width / src.height > 540 / 720 else 540 / src.width
        src = src.resize((int(src.width * s), int(src.height * s)))
        im.paste(src.crop(((src.width - 540) // 2, (src.height - 720) // 2, (src.width + 540) // 2, (src.height + 720) // 2)),
                 (W - 540, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((50, 50, 470, 130), radius=40, fill=YELLOW)
    f = fit(d, a.badge, BOLD, 46, 380)
    b = d.textbbox((0, 0), a.badge, font=f)
    d.text((50 + (420 - (b[2] - b[0])) / 2 - b[0], 90 - (b[3] + b[1]) / 2), a.badge, font=f, fill=(20, 20, 20))
    if a.bullets:   # owner 2026-10-19: series promise on top, topics as a bullet list (no "FAMILY CAFE" mix-ups)
        d.text((50, 150), a.line1, font=fit(d, a.line1, BOLD, 100, 660), fill=TEAL)
        d.text((50, 255), a.line2, font=fit(d, a.line2, BOLD, 84, 660), fill=TERRA)
        for i, t in enumerate(a.bullets.split("|")):
            y = 375 + i * 58
            d.ellipse((58, y + 16, 76, y + 34), fill=TERRA)
            d.text((92, y), t.strip(), font=fit(d, t.strip(), BOLD, 46, 600), fill=(51, 51, 51))
        if a.arabic:
            fa = fit(d, a.arabic, AR, 72, 640, direction="rtl", language="ar")
            b = d.textbbox((0, 0), a.arabic, font=fa, direction="rtl", language="ar")
            d.text((60 - b[0], 570 - b[1]), a.arabic, font=fa, fill=TEAL, direction="rtl", language="ar")
        return im
    d.text((50, 160), a.line1, font=fit(d, a.line1, BOLD, 120, 660), fill=TEAL)
    d.text((50, 300), a.line2, font=fit(d, a.line2, BOLD, 120, 660), fill=TERRA)
    if a.line3:
        d.text((50, 450), a.line3, font=fit(d, a.line3, BOLD, 64, 660), fill=(51, 51, 51))
    if a.arabic:
        fa = fit(d, a.arabic, AR, 110, 660, direction="rtl", language="ar")
        b = d.textbbox((0, 0), a.arabic, font=fa, direction="rtl", language="ar")
        d.text((60 - b[0], 560 - b[1]), a.arabic, font=fa, fill=TEAL, direction="rtl", language="ar")
    return im


MISSING_GLYPHS = "→▶…_"   # not in Noto Sans Bold / Naskh Bold → would render as empty boxes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("out")
    ap.add_argument("--badge", required=True)
    ap.add_argument("--line1", required=True)
    ap.add_argument("--line2", required=True)
    ap.add_argument("--line3", default="")
    ap.add_argument("--bullets", default="", help="wide only: topics separated by | (shown as a bullet list)")
    ap.add_argument("--arabic", default="")
    ap.add_argument("--wide", action="store_true")
    ap.add_argument("--crop", default="", help="zoom into the object: x,y,w,h as fractions of the source image")
    ap.add_argument("--fit", action="store_true", help="wide only: show the whole (cropped) picture on white instead of filling the panel")
    ap.add_argument("--style", choices=["subject", "classic"], default="subject",
                    help="subject (default, 2026-10-16): big English subject words + small Arabic; classic: the old layout")
    a = ap.parse_args()
    for t in (a.badge, a.line1, a.line2, a.line3, a.arabic, a.bullets):
        if any(ch in MISSING_GLYPHS for ch in t or ""):
            raise SystemExit(f"'{t}' contains a character the fonts don't have ({MISSING_GLYPHS}) — rephrase")
    im = wide(a) if a.wide else vertical(a)
    im.save(a.out, quality=92)
    im.resize((im.width // 3, im.height // 3)).save(a.out.rsplit(".", 1)[0] + "-phone-size.png")
    print(f"{a.out} (+ phone-size preview)")


if __name__ == "__main__":
    main()
