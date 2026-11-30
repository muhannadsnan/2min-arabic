---
name: produce-day
description: Produce one daily lesson video for the 2 Minute Arabic YouTube channel, end to end — script, recording sheet for the owner (and Koki), splitting the recording, English voice, images, assembly, every quality check, thumbnail, captions and the upload sheet. Use this whenever the user asks for "Day N", the next day/lesson/video, a new episode, redoing a day, or sends an Arabic recording for a day, even if they don't say "produce".
---

# Produce a daily video (2 Minute Arabic)

Repo: `/home/msn/Documents/Youtube channels/2min-arabic`. The owner is a busy dad: he records the Arabic, watches
the finished video once and uploads it. Everything else is yours. The source of truth for the rules is
`docs/02-format.md`, `docs/04-curriculum-30-days.md`, `docs/05-style-guide.md`, `docs/06-publishing.md`,
`docs/10-production-flow.md` and `docs/11-monetization-policy.md` — read the parts you need; this skill is the
running order plus the traps we already fell into.

Python: `TTS=/media/msn/GamesLinux/AI/tts/venv/bin/python` for anything that needs Whisper/Chatterbox/DeepFilterNet
(`split_recording.py`, `final_check.py`); plain `python3` for the rest (`make_audio.py` calls the TTS venv itself).

## Never again — fixed problems (check BEFORE assembling, not after the owner watches)

Every item here cost a rebuild once. Apply them while writing the script and building the audio/images.

