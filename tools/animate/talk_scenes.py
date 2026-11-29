#!/usr/bin/env python3
"""3D talking scenes for a video (owner 2026-11-27: back to semi-3D — the 3D counterpart of pencil_scene_clips.py).

    $TTS tools/animate/talk_scenes.py 034-hobby [--only 1,13]

Reads images/<video>/prompts.json entries that have a "talk" spec next to their "clip":
    {"s": 13, "clip": "sets/scenes/d34-s13", "clip_mode": "loop",
     "talk": {"bg": "library/backgrounds/home-living.png",
              "layers": [{"who": "sami", "set": "sami_side_free", "x": 0.27, "h": 0.66},
                         {"who": "lina", "set": "lina_side", "x": 0.73, "h": 0.66, "mirror": false}]}}
"who" = sami / lina / omar / waiter for their own recorded lines, or "narrator" for the presenter (the narrator is
the owner's male voice → a man's close-up; his mouth moves on the narrator's voiced parts only, never on Arabic lines).
"set" = library/sets/v2/<set>.png + <set>_talk1–5.png. The scene's length and the speaking times come from
audio/<video>/timeline.json (voiced parts only: the mouth closes when the sentence ends — tools/animate/voiced.py).
Writes library/sets/scenes/specs/<name>.json and library/<clip>-loop.mp4 (compose_talk.py), the name assemble.py loads.
Sizes (animation-library skill): two-shots h 0.66 (owner 27 Nov), presenter cB 0.7232, close2 1.0.

Cartoon-style shots (owner approved 29 Nov): instead of "layers", a talk spec may name a "shot" — ots_sami / ots_lina
(over the other one's shoulder), prof_sami / prof_lina (profile close-up), near_sami / near_lina ("next to the
viewer": almost facing the camera, eyes just past the lens) — or "auto": the scene's speaker gets the next shot in
SHOT_CYCLE (over-the-shoulder → next-to-viewer → profile → …), so a conversation cuts like a cartoon (shot /
reverse shot, Sami left facing right, Lina right facing left — the 180° rule). Every head top sits below y ≈ 890, under
a 4-line card (bottom ≈ 865); these scenes set "captions": "card" in prompts.json themselves (subtitles right under
the card = on the hair line, never on the mouth, which sits at y ≈ 1290–1520).
"""
import argparse, json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools" / "animate"))
from voiced import voiced_parts   # noqa: E402

