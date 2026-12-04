---
name: short-shorts
description: Make the 2 Minute Arabic "short Shorts" — 8–20 s vertical one-idea Shorts built from recordings we already have (q-numbered stems, data/short-shorts/*.json specs) — reading challenges, word lists, "words from Arabic" and "Arabic in 8 languages" tables, one-rule Shorts, 10-s Sami & Lina skits — from the spec to the checked files in ~/Downloads/to confirm, the API fill and the Instagram queue. Use this whenever the owner asks for new Shorts, the week's batch, "q" videos, reading challenges, word tables, languages Shorts, a re-upload with a new title, or the weekly hand-over, even if he doesn't say "short Shorts".
---

# Short Shorts (from 1 Dec 2026)

Why: our 2-minute lesson Shorts sat at a median of ~100 views for 7 weeks. The Arabic-learning Shorts channels that grew
in autumn 2026 post 10–30 s one-idea Shorts, 1–4 a day. Our first short Shorts reached ~1,000 views each in ~6 h
(docs/12, 3 Dec). The owner approves each **format** once; Claude picks the format per Short, may invent new formats,
and hands over finals only (memory 2min-strategy-review-dec1).

## What we know works (update at every review: docs/12)

| Format | Example | Result |
|---|---|---|
| Reading challenge ("Can you read these 3 Arabic words?", numbered) | q01, q09, q18 | ~1,000–1,100 views, 2/2 so far: the best pattern |
| Names / word list with a twist | girls' names q06 | ~1,000 |
| Words shared with Urdu/Hindi | q12 | 131 views in 2 h (early) |
| One word in many languages, from Arabic or not (language table) | q22–q27 | new 4 Dec, first verdict a week after upload |
| One rule in 15 s | "Arabic has no word for is" | 14 views in 49 h: weak (it went public unfilled) |
| 10-s Sami & Lina skit | q05, q13, q19 | 21 views in 22 h: weak so far |

Format decides, not length (9–18 s all reached ~1k when the format was right). Each Short stalls near 1k within ~6 h,
so volume (3 a day) is what grows the channel. Length buckets in file names (sh-9 … sh-18) let the Sun 20 Dec
verdict compare lengths inside one format.

## Rules that are already decided (don't re-ask)

- **No intro, no outro, no hello/goodbye clip, no subscribe line.** It ends on the last answer and loops.
- **English line first** (the narrator = the owner's clone, American, never says Arabic or transliteration). All Arabic
  is the owner's (or Koki's) real recording, reused with `reuse_recordings.py`; the newest good take wins.
- **No vowel marks** on boards and cards (owner 1 Dec). Simple transliteration everywhere viewers read it: `tr()` in
  short_shorts.py (wa anta, musiqa — no hyphens, capitals or doubled letters; ʿ only for ع).
- **Fast pace:** 0.05 s between lines, 0.15 s inside; repeat pauses 1.0 s, "your turn" 1.5 s; challenge rounds
  3 → 2 → 1 s with `· keep`. No silence over 1 s inside a line. **No clock ticks**; one soft pop on try-it pauses only.
- **Hook:** the first frame doubles as the thumbnail. Big English words in the top band (`hook` in the scene,
  1.5 s), the narrator already speaking at 0.0 s, nothing over a face (`captions: "high"` on close-ups).
- **Pictures:** semi-3D pictures from earlier videos, the reading chalkboard (`images/l02-baa/board.png`), or Sami & Lina
  two-shots. Never mix in pencil pictures. Hands hidden or busy; cards and labels never on heads; check every pause frame.
- **Titles:** `<subject in search words> (+ hook) | <Category>`. No Arabic script, no flags, no hashtags in the
  title; American spelling. Thumbnail = a frame of the video (`data/short-shorts/thumbs/<stem>.jpg`, 0.6 s).
- **Light fill:** short description (hook + the words + 3 hashtags), ~10 tags, playlist "Arabic in 10 Seconds",
  Related video = the Full Course (IA1Pz7onW8g), AI label No, burned-in captions only (no caption tracks).
- **One video per idea, never one upload per language.** Near-identical uploads that differ only in a row of
  translations count as repetitive content (YPP risk). Language variants must be different Shorts (other words,
  other sentence), not copies.

## Format: one word in many languages — from Arabic or not (owner 4 Dec)

One Arabic word (or 2–3 words of one topic, one board each), its English, and how 8 languages say it. **Any row may or
may not come from Arabic** — that's the fun: the viewer finds their own language and sees whether it borrowed the
word. Yellow row = that language took the word from Arabic (legend "yellow = from Arabic"); white = its own word.
Check every etymology before lighting a row (azúcar/sucre yes, şeker no; roti/chai/teh are not Arabic).
- Hook by how many rows are yellow: mostly yellow → "1 ARABIC WORD / 8 LANGUAGES", "APA KABAR? / IT'S ARABIC",
  "HIDDEN IN / YOUR LANGUAGE"; few or none → "<WORD> / IN 10 LANGUAGES" (Arabic + English + 8).
- Shape (9–12 s): hook picture = the word alone (`only_word: true`) + one English line → the table + the owner's word
  + pause 2–2.4 s → one payoff line (who took it from Arabic, or "which of these sounds most like your language?").
- Pinned comment asks "how do you say it in your language?" (comments from every country).
- Ideas: everyday words that travelled (sugar, cotton, lemon, algebra, coffee, book, time/waqt, world/dunya, kabar),
  greetings (salam, shukran, marhaba), food (bread, rice, tea, milk), and the reverse: words Arabic took from others.

**The table board** — `{"table": {...}}` in a scene → `tools/images/word_table.py`: the big Arabic word, the
transliteration (dim italic), **English as the next-biggest line**, a chalk line, then the language rows.
- **Languages (owner 4 Dec), in this order:** Hindi · Urdu · **Farsi** · Turkish · Spanish · French · Indonesian ·
  Malay. Farsi was added for the Persian speakers everywhere: Iran, Afghanistan (Dari: our #3 YouTube country) and
  Tajikistan, plus the diaspora. Write the Farsi word in Persian script (Naskh) with a simple romanization (qahve, ketab,
  motashakeram). Hindi and Urdu use their own scripts + romanization. In the spec, every language keeps its own row
  `[lang, word, roman, from_arabic]`; the renderer merges them.
- **Merge identical rows (owner 4 Dec: "when the word is pronounced identically, like paani, just merge the two" ·
  "same when indonesian/malay have identical spelling — makes more room"):** Hindi + Urdu with the same romanization
  → one row "Hindi · Urdu" showing both scripts (पानी پانی paani); Indonesian + Malay with the same spelling → one row
  "Indonesian · Malay" (kopi). Different ones keep two rows (kofi / kafi, kabar / khabar, kursi / kerusi). Count
  merged rows as 2 languages in hooks and titles ("in 10 languages" = Arabic + English + the 8).
- **Sizes (owner 4 Dec: "enlarge all the fonts by 50%, there is room at the top, they should fit in the board"):**
  rows up to 1.7 × the first version (≥ 1.5 × whenever it fits), transliteration and legend 1.5 ×, English up to
  1.5 ×, the big Arabic word up to 1.3 ×. If the block doesn't fit, the Arabic word shrinks first, then English, then
  the rows; the block is centred inside the board. The renderer prints the scale it used. The Urdu row gets extra
  room above and below (Nastaliq's tall ک and long ی tails); Farsi is drawn 1.15 × (Naskh letters look small).
- **Captions go on the wall above the board** (`captions_mv` 1565) and **YOUR TURN under the board** (`turn_y` 1575),
  so nothing covers the table or the legend. short_shorts.py sets both for table scenes and their `same` repeats.
- Audience fit: Instagram followers are IN 33 %, SA 16 %, AE 9 %, TR 7 %, PK 7 %; YouTube (28 d) AE, IN, AF, MY, ID.
  Hindi/Urdu/Farsi/Turkish/Malay rows reach the biggest groups.
- Sentence cards (week-1 rebuild, Dec 2026): full-width card, Arabic, a smaller orange transliteration, English at the
  same size as the Arabic line, then 3 language rows. Owner 4 Dec: **Hindi · Turkish · Malay**, and a test of
  **French · Spanish · Turkish** over 2–4 weeks. Claude's proposal (owner's OK pending): alternate the two sets on
  *different* Shorts instead of a second copy of each video; the verdict goes into docs/12.

## Spec → files

One JSON per batch in `data/short-shorts/` (`2026-12-07.json` = week 1, `2026-12-04-languages.json` = the table pilot).
Each short: `stem` (`qNN-slug`), `slot` ("YYYY-MM-DD HH:MM", Oslo: 09:00 / 13:00 / 17:00), `format`, `title`, `thumb`,
`search` (a real autocomplete phrase: `python3 tools/suggest.py "<topic> in arabic"`), `desc`, `items`
[[translit, meaning, arabic]], `tags`, `pinned` (a question viewers answer, e.g. "in your language"), `scenes`
[{name, img, card, says [[speaker, text]], pause, captions, hook}], `sfx`. Image kinds: `file` · `board` · `sweep` ·
`mark` · `pair` · `table` · `talk` · `same` (docstring of tools/short_shorts.py). Before choosing a slot, check that no
other spec uses it (`grep -h '"slot"' data/short-shorts/*.json | sort | uniq -d` must print nothing).

```
python3 tools/short_shorts.py data/short-shorts/<spec>.json [--only q22,q23]   # scripts, boards, prompts.json, maps, sheets
```
It prints each map's last line: every Arabic line must have a recorded take ("missing" → the next recording sheet).

## Build (one GPU job at a time — game check before each GPU step)

Write a queue file in `library/work/` (never edit a running one) with `gamewait` before every GPU step and
`LD_LIBRARY_PATH` pointing at the TTS venv's nvidia libs (template: `library/work/queue-languages.sh`):
1. `$TTS tools/check_bursts.py videos/<stem>.md` (CPU is fine) → 0 clips with extra sounds, or trim them.
2. `python3 tools/make_audio.py videos/<stem>.md` for every stem (narrator takes).
3. `CUDA_VISIBLE_DEVICES= $TTS tools/fix_first_word.py videos/<stems>.md` (shortens the stretched first word, CPU).
4. Per stem: `make_audio.py` again (cache) → `tools/assemble.py` → `$TTS tools/final_check.py <mp4>`.
5. Read the audio gate in each make_audio log: **"narrator clips to redo: none"**. Accent drift < 0.88 or "rushed"
   → **reword** the line in the spec (fuller, calmer sentence), rebuild that stem with `--only`, back to step 2.

## Check before hand-over (look, don't trust the code)

- `python3 tools/check_sheet.py /tmp/claude-1000/cs.png <stems>` → look at every tile at full size: the hook frame,
  every scene, every pause. Nothing on a face or head; tables and boards complete; no □ glyphs; Urdu row clear of Hindi.
- final_check: length, −14 LUFS (peak ≤ −1 dB), the transcript says the English lines as written.
- The first frame (0.6 s) = the thumbnail: big words readable at phone size.
- Upload sheet + description: `python3 .claude/skills/pre-upload-gate/check_metadata.py <stem>` style rules (title,
  isolates around Arabic, no `?si=`).

## Hand-over and after

- `python3 tools/week_handover.py data/short-shorts/<spec>.json <folder> q22 q23 …` copies the checked files into
  `~/Downloads/to confirm/<folder>/` as `NN Day DD HH-MM qNN sh-LEN name.mp4` (Studio keeps the file name as the draft
  title; the q-number is how the fill finds it). Number them in **posting order**. Give the folder as an absolute
  link and open it.
- The owner uploads the files as drafts (Related video = Full Course) and says "uploaded". The fill runs by itself
  (`tools/short_shorts_fill.py`, GitHub workflow shorts-fill, after the 09:00 quota reset): title, description, tags,
  thumbnail, playlist, schedule. Read the schedule back (`$Y tools/youtube_api.py videos`). A slot already passed →
  published at once. Then trash the uploaded files from to-confirm (gio trash).
- Instagram: `tools/ig_refill.py` takes only short Shorts, public ≥ 48 h, most-viewed first, 4 at a time.
- **48 h rule:** a Short under ~50 views at 48 h → one re-upload on another day with a new title, then learn from it.
- Measure at 7 days per Short against the old median (100). Verdict Sun 20 Dec 2026: keep formats ≥ 3×, lean the
  weekly mix to the winning formats and length bucket.
