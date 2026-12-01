#!/usr/bin/env python3
"""The owner's Facebook-groups helper page (owner 2026-10-31: "a file with all content, I just copy-paste"):
groups.html on gh-pages. Meta has no API for posting in groups (removed 2024), so the owner posts by hand.

  · English groups: Open the Reel (on the Page) → Share → Group → paste the text.
  · Other languages: the Page stays English-only (owner 2026-10-31), so their version is a FILE the owner uploads
    into the group (~/Downloads/fb-groups/, listed in data/fb-group-files.json) + the text to paste.

3 + 3 groups a day from 3 Nov 2026 (morning + evening, ~6 h apart; 3 before; owner 2026-11-02), by the calendar (the same on every device), plus yesterday's to
catch up. Not more at once: sharing into many groups in one sitting gets "temporarily blocked from posting in groups".

    python3 tools/fb_groups_page.py           # writes /tmp/groups.html to look at
    python3 tools/fb_groups_page.py --push    # commits groups.html to gh-pages (GitHub: site-latest.yml)

English Reels come from the Facebook Page (only those posted after the app went Live, 30 Oct 2026).
"""
import base64
import hashlib
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIVE = "2026-10-30T13:00:00+0000"   # Meta app switched to Live: Reels before this were visible to app roles only
TEMPLATE_VERSION = "2026-12-01a"   # bump when the page layout/script changes, so the next run republishes
START = "2026-11-01"                # day 0 of the rotation
# owner 2026-12-01 (strategy switch): Facebook groups, YouTube Posts and Instagram carousels STOPPED — the page then
# shows no group cards and no Post card, only the Instagram queue line. Set to "" to bring the groups back.
STOPPED = "2026-12-01"
# 2026-11-09 (owner 2026-11-08: "more groups so the circle gets bigger" — admins approve slowly, a post every 4 days was
# too often): 23 → 47 groups, still 6 a day ≈ 8 days a round. Days before EPOCH keep the old rotation of the first
# OLD_N groups (ticks + history stay right); from EPOCH a new rotation of all groups, and each old group continues
# with the video after the one its last old turn showed (new groups start at the first video).
OLD_N = 23
# every change of the list takes effect from the NEXT day (owner had ticked the day's cards already): (first day, how
# many groups — new ones are appended at the end of data/fb-groups.enc, so the first n are always the same groups)
EPOCHS = [("2026-11-09", 48), ("2026-11-10", 56)]
# the owner's groups (2026-10-31); (name, language, members, type). Target 3–5 per language.


def key():
    """The page key (owner 2026-10-31: the group page is private): env GROUPS_KEY (GitHub secret) or
    ~/.config/2min-groups/key. The page and the group list are AES-GCM encrypted with it; the owner's link carries it
    after '#' (never sent to a server)."""
    k = os.environ.get("GROUPS_KEY") or (pathlib.Path.home() / ".config/2min-groups/key").read_text().strip()
    return base64.urlsafe_b64decode(k + "=" * (-len(k) % 4))


def seal(text):
    nonce = os.urandom(12)
    return base64.b64encode(nonce + AESGCM(key()).encrypt(nonce, text.encode("utf-8"), None)).decode()


def unseal(blob):
    raw = base64.b64decode(blob)
    return AESGCM(key()).decrypt(raw[:12], raw[12:], None).decode("utf-8")


# the owner's groups (final list 31 Oct 2026, joined as the Page), encrypted in data/fb-groups.enc (the repo is public):
# name, lang, members, kind, url (→ "Open the group"). Read/change: --show-groups > x.json · edit · --set-groups x.json
_G = json.loads(unseal((ROOT / "data" / "fb-groups.enc").read_text()))
# to drop a group later: set "dropped": "<date>: why" in its entry (--show-groups/--set-groups) instead of deleting it —
# deleting shifts every later day's groups and breaks the owner's ticks
GROUPS = [(x["name"], x["lang"], x["members"], x["kind"]) for x in _G]
DROPPED = {x["name"] for x in _G if x.get("dropped")}
URLS = {x["name"]: x.get("url", "") for x in _G}
START_IDX = {x["name"]: x["start"] for x in _G if x.get("start")}
SHARE = {x["name"] for x in _G if x.get("share")}
LEFT = {x["name"] for x in _G if x.get("left")}
# paused until a date (owner 2026-11-09: a group's Admin Assist declines posts from accounts ≤ 3 months old — the Page is
# from Oct 2026): skipped like a dropped one until then, an extra takes its place, it comes back by itself
PAUSE = {x["name"]: x["pause"] for x in _G if x.get("pause")}
SAY = {x["name"]: x["say"] for x in _G if x.get("say")}            # paste text in another language than the rotation's
PERSONAL = {x["name"] for x in _G if x.get("personal")}            # owner posts there from his personal profile (2026-11-09)
FRESH = {x["name"] for x in _G if x.get("added") and not x.get("start")}   # joined, never posted to yet → can't be pending   # the owner already left the group on Facebook
TODO = {x["name"]: x["todo"] for x in _G if x.get("todo")}   # an open question for the owner (shown on the to-do card)   # new group already posted to by hand before its first turn
LANG = {"en": "English", "ur": "Urdu", "hi": "Hindi", "id": "Indonesian", "tr": "Turkish", "ms": "Malay"}
CLOSE = {
    "en": "I'm a native Syrian Arabic speaker and post a 2-minute lesson every day. Questions welcome 🙂",
    "ur": "میں شام (سیریا) سے ہوں اور روز 2 منٹ کا عربی سبق بناتا ہوں۔ کوئی سوال ہو تو ضرور پوچھیں 🙂",
    "hi": "Main Syria se hoon aur roz 2 minute ka Arabic lesson banata hoon. Koi sawal ho to zaroor poochhein 🙂",
    "hid": "मैं सीरिया से हूँ, अरबी मेरी मातृभाषा है, और मैं रोज़ 2 मिनट का अरबी सबक पोस्ट करता हूँ। कोई सवाल हो तो ज़रूर पूछिए 🙂",
    "id": "Saya penutur asli bahasa Arab dari Suriah dan membuat pelajaran 2 menit setiap hari. Silakan bertanya 🙂",
    "ms": "Saya penutur asli bahasa Arab dari Syria dan membuat pelajaran 2 minit setiap hari. Silakan bertanya 🙂",
    "tr": "Suriyeliyim, ana dilim Arapça. Her gün 2 dakikalık bir ders paylaşıyorum. Sorularınızı bekliyorum 🙂",
}


def order(groups=None):
    """Rotation: each language's groups spread evenly over the round (English has 10 of 23), so a day rarely gets
    the same language twice."""
    by = {}
    for i, g in enumerate(GROUPS if groups is None else groups):
        by.setdefault(g[1], []).append(i)
    slots = [((k + 0.5) / len(ids), -len(ids), i) for ids in by.values() for k, i in enumerate(ids)]
    return [i for *_, i in sorted(slots)]


def creds():
    if os.environ.get("FB_PAGE_TOKEN"):
        return os.environ["FB_PAGE_TOKEN"]
    return json.loads((pathlib.Path.home() / ".config/2min-facebook/page.json").read_text())["page_token"]


