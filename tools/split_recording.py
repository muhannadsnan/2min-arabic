#!/usr/bin/env python3
"""Cut the owner's one-take Arabic recording into the video's lines (runs in the local TTS environment).

    /media/msn/GamesLinux/AI/tts/venv/bin/python tools/split_recording.py videos/003-first-conversation.md

Reads the newest audio/video file in footage/recordings/<video>/ and:
  1. cleans it: phone mics → centered mono, 80 Hz low-cut, DeepFilterNet noise removal, loudness −20 LUFS;
  2. splits it at the pauses (≥ 0.7 s of silence) and transcribes every piece (Whisper, Arabic);
  3. matches the pieces to the recording sheet's lines in order — joining neighbouring pieces when a line had an
     inner pause, and keeping the LAST good take when a line was repeated;
  4. converts Lina's lines to Sara's voice (Chatterbox VC, MIT), keeps everything else as recorded;
  5. writes lines/NN-<speaker>.wav + map.json (used by make_audio.py) + report.md.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from recording_sheet import unique_lines  # noqa: E402
from tts_worker import cer  # noqa: E402

TTS_HOME = pathlib.Path(os.environ.get("TTS_HOME", "/media/msn/GamesLinux/AI/tts"))
SARA_VC = TTS_HOME / "refs" / "sara_ar_2.wav"   # best voice-conversion target in the 2026-09-27 test
SARA_PITCH = 1.1225   # +2 semitones after conversion (owner's pick "B")
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".ogg", ".mov", ".mp4", ".aac", ".flac", ".opus", ".webm"}
SR = 48000


_UNITS = ["صفر", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة"]
_TENS = {2: "عشرون", 3: "ثلاثون", 4: "أربعون", 5: "خمسون", 6: "ستون", 7: "سبعون", 8: "ثمانون", 9: "تسعون"}


def spell_ar(n):
    """0–100 the way our sheets write them (sheet C part 2, 4 Dec 2026)."""
    if n <= 10:
        return _UNITS[n]
    if n in (11, 12):
        return "أحد عشر" if n == 11 else "اثنا عشر"
    if n < 20:
        return f"{_UNITS[n - 10]} عشر"
    if n == 100:
        return "مئة"
    t, u = divmod(n, 10)
    return _TENS[t] if u == 0 else f"{_UNITS[u]} و{_TENS[t]}"


def words_for_digits(text):
    """Whisper often writes a spoken number as digits ("23", "٢٣") — compare it as the words that were said."""
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return re.sub(r"\d+", lambda m: spell_ar(int(m.group())) if int(m.group()) <= 100 else m.group(), text)


def run(cmd):
    subprocess.run(cmd, check=True)


def loudness(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", err[err.rfind("Summary:"):]).group(1))


def clean(src, work):
    raw, dfn, out = work / "raw.wav", work / "dfn.wav", work / "clean.wav"
    channels = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                   "stream=channels", "-of", "csv=p=0", str(src)], capture_output=True,
                                  text=True).stdout.strip() or 1)
    mix = "pan=mono|c0=0.5*c0+0.5*c1," if channels >= 2 else ""
    # adeclip repairs peaks flattened by a hot mic (the Jabra's gain pushed Day 4 over full scale)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:a:0", "-af", f"{mix}adeclip,highpass=f=80",
         "-ac", "1", "-ar", str(SR), str(raw)])
    from df.enhance import enhance, init_df, load_audio, save_audio
    model, state, _ = init_df()
    audio, _ = load_audio(str(raw), sr=state.sr())
    # long recordings in 60-s chunks with a 1-s crossfade: the 13-min story take in one go needed > 6 GB (2026-11-04)
    import torch
    sr_, n, step, ov = state.sr(), audio.shape[-1], 60 * state.sr(), state.sr()
    if n <= 2 * step:
        out_audio = enhance(model, state, audio)
    else:
        out_audio, pos = torch.zeros_like(audio), 0
        ramp = torch.linspace(0, 1, ov)
        while pos < n:
            a0, a1 = max(pos - ov, 0), min(pos + step, n)
            part = enhance(model, state, audio[..., a0:a1].contiguous()).cpu()
            if a0 < pos:   # crossfade the overlap with what is already there
                part[..., :ov] *= ramp; out_audio[..., a0:pos] *= (1 - ramp)
            out_audio[..., a0:a1] += part
            pos = a1
            torch.cuda.empty_cache()
    save_audio(str(dfn), out_audio, state.sr())
    del model, state   # free the GPU for Whisper: a 4-min recording left DeepFilterNet's cache filling 6 GB (2026-10-07)
    import gc, torch
    gc.collect()
    torch.cuda.empty_cache()
    gain = -20.0 - loudness(dfn)
    # owner's choice (2026-09-28): light presence boost for clarity, a touch less low boom
    run(["ffmpeg", "-v", "error", "-y", "-i", str(dfn), "-af",
         f"equalizer=f=3000:t=o:w=1.2:g=3,equalizer=f=180:t=o:w=1:g=-1.5,volume={gain:.2f}dB,alimiter=limit=0.8:level=false",
         "-ar", str(SR), str(out)])
    return out


def pieces(wav, min_silence=1.0, threshold_db=-55):   # after DeepFilterNet, real pauses sit near -80 dB
    """Speech pieces between pauses: [(start, end)] in seconds."""
    y, sr = sf.read(wav)
    hop = int(0.02 * sr)
    frames = len(y) // hop
    rms = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(frames)])
    voiced = 20 * np.log10(rms) > threshold_db
    out, start, quiet = [], None, 0
    for i, v in enumerate(voiced):
        if v:
            if start is None:
                start = i
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet * 0.02 >= min_silence:
                out.append((start * 0.02, (i - quiet + 1) * 0.02))
                start, quiet = None, 0
    if start is not None:
        out.append((start * 0.02, frames * 0.02))
    return [(s, e) for s, e in out if e - s >= 0.25]


def main():
    script = pathlib.Path(sys.argv[1])   # add --as-recorded to keep a real woman's recording as is (no conversion)
    stem = script.stem
    root = HERE.parent
    # monthly story (videos/sNN-story.json, owner 2026-11-04): the lines come from its numbered recording sheet
    # ("📖 6. …"), only the audio-only ones (--lines=5-87; the camera lines are filmed), and the files are named by the
    # sheet's line number (NN-you.wav) in the spec's "clips" folder; --src= picks the voice recording
    story = json.loads(script.read_text(encoding="utf-8")) if script.suffix == ".json" else None
    rec_dir = (root / story["clips"]).parent if story else root / "footage" / "recordings" / stem
    src_arg = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--src=")), None)
    sources = sorted((p for p in rec_dir.iterdir() if p.suffix.lower() in AUDIO_EXT), key=lambda p: p.stat().st_mtime)
    if not sources and not src_arg:
        sys.exit(f"no recording in {rec_dir}")
    src = root / src_arg if src_arg else sources[-1]
    work = rec_dir / "work"
    lines_dir = root / story["clips"] if story else rec_dir / "lines"
    work.mkdir(exist_ok=True)
    lines_dir.mkdir(exist_ok=True)
    print(f"recording: {src.name}")
    wav = clean(src, work)
    y, sr = sf.read(wav)
    gap = float(next((a.split("=")[1] for a in sys.argv if a.startswith("--min-silence=")), 1.0))
    segs = pieces(wav, min_silence=gap)
    print(f"{len(segs)} speech pieces found")

    from faster_whisper import WhisperModel
    dev = os.environ.get("ASR_DEVICE", "cuda")   # ASR_DEVICE=cpu: split while the graphics card is busy (a game)
    asr = WhisperModel("medium", device=dev, compute_type="float16" if dev == "cuda" else "int8")

    def hear(a, b):
        tmp = work / "piece.wav"
        sf.write(tmp, y[int(a * sr):int(b * sr)], sr)
        got, _ = asr.transcribe(str(tmp), language="ar", beam_size=5)  # no prompt: it gets echoed on unclear pieces
        return " ".join(g.text for g in got).strip()

    # candidate spans: single pieces and up to 3 joined neighbours (lines with an inner pause)
    spans = {}
    for i in range(len(segs)):
        for j in range(i, min(i + 3, len(segs))):
            spans[(i, j)] = hear(segs[i][0], segs[j][1])

    if story:
        lo, hi = map(int, next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--lines=")).split("-"))
        numbered = [(int(m.group(1)), m.group(2).strip()) for m in
                    (re.match(r"^\W*?(\d+)\.\s+(.+)$", l) for l in (root / story["sheet"]).read_text(encoding="utf-8").splitlines()) if m]
        numbered = [(n, t.replace("…", " ").replace("...", " ")) for n, t in numbered if lo <= n <= hi]
        expected, numbers = [("you", t) for _, t in numbered], [n for n, _ in numbered]
    else:
        expected = unique_lines(script)
        numbers = list(range(1, len(expected) + 1))
    K, P = len(expected), len(segs)
    score = {(k, span): cer(expected[k][1], words_for_digits(heard)) for k in range(K) for span, heard in spans.items()}
    # order-preserving alignment (dynamic programming): each line gets one span, spans in order, skipped pieces
    # (false starts, repeated takes) cost a little; among equal matches the LATER take wins (retakes).
    SKIP, MISSING = 0.08, 1.0
    # how well a span matches its best line — a piece that sounds like another line (e.g. a false start of the next
    # line) must not be taken as a position-only match
    best_line = {span: min(score[(k, span)] for k in range(K)) for span in spans}
    INF = float("inf")
    f = [[INF] * (P + 1) for _ in range(K + 1)]
    choice = [[None] * (P + 1) for _ in range(K + 1)]
    for p in range(P + 1):
        f[K][p] = 0.02 * (P - p)
    for k in range(K - 1, -1, -1):
        for p in range(P, -1, -1):
            best, pick = MISSING + f[k + 1][p], None
            for i in range(p, P):
                for j in range(i, min(i + 3, P)):
                    # joining pieces must clearly help (+0.12 each); an unreadable single piece in the right
                    # position still beats "missing" (score capped at 0.6 → flagged for review)
                    sc = score[(k, (i, j))]
                    if j == i and sc > 0.6:
                        sc = 0.6 + (0.3 if best_line[(i, j)] < 0.5 else 0.0)
                    c = SKIP * (i - p) + sc + 0.12 * (j - i) - 0.002 * i + f[k + 1][j + 1]
                    if c < best:
                        best, pick = c, (i, j)
            f[k][p], choice[k][p] = best, pick
    # retakes: if the owner said a line again right after it (the pieces the alignment skipped before the next
    # line), the LAST take wins when it matches about as well
    picks, pos = [], 0
    for k in range(K):
        picks.append(choice[k][pos])
        if picks[-1]:
            pos = picks[-1][1] + 1
    for k, pick in enumerate(picks):
        if not pick:
            continue
        nxt = next((p[0] for p in picks[k + 1:] if p), P)
        for q in range(pick[1] + 1, nxt):
            if score[(k, (q, q))] <= score[(k, pick)] + 0.15:
                picks[k] = pick = (q, q)
    result, pos = [], 0
    for k, (speaker, text) in enumerate(expected):
        pick, n = picks[k], numbers[k]
        if pick is None:
            result.append({"n": n, "speaker": speaker, "text": text, "file": None, "heard": "", "cer": 1.0})
            continue
        i, j = pick
        heard, sc = spans[(i, j)], score[(k, (i, j))]
        a, b = max(segs[i][0] - 0.12, 0), min(segs[j][1] + 0.18, len(y) / sr)
        clip = y[int(a * sr):int(b * sr)].copy()
        fade = int(0.03 * sr)
        clip[:fade] *= np.linspace(0, 1, fade)
        clip[-fade:] *= np.linspace(1, 0, fade)
        out = lines_dir / f"{n:02d}-{speaker}.wav"
        sf.write(out, clip, sr)
        result.append({"n": n, "speaker": speaker, "text": text, "file": str(out.relative_to(root)),
                       "heard": heard, "cer": round(sc, 3), "start": round(a, 2), "end": round(b, 2)})
        pos = j + 1

    # Lina's lines → Sara's voice
    female = [r for r in result if r["speaker"] == "lina" and r["file"]] if "--as-recorded" not in sys.argv else []
    if female:
        import torchaudio as ta
        from chatterbox.vc import ChatterboxVC
        vc = ChatterboxVC.from_pretrained("cuda")
        for r in female:
            conv = root / r["file"].replace(".wav", "-sara.wav")
            raw_conv = conv.with_name(conv.stem + "-raw.wav")
            ta.save(str(raw_conv), vc.generate(str(root / r["file"]), target_voice_path=str(SARA_VC)), vc.sr)
            # owner's choice (2026-09-28): Sara 2 semitones lighter, formants kept natural (≈ 265 Hz)
            run(["ffmpeg", "-v", "error", "-y", "-i", str(raw_conv), "-af",
                 f"rubberband=pitch={SARA_PITCH}:formant=preserved", str(conv)])
            raw_conv.unlink()
            r["recorded"], r["file"] = r["file"], str(conv.relative_to(root))

    (rec_dir / "map.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    rows = "\n".join(f"| {r['n']:02d} | {r['speaker']} | {r['text']} | {r['heard']} | {r['cer']:.2f}"
                     f"{' ⚠️' if r['cer'] > 0.35 else ''} |" for r in result)
    (rec_dir / "report.md").write_text(f"# {stem} — recording split\n\nSource: `{src.name}` · {len(segs)} pieces\n\n"
                                       f"| # | Speaker | Line | Heard | CER |\n|---|---|---|---|---|\n{rows}\n",
                                       encoding="utf-8")
    bad = [r for r in result if r["cer"] > 0.35]   # includes lines matched by position only (listen to them)
    print(f"{len(result) - len(bad)}/{len(result)} lines matched" + (f" — check: {[r['n'] for r in bad]}" if bad else ""))


if __name__ == "__main__":
    main()