SETS = ROOT / "library" / "sets" / "v2"
# framing in px on the 1080×1920 frame (picture top, picture height); bg zoom / blur / which part of the room
# over-the-shoulder (owner 2026-11-29: the med34 speakers "look at a third person, not at Lina"): the speaker is the
# near-camera set (face toward the camera, eyes just past the lens on the partner's side), the partner's back on that side;
# depth (owner 2026-11-29, Sami's shot: "the far one looks bigger than the close one"): Lina's near back ~1.5x Sami.
# owner (same day, 2nd look): "make Lina's shoulder show up, as if she is more to the right" → her back higher, a bit
# smaller and pushed 200 px out (dx) so hair + mustard shoulder fill the lower right. Lina's shot stays as it is (owner: "lina talking is acceptable")
SHOTS = {
    "ots_sami": {"bg_zoom": 1.35, "bg_blur": 3, "bg_cx": 0.3, "layers": [
        {"who": "sami", "set": "sami_near", "x": 0.33, "top": 520, "height": 1500},
        {"who": "-", "set": "lina_back", "edge": "right", "top": 330, "height": 1900, "dx": 200, "blur": 2}]},
    "ots_lina": {"bg_zoom": 1.35, "bg_blur": 3, "bg_cx": 0.7, "layers": [
        {"who": "lina", "set": "lina_near", "x": 0.62, "top": 330, "height": 2000},
        {"who": "-", "set": "sami_back", "edge": "left", "top": 640, "height": 1700, "blur": 2}]},
    "prof_sami": {"bg_zoom": 1.6, "bg_blur": 5, "bg_cx": 0.25, "layers": [{"who": "sami", "set": "sami_prof", "x": 0.45, "top": 680, "height": 1900}]},
    "prof_lina": {"bg_zoom": 1.6, "bg_blur": 5, "bg_cx": 0.75, "layers": [{"who": "lina", "set": "lina_prof", "x": 0.55, "top": 660, "height": 2050}]},
    "near_sami": {"bg_zoom": 1.45, "bg_blur": 4, "bg_cx": 0.35, "layers": [{"who": "sami", "set": "sami_near", "x": 0.5, "top": 280, "height": 2100}]},
    "near_lina": {"bg_zoom": 1.45, "bg_blur": 4, "bg_cx": 0.65, "layers": [{"who": "lina", "set": "lina_near", "x": 0.5, "top": 250, "height": 2100}]},
}
SHOT_CYCLE = ["ots", "near", "prof"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--only", default="")
    a = ap.parse_args()
    only = {int(s) for s in a.only.split(",") if s}
    P = json.load(open(ROOT / "images" / a.video / "prompts.json"))
    tl = json.load(open(ROOT / "audio" / a.video / "timeline.json"))
    used, changed = {}, False
    sys.path.insert(0, str(ROOT / "tools"))
    import assemble   # the same card renderer + card position as the final video
    screens = assemble.on_screen_by_scene(ROOT / "videos" / f"{a.video}.md")
    card_top = 290 if any(isinstance(e, dict) and "stars" in e for e in P) else 170   # assemble's CARD_Y

    def card_bottom(s):
        if s > len(screens) or not screens[s - 1]:
            return 0
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "c.png"
            assemble.render_card(screens[s - 1], f, all_bold=(s == 1))
            return card_top + Image.open(f).getbbox()[3]
    for o in P:
        if "talk" not in o:
            continue
        s = o["s"]; sc = tl["scenes"][s - 1]; t0, t1 = sc["start"], sc["end"]
        clips = [c for c in tl["clips"] if t0 - 0.01 <= c["start"] < t1]
        T = dict(o["talk"]); shot = T.get("shot")
        if shot == "auto":   # the scene's main speaker (longest voice) gets the next shot of the cycle
            who = max(("sami", "lina"), key=lambda w: sum(c["end"] - c["start"] for c in clips if c["speaker"] == w))
            k = used.get(who, 0); used[who] = k + 1
            shot = f"{SHOT_CYCLE[k % len(SHOT_CYCLE)]}_{who}"
        if shot:
            T.update({k2: v for k2, v in SHOTS[shot].items()})
            if o.get("captions") != "card":
                o["captions"] = "card"; changed = True
        if only and s not in only:
            continue
        layers = []
        for L in T["layers"]:
            speak = []
            for c in clips:
                if c["speaker"] != L["who"]:
                    continue
                parts = voiced_parts(ROOT / "audio" / a.video / "clips" / c["file"]) or [(0.1, c["end"] - c["start"] - 0.1)]
                speak += [[round(c["start"] - t0 + p, 2), round(c["start"] - t0 + q, 2)] for p, q in parts]
            lay = {"still": str((SETS / f"{L['set']}.png").relative_to(ROOT)), "x": L.get("x", 0.5)}
            lay.update({k2: L[k2] for k2 in ("h", "top", "height", "edge", "blur", "dx") if k2 in L})
            if speak:
                lay["talk"] = [str((SETS / f"{L['set']}_talk{i}.png").relative_to(ROOT)) for i in range(1, 6)]
                lay["speak"] = speak
            if L.get("mirror"):
                lay["mirror"] = True
            layers.append(lay)
        # a person under a card sits low enough that the card never touches the head (owner 2026-11-29: "the card is
        # sitting on his head — shift the person a bit down, this should be a rule"); the hook scene keeps its look
        cb = card_bottom(s) if not o.get("hook") else 0
        if cb:
            from compose_talk import keyed
            for lay in layers:
                if "h" in lay and "top" not in lay:
                    im = keyed(str(ROOT / lay["still"]), lay.get("mirror", False))
                    hh = 1920 * lay["h"]; bb = im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
                    head_top = 1920 - hh + (bb[1] if bb else 0) * hh / im.height
                    if head_top < cb + 40:
                        lay["drop"] = int(min(cb + 40 - head_top, 500))
        spec = {"layers": layers, "bg": T["bg"], "seconds": round(t1 - t0, 2)}
        spec.update({k2: T[k2] for k2 in ("bg_zoom", "bg_blur", "bg_cx") if k2 in T})
        name = pathlib.Path(o["clip"]).name
        sp = ROOT / "library" / "sets" / "scenes" / "specs" / f"{name}.json"
        sp.write_text(json.dumps(spec, indent=1))
        out = ROOT / "library" / f"{o['clip']}-loop.mp4"
        r = subprocess.run([sys.executable, str(ROOT / "tools/animate/compose_talk.py"), str(sp), str(out)],
                           capture_output=True, text=True)
        print(f"s{s:02d} {name}{' [' + shot + ']' if shot else ''}: {spec['seconds']} s · " + (r.stdout.strip().splitlines()[-1] if r.returncode == 0 else "FAILED " + r.stderr[-300:]))
    if changed:   # new shots: subtitles right under the card, off the mouth
        json.dump(P, open(ROOT / "images" / a.video / "prompts.json", "w"), ensure_ascii=False, indent=1)
        print("prompts.json: captions under the card for the new shots")


if __name__ == "__main__":
    main()