def reels():
    q = urllib.parse.urlencode({"fields": "id,created_time,description,permalink_url", "limit": 40, "access_token": creds()})
    with urllib.request.urlopen(f"https://graph.facebook.com/v21.0/me/video_reels?{q}", timeout=60) as r:
        data = json.load(r)["data"]
    return [v for v in data if v["created_time"] > LIVE and v.get("description")]


def is_english(caption):
    first = caption.strip().splitlines()[0]
    return not re.search(r"[؀-ۿऀ-ॿ]|Arapça|bahasa Arab|tiada|minit", first, re.I)


# share-mode groups (owner 2026-11-08): a language group that blocks video uploads but lets members SHARE → it gets the
# English Reel, with the paste text in its own language (who we are + the YouTube subtitles in that language)
SUBS = {"hid": "▶️ पूरे सबक: YouTube पर 2 Minute Arabic (हिंदी सबटाइटल के साथ)", "id": "▶️ YouTube: 2 Minute Arabic (ada subtitle bahasa Indonesia)", "ms": "▶️ YouTube: 2 Minute Arabic (ada sari kata Bahasa Melayu)",
        "tr": "▶️ YouTube: 2 Minute Arabic (Türkçe altyazılı)", "ur": "▶️ YouTube: 2 Minute Arabic (اردو سب ٹائٹلز کے ساتھ)",
        "hi": "▶️ YouTube: 2 Minute Arabic (Hindi subtitles ke saath)"}


def share_text(caption, lang):
    hook = paste_text(caption, "en").split("\n\n")[0]
    return "\n\n".join([hook, CLOSE[lang], SUBS[lang]])


def paste_text(caption, lang):
    """The lesson part of the caption + a friendly line; drops hashtags, other-language lines and 'link in bio'."""
    keep = [p for p in caption.strip().split("\n\n")
            if not re.search(r"#|🌍|link|bio|लिंक|لنک|profil|YouTube", p, re.I)]
    tail = [CLOSE[lang], "▶️ Full lessons: 2 Minute Arabic on YouTube" if lang == "en" else "▶️ YouTube: 2 Minute Arabic"]   # name only, no URL (group rules)
    if lang == "en":   # a shared Reel already shows its own caption (owner 2026-11-03): only the hook + who we are
        hook = re.sub(r"^(Day \d+ of 30|Month \d+, Day \d+) — ", "", keep[0].splitlines()[0]) if keep else ""
        return "\n\n".join([hook[:1].upper() + hook[1:]] + tail)
    return "\n\n".join(keep + tail)


