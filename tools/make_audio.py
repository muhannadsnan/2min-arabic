#!/usr/bin/env python3
"""Turn a video script into ready-to-edit audio with the local voices (owner's cloned voice + Chatterbox; free, MIT).

For every ```say:<speaker>``` block it generates 3 takes, keeps the one that a speech-to-text check hears best,
levels its loudness, and assembles the whole voiceover with the ⏸️ pauses inserted.

Needs: ffmpeg, and the local TTS environment (default /media/msn/GamesLinux/AI/tts, override with TTS_HOME).
See docs/10-production-flow.md.

Usage:
    python3 tools/make_audio.py videos/002-10-most-useful-phrases.md
    python3 tools/make_audio.py videos/*.md --out audio --takes 3

Output (per video), in audio/<video-name>/:
    voiceover.wav   the full voiceover with gaps and pauses — drop it on the timeline at 0:00
    timeline.md     where each scene and each clip starts (human-readable)
    timeline.json   the same, for the assembly script
    captions.srt    every spoken line with timings
    clips/NN-<speaker>.wav   the single clips
    report.md       speech-to-text check of every line (anything flagged ⚠️ deserves a listen)

Clips are cached in audio/.cache by voice + text, so re-running after editing one line only regenerates that line.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

TTS_HOME = pathlib.Path(os.environ.get("TTS_HOME", "/media/msn/GamesLinux/AI/tts"))
TTS_PYTHON = TTS_HOME / "venv" / "bin" / "python"
WORKER = pathlib.Path(__file__).resolve().parent / "tts_worker.py"

# Bump a speaker's version when its voice reference or setting in <TTS_HOME>/local_tts.py changes,
# so only that speaker's clips are regenerated.
VOICE_VERSIONS = {"narrator": "owner-en-6", "teacher": "owner-ar-4", "teacher-slow": "owner-ar-4",
                  "sami": "owner-ar-4", "tom": "owner-ar-4", "omar": "owner-ar-4", "lina": "sara-ar-5", "narrator-kokoro": "kokoro-2"}
# -2: neutral, 5% slower · -3 (Arabic): denoised reference, cfg 0.5, tail check + trim
# owner-en-3 / sara-ar-4: all references denoised with DeepFilterNet (2026-09-27)
# -4/-5: every generated clip also passes through DeepFilterNet (noise-free guarantee)
# owner-en-6 (2026-10-15): narrator tempo 0.9 — calmer for beginners (~3.3 instead of ~3.8 words/s), same voice/accent
SPEAKERS = ("narrator", "teacher", "teacher-slow", "sami", "tom", "omar", "lina", "narrator-kokoro")

MAX_PAUSE = 2.0     # seconds — longer waits bore the viewer (easy words: 1.5 s)
AFTER_FILMED = 0.6   # s of air after a filmed clip (hello) before the next line
GAP = 0.35          # seconds of silence between two clips when the script has no explicit pause
# Shorts move faster (owner 2026-11-20, watching Days 31–33 + Letter 1: "slow rhythm, many silences between
# transitions — reduce the transition silence in short videos so not to bore the viewers"). Long videos (Parts,
# Episodes, Stories, sleep) keep the values above.
LONG_VIDEO = re.compile(r"^(w\d|ep\d|s\d\d|sleep)")
SHORT_GAP = 0.05           # between two lines (owner 20 Nov, 2nd round: "almost no silence when talking"; was 0.2)
SHORT_AFTER_FILMED = 0.15  # after the filmed hello (was 0.3)
SHORT_REPEAT_PAUSE = 1.0   # a ⏸️ right after an Arabic line (repeat it) — the script's 1.2–2 s are capped here
SHORT_TURN_PAUSE = 1.5     # a ⏸️ after the narrator's question, before the answer (Your turn / game: the clock ticks)
INNER_MAX = 1.0           # any silence inside a line, every video (owner 2026-11-23)
SHORT_INNER_MAX = 0.15     # a silence inside a narrator line (between its sentences) is shortened to this (was 0.35)
SAMPLE_RATE = 24000
CLIP_LUFS = -18.0   # per-clip loudness (the final video mix is brought to -14 LUFS)

SCENE = re.compile(r"^### 🎬 (.+?)(?:\s+·\s+[\d:–-]+)?\s*$")
SAY = re.compile(r"^```say:([\w-]+)\s*$")
PAUSE = re.compile(r"⏸️ \*\*Pause (\d+(?:\.\d+)?)s\*\*")
VIDEO = re.compile(r"^🎥 \*\*Clip:\*\*\s*([\w-]+)(?:\s*—\s*(.+))?$")
ROOT = pathlib.Path(__file__).resolve().parent.parent
CLIPS_DIR = ROOT / "footage" / "clips"
ARABIC_SPEAKERS = ("teacher", "teacher-slow", "sami", "tom", "omar", "lina")   # tom = Day 11 tourist, omar = Sami's friend: both voiced by the owner


def parse(script: pathlib.Path):
    """Events: ('scene', name) / ('say', speaker, text) / ('pause', seconds) / ('video', clip name, caption)."""
    events, lines, i = [], script.read_text(encoding="utf-8").splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if m := SCENE.match(line):
            events.append(("scene", m.group(1)))
        elif m := SAY.match(line):
            speaker, body = m.group(1), []
            if speaker not in SPEAKERS:
                sys.exit(f"{script}:{i + 1}: unknown speaker '{speaker}' (known: {', '.join(SPEAKERS)})")
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                body.append(lines[i])
                i += 1
            events.append(("say", speaker, " ".join(" ".join(body).split())))
        elif m := VIDEO.match(line):
            if not (CLIPS_DIR / f"{m.group(1)}.mp4").exists():
                sys.exit(f"{script}:{i + 1}: filmed clip {CLIPS_DIR / m.group(1)}.mp4 not found")
            events.append(("video", m.group(1), (m.group(2) or "").strip()))
        elif m := PAUSE.search(line):   # owner, 2026-10-02: a "your turn" wait is never longer than 2 s
            keep = "keep" in line   # "⏸️ **Pause 3s** · keep" = exactly this long, no caps (x11 speed rounds, owner 2026-11-23)
            events.append(("pause", float(m.group(1)) if keep else min(float(m.group(1)), MAX_PAUSE), keep))
        i += 1
    return events


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def duration(path: pathlib.Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
              capture_output=True, text=True)
    return float(out.stdout)


def loudness(path: pathlib.Path) -> float:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summary = out[out.rfind("Summary:"):]
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    return float(m.group(1)) if m else -70.0


# the owner's own recordings (phone mic + noise removal) sound darker than Koki's and the narrator: lift clarity and
# level them 2 dB above the other clips (owner, 2026-10-02: "my voice is lower and less clear")
OWNER_CLARITY = ("highpass=f=90,equalizer=f=250:t=q:w=1.2:g=-2.5,equalizer=f=2800:t=q:w=1.0:g=3.5,"
                 "highshelf=f=6000:g=4,")   # the EQ the owner approved on Day 8 (hiss is now handled by RECORDED_CLEAN)
# recorded lines (owner + Koki): light spectral denoise + a soft gate in the pauses — the treble boost had lifted the
# phone's hiss to ~-55 dB, audible on headphones next to the narrator's silent pauses (owner, 2026-10-05)
RECORDED_CLEAN = "afftdn=nr=12:nf=-50:tn=1,agate=threshold=0.012:ratio=3:attack=5:release=150:range=0.06"
# Per-recording tone match (2026-10-16, owner: "the old recording sounds good, decide"): the owner's _1620 recording
# ("my recording.mp4", a phone video) came in ~11 dB brighter (strong 5-8 kHz, less bass) than his Voice Memos takes.
# This pre-EQ brings it back to his old tone BEFORE the Day-8 chain, so the result matches the published videos
# (median clarity -21.2 dB, 10-90 % -26.3..-17.9 vs published -22.1, -25.5..-17.0, 84 lines). Older recordings are untouched.
RECORDING_MATCH = {
    "_1620-combined": "lowshelf=f=250:g=2,highshelf=f=1800:g=-10,equalizer=f=6300:t=q:w=0.9:g=-9,",
}
NARRATOR_CLARITY = -22.0   # dB of energy above 2 kHz (voice_balance.clarity) — where the narrator sits


def auto_tone(folder: pathlib.Path):
    """Owner 2026-10-30: phone one day, clip-on mic the next — every recording gets its own treble correction so it
    sounds like the narrator. Measures up to 8 owner lines of the recording (after the usual EQ + clean), sets a 2 kHz
    shelf to land on NARRATOR_CLARITY, and remembers it in <recording>/tone.json (delete the file to measure again)."""
    tf = folder / "tone.json"
    if tf.exists():
        return json.loads(tf.read_text())["filter"]
    lines = sorted(p for p in (folder / "lines").glob("*.wav") if "-orig" not in p.name and "lina" not in p.name)[:8]
    if not lines:
        return ""
    def mean_db(f, extra):
        out = subprocess.run(["ffmpeg", "-i", str(f), "-af", OWNER_CLARITY + RECORDED_CLEAN + extra + "volumedetect",
                              "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"mean_volume: (-?[\d.]+) dB", out)
        return float(m.group(1)) if m else None
    vals = []
    for f in lines:
        full, high = mean_db(f, ","), mean_db(f, ",highpass=f=2000:p=2,highpass=f=2000:p=2,")
        if full is not None and high is not None: vals.append(high - full)
    measured = sorted(vals)[len(vals) // 2]
    g = max(-12.0, min(6.0, round(NARRATOR_CLARITY - measured, 1)))
    filt = f"highshelf=f=2000:g={g}," if abs(g) >= 1 else ""
    tf.write_text(json.dumps({"measured_clarity": round(measured, 1), "target": NARRATOR_CLARITY, "shelf_db": g, "filter": filt}, indent=1))
    print(f"  tone match {folder.name}: clarity {measured:.1f} dB → shelf {g:+.1f} dB")
    return filt


def tone_for(rec_file: str):
    """The tone filter for a recorded line: a hand-set one (RECORDING_MATCH) or the automatic one."""
    for k, m in RECORDING_MATCH.items():
        if f"/{k}/" in f"/{rec_file}":
            return m
    parts = pathlib.Path(rec_file).parts
    if "recordings" in parts and parts.index("recordings") + 1 < len(parts) and "_placeholder" not in rec_file:
        return auto_tone(ROOT / pathlib.Path(*parts[:parts.index("recordings") + 2]))
    return ""
OWNER_LIFT_DB = 1.0   # measured 2026-10-02: +2 put him 2 LU above the narrator; the EQ does most of the work
OWNER_SPEAKERS = {"teacher", "teacher-slow", "sami", "tom", "omar"}


def level(src: pathlib.Path, dst: pathlib.Path, owner=None, match=""):
    """Trim silence at both ends, bring the clip to CLIP_LUFS, keep peaks below -1.5 dB.
    owner=True: the owner's recorded voice — clarity EQ and +2 dB (see OWNER_CLARITY)."""
    if "_placeholder" in str(src):   # silent stand-in for a line not recorded yet (preview builds): keep it as it is
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ar", "24000", "-ac", "1", str(dst)], check=True)
        return
    trimmed = dst.with_suffix(".trim.wav")
    # gentle onset trim (owner, 2026-10-05: "I'm your teacher" sounded cut after the hello clip): -55 dB threshold and
    # 0.12 s kept before the first sound, so soft starts ("I…", "and…") are never clipped
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", trim, "-ac", "1", "-ar", str(SAMPLE_RATE), str(trimmed)])
    if owner is not None:   # a recorded line (owner=True/False): denoise + gate; the owner's also gets the EQ
        eq = dst.with_suffix(".eq.wav")
        chain = match + (OWNER_CLARITY if owner else "") + RECORDED_CLEAN
        run(["ffmpeg", "-v", "error", "-y", "-i", str(trimmed), "-af", chain, str(eq)])
        trimmed.unlink(); eq.rename(trimmed)
    gain = CLIP_LUFS + (OWNER_LIFT_DB if owner else 0.0) - loudness(trimmed)   # owner=None: generated speech
    run(["ffmpeg", "-v", "error", "-y", "-i", str(trimmed), "-af",
         f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=3:release=40:level=false", str(dst)])
    trimmed.unlink()


def tts_env():
    """Environment for the GPU worker: models folder + NVIDIA libraries (must be set before the process starts)."""
    libs = sorted(str(p) for p in (TTS_HOME / "venv").glob("lib/python3*/site-packages/nvidia/*/lib"))
    return dict(os.environ, TTS_HOME=str(TTS_HOME), HF_HOME=str(TTS_HOME / "hf"),
                LD_LIBRARY_PATH=":".join(libs + [os.environ.get("LD_LIBRARY_PATH", "")]))


def synthesize_missing(todo, cache: pathlib.Path, takes: int):
    """todo: {cache_path: (speaker, text)} — generate takes, pick the best, level it.

    Takes are kept in cache/work/ until the line is finished, so a crash never loses generated audio."""
    if not todo:
        return []
    if not TTS_PYTHON.exists():
        sys.exit(f"Local TTS not found at {TTS_HOME} (set TTS_HOME).")
    work = cache / "work"
    work.mkdir(exist_ok=True)
    jobs = []
    for path, (speaker, text) in todo.items():
        key = path.stem
        job = {"text": text, "speaker": speaker, "takes": takes, "prefix": str(work / key),
               "target": str(work / f"{key}-best.wav"), "cache": str(path)}
        job["done"] = all(pathlib.Path(f"{job['prefix']}-take{k}.wav").exists() for k in range(takes))
        jobs.append(job)
    env = tts_env()
    pending = [j for j in jobs if not j["done"]]
    if pending:
        jobs_file = work / "generate.json"
        jobs_file.write_text(json.dumps(pending, ensure_ascii=False), encoding="utf-8")
        print(f"  generating {len(pending)} line(s) x {takes} takes …")
        run([str(TTS_PYTHON), str(WORKER), "generate", str(jobs_file)], env=env)
    jobs_file = work / "score.json"
    jobs_file.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
    print("  checking takes with speech-to-text …")
    run([str(TTS_PYTHON), str(WORKER), "score", str(jobs_file)], env=env)
    jobs = json.loads(jobs_file.read_text(encoding="utf-8"))
    for job in jobs:
        level(pathlib.Path(job["target"]), pathlib.Path(job["cache"]))
        pathlib.Path(job["cache"]).with_suffix(".json").write_text(
            json.dumps({k: job[k] for k in ("speaker", "text", "cer", "heard")}, ensure_ascii=False), encoding="utf-8")
        for k in range(takes):
            pathlib.Path(f"{job['prefix']}-take{k}.wav").unlink(missing_ok=True)
        pathlib.Path(job["target"]).unlink(missing_ok=True)
    return jobs


def timestamp(seconds: float, srt: bool = False) -> str:
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}" if srt else f"{m}:{s:02d}.{ms // 100}"


def render(script: pathlib.Path, out_root: pathlib.Path, takes: int, redo=(), allow_tts=False):
    events = parse(script)
    if not any(e[0] == "say" for e in events):
        print(f"{script}: no say: blocks, skipped")
        return
    short = not LONG_VIDEO.match(script.stem)
    gap_default, after_filmed = (SHORT_GAP, SHORT_AFTER_FILMED) if short else (GAP, AFTER_FILMED)
    last_speaker = None
    out_dir, cache = out_root / script.stem, out_root / ".cache"
    clips_dir = out_dir / "clips"
    shutil.rmtree(clips_dir, ignore_errors=True)
    clips_dir.mkdir(parents=True)
    cache.mkdir(parents=True, exist_ok=True)

    # the owner's own Arabic recording (tools/split_recording.py) replaces generated Arabic voices
    rec_map_file = ROOT / "footage" / "recordings" / script.stem / "map.json"
    recorded = {}
    if rec_map_file.exists():
        for r in json.loads(rec_map_file.read_text(encoding="utf-8")):
            if r.get("file"):
                recorded[(r["speaker"], r["text"])] = r
    missing = [e for e in events if e[0] == "say" and e[1] in ARABIC_SPEAKERS and recorded
               and (e[1], e[2]) not in recorded]
    if missing and not allow_tts:
        sys.exit("lines missing from the recording (re-record or use --allow-tts):\n" +
                 "\n".join(f"  [{e[1]}] {e[2]}" for e in missing))

    def cache_path(speaker, text):
        rec = recorded.get((speaker, text))
        if rec:
            digest = hashlib.sha1((ROOT / rec["file"]).read_bytes()).hexdigest()
            tag = "rec7" if speaker in OWNER_SPEAKERS else "reck2"   # rec4/reck2 = denoise + gate (+ owner EQ)
            tone = tone_for(rec["file"])
            if tone:
                tag += "-t" + hashlib.sha1(tone.encode()).hexdigest()[:6]   # tone-matched: never reuse another tone's cache
            return cache / f"{tag}-{digest}.wav"
        return cache / (hashlib.sha1(f"{VOICE_VERSIONS[speaker]}|{speaker}|{text}".encode()).hexdigest() + ".wav")

    for (speaker, text), rec in recorded.items():   # recorded lines: level them into the cache
        target = cache_path(speaker, text)
        if not target.exists():
            level(ROOT / rec["file"], target, owner=speaker in OWNER_SPEAKERS,
                  match=tone_for(rec["file"]))
            target.with_suffix(".json").write_text(json.dumps(
                {"speaker": speaker, "text": text, "cer": rec["cer"], "heard": "🎙️ recorded: " + rec["heard"]},
                ensure_ascii=False), encoding="utf-8")

    # 1. generate every line that isn't cached yet (--redo N forgets clip N's cached take)
    says = [e for e in events if e[0] == "say"]
    for n in redo:
        cache_path(says[n - 1][1], says[n - 1][2]).unlink(missing_ok=True)
    todo = {}
    PINNED = {sp for sp in VOICE_VERSIONS if sys.argv and f"{sp}=" in " ".join(sys.argv)}
    for e in events:
        if e[0] == "say" and not cache_path(e[1], e[2]).exists():
            todo[cache_path(e[1], e[2])] = (e[1], e[2])
    print(f"{script.name}: {sum(e[0] == 'say' for e in events)} clips, {len(todo)} new line(s)")
    if any(sp in PINNED for sp, _ in todo.values()):
        sys.exit("a pinned voice would need new takes — not allowed: " +
                 "; ".join(t for sp, t in todo.values() if sp in PINNED))
    synthesize_missing(todo, cache, takes)

    # 2. lay the clips out on a timeline
    segments, captions, report = [], [], []
    timeline = ["| Starts at | What |", "|---|---|"]
    data = {"scenes": [], "clips": [], "pauses": [], "videos": []}
    t, n, pending_gap, spoken = 0.0, 0, 0.0, False
    pause_pending, carry_ok = False, False   # see the pause branch (pause-only scene after a pause, 2026-12-01)
    for event in events:
        if event[0] == "scene":
            spoken = False   # a pause in a scene with no speech = the viewer's turn (x11 speed challenge, 2026-11-23)
            carry_ok = pause_pending   # this scene opens while the previous scene's pause is still running
            start = t + ((pending_gap or gap_default) if t > 0 else 0)
            timeline.append(f"| **{timestamp(start)}** | **🎬 {event[1]}** |")
            data["scenes"].append({"name": event[1], "start": round(start, 3)})
        elif event[0] == "video":
            _, name, caption = event
            if t > 0:
                gap = pending_gap or gap_default
                segments.append(("silence", gap))
                t += gap
            pending_gap, pause_pending = after_filmed, False   # a breath after the owner's filmed clip before the narrator speaks
            length = duration(CLIPS_DIR / f"{name}.mp4")
            segments.append(("silence", length))
            timeline.append(f"| {timestamp(t)} | 🎥 filmed clip `{name}` ({length:.1f}s) {caption} |")
            data["videos"].append({"name": name, "caption": caption, "start": round(t, 3), "end": round(t + length, 3)})
            if caption:
                captions.append(f"{len(captions) + 1}\n{timestamp(t, True)} --> {timestamp(t + length, True)}\n{caption}\n")
            t += length
            continue
        elif event[0] == "pause":
            secs = event[1]
            if short and not event[2]:   # after the narrator's question = the viewer answers; after an Arabic line = repeat it
                turn = not spoken or (last_speaker and last_speaker.startswith("narrator"))
                secs = min(secs, SHORT_TURN_PAUSE if turn else SHORT_REPEAT_PAUSE)
            # A pause-only scene right after a pause (q01 reading challenge, 2026-12-01: "the 2nd word shows for 0.5 s"):
            # its pause starts when ITS scene starts, after the previous pause — not on top of it (pending_gap used to be
            # replaced, so the two pauses overlapped and the scene lasted only the difference).
            carried = (data["scenes"][-1]["start"] - t) if (carry_ok and not spoken and data["scenes"]) else 0.0
            pending_gap, pause_pending, carry_ok = carried + secs, True, False
            timeline.append(f"| {timestamp(t + carried)} | ⏸️ pause {secs:g}s |")
            data["pauses"].append({"start": round(t + carried, 3), "end": round(t + carried + secs, 3)})
        else:
            _, speaker, text = event
            cached = cache_path(speaker, text)
            n += 1
            clip = clips_dir / f"{n:02d}-{speaker}.wav"
            # silences INSIDE a line: Shorts' narrator → 0.15 s; every other line (recorded Arabic too, long videos too)
            # → at most 1 s (owner 2026-11-23: Lina's "هذه أمي. … أمي معلمة" had 1.7 s in the middle)
            narr = speaker.startswith("narrator")
            cap, thr = (SHORT_INNER_MAX, -45) if (short and narr) else (INNER_MAX, -45 if narr else -40)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cached), "-af",
                            f"silenceremove=stop_periods=-1:stop_duration={cap}:"
                            f"stop_threshold={thr}dB:detection=peak", str(clip)], check=True)
            last_speaker = speaker; spoken = True; pause_pending = False
            info = json.loads(cached.with_suffix(".json").read_text(encoding="utf-8"))
            if t > 0:
                gap = pending_gap or gap_default
                segments.append(("silence", gap))
                t += gap
            pending_gap = 0.0
            length = duration(clip)
            segments.append(("clip", clip))
            timeline.append(f"| {timestamp(t)} | `{clip.name}` {text} |")
            captions.append(f"{len(captions) + 1}\n{timestamp(t, True)} --> {timestamp(t + length, True)}\n{text}\n")
            data["clips"].append({"n": n, "speaker": speaker, "text": text, "start": round(t, 3),
                                  "end": round(t + length, 3), "file": clip.name})
            flag = " ⚠️" if info["cer"] > 0.25 else ""
            report.append(f"| {n:02d} | {speaker} | {text} | {info['heard']} | {info['cer']:.2f}{flag} |")
            t += length
    # a pause after the last clip — but never after the closing filmed goodbye: the video ends on its last frame, no
    # silent darkening tail ("signals the end and people scroll away", owner 2026-10-31; a hard cut loops the Short)
    if pending_gap and not (events and events[-1][0] == "video"):
        segments.append(("silence", pending_gap))
        t += pending_gap
    for i, scene in enumerate(data["scenes"]):
        scene["end"] = data["scenes"][i + 1]["start"] if i + 1 < len(data["scenes"]) else round(t, 3)
    data["duration"] = round(t, 3)

    # 3. assemble the full voiceover with ffmpeg
    cmd, filters = ["ffmpeg", "-y", "-loglevel", "error"], []
    for i, (kind, value) in enumerate(segments):
        if kind == "clip":
            cmd += ["-i", str(value)]
        else:
            cmd += ["-f", "lavfi", "-t", f"{value}", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono"]
        filters.append(f"[{i}:a]aresample={SAMPLE_RATE},aformat=channel_layouts=mono[a{i}]")
    joined = "".join(f"[a{i}]" for i in range(len(segments)))
    filters.append(f"{joined}concat=n={len(segments)}:v=0:a=1[out]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", str(out_dir / "voiceover.wav")]
    run(cmd)

    (out_dir / "timeline.md").write_text(
        f"# {script.stem} — voiceover timeline\n\nTotal length: **{timestamp(t)}**\n\n" + "\n".join(timeline) + "\n",
        encoding="utf-8")
    (out_dir / "timeline.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "captions.srt").write_text("\n".join(captions), encoding="utf-8")
    (out_dir / "report.md").write_text(
        f"# {script.stem} — speech-to-text check\n\nCER = character error rate of the best take (0 = heard exactly). "
        "⚠️ = worth a listen.\n\n| # | Speaker | Script | Heard | CER |\n|---|---|---|---|---|\n" + "\n".join(report) + "\n",
        encoding="utf-8")
    print(f"{script.name}: {n} clips, {timestamp(t)} -> {out_dir}")
    # audio gate (owner, 2026-10-02): voices level to the ear + every narrator line natural — runs automatically
    gate = subprocess.run([str(TTS_HOME / "venv" / "bin" / "python"), str(ROOT / "tools" / "voice_balance.py"), str(script)],
                          capture_output=True, text=True, env=tts_env())
    lines = [l for l in gate.stdout.splitlines() if l.startswith("⚠️") or "loudness" in l or "clarity" in l or "redo" in l]
    print("  audio gate:\n    " + "\n    ".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scripts", nargs="+", type=pathlib.Path, help="video script .md files")
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path("audio"), help="output folder (default: audio)")
    parser.add_argument("--takes", type=int, default=3, help="takes per line (default: 3)")
    parser.add_argument("--redo", default="", help="comma-separated clip numbers to regenerate (see report.md)")
    parser.add_argument("--allow-tts", action="store_true", help="generate Arabic lines missing from the owner's recording")
    parser.add_argument("--voice", action="append", default=[],
                        help="pin a speaker to an older voice version, e.g. --voice narrator=owner-en-2 "
                             "(re-use a published video's takes; stops if a line would need generating)")
    args = parser.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found — install ffmpeg first.")
    pinned = dict(v.split("=", 1) for v in args.voice)
    VOICE_VERSIONS.update(pinned)
    for script in args.scripts:
        render(script, args.out, args.takes, [int(x) for x in args.redo.split(",") if x], args.allow_tts)


if __name__ == "__main__":
    main()
