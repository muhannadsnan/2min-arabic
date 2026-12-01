#!/usr/bin/env python3
"""Reading-challenge board (short Shorts, owner 2026-12-01): an Arabic word in white chalk on the 3D chalkboard, and a
clip where it lights up in yellow chalk from RIGHT to LEFT (the reading direction) while the owner reads it.

    python3 tools/images/read_sweep.py images/l02-baa/board.png "بَيْت" --still images/q01/s03.png \
        --lit images/q01/s04.png --clip library/sets/scenes/q01-s04.mp4 [--seconds 0.8]

--still = the white word (the "try to read it" scene) · --lit = the lit word (the answer scene's picture after the clip)
· --clip = the sweep itself (assemble.py "clip_mode": "once" plays it, then holds and shows --lit).
Same placement as letter_word.py --board (under the card, inside the board), so every word sits in the same place.
"""
import argparse
import pathlib
import random
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageFilter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from letter_word import word_img          # noqa: E402
from digits import board_box              # noqa: E402

WHITE, YELLOW = (244, 242, 232), (255, 214, 64)


def chalk(board, word, top):
    ink, _ = word_img(word, None, 300)
    bx0, by0, bx1, by1 = board_box(board)
    ink = ink.crop(ink.getbbox()); tw, th = ink.size
    ty0, ty1 = max(by0 + 20, int(board.height * top)), by1 - 30
    s = min((bx1 - bx0) * 0.78 / tw, (ty1 - ty0) * 0.62 / th)
    ink = ink.resize((int(tw * s), int(th * s)), Image.LANCZOS)
    rnd = random.Random(7)
    grain = Image.new("L", ink.size); grain.putdata([rnd.randint(150, 255) for _ in range(ink.width * ink.height)])
    ink = ImageChops.multiply(ink.filter(ImageFilter.GaussianBlur(1.4)), grain.filter(ImageFilter.GaussianBlur(0.6)))
    ox, oy = bx0 + ((bx1 - bx0) - ink.width) // 2, ty0 + ((ty1 - ty0) - ink.height) // 2
    return ink, (ox, oy)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("board"); ap.add_argument("word")
    ap.add_argument("--still"); ap.add_argument("--lit"); ap.add_argument("--clip")
    ap.add_argument("--seconds", type=float, default=0.8); ap.add_argument("--top", type=float, default=0.40)
    a = ap.parse_args()
    board = Image.open(a.board).convert("RGB")
    ink, (ox, oy) = chalk(board, a.word, a.top)
    white = board.copy(); white.paste(Image.new("RGB", ink.size, WHITE), (ox, oy), ink)
    lit = board.copy(); lit.paste(Image.new("RGB", ink.size, YELLOW), (ox, oy), ink)
    for path, im in ((a.still, white), (a.lit, lit)):
        if path:
            pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); im.save(path)
    if not a.clip:
        return
    fps, n = 30, max(2, round(a.seconds * 30))
    x0, x1, soft = ox, ox + ink.width, 24
    with tempfile.TemporaryDirectory() as td:
        for f in range(n + 6):                       # + 0.2 s fully lit at the end
            p = min(1.0, f / (n - 1)); p = p * p * (3 - 2 * p)      # ease in-out
            cut = x1 - (x1 - x0 + soft) * p           # lit = everything right of the cut
            ramp = Image.linear_gradient("L").rotate(90, expand=True).resize((soft, board.height))  # 0 → 255 left → right
            mask = Image.new("L", board.size, 0)
            c = int(round(cut))
            mask.paste(255, (max(c + soft, 0), 0, board.width, board.height))
            if c + soft > 0:
                mask.paste(ramp, (c, 0))
            Image.composite(lit, white, mask).save(f"{td}/f{f:03d}.png")
        pathlib.Path(a.clip).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{td}/f%03d.png", "-c:v", "libx264",
                        "-crf", "14", "-pix_fmt", "yuv420p", a.clip], check=True)


if __name__ == "__main__":
    main()
