#!/usr/bin/env python3
"""Shorten the narrator's stretched first word (owner 2026-12-01: "why is the narrator always stretching the very first
word?!"). The voice model starts a sentence slowly before it finds its rhythm (×1.5–3.1 the normal word length,
measured on the week-1 short Shorts). For every narrator line of the given scripts: find the first word with Whisper
word timestamps; if it is ≥ 1.5× the median word, time-compress just that word (ffmpeg atempo, pitch kept) to ~1.2×
the median. Works on the cached take in audio/.cache (make_audio.py reuses it), keeping the original as *.orig.wav.

    CUDA_VISIBLE_DEVICES= $TTS tools/fix_first_word.py videos/q05-….md …   [--dry-run]   (CPU — safe while a game runs)
"""
import hashlib
import pathlib
import re
import shutil
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "audio" / ".cache"
VERSION = "owner-en-6"   # tools/make_audio.py VOICE_VERSIONS["narrator"]
RATIO, TARGET = 1.5, 1.2


def narrator_lines(script):
    return [t.strip() for sp, t in re.findall(r"```say:([\w-]+)\n(.+?)\n```", script.read_text(encoding="utf-8"), re.S) if sp == "narrator"]


def main():
    dry = "--dry-run" in sys.argv
    from faster_whisper import WhisperModel
    model = WhisperModel("medium", device="cpu", compute_type="int8")
    seen = set()
    for s in [a for a in sys.argv[1:] if not a.startswith("--")]:
        for text in narrator_lines(pathlib.Path(s)):
            wav = CACHE / (hashlib.sha1(f"{VERSION}|narrator|{text}".encode()).hexdigest() + ".wav")
            if wav in seen or not wav.exists():
                continue
            seen.add(wav)
            orig = wav.with_name(wav.stem + ".orig.wav")
            src = orig if orig.exists() else wav            # always measure the untouched take
            segs, _ = model.transcribe(str(src), language="en", word_timestamps=True)
            words = [w for seg in segs for w in seg.words]
            if len(words) < 4:
                continue
            durs = [w.end - w.start for w in words]
            first, med = durs[0], statistics.median(durs[1:])
            if first < RATIO * med:
                print(f"ok    ×{first / med:.1f}  {text}")
                continue
            end = words[0].end
            factor = min(2.8, first / (TARGET * med))   # > 2: two chained atempo filters ("Three" was ×3.1)
            print(f"fix   ×{first / med:.1f} → ×{first / factor / med:.1f}  '{words[0].word.strip()}' 0–{end:.2f} s ×{factor:.2f}  {text}")
            if dry:
                continue
            if not orig.exists():
                shutil.copy(wav, orig)
            tmp = wav.with_name(wav.stem + ".tmp.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(orig), "-filter_complex",
                            f"[0:a]atrim=0:{end:.3f},asetpts=N/SR/TB," + (f"atempo=2.0,atempo={factor / 2:.3f}" if factor > 2 else f"atempo={factor:.3f}") + "[a];"
                            f"[0:a]atrim={end:.3f},asetpts=N/SR/TB[b];[a][b]acrossfade=d=0.012:c1=tri:c2=tri[o]",
                            "-map", "[o]", str(tmp)], check=True)
            tmp.replace(wav)


if __name__ == "__main__":
    main()
