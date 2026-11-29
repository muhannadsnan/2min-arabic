---
name: animation-library
description: Make, check and reuse the 3D animated units of 2 Minute Arabic — scroll-stopper openers (2-s entrances + seamless 5-s loops), green-screen talking characters composited on any background, 3D character references, and the monthly library refresh with rotation so videos don't repeat. Use this whenever the user mentions openers, scroll-stoppers, the first 2–3 seconds, animation, loops, green screen, talking characters, backgrounds, reusable clips/units, 3D, ComfyUI video, Wan, the monthly refresh, or when produce-day / arabic-extras needs scene 1's opener — even if they don't say "library".
---

# Animation library (3D units)

Why it exists: the first ~2 s decide "viewed vs swiped away", and moving 3D characters stop the scroll far better
than a still. Generating video is slow on the owner's laptop (RTX 3060 Laptop **6 GB**, 16 GB RAM, ~6 min per 2-s
clip), so we make **reusable units once a month or on demand** and rotate them across videos. Graphics only need to
be good, not impressive — no bigger models or PC upgrades (owner, 2026-10-01). Full test history: docs/14.

## Licence rule (hard)

Only models whose code **and** weights allow commercial use with no strings. Cleared: **Wan 2.2 TI2V-5B** (Apache
2.0; GGUF Q5_K_M by QuantStack; UMT5-XXL GGUF by city96; Wan 2.2 VAE), **FLUX.2 klein 4B** (Apache 2.0).
Rejected: LTX-Video / LTX-2 (forced in-video AI disclaimer, remote restriction), anything using **InsightFace**
(ReActor, LivePortrait, LatentSync — non-commercial), MuseTalk (non-commercial face parser). Check every new model
before downloading and write the result into docs/14. No AI label on our videos (owner's decision).

## Before a GPU session

Tell the owner to **close all apps** (Chrome, VS Code, WhatsApp): RAM, not the GPU, is the bottleneck; with apps open
the laptop swaps 10–19 GB per clip. Start ComfyUI (`--lowvram --use-split-cross-attention`), record the **python**
PID (`pgrep -f "main.py --listen"`), stop it by that PID at the end.

## Library layout — `library/` (videos git-ignored, `index.json` tracked)

| Folder | Unit | Used for |
|---|---|---|
| `openers/` | `<name>.mp4` (2-s entrance, plays once) + `<name>-loop.mp4` (5.2 s) | scene 1 of every Short |
| `talk/` | green-screen character talking calmly (no lip-sync), 6-s loop — prefer the `*-calm` units | narrator moments, intros, Part videos — on any background |
| `backgrounds/` | 3D stills (and later short animated ones) | behind talk units, still scenes |
| `work/` | keyframes, raw clips, takes | not used directly |

**Owner's rules (2026-10-01):**
- **Every new video (Day, Extra, Part) gets its OWN new opener**, themed to its lesson (Day 6 yes/no → Sami nods and
  shakes his head; a story day → the story's first moment) — no repeated openers, so videos and Part compilations
  look different. ~20 min laptop time per opener (keyframe + 2 seeds + review), accepted.
- **The owner approves every new opener before it is used** (send the clip + its sheet, open it with `xdg-open`).
- **Waving (hello or goodbye):** a couple of waves, then the arm goes down — that's it (owner, 2026-10-01).
- **Model limits seen so far:** with two people, Wan 2.2 5B usually animates only ONE of them (Part 2: Sami waved,
  Lina only smiled) — prefer one-person openers, or prompt the second person's action first and check; a head
  **nod** is too small to see (5–15 px) — use arm actions (wave, thumbs-up, fist pump) instead.
- **Keep it normal, never exaggerated** (owner, 2026-10-01): seated people stay seated; prompt "stays seated, small calm
  natural movements, does not stand up, does not lean forward"; 49 frames and trim before the model adds extra moves.
- **Opener shape:** one simple action (e.g. a wave), the arm goes back down, the final pose holds **1 s**, then the
  scene's own picture continues (slow zoom). No repeated waving, no long freezes.
- **New backgrounds per video** (cheap: ~1 min each) — the talk units and stills sit on fresh scenes every time.
- Library units (talk loops, backgrounds) are reused with rotation; openers are archived after use.

`index.json` lists every unit: character, action, lengths, source, `used_in` (filled automatically by
`assemble.py`). **Rotation:** for a new video pick the unit of the right character with the fewest / oldest
`used_in`; never the same opener on two videos in a row. Target 6–10 openers, extend over time.

## Characters v5 — green-screen picture sequences, blended (owner's plan, 2026-10-26 — replaces Openers v4)

Tested 26 Oct (library/work/seqtest/): FLUX.2 klein edits of ONE approved still, same seed, played as a picture
sequence with soft blends (ffmpeg `framerate=fps=30:interp_start=0:interp_end=255:scene=100`) — sharper than Wan
video, faces stay pretty, the room doesn't flicker. Owner preferred blends over hard cuts, and green screen.
1. **Every character is made on green** (flat #00B140, even light, no props except what they hold / sit at) and
   composited on a background with `tools/animate/composite.py` → characters and backgrounds are reusable separately,
   a new background per video. Add a soft contact shadow under the character and a light colour match so it doesn't
   look pasted in.
2. **Openers: 5 pictures per second**, 3 s = 15 pictures of one action (eyes up, head turn, smile, gesture), each an
   edit of the approved still with the same seed and the phase written out ("eyes halfway up"), blended. The last
   picture is the high-quality still that stays on screen (no fades, no idle clip).
3. **Mid-video scenes: 3 pictures per second** — from **reusable motion sets** (per character + pose, 8–10
   pictures). Owner 2026-10-26: real, lively actions, not only blinking — lifting an arm, handing something over,
   turning around, opening the mouth to talk, nodding, pointing, laughing; pick the action that fits the line spoken played forward/back on green, so they cost GPU time once and are
   reused across scenes and videos (library/sets/<character>-<pose>/).
4. **Fingers (owner: still ugly):** prefer poses with simple hands — resting flat, holding one object, or out of frame
   (chest-up). Check EVERY picture's hands at full size; regenerate a bad one with a new seed, never keep it.
**v5.1 — APPROVED by the owner 2026-10-26 ("very nice… efficient and attractive: face movement on talk only") — the standard for all videos from Day 24 on.** Owner's verdict on the first pilot was "too active, rebuild":
- Characters **stay still unless they speak**; speaking = **mostly the mouth** (5 mouth shapes of the same pose, a new
  one ~6×/s), small or no gestures, **eyes steady** (never looking in all directions). No looping of big movements.
- Quick switches between pictures (~0.07-s blend), not long dissolves.
- The mouth moves **only while the voice is actually sounding** — speaking intervals come from the voiced part of each
  clip (silence-trimmed), so the mouth closes the moment the sentence ends (owner 2026-10-26).
- Dialogue: the listener faces the speaker too (both turned to each other), never one turned away. A side view that
  faces the wrong way is mirrored (ImageOps.mirror), and framed like the partner (head to mid-thigh).
- **Who talks to whom (owner 2026-10-26):** Sami makes plans with a male friend, not with the waiter — **Omar**
  (عُمَر; curly brown-blonde hair, round glasses, short beard, fuller build, mustard-green sweater;
  `assets/characters/omar-3d.png`, green sets `library/sets/v2/omar_*`). Pick the person who fits the situation.
- **Openers (owner 2026-10-26):** no random facial expressions. A good opener = a close-up of one person (e.g. Omar)
  greeting with the face (warm hello smile) whose **mouth moves with the narrator's hook** like a presenter — built with
  compose_talk.py (still = hello face, talk = 5 mouth shapes, speak = the voiced parts of the hook clip).
- **The opener is a close-up of the video's MAIN character speaking the narrator's hook (owner 2026-10-29: "I expect
  him to talk since he is the first to show up")** — Day 27's waiter, Day 26's Sami, Day 28's Lina… Close-up talk
  sets: `library/sets/v2/<name>_close.png` + `<name>_close_talk1–5.png` (Omar, Sami, Lina, the waiter). A new main
  character gets a close set first.
  **The narrator is the owner's male voice → the presenter is always a man** (Sami, Omar, the waiter — owner 2026-10-29:
  "Lina can't be the starting narrator"). In a Lina-centred video Sami presents the hook; Lina's mouth never moves to
  the narrator.
- **cA or cB under a card (2026-10-31, v04 outro):** cB (belly-up, h ≈ 0.72) puts the face at ~y 600–800 — a card of
  3+ lines reaches y ≈ 800 and hides it. Under tall cards use cA (face and shoulders, h ≈ 0.506, face at ~y 1000+).
- **The narrator is the presenter (owner 2026-11-02): when the narrator speaks over a scene that doesn't illustrate
  something specific (outro, "and now…", explanations), show the video's male presenter (Omar / Sami / the waiter) in a
  close-up (cA/cB set) talking to the camera, mouth synced to the narration** — not a still two-shot.
  Under a short card use **cB** (face at y ≈ 600–900): with cA the face sits at subtitle height (≈1300) and the
  subtitles cover the mouth. The SUBSCRIBE overlay sits at y 1500 (chest), never on a face.
- **Generated scene pictures (families, places, food…) never put a face under the card (owner 2026-11-02).** Make them
  landscape (896×768), filling **80 % of the video height** (owner 2026-11-02: smaller looked lost), placed with
  `tools/place_picture.py <in> <out> --top <y> --cx <x>` so every face sits **between the card's bottom and y ≈ 1280**
  (subtitles: 1290–1380) or wholly below 1390; prompts.json entry `"noshift": true` (else assemble moves it 120 px).
  Measure faces on a 50-px grid; two faces stacked vertically (father above baby) never fit — prompt "faces side by
  side at the same height". Check one frame per scene with card + subtitle on. Children's
  clothes fit their age (a baby wears baby clothes), shoes match, men don't get skirts, two people don't wear the same outfit.
- **Two people side by side = the same height on screen (owner 2026-11-01, Day 30: Omar looked too small).** Each side
  picture has its own empty margin, so equal `h` doesn't mean equal height: measure the keyed figure (alpha rows ×
  scale) and match it — **head top AND clothes hem on the same line** (owner 2026-11-01: "the sweater end also aligns"), so
  the bodies match, not only the faces: scale by the head→hem distance, then crop the picture's bottom so the head sits
  at the partner's height. Current: sami_side_free 0.55 · lina_side 0.55 · **omar_side4** (omar_side3 cropped to 940 rows) 0.5558 · waiter_side3 ≈0.562.
  **Bigger from 27 Nov (owner: "the background is huge, they look too small"):** multiply those by **1.2** → sami_side_free / lina_side **0.66**,
  omar_side4 ≈0.667, waiter_side3 ≈0.674, x ≈ 0.27 / 0.73 — faces then sit at y ≈ 780–1050, under a short card (≤ y 800) and above the
  subtitles. Under a tall card (3+ lines) drop back to 0.55. Sample: library/work/bg-dec/pair-sizes.png.
- **Cartoon-style shots (owner approved 2026-11-29, "like cartoon series: the same talking pose at many positions and
  distances")** — new sets in library/sets/v2 (each with _talk1–5, mouths inpainted with a mask so nothing else moves):
  `sami_med34` / `lina_med34` (waist-up three-quarter, looking at the partner, not the camera), `sami_prof` / `lina_prof`
  (profile close-up), `sami_near` / `lina_near` ("next to the viewer": almost facing the camera, eyes just past the
  lens), `sami_back` / `lina_back` (still only: the back of the head + shoulder for over-the-shoulder foregrounds).
  In prompts.json a talk spec takes `"shot"`: `ots_sami` / `ots_lina` (over the other one's shoulder, the room closer
  and softly blurred), `prof_*`, `near_*`, or `"auto"` (the scene's speaker gets the next of ots → near → prof) —
  presets in tools/animate/talk_scenes.py SHOTS. Shape of a conversation: open WIDE (the two-shot, layers as before),
  then cut shot / reverse shot per line; Sami stays left facing right, Lina right facing left (180° rule). Head tops
  sit below y ≈ 890 (under a 4-line card) and these scenes get `"captions": "card"` automatically.
  Lessons from making them (library/work/poses1/): never write "a friend" in a one-person prompt (it draws one —
  write "ALONE, nobody else visible"); Lina in side/profile views needs "a LOOSE roomy cardigan… no visible body shape"
  and a crop below the collar; a back view is cut by its own picture edge → `edge` puts that edge on the frame edge.
  **The partner's back shows hair AND shoulder (owner 2026-11-29: "make Lina's shoulder show up, as if she is more to the
  right"):** ots_sami puts lina_back higher (top 330, height 1900) and 200 px further out (`dx`), so the mustard
  shoulder fills the lower-right corner; its head top stays under the card.
  **Over-the-shoulder = the near set as the speaker (owner 2026-11-29):** with the med34 sets the speaker "looks at a
  third person, not at Lina" (a near-profile looking past the partner's head). The speaker must face the camera almost
  fully, eyes just past the lens on the partner's side, the partner's head at the speaker's eye line → `ots_*` use
  `sami_near` / `lina_near`; the med34 sets are kept for wide/medium two-shots only. A regenerate with "a friend in
  front of him" in the prompt drew a second Sami (29 Nov) — the "never write a friend" rule holds for gaze prompts too.
- **One person talking alone → often a close-up** (owner 2026-10-29), not the standing full figure; two people talking
  → the two-shot.
- **Close-up framing (owner 2026-10-29, Day 27):** the person sits in the **lower half** of the picture (cards, badge and
  stars own the upper half), head and shoulders, and the picture spans the **full video width** — the shoulders run off
  the bottom/sides naturally; never a narrow picture whose side edges show inside the frame. Sets:
  `<name>_close2.png` + `<name>_close2_talk1–5.png`, placed with h = 1.0 (made from a crop of the approved front picture
  pasted into the lower half of a green 9:16 canvas, then sharpened with klein `--no-style`).
- **No `--style` on edits of existing characters:** the style text (cream palette, loose jeans) overrides the reference —
  the first close-ups came back in cream turtlenecks. Use `--no-style` and name the clothes.
- **Two-shots:** heads the same size (scale the partner, don't trust the picture's own framing); Sami without the books
  when he just talks (`sami_side_free`); the waiter has natural cheeks (no pink blush).
- **Two people standing (owner 2026-10-29):** the second one **mirrors the first one's stance**: same three-quarter view
  turned to the partner, same crop (just above the knees), same scale (heads the same size) — never one full-length
  "floating" next to one cut at the thighs. Props are **held** in a hand (the waiter's notepad floated). A character
  framed differently gets a new side picture framed like Sami's (`--ref <identity> --ref sami_side.png`).
- Dark clothes keep their green bounce light → compose_talk.py keeps anything darker than the screen solid (the
  waiter's trousers were see-through, 29 Oct). Check every new character on a pink background before use.
- **New mouth sets: inpaint, don't re-edit the whole picture (owner 2026-11-03).** A whole-picture klein edit redraws the
  beard/face a little, and blending its mouth back leaves a ghost ("shadow of the mustache"). Make the mouth shapes with
  `tools/images/generate.py --ref still.png --mask mouthmask.png` (white ellipse over lips + chin), then composite with the
  mask so everything outside is the still's own pixels. Same for a blink (eye mask). Frozen hands look unnatural: frame
  chest-up, and give a long narrator some body life (breathing, sway — tools/animate/narrator.py).
- Speaking intervals: `tools/animate/voiced.py` → `speaking(stem)` (voiced parts only, breaths < 0.15 s ignored).
- Two-person scenes: they **face each other** (three-quarter side views), each moves **only during their own line**
  (speaking times from audio/<video>/timeline.json); expressions (laugh, smile, hopeful) as single "react" pictures.
- No green rim: strong despill + 1-px eroded edge (`tools/animate/compose_talk.py`, `compose_scene.py`).
- Tool: `$TTS tools/animate/compose_talk.py scene.json out.mp4` (still / talk / speak / react per character).
- **Recordings:** before using a line, check it for a second sound burst (throat clearing, a breath, a word from the
  next line) — Day 24's هَيَّا carried a throat-clear (cut 26 Oct). Silent bursts below −50 dB are harmless.

5. Keep clothes in the prompt every time (Lina: mustard cardigan, white high-neck blouse, long dark-teal skirt) — the
   green test changed her skirt to trousers.

## Openers v4 — a 3-s action ending on a high-quality still (owner, 2026-10-25 — replaces every older opener shape)

Owner: "only a 3-second video with the last frame as a separate high-quality image, no fade in/out; extra attention to
the fingers; faces like the first 3D versions (prettier, nicer eyes); drop the 'alive' idle part — a good image does better".
1. **Still first:** FLUX, `--style 3d` with `assets/characters/<name>-3d.png` (the Day 6–13 look the owner prefers),
   "MEDIUM CLOSE-UP portrait from the chest up … centered … empty space above the head for a title", big bright eyes,
   pretty warm face, simple relaxed hands with five clear fingers; 4 takes; check face AND fingers at full size.
   Crop 9:16 (90 % height, centred) → `<n>_still.png` 1080×1920 (the scene picture) + `<n>_anim.png` 576×1024.
2. **Animate the OPPOSITE movement from the still** (looks down at the notepad / turns the head away), hands still,
   2 seeds, 49 frames. `tools/animate/opener_v4.sh away.mp4 still.png library/openers/<name>.mp4` plays it backwards,
   slowed to ~3 s: the action (looks up / turns to the camera) ends exactly on the still. No fades, no idle clip.
3. `prompts.json`: `{"s": 1, "clip": "openers/<name>", "hold": 0, "shift": 0}` + copy the still to `images/<video>/s01.png`.
4. Check: first, middle and last frame at full size — eyes, fingers, held objects unchanged, face matches the still.

## Making a unit

1. **Keyframe (3D still)** — `python3 tools/images/generate.py "<prompt>" out.png --style 3d --ref assets/characters/<name>-3d.png`
   (3 takes, seeds 900+k). Start **mid-action** so the motion completes it (half-hidden behind a wall, looking down at a
   notebook). Green-screen units: "… on a perfectly flat solid chroma-key green background (pure #00B140), evenly lit,
   no shadow, no floor, no props". Check at full size: face, hands (5 fingers), no text/signs.
2. **Animate** — `python3 tools/animate/animate.py key.png raw.mp4 --look 3d --width 576 --height 1024 --frames 61 --fps 24 --steps 20 --seed N --prompt "<gentle motion>"`
   (61 frames ≈ 20 real frames per second once stretched to 3 s — smoother than 49; 73 frames drift).
   Two seeds per unit, pick the clean one. **49 frames (2 s) is the sweet spot**: 73 frames drift in the last second
   (creepy faces). Gentle words only ("smiles, waves, looks up"); never "leans into the camera", "zooms", fast moves.
   Avoid revealing a hidden mouth/face (the model invents it: painted moustaches).
3. **Check every frame** (6-frame sheet + close-ups of face and hands). Reject: face drift, eyes changing, extra
   fingers, melting hands, sudden zoom, colour blobs. Ask: "would a viewer find this odd?" — if yes, reject.
4. **Build** — `python3 tools/animate/make_loop.py raw.mp4 openers/<name> --character sami --action "…" --speed 0.667 [--tail 0.8] [--green]`
   → `<name>.mp4` (the 2-s clip stretched to **3 s** with motion-compensated in-between frames — no extra GPU time),
   `<name>-loop.mp4` (**6-s pendulum**: start → end → start, slowing gently into each turn — no frozen frames; first
   and last frame identical, so it repeats seamlessly), `<name>-tail.mp4` (end pose ↔ a little back, eased: plays
   after an entrance so the character keeps moving instead of freezing), sheet, `index.json` entry.
   Owner's rules (2026-10-01): **no freezes**; **calm, neutral gestures** for anything that loops (big arm swings
   reveal the loop); entrances may be lively. Fast motion (a quick arm raise) shows 2–3 frames of smear after the
   in-betweening — reads as motion blur, but check it.
5. **Green-screen units** — `python3 tools/animate/composite.py library/talk/<name>-loop.mp4 <background> out.mp4 --seconds N [--zoom]`
   (green-dominance key: only clearly bright-green pixels go transparent, so Sami's **olive** hoodie survives — a
   chroma-distance key made it see-through; green fringe pulled down). Look at hair edges and clothes; lower
   `--dominance` (default 1.3) if green remains, raise it if the character gets holes.
6. **Longer actions** — chain 2-s parts: animate the next part from the last frame of the previous one, then check the
   join and the face across both parts (see docs/14 for the test result).

## Using units in a video (assemble.py, via images/<video>/prompts.json)

- `{"s": 1, "clip": "openers/<name>"}` — the opener once, its final pose held 1 s (`"hold"`), then the scene's
  own picture `sNN.png` with the slow zoom. `"clip_mode": "tail"` keeps the end moving instead (rarely wanted).
- `{"s": 4, "clip": "talk/…-on-cafe", "clip_mode": "loop"}` — repeats a loop for the whole scene.
- `{"s": 9, "motion": "still"}` / `"fade"` — a still picture with no zoom / with a slow fade in and out (photo-only
  scenes). Default is the slow zoom.
- From Day 6 on the whole video uses the 3D look: put `{"style": "3d"}` first in prompts.json (batch.py then uses the
  3D character references `assets/characters/<name>-3d.png`).

## Monthly refresh (calendar in CLAUDE.md)

Make 3–5 new openers (different entrances per character: peek, look-up, turn-around, walk-in, wave from a balcony …),
1–2 talk units, a few backgrounds. ~15 min laptop time per unit (2 seeds + review). Update docs/14 with what worked.

## Characters and variety

**Image check — every picture, thumbnail and opener frame, at full size, BEFORE it's used (owner, 2026-10-05):**
1. **Eyes:** both eyes look the same direction, same size, natural; no squint, drift or "dead" stare. In openers, check
   the first, middle and last frame.
2. **Arms and hands:** count arms per person (exactly two, one on each side, attached at the shoulders); count hands
   and fingers; no half arms, no extra or floating hands, no arm growing from the wrong side.
3. **Clothing:** modest per the rule below; sleeves, hems and collars continuous (no clothing melting into skin).
4. **Objects complete:** spiral wires, cup handles, chair legs, clock faces, books — whole and believable (prefer
   objects without fiddly details: a hardcover notebook instead of a spiral one).
5. **No text, letters or fake writing** on boards, signs, screens or book covers.
6. **Two-person scenes:** both characters correct (refs for both), no touching between unrelated men and women.
7. **Poses that break arms — avoid them in prompts:** a hand on the chest, holding a bag strap, a hand near the face
   at rest. The model then draws a second sleeve hanging down on the same side (three arms; Day 9, twice). Prefer
   arms relaxed at the sides, both hands holding one object, or one clear gesture.
8. **Openers — close-up for good eyes (owner, 2026-10-05):** frame the character head-and-shoulders (crop the keyframe
   if the model draws wider) so the face is large and the model draws clean eyes; one **quick** eye-catching action
   (~1–1.5 s, e.g. a hand snaps up with one finger), then **hold** that pose — the held last frame must be the
   sharpest, cleanest frame of the clip. 49 frames, several seeds.
9. **Openers:** start pose = arms down at the sides; check the first, middle, last frame AND the held last frame at
   full size (arms, hands, eyes); the action must be real and readable (a raised finger, a wave), never standing still.
Reject the take if any item fails — a clear still beats an odd one.

**Openers — the double check (owner, 2026-10-06, after Lina's odd eyes in x04 slipped through):**
- Always a **close-up** (head and shoulders) **with a real movement/action** — never a still pose.
- **Start from a keyframe where the eyes are already open and looking at the camera.** Actions that open the eyes
  or turn the face up from looking down ("looks up from the menu") make the model invent the eyes mid-clip → odd eyes.
- Check **at full size** (not the 6-frame strip): the first frame, 3 middle frames and the held last frame — eyes
  (same size, same direction, round pupils, no drift/squint), arms (two, attached), fingers (five, not merged).
  Zoom into the face (crop ~2×) on the last frame: it is on screen for 1–1.5 s.
- Make 3–4 seeds and compare them side by side; when in doubt, reject and run another seed.
- **Three more checks the owner caught (2026-10-07, d12/d15/v01) — do them on every opener before showing it:**
  1. **Which arm does what:** trace each hand back to its shoulder. Two hands from the **same** side (a thumbs-up and
     a book-holding hand both on the left) = two arms on one side → reject. In the keyframe prompt, say which side
     holds the object ("holds the book with the hand on the right side of the picture") and keep the free arm on the
     other side.
  2. **One hand, one job:** a hand holding a glass **and** its saucer, or an object plus a gesture, looks wrong →
     drop the extra object (tea glass without a saucer).
  3. **Natural speed:** play the clip at real speed (not only the strip) — a quick, jerky or "stressed" wave reads as
     unnatural. Prompt "slowly and calmly"; build with `make_loop.py --speed 0.8` (slower) when the move is fast.
  Objects held near the body need **contrast** with the clothes (a red book on the olive hoodie, not a green one).
- **41 frames is the default for openers (test 2026-10-06, same keyframe + prompt, 2 seeds each):** 49 frames
  ~6.5 min, 0/2 usable (a red cuff / a glowing fingertip appeared); **41 frames ~5 min, 2/2 clean**; 37 frames
  ~4.4 min, 0/2 (the arm overshot out of frame, a pink object appeared). Wan only takes 4k+1 frames (33, 37, 41, 45, 49).
  Resolution stays 576×1024 (Wan 2.2 5B trained at 720p; 6 GB can't go higher) — close-ups give the face the pixels.
- **Scene 1's still (`s01.png`) = the opener's last frame** (`ffmpeg -sseof -0.05 -i library/openers/<name>.mp4 -vframes 1`):
  the full-length keyframe put heads under the card after the clip (Week 3); the last frame makes the hold seamless.
- **Avoid objects in front of the face:** "lifts the menu" made the model hide her mouth/face 4 times out of 4.
- **What works / what fails (Week 3, 2026-10-06, 26 takes):**
  - ✅ reliable: one open hand raised beside the shoulder ("excuse me", hello) from a **standing** pose with arms
    down — 1st or 2nd seed works; a thumbs-up while the other hand keeps holding an object; offering a held glass a
    little forward; a wave with the free hand while the other hand keeps a frame.
  - ❌ unreliable: **pointing** (sideways or at a board — 5 of 6 failed: the arm leaves the frame, points at the
    camera, the face turns away), **seated at a table** with a cup (extra arms, a spoon or a bag appears), waving
    with the hand that holds the object (the object floats), anything that turns the head toward a board.
  - Start every opener from a keyframe with **nobody else in the background** (copy-pasted crowd faces drift).
  - Say in the prompt which hand does what ("keeps holding the frame with one hand, waves with the other").

**Modest, culturally respectful people (owner, 2026-10-05) — check every picture and opener:** no exposed body parts on
women (no bare legs or shoulders, no slit dresses), nothing tight (tight jeans/tops, visible chest shape) — loose long skirts, wide
trousers or loose jeans (not too conservative), loose tops with high necklines, sleeves at least to the elbow. Hijab is optional. Men and
women who aren't family don't touch (no hand-holding, no arms around each other). Lina's standard outfit is now the
loose mustard cardigan + white high-neck blouse + long dark-teal skirt (`assets/characters/lina-3d.png`). The 3D
style suffix in generate.py asks for this automatically, but **look** at every take: a slit or tight jeans = reject.

3D references: `assets/characters/{sami,lina,waiter}-3d.png` (the 3D waiter is deliberately different from Sami:
late fifties, grey hair, glasses, moustache, waistcoat, red apron). **Future:** give Sami and Lina several outfits and
styles (seasonal clothes, formal/casual) as extra keyframe sets, so talk units and openers don't look identical across
months — same face, different clothes.

## Livelier videos (owner, 2026-10-15) — the direction for new units

- **Style A "semi-realistic 3D"** (owner's pick 2026-10-15; sample: `library/work/styletest/a_semi_*`): realistic
  proportions, detailed skin/fabric, painterly light, still clearly animated → no AI label needed (never drift to
  photoreal). Same models (FLUX.2 klein 4B, Wan 2.2 5B — both Apache 2.0) and same speed; only the style text changes.
  New character refs in style A before the switch. Keep the current model (owner: no slower bigger model if results are good).
- **Complete actions:** every gesture finishes — wave → arm comes down → relaxed pose. Never stop mid-gesture.
- **No frozen hold:** after the action, play an **idle clip** (a 2nd 41-frame clip from the last frame: "stays in the
  pose, breathes gently, blinks, tiny natural movement") instead of a still last frame; cross-fade into the scene.
- **Invitation openers** (the viewer feels addressed): "come, follow me" hand wave, "sit with me" at the café table,
  "come in" at a door, leaning forward with a secret, pointing at the board → the lesson starts.
- **Presenter units:** green-screen characters (upper body or full shot) talking calmly to the viewer with natural
  gestures (open hands, pointing, counting on fingers), several characters, 5-s loops (no lip-sync; loop only the calm
  parts) — composited next to the board/cards so narrator scenes aren't static.
- **~7-s openers:** chain two 41-frame clips (2nd starts from the 1st's last frame) = two connected actions.
- **Style-A test results (2026-10-15, `output/openers-for-approval/style-a-test.mp4`):** references
  `assets/characters/{sami,lina,waiter,tom}-semi.png` (text-only + style "semi"; a 3D ref pulls the look back to
  Pixar). Full-body keyframes come out full-body even when asked for "upper body" → **crop to waist-up** (faces get the
  pixels). Wan 5B animates style A fine: wave → arm down (complete) 2/2 usable; talking presenter with open-palm
  gestures 1/2 usable (the other merged hands); idle clip from the last frame = subtle sway + smile, no freeze.
  Check clips with `python3 tools/animate/check_clip.py clip.mp4 out.png` (strip + held frame + face 2×).

**Talking/idle loops = constant speed (owner, 2026-10-17):** the pendulum loop (make_loop.py: forward → back, eased
turns) looked "too fast, then suddenly too slow". For talk units use `tools/animate/loop_xfade.sh raw.mp4 out-loop.mp4
[0.85] [0.6]`: forward only at one steady speed (85 %), last 0.6 s cross-faded into the first → seamless and natural.
Characters who wear green → blue screen (`composite.py --key blue --dominance 1.6`); the owner's clay presenter:
library/talk/owner-close-talk-loop.mp4 + owner-wide-talk-loop.mp4.

**Talking presenter = continuous takes, not loops (owner, 2026-10-17, after rejecting both the pendulum and the
cross-fade loop):** chain 3 parts of 69 frames, each animated from the previous part's last frame
(`ffmpeg -sseof -0.3 -i part.mp4 -update 1 -q:v 1 last.png`), then `tools/animate/join_chain.sh out.mp4 p1 p2 p3`
(drops the duplicate frame, one 60→30-fps pass at real speed) → ~8.6 s with no visible join. Prompt for real talking:
"lips and jaw move continuously with every word … steady natural rhythm"; frame wide shots to the hips (a face at
knee framing is too small to animate the mouth). Check each part — reject stray objects (a yellow sleeve appeared once),
tongue-out, body turning. Longer videos cut between the close and wide take on sentences.
Owner presenter: library/talk/owner-close-take.mp4 + owner-wide-take.mp4 (blue screen).
