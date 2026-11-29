#!/usr/bin/env python3
"""Simple transliteration for beginners (owner 2026-11-29): the viewers are not phonetics specialists.

    python3 tools/simple_translit.py videos/035-sleep-early-late.md            # dry run: old → new per card
    python3 tools/simple_translit.py videos/035-sleep-early-late.md --apply    # rewrite the cards (+ description)

Rules (owner: "khkh is too long for a newcomer", "wa-anta does not need a hyphen", "at-taswiir: a hyphen signals
complicated prefix grammar, not a sound"):
- no hyphens: "wa-anta" → "wa anta"; the article joins its word: "at-taSwiir" → "attaswiir", "al-qiraa'a" →
  "alqiraa'a"; inside a phrase the article keeps its own spelling: "hiwaayatii r-rasm" → "hiwaayatii arrasm";
- no capital letters for the "heavy" sounds: S D T H Z DH → s d t h z dh;
- a doubled two-letter sound is written once: khkh → kh, shsh → sh, thth → th, dhdh → dh, ghgh → gh.
- long vowels are written once (owner, same day: aa reads like a madda; muusiiqaa -> musiqa):
  maa hiwaayatuki -> ma hiwayatuki, al-muusiiqaa -> almusiqa, liinaa -> lina.
- no doubled letters at all (mubakiran, uhibu, arasm) — a doubled vowel only for ع: ba'da → baada.\nThe apostrophe (a short break, hamza) stays.
"""
import pathlib
import re
import sys

ARABIC = re.compile(r"[؀-ۿ]")


def simplify(s: str) -> str:
    s = re.sub(r"\bwa-l-", "wal ", s)                  # "wa-l-muusiiqaa" → "wal muusiiqaa"
    s = re.sub(r"\bwa-", "wa ", s)                     # "wa-anta" → "wa anta"
    s = re.sub(r"(^|[\s?!,…])([a-zA-Z]{1,2})-(\2)", r"\1a\2\3", s)   # "r-rasm" → "arrasm" (same as its own card)
    s = re.sub(r"(^|[\s?!,…])l-", r"\1al", s)          # "l-layl" → "allayl"
    s = re.sub(r"-", "", s)                            # the article joins its word: "at-taSwiir" → "attaSwiir"
    s = s.lower()
    out = []
    for tok in s.split(" "):
        if "\x02" not in tok:   # a word with ع keeps its doubled vowel (below)
            for d in ("kh", "sh", "th", "dh", "gh"):
                tok = tok.replace(d + d, d)
            tok = re.sub(r"([aiu])\1+", r"\1", tok)   # owner 29 Nov: "muusiiqaa: enough is musiqa"
            tok = re.sub(r"([b-df-hj-np-tv-z])\1", r"\1", tok)   # "a doubled letter should be mostly for ع"
        out.append(tok)
    s = " ".join(out)
    s = re.sub(r"([aiu])\x01", r"\1\1", s)   # ع after a vowel: ba'da → baada
    s = re.sub(r"\x01([aiu])", r"\1\1", s)   # ع before a vowel: 'arabi → aarabi
    return s.replace("\x01", "").replace("\x02", "")


def mark_ain(arabic: str, translit: str) -> str:
    """words with ع: their apostrophe becomes a doubled vowel (owner 29 Nov: the doubled letter is for ع), and the
    word is flagged so its doubled vowel survives a re-run"""
    aw = [w for w in re.split(r"[\s،,.؟?!…]+", arabic) if w]
    tw = translit.split(" ")
    if "ع" not in arabic or len(aw) != len(tw):
        return translit
    return " ".join(t.replace("'", "\x01") + "\x02" if "ع" in a else t for a, t in zip(aw, tw))


def fix_script(text: str):
    out, changes = [], []
    for line in text.split("\n"):
        if line.startswith("🔤") and " · " in line:
            head, rest = line.split(":**", 1)
            parts = rest.split(" · ")
            if len(parts) > 1 and ARABIC.search(parts[0]) and parts[1].strip().startswith("*"):
                new = "*" + simplify(mark_ain(parts[0], parts[1].strip().strip("*"))) + "*"
                if new != parts[1].strip():
                    changes.append((parts[1].strip(), new))
                    parts[1] = " " + new if parts[1].startswith(" ") else new
                line = head + ":**" + " · ".join(parts)
        out.append(line)
    return "\n".join(out), changes


def fix_description(text: str):
    """description lines "translit — meaning — ⁧Arabic⁩": simplify the part before the first " — "."""
    out, changes = [], []
    for line in text.split("\n"):
        if "⁧" in line and " — " in line:
            pre, post = line.split(" — ", 1)
            m = re.match(r"^(\W*)(.*)$", pre)
            ar = line[line.find("\u2067") + 1:line.find("\u2069")] if "\u2069" in line else ""
            new = m.group(1) + simplify(mark_ain(ar, m.group(2)))
            if new != pre:
                changes.append((pre, new))
                line = new + " — " + post
        out.append(line)
    return "\n".join(out), changes


def main():
    script = pathlib.Path(sys.argv[1])
    apply = "--apply" in sys.argv
    files = [(script, fix_script)]
    desc = script.with_name(script.stem + "-description.txt")
    if desc.exists():
        files.append((desc, fix_description))
    for f, fn in files:
        new, changes = fn(f.read_text(encoding="utf-8"))
        for a, b in changes:
            print(f"{f.name}: {a}  →  {b}")
        if apply and changes:
            f.write_text(new, encoding="utf-8")
    if not apply:
        print("(dry run — add --apply)")


if __name__ == "__main__":
    main()