**Narration (English, owner's clone) — the narrator is the viewer's teacher, human and calm:**
- **The narrator never pronounces Arabic (owner, 2026-11-20: "it sounds just wrong"):** no transliterations in
  narrator lines ("lawn means color", "uhibbu", "alif"). Say it in English ("the word for color", "this letter") or
  give the word its own real recording (teacher/Koki clip). Sound descriptions are fine ("a soft ah sound").
- No rapid-fire lists ("Yes, no, sorry, okay."). Put lists inside a sentence: "…four little words: yes, no, sorry and okay."
- No short casual lines ("Keep that word in mind.") — the clone rushes them (> 3.6 words/s). Write fuller, calmer
  sentences ("Remember this word well, because you will need it again today.").
- No two short sentences in one line when the clone leaves a long gap between them (> 0.9 s) — join them with a comma
  or "so" ("Now imagine someone thanks you, so how do you say you're welcome?").
- No one-word lines or exclamations; no "Number one/two…" lists — use "Let's start with an easy one…", "Next…".
- A connector at every scene change: "And later that day…", "Then…", "Back at the café…".
- **Sounds are written the way they sound, never as a single letter:** "a soft ah", "an ee sound" — not "a soft a"
  (the clone glues a lone letter to the next word: "soft a sound" → "soft-a sound"; owner, 2026-10-05).
- **Accent — American only, every word (owner, 2026-10-05):** the clone sometimes slips a few words into a British-
  sounding accent. Two automatic checks: the whole line vs. the owner's reference ("voice/accent drift" < 0.88) and
  **1.6-s windows** across the line ("accent slip" < 0.70 at a time range — calibrated on the owner's real voice,
  whose windows score 0.47–0.87). Both run in the take picker and in the audio gate; a flagged line is re-voiced or
  reworded. Also **listen to the approval preview for single words that sound British** ("tomorrow", "can't",
  "water", "bottle", "schedule", "either") — numbers can't catch everything; the owner's ear is the final check.
  Words that invite a British vowel can be swapped ("next day" for "tomorrow" if it keeps slipping).
- **American spelling everywhere** viewers read it (narration → burned-in captions, cards, descriptions): favorite,
  color, neighbor, gray, practice (verb), center — never the British forms (x02 shipped with "favourite").
- **Never change how the voice is made without the owner's OK (2026-10-05):** the approved sound = the Day 9/10 audio
  (take picker with the overall voice-match score, onset trim −45 dB / 0.05 s, Day-8 EQ + denoise on recordings).
  New accent checks are **report-only** in the audio gate — they flag lines for a normal re-take (more takes /
  rewording), they never change the take picker or the processing. A `--redo` of a line that's shared across
  videos ("Subscribe…", "I'm your teacher…") replaces the approved take — restore it from an earlier video instead.
- **Same accent in every sentence (owner, 2026-10-05: keep the narrator, keep it consistent):** the audio gate compares
  each narrator line with all the other lines of the same video (`CONSIST = 0.92`; normal lines score 0.93–0.96)
  and flags "accent differs from the other lines" — re-voice or reword those. Don't change the narrator voice.
- **What the accent check really measures:** closeness to the owner's own English recording, not "American-ness".
  The owner is not a native English speaker (2026-10-05), so his clone inherits his accent; the check only catches
  drift away from him. Owner decided (2026-10-05): keep his cloned narrator; enforce consistency between sentences instead.
- **Accent:** the narrator is the owner's relaxed American accent. The take picker now scores each take's voice
  against his reference (Chatterbox voice encoder) and the audio gate flags "voice/accent drift" below 0.88 —
  redo those lines. Very short lines drift most ("Subscribe so you don't break your streak." scored lowest).
- **The approval preview includes the filmed hello/goodbye clips** (`tools/preview_audio.py`), otherwise their
  slots sound like silent gaps.
- **Write numbers in words in narrator lines** ("Day thirty-three", not "Day 33"): the clone read "33" as "three three" (owner 2026-11-20). Check the day number in the final transcript.
- Numbers and maths are hard to say: "one point zero one, seven times" stumbles — say it in words of meaning.
- Fix a flagged line by **rewording**, not just more takes.

**Narrator pace (owner, 2026-10-15):** narrator generated at **tempo 0.9** (local_tts.py, voice version owner-en-6):
~3.3 words/s, calmer for beginners and non-native English speakers, same voice and accent. The owner rejected
phrase-by-phrase generation (a "shhh" at some starts, a robotic echo). Accent improvements = later (a new reference).

**Slides, every Short (owner 2026-11-20: "the transition of intro is great… very nice and don't add to the boreness"):**
assemble.py does all of it by itself (not for long videos):
- **Intro:** the filmed hello slides in from the right (0.3 s) and out to the left (0.25 s); its end silence is cut to a
  quarter (footage/clips/hello.mp4, original kept as hello-before-2026-11-20.mp4).
- **Outro:** the filmed goodbye slides in from the right (0.3 s) and never out — the video still ends on its last frame.
- **Word cards:** a card slides in **only together with its swoosh** (owner: "without the sound no transition, they stay
  together"). Rotation over the swoosh cards: right→left, left→right, none (the "none" card keeps its swoosh) — so about
  2 of every 3 cards slide. Never the hook card, never a card identical to the previous one, never a card right after a
  star chime (no swoosh there). With a cross-fade the card waits for the old one to fade first. Force one in
  prompts.json: `"card_slide": "rl" | "lr" | "none"`.
- **Filmed-clip captions** (hello / goodbye) always stay low, on the chest, whatever the scene's "captions" setting (owner 2026-11-20: the goodbye text sat on his face).
- **Subscribe:** the LIKE + SUBSCRIBE + bell animation (assets/like-subscribe.mov, tools/make_like_subscribe.py: like
  turns blue, SUBSCRIBED, bell rings; 3 clicks + ding) under "Subscribe so you don't break your streak." (owner
  2026-11-20; the SUBSCRIBE-only one is only a fallback).
**Pauses:** "Your turn" waits are **at most 2 s** (`make_audio.py` caps them); easy single words 1.5 s.
**Fast-paced narration = our style for every Short (owner 2026-11-20: "this fast paced narration style should be our
style from now on… eliminates the silences"; real Shorts have almost no silence while talking):** `make_audio.py` does it
by itself for Days, Letters, Extras, Vocab (not Parts/Episodes/Stories/sleep — `LONG_VIDEO`): **0.05 s between two lines**
(plus the ~0.15 s each clip keeps at its edges), **0.15 s after the hello clip**, **pauses between the narrator's own
sentences cut to 0.15 s**; the practice waits stay: a ⏸️ after an Arabic line (repeat it) → **1.0 s**, a ⏸️ after the
narrator's question (Your turn / game) → **1.5 s**. Write the script's ⏸️ values as before; the tool caps them. Days land
at ~1:45–1:55 now — fine. The audio gate's "rushed" flag now fires on lines whose takes are fine (it counts words per
second including the removed silences): only a line that sounds rushed TO THE EAR needs a re-take; check cut words in
the final transcript instead. Never raise these values back without the owner.
**No silence over 1 s INSIDE any line, every video (owner 2026-11-23: Lina's «هذه أمي. … أمي معلمة» had 1.7 s in the
middle):** make_audio caps every in-line silence at 1.0 s (`INNER_MAX`) — recorded Arabic (owner, Koki) and the narrator
in long videos too; the Shorts narrator keeps 0.15 s. Automatic; just don't remove it.
**Timed challenges (x11, owner 2026-11-23):** a ⏸️ line ending in `· keep` (`⏸️ **Pause 3s** · keep`) is used exactly,
no caps — speed rounds go 3 s → 2 s → 1 s (beginners need 3 s in round 1; 1.5 s was too short).
**Style = semi-3D again (owner 2026-11-27):** every new video uses `{"style": "semi"}` pictures (generate.py STYLE_SEMI,
refs assets/characters/*-semi.png / *-3d.png), 3D openers from library/openers (rotation, owner approves new ones) and
the 3D talk sets in library/sets/v2 (Sami, Lina, Omar, waiter; tools/animate/compose_talk.py). Pencil (pencil_scene_clips,
pencil_frame) is no longer used for videos — pencil lost about half the reach on Instagram + Facebook while YouTube was
indifferent (docs/12, 27 Nov). Carousels stay pencil until the 11 Dec check. The full-size image check (eyes, arms,
hands, clothing) applies to every 3D picture again.
**Narrator alone = big (owner 2026-11-23: "when narrator speaks alone and no card above him, make him bigger, like in
opener"):** pencil_scene_clips.py zooms the narrator like the hook whenever his scene has no card or one short line
without "·" (outros, "your answer in the comments"). Check the outro frame: captions above the head, not on the face.
**Slides, every Short (owner 2026-11-20: "the transition of intro is great… very nice and don't add to the boreness"):**
assemble.py does all of it by itself (not for long videos):
- **Intro:** the filmed hello slides in from the right (0.3 s) and out to the left (0.25 s); its end silence is cut to a
  quarter (footage/clips/hello.mp4, original kept as hello-before-2026-11-20.mp4).
- **Outro:** the filmed goodbye slides in from the right (0.3 s) and never out — the video still ends on its last frame.
- **Word cards:** a card slides in **only together with its swoosh** (owner: "without the sound no transition, they stay
  together"). Rotation over the swoosh cards: right→left, left→right, none (the "none" card keeps its swoosh) — so about
  2 of every 3 cards slide. Never the hook card, never a card identical to the previous one, never a card right after a
  star chime (no swoosh there). With a cross-fade the card waits for the old one to fade first. Force one in
  prompts.json: `"card_slide": "rl" | "lr" | "none"`.
- **Subscribe:** the LIKE + SUBSCRIBE + bell animation (assets/like-subscribe.mov, tools/make_like_subscribe.py: like
  turns blue, SUBSCRIBED, bell rings; 3 clicks + ding) under "Subscribe so you don't break your streak." (owner
  2026-11-20; the SUBSCRIBE-only one is only a fallback).
**Pauses:** "Your turn" waits are **at most 2 s** (`make_audio.py` caps them); easy single words 1.5 s.
**Shorts pace — no dead air (owner 2026-11-20: "slow rhythm, many silences between transitions… reduce the transition
silence in short videos so not to bore the viewers"):** `make_audio.py` does it for every Short by itself (Days, Letters,
Extras, Vocab; not Parts/Episodes/Stories/sleep): 0.2 s between lines (long videos 0.35), 0.3 s after the hello clip,
a ⏸️ after an Arabic line (repeat it) → **1.0 s**, a ⏸️ after the narrator's question (Your turn / game) → **1.5 s**,
and pauses between the narrator's own sentences shortened to 0.35 s. Write the script's ⏸️ values as before; the tool
caps them. A Day may now land at ~1:50 — that's fine.

**Voices — the same level to the ear (owner approved Day 8's sound, 2026-10-02: keep this pattern):**
- Every clip is normalised to its target both ways (quiet clips raised, loud clips lowered): narrator −18 LUFS,
  Koki −18, owner's recorded lines −17 after the clarity EQ (`OWNER_CLARITY`, `OWNER_LIFT_DB = 1.0`).
- **No hiss in recorded lines** (owner heard noise, 2026-10-05): every recorded line (owner + Koki) gets a light
  spectral denoise + a soft gate in the pauses (`RECORDED_CLEAN` in make_audio.py) — pause noise ≈ −70…−82 dB, like
  the narrator's −78. The owner's EQ is still the Day-8 one he approved. Loudness: −14 LUFS target, true peak
  ≤ −1 dB (YouTube normalises louder videos down, never clips them).
- The **audio gate runs automatically** at the end of `make_audio.py` (`tools/voice_balance.py`): all ✅ and
  "narrator clips to redo: none" before assembling. Koki is naturally brighter — never EQ her.

**Pictures and cards:**
- Cards and the YOUR TURN label never cover a head or face → `"shift"` per scene (clips too); look at `contact.png`.
- Count hands on every person, including picture edges and the lower half (a floating hand slipped through on Day 6).
- Two-person scenes: give **both** character refs, or the model draws two Samis.
- **Counting scenes** ("three cups"): the image model can't count — composite with `tools/images/cups.py` (an empty
  table + one object on green, N copies placed exactly, table zoomed so the objects sit mid-frame, clear of the
  card above and the subtitles / YOUR TURN label below).
- Thumbnails: `thumbnail.py` refuses → ▶ … _ (missing glyphs) — write "MAN OR WOMAN?", not "MAN → WOMAN".
- Scene-1 card: one line, comma-separated, one style. Pauses fit the difficulty.
- **Card text is phone-size readable (owner, 2026-10-06 — Instagram too):** English lines 60 px with a 1-px stroke
  (semi-bold), transliteration bold italic 66 px, titles 76 px; a long line wraps onto two lines instead of
  shrinking (scene 1 stays one line). Set in `render_card` (assemble.py) — don't go back to thin small text.

**Image check — every picture, thumbnail and opener frame, at full size, BEFORE it's used (owner, 2026-10-05):**
1. **Eyes:** both eyes look the same direction, same size, natural; no squint, drift or "dead" stare. In openers, check
   the first, middle and last frame.
2. **Arms and hands:** count arms per person (exactly two, one on each side, attached at the shoulders); count hands
   and fingers; no half arms, no extra or floating hands, no arm growing from the wrong side.
3. **Clothing:** modest per the rule below; sleeves, hems and collars continuous (no clothing melting into skin).
4. **Objects complete:** spiral wires, cup handles, chair legs, clock faces, books — whole and believable (prefer
   objects without fiddly details: a hardcover notebook instead of a spiral one).
   **Simplest object per word, in the videos too (owner 2026-11-29: the Day 34 book stack, the oud with guitar tuners
   and the Day 35 alarm clock "look odd… misaligned, ugly, false dimension"):** one single object, plain shapes — one
   open book (not a stack), headphones for music (not an instrument), a sunrise through the window (not a clock); a
   clock only as a digital clock with real numbers composited by us.
5. **No text, letters or fake writing** on boards, signs, screens or book covers.
6. **Two-person scenes:** both characters correct (refs for both), no touching between unrelated men and women.
7. **Poses that break arms — avoid them in prompts:** a hand on the chest, holding a bag strap, a hand near the face
   at rest. The model then draws a second sleeve hanging down on the same side (three arms; Day 9, twice). Prefer
   arms relaxed at the sides, both hands holding one object, or one clear gesture.
8. **Openers:** start pose = arms down at the sides; check the first, middle, last frame AND the held last frame at
   full size (arms, hands, eyes); the action must be real and readable (a raised finger, a wave), never standing still.
Reject the take if any item fails — a clear still beats an odd one.

**Modest, culturally respectful people (owner, 2026-10-05) — check every picture and opener:** no exposed body parts on
women (no bare legs or shoulders, no slit dresses), nothing tight (tight jeans/tops, visible chest shape) — loose long skirts, wide
trousers or loose jeans (not too conservative), loose tops with high necklines, sleeves at least to the elbow. Hijab is optional. Men and
women who aren't family don't touch (no hand-holding, no arms around each other). Lina's standard outfit is now the
loose mustard cardigan + white high-neck blouse + long dark-teal skirt (`assets/characters/lina-3d.png`). The 3D
style suffix in generate.py asks for this automatically, but **look** at every take: a slit or tight jeans = reject.

**Motion (owner, 2026-10-05):** only the scene-1 opener moves; it must have a clear, curiosity-triggering action (a
real gesture or event — standing still and smiling is NOT a scroll-stopper). All other scenes are clear still pictures
with a soft 0.3 s cross-fade between scenes (assemble.py default for 3D videos). Animating every scene would cost
~8 min of GPU per scene (~2–3 h per video) and odd motion is worse than a clean still.
**Filmed clips (fixed 2026-10-05):** `footage/clips/hello.mp4` now says "Welcome to 2 Minute Arabic" (the "s" of
"minutes" cut, 37 ms); `goodbye.mp4` ends at 2.73 s, before the owner reaches for the camera. Originals kept as
`*-original.mp4`. The channel name is **2 Minute Arabic** (singular) everywhere — never "2 Minutes". Desk scenes:
the intro desk (`desk-intro-3d.png`) is used for both intro and outro.
**Outro progress card (owner 2026-10-31):** `Day N · +1% today = +N% total · next: …` — the percent is simply the day
number, never `1.01ⁿ = …` (newcomers didn't understand it); narration says "N percent better", not the compound value.
**Counting scenes:** cups.py lays objects out without overlap across the full width (≤ 4 per row).
**Hello-clip join:** the narrator line after the filmed hello starts 0.6 s after it ends (`AFTER_FILMED`) and the
onset trim keeps 0.12 s before the first sound — listen to that join in the approval preview; nothing may sound cut.

**Openers:** one simple, normal action (no exaggeration), arms back down, 1-s hold, then the scene picture;
one person per opener; the owner approves each one before use.
Double-check every opener (owner, 2026-10-06): close-up + a real action; start from open eyes looking at the camera;
eyes / arms / fingers at full size on the first, middle and held last frame (zoomed 2× on the face) — see the
animation-library skill.

## Lesson shape from Day 16 on (owner approved 2026-10-15 — source: learning/notes/2026-10-15-danny-why-easiest-way-monetized.md)

Our retention lost 35–50 % at 7–18 s on every Day (the channel intro), and the warm-up recall talked to returning
viewers right where new ones were leaving. So:
1. **Short intro:** scene 2 = the owner's hello clip + **one** short line — never "Welcome to Day N" (the clip already
   says "Welcome to 2 Minute Arabic"; owner 2026-10-26: duplicate) — e.g. "Day 25, and today you…", and **no card** (owner 2026-10-25: the white
   "2 Minute Arabic · Day N" card only repeated the yellow badge — leave out the 🔤 line in scene 2) ("Day 16 — let's go."). The
   "I'm your teacher… my promise is simple…" line is only for Day 1 and the Parts.
2. **Quests, visible:** the hook names the quests ("3 new words, 1 game and a twist"); cards show progress
   ("Word 2/3", "Round 1/2"); something pays off every 20–30 s (a new word, a game answer, a story beat).
3. **Works for a stranger:** from the hook go **straight to the first new word**. The "recall yesterday" warm-up moves
   into the "Your turn" block at the end (it still recalls due words — spaced repetition stays).

**Aspiration hook — "What if you could…, not just…?" (owner 2026-11-25, from a sports video: "what if you could move like
an athlete, not just look like one"):** every new opener (Days, Extras, Vocab, Stories, Episodes) starts with the
viewer's wish, so it pulls in people who only *plan* to learn Arabic: **"What if you could <a real thing this video gives
you>, not just <the passive state they are in now>?"** + one line naming this video's concrete payoff (the quests).
Examples: "What if you could answer an Arab in Arabic, not just smile and nod? Here are the five questions you'll hear."
· "What if you could hear an Arabic name and know what it means, not just how it sounds?" · "What if you could say any
number in Arabic without thinking, not just count on your fingers?" The promise must be what THIS video delivers
(pre-upload-gate 3): never "speak like a native / fluent in 2 minutes / secret method". Vary the second half every
video; alternate with the other hook shapes (contradiction, challenge, number) so it doesn't become a template — but
"What if…" is the default when nothing sharper fits.

**One GPU job at a time (2026-10-16, three crashes in one session):** ComfyUI (images/animation), `make_audio.py`
(Chatterbox + Whisper), `final_check.py` and `sync_captions.py` (Whisper) each need most of the 6 GB card. Run them in
ONE serial queue; never start a check while audio or ComfyUI runs (the owner's own ComfyUI counts too — use the PID
that owns port 8188). Two `make_audio.py` runs at once also clash on `audio/.cache/work/generate.json`.
Never edit a shell script while it is running (bash reads it as it goes) — write a new queue file instead.

**Progress stars (owner, 2026-10-17 — from Day 21 on):** three grey stars above the badge; each turns gold with a
pop + soft chime (`assets/stars/`) at the end of a milestone scene. **Star placement (owner 2026-10-25):** star 1 early — at the first win, within ~35 s (keeps viewers from leaving); star 2 BETWEEN HALF AND TWO-THIRDS of the video (owner 2026-11-27: later is boring — Day 34 had it at 74 %, moved to 62 %), right after an answer the viewer is waiting for (e.g. Sami's "shukran. bikam haadhaa?");
star 3 right after the very last answer / bonus word — split the scene if a reply follows (the waiter's "tikram" gets
its own scene AFTER the star). Each star snapped to a REAL
milestone (new words learned · story/game/conversation done · "Your turn" done) — never on a timer. In
`images/<video>/prompts.json` add `{"stars": [s1, s2, s3]}` (scene numbers); assemble.py does the rest. Not for the
talking/trailer videos (no milestones). Check `contact.png` and listen: the chime never covers a word.

**YOUR TURN label (owner, 2026-10-28):** it sits right under the white card (assemble.py, per scene), so in a
scene with a ⏸️ pause nothing important may be in the ~150 px under the card: put characters lower (h ≈ 0.5 for a
single still) and objects centered below it; check a frame inside every pause. Pauses are 2 s with the clock ticking
through them.

**Sound effects (owner, 2026-10-28: "much nicer and livelier"):** every Day, Extra and Part gets them — our own
sounds from `tools/make_sfx.py` → `assets/sfx/`, placed by assemble.py: whoosh as the hook card leaves · an airy
swoosh (`card`) when a word card appears (not right after a star chime) · pop as the YOUR TURN label appears, then
tick-tock through the ⏸️ pause when it is ≥ 1.8 s (a game or "Your turn"; short repeat-after-me pauses: pop only) · per-scene extras in prompts.json `{"sfx": [[scene, "boing"], …]}` — **boing** for a funny twist,
**sparkle** for an "aha"/magic moment, **pop** for anything that appears without a sound of its own. Pick 1–3 extras
per video from the script (a twist, a reveal, a punchline). Reuse the library; **now and then make a new sound** in
make_sfx.py (owner allows it) when a moment needs one — never downloaded sounds with unclear licences.

**Content rules from the analytics (owner, 2026-10-17):**
- **Mini story:** one place, two characters, one twist, ≤ 4 new words. Shape: play the story → replay it with the new
  words on screen → end on ONE line the viewer can use.
- **Grammar:** open with an example the viewer can picture; the rule comes second.
- **Review day = a real-situation challenge** ("Can you answer what a waiter asks you?"), never "Week N quiz".
- **Share hook** as the last narrator line before "Subscribe…", one per video, varied: "Send this to the friend you'll
  say it to" · "Tag someone who can't answer this" · "Say this to your Arab friend and watch their face". (Baseline:
  8 shares in total by 14 Oct — channel-review compares.)


**Ending on the high point (owner 2026-10-25, learning/notes/2026-10-24-danny-why…):** people remember the strongest
moment and the last one. The video ends: last win ("Your turn" answer / score / payoff) → share hook → one "next lesson"
line → "Subscribe so you don't break your streak." → goodbye clip. The line "That's your two minutes for today. Come back
tomorrow — same place, two minutes." is NOT used any more.
**Stranger check (same note, also in pre-upload-gate):** every Arabic word the narrator says has been shown on a card
before, or comes with its meaning in the same line.
**"Your turn" stays (2026-10-25):** retrieval practice — answering before hearing the answer — is the strongest
memory booster we have, and our retention data shows no drop at the 2-s recall pauses (Day 15 holds ~40 % to the end).
Keep 1–2 short items, pauses ≤ 2 s, framed as a game the viewer wins.
**Characters + openers:** the v5 plan in the animation-library skill (green-screen picture sequences: openers 5/s,
mid-video 3/s from reusable motion sets; pilot = Day 24). Earlier: the v4 shape (3-s action ending on a high-quality still, 3D faces,
person centred, no fades, no idle).

**Repeated lines: always the LAST take** (owner 2026-10-26; split_recording keeps the last good take — check the
report when a line was repeated). **A throat-clear marks a retake (owner 2026-10-30):** whatever follows it is a new take
of the same line, so the take AFTER the last throat-clear wins, even if the earlier one sounded fine. **Throat clearing,
coughs and false starts are always removed** — never in a video.
**Recordings are checked for extra sounds before use (owner 2026-10-26: "don't you listen to the audio?"):**
`$TTS tools/check_bursts.py videos/NNN-….md` splits every recorded clip at its pauses and transcribes each sound
burst on its own; a loud burst that isn't part of the line (throat clearing, a cough, a stray word) is cut
(`--fix`, original kept as *-orig.wav). Run it after building map.json and before make_audio — every video.

## 1. Script — `videos/NNN-<slug>.md`

**Simple transliteration (owner 2026-11-29):** after writing the cards run `python3 tools/simple_translit.py videos/<stem>.md --apply`
— no hyphens (wa anta, attaswiir), no capital "heavy" letters (taswiir, not taSwiir), no doubled digraphs (muta'akhiran).
**Talking close-up = narrator from its first frame (owner 2026-11-29):** the closing Arabic question ("And you, …?")
plays over the PREVIOUS picture in its own scene; the presenter close-up starts with the narrator's line.
**The narrator's close-up has no Arabic card while he speaks English (owner 2026-11-29: "why is the Arabic card still
hanging there, sitting on him?")** — leave out the 🔤 line in that scene. Any talking person under a card sits below it:
talk_scenes.py drops the figure so its head starts 40 px under the scene's card (automatic, `drop` in the spec).

Copy the markup of the previous day (`say:<speaker>` blocks, `🎬 Scene`, `🖼️ Image`, `🔤 On screen`,
`⏸️ Pause`, `🎥 Clip: hello` / `🎥 Clip: goodbye`). Rules that matter:
- Length ~1:45–2:40 when spoken (fast-paced narration, 2026-11-20) (never over 2:59 — it's a Short). 5–8 new words, following the curriculum.
- Sukun on the last letter of every Arabic phrase. Arabic is only ever spoken by Arabic speakers
  (`teacher`, `teacher-slow`, `sami`, `lina`), never by the narrator.
- From Day 6 on: no English repetition after each Arabic line (the card shows the meaning).
- The line after the hello clip continues the thought (no second "welcome").
- "Subscribe so you don't break your streak." is its **own** narrator block — the subscribe animation starts there.
- Narrator lines are full sentences: one-word lines and exclamations ("Goodbye!") come out in a different register.
- Every lesson must feel different from the others (inauthentic-content policy, docs/11).

- **Scene 1's card** (today's subject): keep it to **one line**, items comma-separated ("Yes, No, Sorry, OK"); if it
  has more lines, assemble.py renders them all in the same style (bold, same size, same colour) — owner, 2026-10-02.
- **Pauses fit the difficulty:** very easy words (yes, no, a number) get ~1.5 s to repeat; phrases 3 s; full
  sentences in "Your turn" 4 s. Don't bore the viewer (owner, 2026-10-02).

- **The narrator is the viewer's teacher — human and natural, never robotic** (owner, 2026-10-02):
  - no rapid-fire lists ("Yes, no, sorry, okay."): put lists inside a sentence and join the last item with "and"
    ("So now you know four little words: yes, no, sorry and okay.");
  - every **scene change gets a connector** so the story flows: "And later that day…", "Then…", "Now…", "Back at the
    café…" — never jump into a new situation cold;
  - full, relaxed sentences; listen for rushed or flat delivery in the report and re-voice it.

Then render the cards: `python3 tools/check_cards.py videos/NNN-….md` → look at `output/<video>/cards-sheet.png`.
**Month 2 = a series again (owner 2026-11-27, docs/12 review of 27 Nov):** after Day 30 the views from subscribers fell
476 → 135 a week — the daily "Day N of 30" habit was gone. From Day 34 on: the badge reads `MONTH 2 · DAY 4` (assemble.py
does it for every Day > 30), the description's first line starts `Month 2, Day 4 — …` (it becomes the Instagram/Facebook
caption), the title ends `| <Category> · Month 2` (no "Day 34": it tells a stranger from search they missed 33 lessons),
and the "next lesson" line (after the share hook, before Subscribe) is a **curiosity teaser for the next Month 2 day** ("Next lesson: the one
question every Arab asks before dinner…"), never a flat topic name ("Next lesson, your hobby.").

**Harakat rule (owner 2026-11-03):** Arabic for learners is shown WITHOUT harakat, except where the plain word would be read as another word (مَن/مِن, أنتَ/أنتِ, final ـكِ) — `tools/arabic_text.py minimal()` for every card, slide and caption from Month 2 on (published videos stay).
Fonts lack `…`, `_` (Arabic font) and `→`, `▶` (bold Latin) — they show as □.
**Never put Arabic inside the English part of a card** (2026-10-31, Days 29/30 + x08): `before (≠ بَعْدَ after)` or
`love → حَبِيبِي` rendered as "( □□□□□□ after)". Arabic goes only in the first (Arabic) field; English lines say it in
words ("before (the opposite of after)"). Also don't split an English sentence with ` · ` — every ` · ` starts a new card
line ("to a woman: you · your · student" came out as three broken lines). Check `cards-sheet.png` for □ every time.

## 2. Recording sheets → WhatsApp

`python3 tools/recording_sheet.py videos/NNN-….md` → paste the owner's lines **in the chat as WhatsApp-ready text**
(numbered, Arabic with tashkeel, no markdown tables). Lina's lines go to Koki in a separate list — check first whether
`footage/recordings/_lina-koki/map.json` already has them (exact same text); only new ones need recording.
Remind: record in **iPhone Voice Memos** and send it as a **document** (WhatsApp voice notes are 7–9 kbps and smear
consonants), ~2 s between lines, a repeated line = the last take wins. Files land in
`footage/recordings/<video>/`.

**Re-record block — every sheet (owner 2026-11-30: "provide all the old recordings in my voice that you might reuse,
since they are bad audio quality"):** the sheet ends with "Re-record (old takes we will reuse)" — every owner line from
older sessions (Days 1–30, sheets before A/B) that the videos planned for the next ~4 weeks reuse (no-recording
Thu/Sat Shorts, ranked ladders, sleep videos, Parts) plus the most-reused old lines. After the session the maps point
at the NEW takes (newest recording wins).

## 3. Split the recording

```
$TTS tools/split_recording.py videos/NNN-….md                     # the owner's lines
python3 tools/merge_koki.py videos/NNN-….md                        # Koki's Lina lines into the day's map.json
```
Koki's own sheet is split with `--as-recorded --min-silence=0.5` (never voice-convert her). Read
`footage/recordings/<video>/report.md`: every line matched, CER low; listen-worthy lines flagged.

**Owner's voice treatment (automatic, 2026-10-02):** `make_audio.py` gives the owner's recorded lines (teacher,
teacher-slow, sami) a clarity EQ (−2.5 dB at 250 Hz, +3.5 dB at 2.8 kHz, +4 dB shelf from 6 kHz) and +1 dB, because his
phone recordings sounded darker and quieter than Koki's. Koki's lines are left as they are.

**Audio gate — before building any video (owner, 2026-10-02):** after `make_audio.py`, run
`$TTS tools/voice_balance.py videos/NNN-….md`. It must show:
- narrator / owner / Koki loudness within ±1.5 LU of each other (same level to the ear);
- owner vs narrator clarity within ±3 dB (Koki is naturally brighter — leave her);
- "narrator clips to redo: none" (no rushed > 3.6 w/s, flat < 6 st, or gap > 0.9 s lines).
Fix flagged narrator lines by **rewording** into a calmer, fuller sentence (more takes alone rarely fixes a rushed
short line — the clone hurries short casual sentences), re-run, and only then assemble.

## 4. Voice — `python3 tools/make_audio.py videos/NNN-….md`

English narrator = the owner's clone (energetic Day 1 reference). The delivery check rejects flat, rushed,
stretched, gappy and pitch-drifting takes automatically; still read `audio/<video>/report.md` and redo flagged lines
with `--redo N,M --takes 8`. It stops if an Arabic line has no recording — fix the recording, don't reach for
`--allow-tts` (robotic Arabic TTS is why the owner records). If the voice setup changed, send the owner a 30 s
sample before building the whole video — his ear is the judge, and overstating checks has burned us before.
**Hesitations (owner 2026-10-29: an "aaahh" before "Day 27"):** the audio gate now flags any uh / um / ahh / er / hmm
in a narrator clip (`voice_balance.py`, Whisper with a disfluent prompt — normal transcription silently drops them).
A flagged clip is never shipped: redo it, and if the filler comes back, reword the line's start (the clone tends to
hesitate before a number at the very start: prefer "This is Day 27." over "Day 27, and…").

## 5. Images — ComfyUI + FLUX.2 klein

Start: `cd /media/msn/GamesLinux/AI/ComfyUI && venv/bin/python main.py --listen 127.0.0.1 --port 8188 --lowvram
--use-split-cross-attention` (background), then `python3 tools/images/batch.py images/<video>` (reads its `prompts.json`)
(`--only`, `--seed-offset` for redos). Follow the image QA rules in docs/05 (character refs in `assets/`, olive skin,
simple hands, no text). Reuse shots with `"same"`. Inspect every candidate sheet at full size, copy the chosen take to `sNN.png`, reasons in `picks.json`.
**Hands:** count hands per person and look at the *edges and the lower half* too — a stray floating hand next to
a knee slipped through on Day 6 (owner caught it). Every visible hand must belong to someone's arm.
**Stop ComfyUI by its PID** when done (never `pkill -f`, and never `kill $(pgrep -f "main.py --listen…")` inside a longer
command — the pattern matches that command's own shell and kills it; stop ComfyUI in a separate, short command) and before the laptop sleeps.

**3D look from Day 6 on** (owner, 2026-10-01 — costs the same as flat, animates far better): put `{"style": "3d"}` as
the first entry of prompts.json; batch.py then uses the 3D style and `assets/characters/<name>-3d.png`. Days 1–5 and
x01/x02 stay flat. Per-scene options: `"clip"` (a library unit), `"motion": "still" | "fade"` (photo-only scenes),
`"shift"` (move the picture down so the card never hides a face).

**Scroll-stopper (scene 1):** make a **new opener for this video**, themed to its lesson (animation-library skill),
**get the owner's approval**, then `{"s": 1, "clip": "openers/<name>"}`. Also make this video's own 3D backgrounds.
Ask the owner to close all apps for the GPU session.

## 6. Assemble + final check

```
python3 tools/assemble.py videos/NNN-….md
$TTS tools/final_check.py output/<video>/<video>.mp4
```
`final_check` must show: length ✅, −14 LUFS ✅, peak < −1 dB ✅, EN and AR transcripts in the right order with
0 overlaps. **Cards must never cover a head or face** (owner, 2026-10-02): in `contact.png`, every character's
hair-top must sit below the card; if not, add `"shift": 0.08–0.18` to that scene (clips too) and re-assemble.
Open `check-frames.png` and `contact.png` and actually look: hello clip, YOUR TURN, subscribe
animation, goodbye; captions don't cover faces or cards.

## 7. Thumbnail, captions, description, upload sheet

- **Packaging rules (2026-10-16, upload-handover skill):** title = subject first in search words + `| <Category> · Day N`;
  thumbnail = big English subject words + one small Arabic word + badge, one big object/place (`thumbnail.py --crop`);
  the first ~1.5 s of the video = the same big words over the opener (thumbnail look), narrator from 0.0 s.
- Thumbnail from one of the video's own images (the caption-free original in `images/`, not a frame with burned-in
  captions): `python3 tools/thumbnail.py images/<video>/sNN.png "output/<video>/thumbnail (vertical).jpg"
  --badge "DAY N" --line1 … --line2 … --arabic …` → check the `-phone-size.png`.
- **Captions (owner, 2026-10-05: sync problems with CC/auto-translate):** `$TTS tools/sync_captions.py videos/NNN-….md`
  on the FINAL video file → `output/<video>/captions-upload.srt` — script text, timed against the video's own audio
  (Whisper word times, in-order alignment), short captions ≤ 42 characters, Arabic as "Arabic (transliteration)".
  The report must say "0 with weak sync"; rerun it whenever the video is rebuilt (never reuse an older .srt).
  (`upload_captions.py` = the old timeline-based version; don't use it for uploads.)
- `videos/NNN-description.txt` + `videos/NNN-upload.md` → follow the **upload-handover** skill.

## 8. Hand over

**Every video the owner should watch goes to `/home/msn/Downloads/to confirm/`** (owner 2026-10-30), named so he
recognises it (`day26-sami-arabic-test.mp4`, `x08-habibi.mp4`), with absolute links + the folder opened.
Before that, look at one frame from the middle of every scene yourself (a contact sheet): close-ups, two-shots,
YOUR TURN, □ glyphs, cards covering faces (v04's outro: a tall 4-line card hid Sami's face in the belly-up cB framing →
use the face-and-shoulders cA set under tall cards).

Run the **pre-upload-gate** skill first (SHIP / FIX / KILL); only a SHIP gets handed over.
Commit and push (recordings, audio, images, output are git-ignored; voice references are private and never
committed). Then hand over per the upload-handover skill with a short, honest report: what was checked, what was
redone and why, anything worth a listen. Update the memory notes if something new was learned.

**Narrator saying a transliterated word (owner, 2026-10-06):** the clone splits double vowels ("ismii" → "ismi-i").
In `say:narrator` text write it the English way ("ismee", "shookran"); the cards and captions keep the course
spelling (fix the .srt after sync_captions if needed).
**What the owner liked (x03, 2026-10-06):** a smooth line-by-line flow, then a short real conversation shown on a
few good images (one strong two-person picture reused across the conversation lines) — not a new picture per line.