def queues():
    """How many Instagram trials / carousels are left (owner 2026-11-10: a card reminds when the trials run low).
    Counted from the encrypted release queues; trials post one a day at ~17:37 Oslo, carousels on Sundays."""
    out = {}
    try:
        names = lambda tag: subprocess.run(["gh", "release", "view", tag, "--json", "assets", "--jq", ".assets[].name"],
                                           cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.split()
        oslo = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
        t = [n for n in names("ig-trial") if n.startswith("trial-") and n.endswith("-v2.bin")]
        today_left = 2 if oslo.hour < 12 else 1 if oslo.hour < 18 else 0   # two trials a day from 2026-12-01 (am + pm)
        last = oslo.date() + datetime.timedelta(days=-(-max(0, len(t) - today_left) // 2))
        out["trial"] = {"left": len(t), "last": last.isoformat() if t else ""}
        if not STOPPED:
            out["carousel"] = {"left": len([n for n in names("ig-carousel") if n.startswith("carousel-")])}
    except Exception:
        pass
    return out


def content():
    # oldest first: round r of the rotation shares English Reel r with every English group (owner 2026-11-01: "the previous
    # one hasn't gone to all groups") — one Reel goes round all groups, then the next
    en = [v for v in sorted(reels(), key=lambda v: v["created_time"]) if is_english(v["description"])]
    # owner 2026-11-16: "share the best Reels rotated" — data/fb-group-reels.json fixes the sharing order (the Reels
    # already shared keep their places, then best first by Instagram views); Reels not listed yet follow by date
    order_file = ROOT / "data" / "fb-group-reels.json"
    if order_file.exists():
        of = json.loads(order_file.read_text(encoding="utf-8"))
        want = [x["url"] for x in of["order"]]
        skip = {x["url"] for x in of.get("skip", [])}   # weak Reels left out of the group rotation (owner 2026-11-16)
        pos = {u: i for i, u in enumerate(want)}
        en = sorted([v for v in en if v["permalink_url"] not in skip], key=lambda v: (pos.get(v["permalink_url"], len(want)), v["created_time"]))
    files = json.loads((ROOT / "data" / "fb-group-files.json").read_text(encoding="utf-8"))
    return {
        "en": [{"url": "https://www.facebook.com" + v["permalink_url"], "title": v["description"].splitlines()[0][:90],
                "text": paste_text(v["description"], "en"),
                "local": {l: share_text(v["description"], l) for l in SUBS}} for v in en],
        # one video per round per language, like the English Reels (owner 2026-11-07: a group got Day 12 again while its last
        # Day 12 post was still pending) — data/fb-group-files.json: {lang: [round 0, round 1, …]}, the last one repeats
        "files": {l: [{"file": f["file"], "title": f["video"], "text": paste_text(f["caption"], l)} for f in fs] for l, fs in files.items()},
        # the YouTube Post that goes with each carousel (tools/yt_post.py; owner 2026-11-04) — shown on its day
        "yt": [] if STOPPED else json.loads((ROOT / "data" / "yt-posts.json").read_text(encoding="utf-8")) if (ROOT / "data" / "yt-posts.json").exists() else [],
        "q": queues(),
    }


def page(groups, rotation, data):
    assert EPOCHS[-1][1] == len(GROUPS), "new groups: add an EPOCHS entry (from tomorrow) with the new count"
    plain = json.dumps({"groups": groups, "order": rotation, "order_old": order(GROUPS[:OLD_N]), "start": START,
                        "epochs": [{"date": d, "order": order(GROUPS[:n])} for d, n in EPOCHS], "stopped": STOPPED, **data}, ensure_ascii=False)
    blob = seal(plain)
    fp = hashlib.sha256((plain + TEMPLATE_VERSION).encode()).hexdigest()[:16]   # content fingerprint: the ciphertext changes every run
    built = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow">
<title>Tasks</title><link rel="icon" href="favicon.png">
<style>
:root{{--bg:#fbf6ee;--card:#fff;--ink:#2a2420;--soft:#6f6258;--teal:#1f6f6b;--terra:#c8643b;--line:#eadfce}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1d1a17;--card:#27231f;--ink:#f3ece3;--soft:#b9ab9c;--line:#3a332c;--teal:#5fb3ad;--terra:#e08a63}}}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
.wrap{{max-width:640px;margin:0 auto;padding:20px 16px 48px}}
h1{{font-size:1.5rem;margin:0 0 4px}} h3{{font-size:1rem;margin:14px 0 8px;color:var(--soft)}} h2{{font-size:1.1rem;margin:26px 0 10px}} .sub{{color:var(--soft);margin:0 0 18px}}
.steps{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-bottom:18px;color:var(--soft);font-size:.95rem}}
.steps b{{color:var(--ink)}} .steps p{{margin:4px 0}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-bottom:10px}}a.g{{color:var(--ink);text-decoration:underline;text-decoration-color:var(--line)}}a.g:hover{{color:var(--teal)}}button.name{{background:var(--bg);color:var(--ink);border:1px solid var(--line);padding:4px 10px;font-size:.85rem}}.btns{{margin:8px 0 8px}}label{{margin-top:6px}}
.card{{background:color-mix(in srgb,var(--terra) 14%,var(--card));border-color:color-mix(in srgb,var(--terra) 45%,var(--line))}}@media (prefers-color-scheme:dark){{.card{{background:#4a3a2b;border-color:#7a5a3c}}.card .box pre{{background:#1f1b18}}}}.card.done{{opacity:.55;background:#d6d6d6}}@media (prefers-color-scheme:dark){{.card.done{{background:#3a3a3a}}}}
.top{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}.top .right{{margin-left:auto;display:flex;gap:8px;align-items:center;white-space:nowrap}}.top .meta{{display:flex;gap:6px;align-items:center}}.top .lang{{margin:0}}.tick{{margin:0;display:flex;gap:6px;align-items:center;font-weight:600}}.card.done pre,.card.done button.copy,.card.done .btns{{display:none}}.card.done{{padding-bottom:8px;padding-top:8px;border-color:transparent}}.btns{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}.btns .meta{{margin-left:auto;display:flex;gap:6px;align-items:center}}.box{{position:relative}}.box pre{{padding-right:120px}}.box button.copy{{position:absolute;top:8px;right:8px;padding:8px 12px}}.head{{display:flex;align-items:center;gap:10px;flex-wrap:wrap}}.tips{{margin-left:auto;display:flex;gap:6px}}button.tip{{position:relative;background:var(--card);color:var(--soft);border:1px solid var(--line);font-size:.8rem;padding:4px 10px}}.tip .pop{{display:none;position:absolute;right:0;top:110%;width:min(320px,85vw);background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:12px;padding:12px;font-weight:400;font-size:.9rem;text-align:left;box-shadow:0 6px 24px rgba(0,0,0,.25);z-index:5}}.tip:hover .pop,.tip:focus .pop,.tip:focus-within .pop{{display:block}}
.num{{background:var(--terra);color:#fff;border-radius:50%;width:30px;height:30px;display:grid;place-items:center;font-weight:700;flex:none}}
.g{{font-weight:700;font-size:1.08rem}} .meta{{color:var(--soft);font-size:.88rem}}
/* one colour per language (owner 2026-11-07) */.vt{{display:block;max-width:15em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:default}}.lang{{min-width:7.4em;text-align:center;box-sizing:border-box}}.lang.en{{background:#d93025!important}}.lang.id{{background:#1f7a4d!important}}.lang.tr{{background:#c2620a!important}}.lang.hi{{background:#7b3fc4!important}}.lang.ur{{background:#0b7285!important}}.lang.ms{{background:#c2255c!important}}.lang{{display:inline-block;background:var(--teal);color:#fff;border-radius:999px;padding:1px 10px;font-size:.8rem;font-weight:600;margin-right:6px}}
.btns{{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 10px;align-items:center}}
a.btn,button{{font:inherit;font-weight:600;border-radius:10px;padding:10px 14px;border:0;cursor:pointer;text-decoration:none}}
a.btn{{background:var(--teal);color:#fff}} a.btn.grp{{background:#3b5998}} button.copy{{background:var(--terra);color:#fff}}
.file{{background:var(--bg);border:1px dashed var(--teal);border-radius:10px;padding:8px 12px;font-size:.93rem}}
.file b{{font-family:ui-monospace,monospace}}
pre{{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:10px;margin:0;font:inherit;font-size:.93rem;max-height:4.6em;line-height:1.45;overflow:auto}}
label{{display:flex;gap:8px;align-items:center;margin-top:10px;font-weight:600}} input{{width:20px;height:20px}}
.none{{color:var(--soft);font-style:italic}}
details{{margin-top:26px}} summary{{cursor:pointer;font-weight:700}}
table{{border-collapse:collapse;width:100%;font-size:.9rem;margin-top:10px}} td,th{{border-bottom:1px solid var(--line);padding:6px 4px;text-align:left;vertical-align:top}}
.foot{{color:var(--soft);font-size:.8rem;margin-top:24px}}
button.pend{{background:var(--bg);color:var(--soft);border:1px solid var(--line);padding:4px 10px;font-size:.8rem}}.card.done button.pend.on{{color:var(--terra);border-color:var(--terra)}}.note{{margin:8px 0 0;color:var(--terra);font-size:.88rem;font-weight:600}}.card.done .note{{display:none}}
</style></head><body><div class="wrap">
<div id="locked" hidden><h1>Private page</h1><p class="sub">This page is private.</p></div>
<div id="app" hidden><div class="head"><h1>Tasks</h1><span class="tips">
<button class="tip" type="button">English ?<span class="pop"><b>English:</b> Copy text → Open the Reel → <b>Share</b> → click <b>Group</b> at the bottom (don't type in the first box, don't press "Share now") → pick the group → paste into <b>"Create a public post…"</b> → <b>Post</b>.</span></button>
<button class="tip" type="button">Other ?<span class="pop"><b>Other languages:</b> open the group → <b>Create post</b> → <b>Photo/video</b> → pick the file from <b>Downloads → fb-groups</b> → <b>paste</b> → Post.<br><br><b>"You have a pending post"</b> in a group (the admins haven't approved the last one yet)? Don't post again: tap <b>Still pending</b>. The group is skipped today, gets the video it missed next round, and its card reminds you to check first.<br><br>Every day: a first 3 and a second 3, 6 hours apart (the same on every device). Posted the first 3 early (the day before)? Then the second 3 can already be open in the morning. Skipped ones come back in the next round.</span></button>
</span></div><p class="sub" id="date"></p>
<h2>YouTube</h2><div id="yt"></div>
<h2>Instagram</h2><div id="ig"></div>
<h2>Facebook</h2><div id="todo"></div><h3>Today's groups</h3><div id="today"></div>

<details><summary id="allsum">All groups, next turn first</summary><div id="all"></div></details>
</div><p class="foot" id="foot" data-built="{built}" data-fp="{fp}"></p>
</div><script>
const SEALED = "{blob}";
(async () => {{
  let D;
  try {{
    let k = location.hash.startsWith("#k=") ? location.hash.slice(3) : null;
    try {{ k = k || localStorage.getItem("gk"); }} catch (e) {{}}
    const b = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4)), c => c.charCodeAt(0));
    const raw = b(SEALED), ck = await crypto.subtle.importKey("raw", b(k), "AES-GCM", false, ["decrypt"]);
    D = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({{name: "AES-GCM", iv: raw.slice(0, 12)}}, ck, raw.slice(12))));
    try {{ localStorage.setItem("gk", k); }} catch (e) {{}}
    if (location.hash) history.replaceState(null, "", location.pathname);
  }} catch (e) {{ document.getElementById("locked").hidden = false; return; }}
  document.getElementById("app").hidden = false;
  main(D);
}})();
function main(D) {{
const now = new Date(new Date().toLocaleString("en-US", {{timeZone: "Europe/Oslo"}}));
const ymd = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
const dayNo = Math.round((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.parse(D.start + "T00:00:00Z")) / 864e5);
const esc = s => s.replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}})[c]);
const NO = D.order_old.length, mod = (a, n) => ((a % n) + n) % n;
// rotations: before the first epoch the old 3+6-a-day one of 23 groups; from each epoch's day a rotation of that many groups
const EP = D.epochs.map(e => ({{E: Math.round((Date.parse(e.date + "T00:00:00Z") - Date.parse(D.start + "T00:00:00Z")) / 864e5), order: e.order, N: e.order.length}}));
const epOf = day => {{ let r = -1; EP.forEach((e, i) => {{ if (day >= e.E) r = i; }}); return r; }};
function ticks() {{ try {{ return JSON.parse(localStorage.getItem("fbg2") || "{{}}"); }} catch (e) {{ return {{}}; }} }}
function tick(k, on) {{ try {{ const t = ticks(); on ? t[k] = Date.now() : delete t[k]; localStorage.setItem("fbg2", JSON.stringify(t)); }} catch (e) {{}} }}
// owner 2026-11-18 "it used to show 3 posts in morning and 3 in evening": every REAL day shows the next groups IN LINE
// (whichever rotation day they belong to) — First 3, then Second 3 six hours after the 3rd post, 6 a day at most
// (owner 2026-11-17: not too many at once). Posting ahead (16 Nov) had made the dated lists run days ahead, so a new
// morning showed one new card next to an old, finished list — the line never does. A group tapped "Still pending" is
// skipped and the next one in line moves up (replaces the "extras"); a missed day just comes back first.
const DAILY_MAX = 6;
function handledToday() {{   // cards ticked today by the real clock, oldest first: {{d, name, at, pend}}
  const t = ticks(), p = pends(), d0 = new Date(); d0.setHours(0, 0, 0, 0);
  return Object.entries(t).filter(([k, v]) => /^-?\\d+-/.test(k) && typeof v === "number" && v > d0.getTime())
    .map(([k, v]) => {{ const d = parseInt(k, 10), name = k.slice(String(d).length + 1); return {{d, name, at: v, pend: pendOn(p[name], d)}}; }})
    .sort((a, b) => a.at - b.at);
}}
function nextInLine(n, skip) {{   // the next n open groups in rotation order, one card per group
  const t = ticks(), out = [], seen = new Set(skip);
  for (let d = Math.max(0, dayNo - 3); d < dayNo + 60 && out.length < n; d++)
    slots(d).forEach((g, i) => {{
      if (out.length >= n || g.left || offToday(g, d) || t[d + "-" + g.name] || seen.has(g.name) || waiting(g.name)) return;
      seen.add(g.name); out.push({{name: g.name, d, i}});
    }});
  return out;
}}
// owner 2026-11-18 "so many pending posts for those groups": a group tapped "Still pending" waits OUT of the line until
// its 3 weeks are up (no re-check every few days); then it comes back once — still pending → the 3-week pause (14 Nov plan)
const waiting = name => {{ const p = pends()[name], st = stageOf(p); return (st === 1 || st === 3) && p.date < ymd(now) && ymd(now) < plus(p.since || p.date, WAIT); }};
function today() {{
  const box = document.getElementById("today"); box.innerHTML = "";
  const h = handledToday(), names = h.map(x => x.name); let num = 0, posts = 0;
  const show = x => {{ const g = D.groups.find(y => y.name === x.name); if (!g) return;
    const i = x.i !== undefined ? x.i : Math.max(0, slots(x.d).findIndex(y => y.name === x.name));
    const c = card(Object.assign({{}}, g), i, x.d, 0), s = c.querySelector(".num"); if (s) s.textContent = ++num; box.appendChild(c); }};
  const lock = msg => box.insertAdjacentHTML("beforeend", `<div class="card locked"><p class="none">${{msg}}</p></div>`);
  const morning = [], evening = [], skipped = h.filter(x => x.pend);
  const tail = () => {{ if (!skipped.length) return;   // today's "Still pending" taps: one small list at the end, no numbers
    const nW = Object.values(pends()).filter(q => [1, 3].includes(stageOf(q)) && ymd(now) < plus(q.since || q.date, WAIT)).length, det = document.createElement("details");
    det.innerHTML = `<summary class="meta">Skipped today — post still pending (${{skipped.length}}) · ${{nW}} groups wait for an admin; each comes back by itself when its 3 weeks are up</summary>`;
    skipped.forEach(x => {{ const g = D.groups.find(y => y.name === x.name); if (g) det.appendChild(card(Object.assign({{}}, g), Math.max(0, slots(x.d).findIndex(y => y.name === x.name)), x.d, 0)); }});
    box.appendChild(det); }};
  h.filter(x => !x.pend).forEach(x => {{ if (posts < 3) {{ morning.push(x); posts++; }} else evening.push(x); }});
  box.insertAdjacentHTML("beforeend", "<h3>First 3</h3>");
  morning.forEach(show);
  if (posts < 3) {{ nextInLine(3 - posts, names).forEach(show);
    box.insertAdjacentHTML("beforeend", "<h3>Second 3 — 6 h after the first</h3>"); lock("Opens 6 hours after your 3rd post of the first 3."); tail(); return; }}
  box.insertAdjacentHTML("beforeend", "<h3>Second 3 — 6 h after the first</h3>");
  evening.forEach(show);
  const done = h.filter(x => !x.pend).length, opens = h.filter(x => !x.pend)[2].at + GAP;
  if (done >= DAILY_MAX) {{ box.insertAdjacentHTML("beforeend", `<p class="none">Done for today ✓ — ${{done}} posts. The next groups open tomorrow morning.</p>`); tail(); return; }}
  if (Date.now() < opens) {{ lock(`Opens in ${{span2(opens - Date.now())}} (at ${{new Date(opens).toLocaleTimeString("en-GB", {{hour: "2-digit", minute: "2-digit"}})}}) — 6 hours after your first 3.`); tail(); return; }}
  nextInLine(DAILY_MAX - done, names).forEach(show); tail();
}}
// groups whose last post still waits for admin approval (owner 2026-11-06): {{name: {{day, date, n}}}} — n = rounds in a row
function pends() {{ try {{ return JSON.parse(localStorage.getItem("fbgp") || "{{}}"); }} catch (e) {{ return {{}}; }} }}
// owner 2026-11-14 — a group whose posts stay pending: 3 weeks pending → 3 weeks paused → post anyway (a fresh post for
// the admin) → 3 weeks pending → 3 weeks paused → one last check: still pending → leave it for good (and never re-join).
// fbgp[name] = {{day, date (last tap), n, since (pending since), stage, until (end of a pause), posted (the fresh post)}}
// stage 1 waiting · 2 paused · 3 waiting after the fresh post · 4 second pause · 5 dropped (replaces the 9 Nov
// "3 rounds after 15 Jan" rule)
const dateOf = day => {{ const d = new Date(Date.parse(D.start + "T00:00:00Z") + day * 864e5); return d.toISOString().slice(0, 10); }};
const paused = (g, day) => !!(g.pause && dateOf(day) < g.pause);
const WAIT = 21, plus = (ds, n) => {{ const d = new Date(ds + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }};
const stageOf = p => p ? p.stage || 1 : 0;
const pendOn = (p, day) => !!(p && p.day === day && !p.posted);   // tapped Still pending on that day's card
const pPaused = (name, day) => {{ const p = pends()[name]; return !!(p && p.until && p.day < day && dateOf(day) < p.until); }};
const dead = name => stageOf(pends()[name]) >= 5;
const postDate = name => {{ const ds = Object.keys(sentLog()).filter(k => k.endsWith("-" + name)).map(k => parseInt(k, 10)); return ds.length ? dateOf(Math.max(...ds)) : null; }};
const offToday = (g, day) => g.left || g.dropped || paused(g, day) || pPaused(g.name, day) || (dead(g.name) && pends()[g.name].day < day);
function setPend(name, v) {{ try {{ const p = pends(); v ? p[name] = v : delete p[name]; localStorage.setItem("fbgp", JSON.stringify(p)); }} catch (e) {{}} }}
// which video each group got (owner 2026-11-07: "that group has not got the x03"): {{"day-name": video index}}. A group
// skipped as pending gets the video it missed next time and never jumps one; on-time groups follow the round.
function sentLog() {{ try {{ return JSON.parse(localStorage.getItem("fbgs") || "{{}}"); }} catch (e) {{ return {{}}; }} }}
function logSent(k, idx) {{ try {{ const s = sentLog(); idx === null ? delete s[k] : s[k] = idx; localStorage.setItem("fbgs", JSON.stringify(s)); }} catch (e) {{}} }}
const oldRound = (day, k) => Math.max(Math.floor((first(day) + k + 3) / NO), 0);
const BASE = {{}};   // a group's video at its first turn in rotation `ep` = the one after its last turn before it
function base(ep, name) {{
  const key = ep + "|" + name; if (key in BASE) return BASE[key];
  let v = (D.groups.find(g => g.name === name) || {{}}).start || 0;   // never had a turn: the first video, or "start" if posted early by hand
  for (let d = EP[ep].E - 1; d >= 0; d--) {{ const k = slots(d).findIndex(x => x.name === name); if (k >= 0) {{ v = roundOf(d, k) + 1; break; }} }}
  return BASE[key] = v;
}}
const roundOf = (day, k) => {{ const ep = epOf(day);
  return ep < 0 ? oldRound(day, k) : base(ep, slots(day)[k].name) + Math.floor((6 * (day - EP[ep].E) + k) / EP[ep].N); }};
function videoIdx(g, day, i, n) {{
  const round = roundOf(day, i), s = sentLog(), mine = Object.keys(s).filter(k => k.endsWith("-" + g.name)).map(k => s[k]);
  let idx = round;
  if (mine.length) idx = Math.min(Math.max(...mine) + 1, round);
  else {{ const pr = pends()[g.name];                                   // skipped before this log existed: the round it missed
    if (pr && pr.day < day) {{ const k = slots(pr.day).findIndex(x => x.name === g.name); if (k >= 0) idx = roundOf(pr.day, k); }} }}
  return Math.max(0, Math.min(idx, n - 1));
}}
// the evening 3 open 6 h after the LAST of the morning 3 was ticked (owner 2026-11-02)
const GAP = 6 * 3600e3;
function eveningOpensAt(day) {{
  const t = ticks(), times = slots(day).slice(0, 3).map(g => t[day + "-" + g.name]);
  if (slots(day).slice(0, 3).some((g, k) => !times[k] && !offToday(g, day))) return null;                                   // morning not finished yet
  return Math.max(0, ...times.filter(Boolean).map(x => x === 1 ? 0 : x)) + GAP;               // 1 = ticked before this rule: open now
}}
// 3 a day until 2 Nov, 5 a day from 3 Nov (owner 2026-11-02) — the rotation continues where it was
const per = day => day < 1 ? 3 : 6;   // 3 + 3: a morning and an evening session ~6 h apart (owner 2026-11-02)
const first = day => day < 1 ? 3 * day : 3 + 6 * (day - 1);
function slots(day) {{ const ep = epOf(day); return Array.from({{length: per(day)}}, (_, k) => ep < 0 ? D.groups[D.order_old[mod(first(day) + k, NO)]]
                                                                 : D.groups[EP[ep].order[mod(6 * (day - EP[ep].E) + k, EP[ep].N)]]); }}
// a dropped group (no posting allowed) counts as done, so its session can still finish and it shows as a slim note
const isDone = (t, day, g) => g.dropped || !!t[day + "-" + g.name];
function card(g, i, day, enIdx) {{
  const key = day + "-" + g.name, done = !!ticks()[key], pr = pends()[g.name], pendNow = pendOn(pr, day);
  const pendOld = pr && pr.day < day ? pr : null, st = stageOf(pendOld), since = pendOld && (pendOld.since || postDate(g.name) || plus(pendOld.date, -8 * ((pendOld.n || 1) - 1)));
  let body;
  // the round this card belongs to (round 0 = 31 Oct–4 Nov, the first one the owner posted): the same video for all groups
  let shown = 0;   // the video index this card shows (logged when ticked Posted)
  if (g.code === "en" || g.share) {{   // share mode: a language group that only lets members share → the English Reel
    shown = videoIdx(g, day, i, D.en.length); const r = D.en.length ? D.en[shown] : null, txt = r && (g.say ? r.local[g.say] : g.share ? r.local[g.code] : r.text);
    body = r ? `<div class="btns"><a class="btn" href="${{r.url}}" target="_blank" rel="noopener">Open the Reel</a>${{g.share ? ` <span class="file">Share the English Reel (this group allows no uploads)</span>` : ""}}${{g.personal ? ` <span class="file"><b>Share from your personal profile</b> (the group declines new accounts)</span>` : ""}}
</div><pre>${{esc(txt)}}</pre><button class="copy">Copy text</button>` : `<p class="none">No English Reel on the page yet.</p>`;
    g._text = txt;
  }} else {{
    const fs = D.files[g.code] || []; shown = videoIdx(g, day, i, fs.length); const f = fs[shown];
    body = f ? `<div class="btns"><span class="file">Upload: <b>${{esc(f.file)}}</b> <span class="meta">(${{esc(f.title)}})</span></span></div><pre>${{esc(f.text)}}</pre><button class="copy">Copy text</button>`
             : `<p class="none">No ${{g.lang}} version yet: skip this one.</p>`;
    g._text = f && f.text;
  }}
  const c = document.createElement("div"); c.className = "card" + (done ? " done" : "");
  c.innerHTML = `<div class="top"><button class="name">Copy name</button>
    ${{g.url ? `<a class="g" href="${{g.url}}" target="_blank" rel="noopener">${{esc(g.name)}}</a>` : `<span class="g">${{esc(g.name)}}</span>`}}
    <span class="right"><button class="pend${{pendNow ? " on" : ""}}" type="button">${{pendNow ? (dead(g.name) ? "Pending — leave it" : "Pending — skipped") : st === 4 ? "Still pending → leave" : st === 2 ? "Can't post — still pending" : "Still pending"}}</button><label class="tick"><input type="checkbox" ${{done && !pendNow ? "checked" : ""}}> Posted</label><span class="num">${{day === dayNo || day === dayNo - 1 ? i + 1 : "+"}}</span></span></div>` +
    (pendOld ? `<p class="note">${{st === 2 ? `Paused 3 weeks because your post stayed pending. Post this one anyway, even if Facebook says a post is pending — the admin gets a fresh one to approve. Then tick Posted. Facebook won't let you post (a post is still pending)? Tap "Can't post — still pending": the group is skipped today and its second 3-week wait starts now.`
      : st === 4 ? `Last check (pending, paused twice): open the group. Did the admin publish one of your posts? Yes → post this one and tick Posted. Still pending → tap "Still pending → leave": the group goes on the leave list for good.`
      : pendOld.posted ? `You posted here anyway on ${{pendOld.date}}. Open the group first: if Facebook says a post is pending, tap Still pending.`
      : `Your last post here is still waiting for approval (pending since ${{since}}, ${{(d => d < 14 ? d + " days" : Math.floor(d / 7) + " weeks")(Math.round((Date.parse(ymd(now)) - Date.parse(since)) / 864e5))}}). Open the group first: if Facebook says a post is pending, tap Still pending.${{st === 3 ? " After 3 weeks it pauses once more, then one last check." : " After 3 weeks the group pauses for 3 weeks, then you post again anyway."}}`}}</p>` : "") +
    body.replace('<div class="btns">', `<div class="btns">`).replace("</div><pre>", `<span class="meta">${{g.members}} members <span class="lang ${{g.code}}">${{g.lang}}</span></span></div><div class="box"><pre>`).replace('<button class="copy">Copy text</button>', '<button class="copy">Copy text</button></div>');
  const b = c.querySelector("button.copy"), text = g._text;
  c.querySelector("button.name").onclick = e => navigator.clipboard.writeText(g.name.replace(/ \\(.*\\)$/, "")).then(() => {{ e.target.textContent = "Copied ✓"; setTimeout(() => e.target.textContent = "Copy name", 1500); }});
  if (b) b.onclick = () => navigator.clipboard.writeText(text).then(() => {{ b.textContent = "Copied ✓"; setTimeout(() => b.textContent = "Copy text", 1500); }});
  c.querySelector("input").onchange = e => {{ tick(key, e.target.checked); logSent(key, e.target.checked ? shown : null); setPend(g.name, !e.target.checked ? pendOld : st === 2 ? {{day, date: ymd(now), n: 0, stage: 3, since: ymd(now), posted: true}} : null); c.classList.toggle("done", e.target.checked); render(); }};
  if (c.querySelector("button.pend")) c.querySelector("button.pend").onclick = () => {{
    if (pendNow) {{ setPend(g.name, pr.prev || null); tick(key, false); }}               // tapped by mistake: undo (back to the record before the tap)
    else {{ const today = ymd(now), v = {{day, date: today, n: (pendOld ? pendOld.n : 0) + 1, stage: st || 1, since: since || postDate(g.name) || today, prev: pendOld ? Object.assign({{}}, pendOld, {{prev: undefined}}) : null}};
      if (st === 4) v.stage = 5;                                                       // the last check: leave for good
      else if (st === 2) {{ v.stage = 3; v.since = today; }}   // owner 2026-11-27: "post anyway" impossible (Facebook blocks a 2nd pending post) → the second 3-week wait starts now, as if posted
      else if ((v.stage === 1 || v.stage === 3) && today >= plus(v.since, WAIT)) {{ v.stage++; v.until = plus(today, WAIT); }}   // 3 weeks pending → 3 weeks paused
      setPend(g.name, v); tick(key, true); }}   // counts as done, so the session can finish
    render();
  }};
  return c;
}}
const span2 = ms => {{ const m = Math.max(1, Math.round(ms / 60000)), h = Math.floor(m / 60); return h ? `${{h}} h ${{m % 60}} min` : `${{m}} min`; }};
function fill(id, day, lockEvening) {{
  const box = document.getElementById(id); box.innerHTML = ""; let en = 0;
  const opens = eveningOpensAt(day), t = ticks();
  slots(day).forEach((g, i) => {{
    if (per(day) > 3 && i % 3 === 0) box.insertAdjacentHTML("beforeend", `<h3>${{i ? "Second 3 — 6 h after the first" : "First 3"}}</h3>`);
    const isEn = g.code === "en", idx = isEn ? en++ : 0;
    if (g.left) return;   // owner 2026-11-10: groups he has left disappear from the page (their slot still gets an extra)
    if (offToday(g, day)) {{ box.insertAdjacentHTML("beforeend", `<div class="card done"><span class="g">${{esc(g.name)}}</span> <span class="meta">— skipped: ${{g.dropped ? "no posting allowed" : paused(g, day) ? "paused until " + g.pause + " (declines new accounts)" : pPaused(g.name, day) ? "paused until " + pends()[g.name].until + " (posts stay pending)" : "dropped (pending twice, 12 weeks) — leave it"}}</span></div>`); return; }}
    if (lockEvening && i >= 3 && !t[day + "-" + g.name] && (opens === null || Date.now() < opens)) {{
      if (!box.querySelector(".locked")) box.insertAdjacentHTML("beforeend", `<div class="card locked"><p class="none">${{opens === null
        ? "Opens 6 hours after you tick the 3rd group of the first 3."
        : `Opens in ${{span2(opens - Date.now())}} (at ${{new Date(opens).toLocaleTimeString("en-GB", {{hour: "2-digit", minute: "2-digit"}})}}) — 6 hours after your first 3.`}}</p></div>`);
      return;
    }}
    box.appendChild(card(Object.assign({{}}, g), i, day, idx));
  }});
}}
// the YouTube Post on carousel days (Sundays since 2026-11-26; owner 2026-11-04): the same pictures + text as the Instagram carousel,
// which Instagram and the Facebook Page get automatically at 19:00. Yesterday's stays until it's ticked.
function ytCard() {{
  const today = ymd(now), yd = new Date(now); yd.setDate(yd.getDate() - 1);
  const p = (D.yt || []).find(p => p.date === today) || (D.yt || []).find(p => p.date === ymd(yd) && !ticks()["yt-" + p.date]);
  if (!p) return null;
  const key = "yt-" + p.date, done = !!ticks()[key], wrap = document.createElement("div");
  wrap.innerHTML = `<h3>Post${{p.date === today ? "" : " (yesterday's)"}}</h3><div class="card${{done ? " done" : ""}}"><div class="top">
    <span class="g">${{esc(p.title)}}</span><span class="right"><label class="tick"><input type="checkbox" ${{done ? "checked" : ""}}> Posted</label></span></div>
    <div class="btns"><a class="btn" href="https://www.youtube.com/@2MinArabic/posts" target="_blank" rel="noopener">Open YouTube Posts</a>
    <span class="file">Pictures: <b>Downloads → yt-posts → ${{esc(p.folder)}}</b> (all ${{p.n}})</span></div>
    <div class="box"><pre>${{esc(p.text)}}</pre><button class="copy">Copy text</button></div></div>`;
  const b = wrap.querySelector("button.copy");
  b.onclick = () => navigator.clipboard.writeText(p.text).then(() => {{ b.textContent = "Copied ✓"; setTimeout(() => b.textContent = "Copy text", 1500); }});
  wrap.querySelector("input").onchange = e => {{ tick(key, e.target.checked); wrap.querySelector(".card").classList.toggle("done", e.target.checked); }};
  return wrap;
}}
// Facebook to-dos (owner 2026-11-08: "remind me of those to remove"): dropped groups to leave (tick "Left"), groups to test
function todoCard() {{
  let left = {{}}; try {{ left = JSON.parse(localStorage.getItem("fbgl") || "{{}}"); }} catch (e) {{}}
  const leave = D.groups.filter(g => ((g.dropped && !g.left && !g.todo) || (!g.dropped && dead(g.name))) && !left[g.name]), test = D.groups.filter(g => g.todo);
  const box = document.getElementById("todo"); box.innerHTML = "";
  if (!leave.length && !test.length) return;
  box.innerHTML = `<h3>Facebook to-dos</h3><div class="card">` +
    (leave.length ? `<p class="meta" style="margin:0 0 6px">Leave these groups (no posting allowed, or posts pending through both pauses — never join them again; tell Claude too) — open → Joined ▾ → Leave group:</p>` +
      leave.map(g => `<label class="tick" style="margin:4px 0"><input type="checkbox" data-n="${{esc(g.name)}}"> ${{esc(g.name)}}</label>`).join("") : "") +
    (test.length ? `<p class="meta" style="margin:${{leave.length ? 12 : 0}}px 0 6px">To check, then tell Claude:</p>` +
      test.map(g => `<p style="margin:4px 0"><b>${{esc(g.name)}}</b> — ${{esc(g.todo)}}</p>`).join("") : "") + `</div>`;
  box.querySelectorAll("input").forEach(i => i.onchange = () => {{ try {{ left[i.dataset.n] = Date.now(); localStorage.setItem("fbgl", JSON.stringify(left)); }} catch (e) {{}} todoCard(); }});
}}
// YouTube section: the Post on carousel days, otherwise a quiet line with the next one
function ytSection() {{
  const box = document.getElementById("yt"); box.innerHTML = ""; const y = ytCard();
  if (y) {{ box.appendChild(y); return; }}
  const nx = (D.yt || []).filter(p => p.date > ymd(now)).sort((a, b) => a.date < b.date ? -1 : 1)[0];
  box.innerHTML = `<p class="none">Nothing to do today.${{nx ? " Next YouTube Post: " + new Date(nx.date + "T12:00").toLocaleDateString("en-GB", {{weekday: "short", day: "numeric", month: "short"}}) + "." : ""}}</p>`;
}}
// Instagram section (owner 2026-11-10): everything posts by itself; a card only when a queue Claude fills runs low
function igSection() {{
  const box = document.getElementById("ig"), q = D.q || {{}}, t = q.trial, c = q.carousel; box.innerHTML = "";
  const day = d => new Date(d + "T12:00").toLocaleDateString("en-GB", {{weekday: "short", day: "numeric", month: "short"}});
  const low = [];
  if (t && t.left <= 5) low.push(`<p style="margin:4px 0"><b>Language trials: ${{t.left ? t.left + " left — the last one " + day(t.last) : "the queue is empty"}}.</b> Tell Claude <b>"fill the trials"</b>.</p>`);
  if (c && c.left <= 2) low.push(`<p style="margin:4px 0"><b>Carousels: ${{c.left ? c.left + " left" : "the queue is empty"}}.</b> Tell Claude <b>"make the next carousels"</b>.</p>`);
  if (low.length) box.innerHTML = `<div class="card">${{low.join("")}}</div>`;
  else box.innerHTML = `<p class="none">Nothing to do — posting by itself.${{t ? " Trials: " + t.left + " queued (to " + day(t.last) + ")." : ""}}${{c ? " Carousels: " + c.left + " queued." : ""}}</p>`;
}}
// owner 2026-12-01: groups + YouTube Posts + carousels stopped — no cards, just say so (D.stopped = the date)
function stoppedView() {{
  document.getElementById("todo").innerHTML = `<p class="none">Facebook groups: stopped on 1 Dec 2026 — nothing to do by hand. The Page posts by itself.</p>`;
  const td = document.getElementById("today"); td.innerHTML = ""; if (td.previousElementSibling) td.previousElementSibling.hidden = true;
  const al = document.getElementById("all"); if (al && al.closest("details")) al.closest("details").hidden = true;
  const tp = document.querySelector(".tips"); if (tp) tp.style.display = "none";   // the .tips flex rule beats [hidden]
  document.getElementById("yt").innerHTML = `<p class="none">YouTube Posts: stopped on 1 Dec 2026 — nothing to do.</p>`;
}}
function render() {{ if (D.stopped) {{ stoppedView(); igSection(); return; }} todoCard(); if (document.getElementById("all").innerHTML) allTable(); today(); ytSection(); igSection(); }}
// footer: last update + countdown to the next one (site-latest.yml runs hourly at :25, 05–20 UTC)
const UPD = Array.from({{length: 16}}, (_, k) => 5 + k).map(h => h);  // checks at :05 (laptop) and :25 (GitHub)
function footer() {{
  const f = document.getElementById("foot"), built = new Date(f.dataset.built), t = new Date();
  let next = null;
  for (let d = 0; d < 2 && !next; d++) for (const h of UPD) {{
    const c = new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth(), t.getUTCDate() + d, h, 25));
    if (c > t) {{ next = c; break; }}
  }}
  // owner 2026-11-04: three short lines — "updated: 1:56h ago (4.nov)" / "next hourly check in 22min" / "auto-refreshing page"
  const span = ms => {{ const m = Math.round(Math.abs(ms) / 60000), h = Math.floor(m / 60);
    return h ? `${{h}}:${{String(m % 60).padStart(2, "0")}}h` : `${{m}}min`; }};
  const at = d => d.toLocaleDateString("en-GB", {{timeZone: "Europe/Oslo", day: "numeric"}}) + "."
    + d.toLocaleDateString("en-GB", {{timeZone: "Europe/Oslo", month: "short"}}).toLowerCase();
  f.innerHTML = `updated: ${{span(t - built)}} ago (${{at(built)}})<br>next hourly check in ${{span(next - t)}}<br>auto-refreshing page`;
}}
footer(); setInterval(footer, 60000);
// self-refresh (owner 2026-11-03): every 5 min, only while the page is on screen — the content changes at most hourly
// and GitHub Pages caches it 10 min, so faster gains nothing. A tiny conditional request (304 when unchanged); the
// page reloads only when the content fingerprint changed or the Oslo day turned over. Ticks live in localStorage.
let lastCheck = Date.now();
async function refresh() {{
  if (document.visibilityState !== "visible" || Date.now() - lastCheck < 60000) return;
  lastCheck = Date.now();
  const day = ymd(new Date(new Date().toLocaleString("en-US", {{timeZone: "Europe/Oslo"}})));
  if (day !== ymd(now)) return location.reload();
  try {{
    const r = await fetch(location.pathname, {{cache: "no-cache"}});
    const m = r.ok && (await r.text()).match(/data-fp="([^"]*)"/);
    if (m && m[1] !== document.getElementById("foot").dataset.fp) location.reload();
  }} catch (e) {{}}   // offline: try again next time
}}
setInterval(refresh, 5 * 60000);
document.addEventListener("visibilitychange", refresh);   // back to the tab → check at once
document.getElementById("date").textContent = now.toLocaleDateString("en-GB", {{weekday: "long", day: "numeric", month: "long"}});
render(); setInterval(() => {{ if (document.querySelector(".card.locked")) render(); }}, 60000);
// the table also shows each group's next turn and the video it will get (owner 2026-11-07)
function allTable() {{
  const t = ticks();
  const nextTurn = name => {{
    for (let d = dayNo; d < dayNo + 60; d++) {{
      const k = slots(d).findIndex(x => x.name === name);
      if (k >= 0 && !t[d + "-" + name]) return [d, k];   // posted early → its next turn
    }}
    return null;
  }};
  const when = d => {{ const x = new Date(now); x.setDate(x.getDate() + d - dayNo);
    return d === dayNo ? "today" : d === dayNo + 1 ? "tomorrow" : x.toLocaleDateString("en-GB", {{weekday: "short", day: "numeric", month: "short"}}); }};
  document.getElementById("all").innerHTML = "<table><tr><th>#</th><th>Group</th><th>Next video</th></tr>" +
    // owner 2026-11-15: sorted by the next turn (soonest first) — rotation order made row 1 look like "next" though it was 4 days away
    D.order.filter(gi => !D.groups[gi].left).map(gi => {{ const nt = nextTurn(D.groups[gi].name); return [gi, nt ? nt[0] * 10 + nt[1] : 1e9]; }})
      .sort((a, b) => a[1] - b[1]).map(x => x[0]).map((gi, i) => {{
      const g = D.groups[gi]; let next = "—";
      if (g.dropped) next = "dropped";
      else if (g.pause && dateOf(dayNo) < g.pause) next = `paused until ${{g.pause}}`;
      else if (dead(g.name)) next = "dropped — leave it";
      else if (pPaused(g.name, dayNo)) next = `paused until ${{pends()[g.name].until}} (pending)`;
      else {{
        const nt = nextTurn(g.name), list = g.code === "en" || g.share ? D.en : (D.files[g.code] || []);
        if (nt && list.length) {{ const v = list[videoIdx(g, nt[0], nt[1], list.length)];
          next = `<span class="vt" title="${{esc(v.title)}}">${{esc(v.title)}}</span><span class="meta">${{when(nt[0])}}, ${{nt[1] < 3 ? "first 3" : "second 3"}}${{pends()[g.name] ? (stageOf(pends()[g.name]) === 2 ? " · post anyway" : stageOf(pends()[g.name]) === 4 ? " · last check" : " · was pending") : ""}}</span>`; }}
      }}
      return `<tr><td>${{i + 1}}</td><td><span class="lang ${{g.code}}">${{g.lang}}</span> ${{esc(g.name)}}</td><td>${{next}}</td></tr>`;
    }}).join("") + "</table>";
  document.getElementById("allsum").textContent = `All groups (${{D.groups.filter(g => !g.left).length}}), next turn first`;
}}
allTable();
}}
</script></body></html>
"""


REDIRECT = ('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><title>Tasks</title>'
            '<script>location.replace("tasks.html" + location.hash)</script><a href="tasks.html">Tasks</a>\n')


def main():
    if "--show-groups" in sys.argv:
        print(json.dumps(_G, ensure_ascii=False, indent=1)); return
    if "--set-groups" in sys.argv:
        src = pathlib.Path(sys.argv[sys.argv.index("--set-groups") + 1])
        (ROOT / "data" / "fb-groups.enc").write_text(seal(json.dumps(json.loads(src.read_text(encoding="utf-8")), ensure_ascii=False)) + "\n")
        print("data/fb-groups.enc updated"); return
    groups = [{"name": n, "code": l, "lang": LANG[l], "members": m, "kind": k, "url": URLS.get(n, ""), "dropped": n in DROPPED, "start": START_IDX.get(n, 0), "share": n in SHARE, "todo": TODO.get(n, ""), "left": n in LEFT, "fresh": n in FRESH, "pause": PAUSE.get(n, ""), "say": SAY.get(n, ""), "personal": n in PERSONAL} for n, l, m, k in GROUPS]
    out = page(groups, order(), content())
    if "--push" not in sys.argv:
        p = pathlib.Path(tempfile.gettempdir()) / "tasks.html"; p.write_text(out, encoding="utf-8"); print(p); return
    wt = pathlib.Path(tempfile.mkdtemp()) / "gh"
    run = lambda *a, **k: subprocess.run(a, cwd=k.get("cwd", ROOT), check=True, capture_output=True, text=True)
    run("git", "fetch", "-q", "origin", "gh-pages")
    run("git", "worktree", "add", "--detach", str(wt), "origin/gh-pages")
    try:
        f = wt / "tasks.html"
        old = f.read_text(encoding="utf-8") if f.exists() else ""
        if re.search(r'data-fp="([^"]*)"', old) and re.search(r'data-fp="([^"]*)"', old).group(1) == re.search(r'data-fp="([^"]*)"', out).group(1):
            print("no change"); return
        f.write_text(out, encoding="utf-8")
        (wt / "groups.html").write_text(REDIRECT, encoding="utf-8")   # old bookmarks (owner 2026-11-10: renamed to the task page)
        run("git", "add", "tasks.html", "groups.html", cwd=wt)
        run("git", "commit", "-m", "Group posts page", cwd=wt)
        for attempt in range(4):   # another job may push gh-pages at the same moment (25 Nov: rejected) → rebase + retry
            try:
                run("git", "push", "-q", "origin", "HEAD:gh-pages", cwd=wt); break
            except subprocess.CalledProcessError:
                if attempt == 3: raise
                import time; time.sleep(5 + 5 * attempt)
                run("git", "pull", "-q", "--rebase", "origin", "gh-pages", cwd=wt)
        print("pushed")
    finally:
        run("git", "worktree", "remove", "--force", str(wt))


if __name__ == "__main__":
    main()
