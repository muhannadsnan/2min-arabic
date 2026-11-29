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
Long vowels (aa, ii, uu) and the apostrophe (a short break) stay: they help reading.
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
    for d in ("kh", "sh", "th", "dh", "gh"):
        s = s.replace(d + d, d)
    return s


def fix_script(text: str):
    out, changes = [], []
    for line in text.split("\n"):
        if line.startswith("🔤") and " · " in line:
            head, rest = line.split(":**", 1)
            parts = rest.split(" · ")
            if len(parts) > 1 and ARABIC.search(parts[0]) and parts[1].strip().startswith("*"):
                new = "*" + simplify(parts[1].strip().strip("*")) + "*"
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
            new = m.group(1) + simplify(m.group(2))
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
