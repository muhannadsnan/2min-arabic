#!/usr/bin/env python3
"""Our own YouTube connection (official Google API, the owner's OAuth login; nothing third-party).

Run with the small venv that has the Google libraries:
    Y=~/.local/share/2min-yt/venv/bin/python

    $Y tools/youtube_api.py login                      # once: browser opens → pick the channel → Allow
    $Y tools/youtube_api.py videos                     # every upload: id, date, privacy, views, title
    $Y tools/youtube_api.py stats [--days 28]          # per video: views, watch time, avg % viewed, subs, likes…
    $Y tools/youtube_api.py retention <video-id>       # audience retention curve (for channel-review)
    $Y tools/youtube_api.py search-terms [--days 28]   # what people typed to find us (→ tags)
    $Y tools/youtube_api.py comments [--max 50]        # latest comments (for channel-review)
    $Y tools/youtube_api.py audit                      # every video vs our upload + tag rules (weekly)
    $Y tools/youtube_api.py fill <stem> <video-id> [--publish-at next|2026-10-02T16:00:00+02:00] [--apply]
        # --publish-at next = the day after the channel's latest (scheduled) video, same time of day
    $Y tools/youtube_api.py title <video-id> "New title" [--apply]
    $Y tools/youtube_api.py post-comments              # hourly job: posts the sheet's pinned comment once a video is live
        # fills title, description, tags, category, language, not-for-kids, AI label, thumbnail, captions, playlist
        # from videos/<stem>-upload.md. Without --apply it only prints what it WOULD change.

Secrets live outside the repo in ~/.config/2min-youtube/ (client_secret.json from Google Cloud, token.json after
login) — never commit them. Uploading the video file itself stays manual: YouTube keeps videos uploaded by an
unaudited API project private, so the owner drops the file in Studio and this tool fills in everything else.
"""
import argparse
import datetime as dt
import json
import time
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONF = pathlib.Path.home() / ".config" / "2min-youtube"
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]
EDUCATION = "27"


def creds(channel):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    tok = CONF / f"token-{channel}.json"
    if not tok.exists():
        sys.exit(f"not logged in for '{channel}': run  login --channel {channel}")
    c = Credentials.from_authorized_user_file(str(tok), SCOPES)
    if True:   # always refresh: the saved expiry was sometimes wrong → intermittent 401s mid-batch (2026-10-07)
        from google.auth.exceptions import RefreshError
        try:
            c.refresh(Request())
        except RefreshError:   # Testing-mode apps: Google expires the login after 7 days
            sys.exit(f"login for '{channel}' expired (weekly in Testing mode): run  login --channel {channel}  and "
                     "send the owner the link — brand account '2 Minute Arabic'")
        tok.write_text(c.to_json())
    return c


def yt(channel):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=creds(channel), cache_discovery=False)


def yta(channel):
    from googleapiclient.discovery import build
    return build("youtubeAnalytics", "v2", credentials=creds(channel), cache_discovery=False)


def login(a):
    from google_auth_oauthlib.flow import InstalledAppFlow
    secret = CONF / "client_secret.json"
    if not secret.exists():
        sys.exit(f"put the downloaded OAuth client file at {secret} first")
    c = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0, prompt="consent")
    CONF.mkdir(parents=True, exist_ok=True)
    tok = CONF / f"token-{a.channel}.json"
    tok.write_text(c.to_json())
    tok.chmod(0o600)
    me = yt(a.channel).channels().list(part="snippet,statistics", mine=True).execute(num_retries=3)["items"][0]
    print(f"logged in: {me['snippet']['title']} ({me['id']}) · {me['statistics'].get('subscriberCount')} subscribers")


def my_videos(y):
    ch = y.channels().list(part="contentDetails", mine=True).execute(num_retries=3)["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        r = y.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute(num_retries=3)
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        token = r.get("nextPageToken")
        if not token:
            break
    out = []
    for k in range(0, len(ids), 50):
        out += y.videos().list(part="snippet,status,statistics,contentDetails", id=",".join(ids[k:k + 50])).execute(num_retries=3)["items"]
    return out


def videos(a):
    for v in my_videos(yt(a.channel)):
        s = v["status"]
        when = s.get("publishAt") or v["snippet"]["publishedAt"]
        print(f"{v['id']}  {when[:16]}  {s['privacyStatus']:9}  {v['statistics'].get('viewCount', '0'):>6} views  "
              f"{v['snippet']['title']}")


def span(days):
    end = dt.date.today()
    return str(end - dt.timedelta(days=days)), str(end)


def stats(a):
    start, end = span(a.days)
    metrics = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,comments,shares"
    r = yta(a.channel).reports().query(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics,
                                       dimensions="video", sort="-views", maxResults=50).execute(num_retries=3)
    titles = {v["id"]: v["snippet"]["title"] for v in my_videos(yt(a.channel))}
    cols = [h["name"] for h in r["columnHeaders"]]
    print(f"{start} → {end}\n" + " | ".join(["title"] + cols[1:]))
    for row in r.get("rows", []):
        d = dict(zip(cols, row))
        print(" | ".join([titles.get(d["video"], d["video"])[:60]] + [str(round(d[c], 1)) for c in cols[1:]]))
    if a.json:
        (ROOT / "output" / f"stats-{end}.json").write_text(json.dumps(r, indent=1))


def retention(a):
    start, end = span(365)
    r = yta(a.channel).reports().query(ids="channel==MINE", startDate=start, endDate=end, filters=f"video=={a.video}",
                                       metrics="audienceWatchRatio,relativeRetentionPerformance",
                                       dimensions="elapsedVideoTimeRatio").execute(num_retries=3)
    for t, watch, rel in r.get("rows", []):
        print(f"{t:4.2f}  {watch:5.2f}  {'#' * int(watch * 40):40}  rel {rel:4.2f}")


def search_terms(a):
    start, end = span(a.days)
    r = yta(a.channel).reports().query(ids="channel==MINE", startDate=start, endDate=end, metrics="views",
                                       dimensions="insightTrafficSourceDetail", filters="insightTrafficSourceType==YT_SEARCH",
                                       sort="-views", maxResults=25).execute(num_retries=3)
    for term, views in r.get("rows", []):
        print(f"{views:5}  {term}")


def comments(a):
    y = yt(a.channel)
    cid = y.channels().list(part="id", mine=True).execute(num_retries=3)["items"][0]["id"]
    r = y.commentThreads().list(part="snippet", allThreadsRelatedToChannelId=cid, maxResults=a.max,
                                order="time").execute(num_retries=3)
    for t in r["items"]:
        c = t["snippet"]["topLevelComment"]["snippet"]
        print(f"[{c['publishedAt'][:10]}] {t['snippet']['videoId']} · {c['authorDisplayName']}: {c['textOriginal']}"
              f"  ({t['snippet']['totalReplyCount']} replies)")


REPLIES = pathlib.Path.home() / ".local/share/2min-yt/replies.jsonl"


def channel_about(a):
    """Channel About text in other languages (owner 2026-10-19): tools/channel-about-translations.json → channel
    localizations, one language per call (a refused one doesn't block the rest); title stays "2 Minute Arabic"."""
    from googleapiclient.errors import HttpError
    d = json.loads((ROOT / "tools" / "channel-about-translations.json").read_text(encoding="utf-8"))
    y = yt(a.channel); c = y.channels().list(part="localizations", mine=True).execute(num_retries=3)["items"][0]
    locs = c.get("localizations") or {}; bad = []
    for lang, text in d.items():
        if locs.get(lang, {}).get("description") == text: continue
        try:
            y.channels().update(part="localizations", body={"id": c["id"], "localizations": {
                **locs, lang: {"title": "2 Minute Arabic", "description": text}}}).execute(num_retries=3)
            locs[lang] = {"title": "2 Minute Arabic", "description": text}; print(f"  ✅ {lang}")
        except HttpError as e:
            if "quota" in str(e).lower(): sys.exit("quota used up — the rest tomorrow")
            bad.append(lang); print(f"  ❌ {lang}: {str(e)[-80:]}")
    print(f"channel About: {len(locs)} languages" + (f" · refused: {bad}" if bad else ""))
    if bad: sys.exit(1)


PDF_LINE = "📄 Free PDF: https://muhannadsnan.github.io/2min-arabic/free/"
ABOUT_LONG = "🌍 Learn in your language. Subtitles in 13 languages are being added to every lesson: Hindi, Urdu, Indonesian, Bengali, Turkish, Persian, Malay, French, Russian, German, Somali, Swahili and Spanish. Our most popular lessons also have narration in 11 languages (tap ⚙️ → Audio track). The Arabic is always my own voice."
ABOUT_SHORT = "🌍 Learn in your language: subtitles in 13 languages (Hindi, Urdu, Indonesian, Bengali, Turkish, Persian, Malay, French, Russian, German, Somali, Swahili, Spanish), narration in 11 on our top lessons (⚙️ → Audio track). The Arabic is always my voice."


def channel_pdf_link(a):
    """Put the free-downloads line into the channel's About text, above the closing "🗓 New lesson…" line (owner
    2026-10-20). Only if missing — safe to repeat."""
    y = yt(a.channel); c = y.channels().list(part="brandingSettings", mine=True).execute(num_retries=3)["items"][0]
    ch = c["brandingSettings"]["channel"]; d = ch.get("description", "")
    if "/2min-arabic/free/" in d:
        print("= the About text already has the free-downloads link"); return
    d = d.replace(ABOUT_LONG, ABOUT_SHORT)   # room for the link (the About text was at YouTube's 1000-character limit)
    anchor = "🗓 New lesson every day"
    ch["description"] = d.replace(anchor, PDF_LINE + "\n\n" + anchor, 1) if anchor in d else d.rstrip() + "\n\n" + PDF_LINE
    if len(ch["description"]) > 1000: sys.exit(f"About text would be {len(ch['description'])} > 1000 characters")
    y.channels().update(part="brandingSettings", body={"id": c["id"], "brandingSettings": c["brandingSettings"]}).execute(num_retries=3)
    print("✅ free-downloads link added to the About text")


def pending_comments(a):
    """Comments that still need an answer (owner 2026-10-19, daily reply routine): top-level comments on our videos
    without a reply from the channel and not answered before (replies.jsonl). JSON lines for the reply run."""
    y = yt(a.channel)
    cid = y.channels().list(part="id", mine=True).execute(num_retries=3)["items"][0]["id"]
    done = {json.loads(l).get("parent") for l in REPLIES.read_text().splitlines() if l.strip()} if REPLIES.exists() else set()
    r = y.commentThreads().list(part="snippet,replies", allThreadsRelatedToChannelId=cid, maxResults=100,
                                order="time").execute(num_retries=3)
    titles = {}
    def title(vid):
        if vid not in titles:
            titles[vid] = y.videos().list(part="snippet", id=vid).execute(num_retries=3)["items"][0]["snippet"]["title"]
        return titles[vid]
    for t in r["items"]:
        top = t["snippet"]["topLevelComment"]; c = top["snippet"]; vid = t["snippet"]["videoId"]
        reps = sorted((t.get("replies") or {}).get("comments", []), key=lambda x: x["snippet"]["publishedAt"])
        if t["snippet"].get("totalReplyCount", 0) > len(reps):   # the thread list only carries the first replies
            reps = sorted(y.comments().list(part="snippet", parentId=top["id"], maxResults=100).execute(num_retries=3)["items"],
                          key=lambda x: x["snippet"]["publishedAt"])
        mine = lambda x: x["snippet"].get("authorChannelId", {}).get("value") == cid
        ours = [x for x in reps if mine(x)]
        if c.get("authorChannelId", {}).get("value") == cid:
            continue
        if not ours:
            if top["id"] not in done:
                print(json.dumps({"platform": "youtube", "id": top["id"], "video": title(vid), "author": c["authorDisplayName"],
                                  "text": c["textOriginal"], "date": c["publishedAt"][:10]}, ensure_ascii=False))
            continue
        # follow-ups (owner 2026-10-20): a viewer writing again after our last reply → id "<top>/<follow-up>"
        last = ours[-1]["snippet"]["publishedAt"]
        thread = [{"author": c["authorDisplayName"], "text": c["textOriginal"]}] + \
                 [{"author": x["snippet"]["authorDisplayName"], "text": x["snippet"]["textOriginal"]} for x in reps]
        for x in reps:
            if not mine(x) and x["snippet"]["publishedAt"] > last and x["id"] not in done:
                print(json.dumps({"platform": "youtube", "id": f"{top['id']}/{x['id']}", "video": title(vid),
                                  "author": x["snippet"]["authorDisplayName"], "text": x["snippet"]["textOriginal"],
                                  "date": x["snippet"]["publishedAt"][:10], "followup": True, "thread": thread}, ensure_ascii=False))


def reply(a):
    """Reply as the channel to a top-level comment and log it (replies.jsonl)."""
    y = yt(a.channel)
    top, _, follow = a.parent.partition("/")   # "<top>/<follow-up>" = answering a follow-up in that thread
    r = y.comments().insert(part="snippet", body={"snippet": {"parentId": top, "textOriginal": a.text}}).execute(num_retries=3)
    with REPLIES.open("a") as f:
        f.write(json.dumps({"platform": "youtube", "parent": follow or top, "reply_id": r["id"], "text": a.text,
                            "at": dt.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False) + "\n")
    print(f"✅ replied to {a.parent}: {a.text}")


def seconds(iso):
    """ISO 8601 duration (PT1M4S) → seconds."""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "P")
    d, h, mi, se = (int(x or 0) for x in m.groups()) if m else (0, 0, 0, 0)
    return d * 86400 + h * 3600 + mi * 60 + se


# weekdays with no Shorts (Mon=0 … Sun=6). 10–14 Nov: Thu + Sat off (owner); back to 7 a week from 15 Nov (owner:
# every new Short ≈ 100 views in its first two weeks; Thu + Sat get Shorts built from recordings we already have).
OFF_DAYS = set()
from zoneinfo import ZoneInfo as _ZI
OSLO_TZ = _ZI("Europe/Oslo")


def next_slot(y, exclude=None):
    """The day after the latest scheduled/published video OF THE SAME KIND, at the same time of day (UTC ISO).
    Shorts (≤ 3 min) and long videos (Parts) keep separate daily chains: a Part on 2 Oct must not push the next
    Short to 3 Oct and leave a gap in the Shorts tab (owner, 2026-10-01)."""
    vids = my_videos(y)
    me = next((v for v in vids if v["id"] == exclude), None)
    short = seconds(me["contentDetails"].get("duration")) <= 180 if me else True
    times = []
    for v in vids:
        if v["id"] == exclude or (seconds(v["contentDetails"].get("duration")) <= 180) != short:
            continue
        t = v["status"].get("publishAt") or v["snippet"]["publishedAt"]
        times.append(dt.datetime.fromisoformat(t.replace("Z", "+00:00")))
    last = max(times)
    slot = last + dt.timedelta(days=1)
    now = dt.datetime.now(dt.timezone.utc)
    while slot < now + dt.timedelta(hours=1) or (short and slot.astimezone(OSLO_TZ).weekday() in OFF_DAYS):
        slot += dt.timedelta(days=1)
    return slot.strftime("%Y-%m-%dT%H:%M:%SZ"), last


def title(a):
    y = yt(a.channel)
    v = y.videos().list(part="snippet", id=a.video).execute(num_retries=3)["items"][0]
    snip = {k: v["snippet"][k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage",
                                         "defaultAudioLanguage") if k in v["snippet"]}
    print(f"{v['snippet']['title']}\n→ {a.title}")
    if a.apply:
        snip["title"] = a.title
        y.videos().update(part="snippet", body={"id": a.video, "snippet": snip}).execute(num_retries=3)
        print("✅ title changed")
    else:
        print("dry run — add --apply")


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def post_comments(a):
    """For videos that went public in the last few days: post the sheet's pinned-comment text as the channel (once).
    Pinning itself has no API — the owner taps ⋮ → Pin."""
    y = yt(a.channel)
    me = y.channels().list(part="id", mine=True).execute(num_retries=3)["items"][0]["id"]
    sheets = {}
    for f in (ROOT / "videos").glob("*-upload.md"):
        sh = f.read_text(encoding="utf-8")
        t, c = box(sh, "Title"), box(sh, "Pinned comment")
        if t and c:
            sheets[norm(t)] = (f.name, c.strip(), setting(sh, "Related video"))
    now = dt.datetime.now(dt.timezone.utc)
    for v in my_videos(y):
        if v["status"]["privacyStatus"] != "public":
            continue
        age = now - dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        if age > dt.timedelta(days=a.days):
            continue
        hit = sheets.get(norm(v["snippet"]["title"]))
        if not hit:
            print(f"–  no sheet with this title: {v['snippet']['title']}")
            continue
        threads = y.commentThreads().list(part="snippet", videoId=v["id"], maxResults=100).execute(num_retries=3)["items"]
        if any(t["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == me for t in threads):
            print(f"=  already commented: {v['snippet']['title']}")
            continue
        y.commentThreads().insert(part="snippet", body={"snippet": {"videoId": v["id"], "topLevelComment": {
            "snippet": {"textOriginal": hit[1]}}}}).execute(num_retries=3)
        title = v["snippet"]["title"]
        day = re.search(r"Day \d+|Part \d+|Episode \d+", title)
        name = day.group(0) if day else title.split(" | ")[0][:45]
        # Related video exists only for Shorts — Parts and Episodes (long videos) just get the pin (owner 2026-11-01)
        long_video = bool(re.search(r"\| (Part|Episode) \d+", title))
        rel = re.sub(r"\s*\(only after it.s live\)", "", hit[2] or "the previous day")
        related = "" if long_video else f" and set Related video = {rel}"
        print(f"✅ comment posted on {title} → owner: ⋮ → Pin{related}")
        print(f"NOTIFY {name} is live: pin the comment (⋮ → Pin){related}")


AR = re.compile("[\u0600-\u06ff]")
GENERIC_AR = ("شورتس", "فيرال", "ترند", "اكسبلور")   # generic Arabic reach tags → wrong audience (Arabic speakers)


def clean_playlists(a):
    """Remove "Deleted video" placeholders from every playlist (after a re-upload, owner 2026-11-16). "Private video"
    entries stay: scheduled videos are private until they go out."""
    y = yt(a.channel); n = 0
    for p in y.playlists().list(part="snippet", mine=True, maxResults=50).execute(num_retries=3)["items"]:
        for i in y.playlistItems().list(part="snippet", playlistId=p["id"], maxResults=50).execute(num_retries=3)["items"]:
            if i["snippet"]["title"] == "Deleted video":
                y.playlistItems().delete(id=i["id"]).execute(num_retries=3); n += 1
                print(f"  removed 'Deleted video' from {p['snippet']['title']}")
    print(f"{n} placeholder(s) removed")


def audit(a):
    """Every video on the channel against our upload + tag rules (weekly, in channel-review)."""
    y = yt(a.channel)
    vids = my_videos(y)
    in_pl = {}
    for p in y.playlists().list(part="snippet", mine=True, maxResults=50).execute(num_retries=3)["items"]:
        for i in y.playlistItems().list(part="snippet", playlistId=p["id"], maxResults=50).execute(num_retries=3)["items"]:
            if i["snippet"]["title"] in ("Deleted video", "Private video"):
                print(f"⚠️ placeholder '{i['snippet']['title']}' in playlist {p['snippet']['title']}")
            in_pl.setdefault(i["snippet"]["resourceId"]["videoId"], []).append(p["snippet"]["title"])
    bad = 0
    for v in sorted(vids, key=lambda v: v["status"].get("publishAt") or v["snippet"]["publishedAt"]):
        sn, st = v["snippet"], v["status"]
        tags = sn.get("tags", [])
        ar = [t for t in tags if AR.search(t)]
        caps = [c["snippet"]["language"] for c in y.captions().list(part="snippet", videoId=v["id"]).execute(num_retries=3)["items"]
                if c["snippet"]["trackKind"] == "standard"]
        issues = []
        if "#" in sn["title"]: issues.append("hashtag in title")
        if "____" in sn["description"] or "[playlist link]" in sn["description"] or len(sn["description"]) < 200:
            issues.append("TEMPLATE/empty description (Studio overwrote the fill? re-set it from videos/<stem>-description.txt)")
        if AR.search(sn["title"]): issues.append("Arabic script in title")
        if not 12 <= len(tags) <= 34: issues.append(f"{len(tags)} tags")   # 28 → 34 (2026-10-18): +10 short language tags; YouTube only limits 500 chars
        if len(", ".join(tags)) > 500: issues.append("tags > 500 chars")
        if len(ar) < 5: issues.append(f"only {len(ar)} Arabic tags")
        if not any(AR.search(t) and re.search(r"[A-Za-z]", t) for t in tags): issues.append("no mixed 'X meaning' tag")
        if any(g in t for t in tags for g in GENERIC_AR): issues.append("generic Arabic reach tag")
        if AR.search(sn["description"]) and "\u2067" not in sn["description"]: issues.append("Arabic without direction isolates")
        if re.search("[\U0001F1E6-\U0001F1FF]", sn["description"] + sn["title"]): issues.append("flag emoji (renders outdated flags)")
        if sn.get("defaultLanguage") != "en": issues.append(f"title language {sn.get('defaultLanguage')}")
        if sn["categoryId"] != EDUCATION: issues.append("not Education")
        if st.get("selfDeclaredMadeForKids"): issues.append("made for kids")
        if "en" not in caps: issues.append("no English captions")
        if v["id"] not in in_pl: issues.append("in no playlist")
        bad += bool(issues)
        when = (st.get("publishAt") or sn["publishedAt"])[:10]
        print(f"{'⚠️' if issues else '✅'} {when} {sn['title'][:50]:50} {', '.join(issues) or 'ok'}")
    print(f"\n{len(vids) - bad}/{len(vids)} videos pass")


def captions(a):
    """List a video's caption tracks, or replace its standard English track with a new .srt (--replace FILE)."""
    from googleapiclient.http import MediaFileUpload
    y = yt(a.channel)
    tracks = y.captions().list(part="snippet", videoId=a.video).execute(num_retries=3)["items"]
    for t in tracks:
        print(f"  {t['snippet']['language']:3} {t['snippet']['trackKind']:9} {t['snippet'].get('name', '')!r} {t['id']}")
    if a.replace:
        for t in tracks:   # every non-automatic English track (any name/variant) — otherwise insert hits "captionExists"
            sn = t["snippet"]
            if sn["trackKind"] != "asr" and (sn["language"].lower().startswith("en") or sn.get("name") == "English"):
                y.captions().delete(id=t["id"]).execute(num_retries=3)
                print(f"  - removed old track {sn['language']} {sn.get('name')!r}")
        y.captions().insert(part="snippet", body={"snippet": {"videoId": a.video, "language": "en", "name": "English",
                                                              "isDraft": False}},
                            media_body=MediaFileUpload(a.replace, mimetype="application/octet-stream")).execute(num_retries=3)
        print(f"  ✅ English captions replaced with {a.replace}")


def subtitle(a):
    """Add (or replace) a translated subtitle track: subtitle <video id> <lang> <file.srt> (tools/dub_subs.py makes them)."""
    from googleapiclient.http import MediaFileUpload
    y = yt(a.channel)
    for t in y.captions().list(part="snippet", videoId=a.video).execute(num_retries=3)["items"]:
        if t["snippet"]["trackKind"] == "standard" and t["snippet"]["language"] == YT_LANG.get(a.lang, a.lang):
            y.captions().delete(id=t["id"]).execute(num_retries=3)
    y.captions().insert(part="snippet", body={"snippet": {"videoId": a.video, "language": YT_LANG.get(a.lang, a.lang), "name": "", "isDraft": False}},
                        media_body=MediaFileUpload(a.srt, mimetype="application/octet-stream")).execute(num_retries=3)
    print(f"  ✅ {a.lang} subtitles on {a.video} ({a.srt})")
    stem = next((k for k, v in json.loads((ROOT / "dubs" / "ids.json").read_text()).items() if v == a.video), None)
    rec = json.loads(SUBS_DONE.read_text()) if SUBS_DONE.exists() else []
    if stem and f"{stem}:{a.lang}" not in rec: SUBS_DONE.write_text(json.dumps(rec + [f"{stem}:{a.lang}"], indent=0))


# owner 2026-10-18: 13 languages in priority order (pt, zh dropped); the backlog does each language on all videos first
SUB_LANGS = ["hi", "ur", "id", "bn", "tr", "fa", "ms", "fr", "ru", "de", "so", "sw", "es"]
YT_LANG = {"zh": "zh-Hans"}
SUBS_DONE = pathlib.Path.home() / ".local/share/2min-yt/subs-done.json"   # "stem:lang" already on YouTube


def subtitle_backlog(a):
    """Daily (caption_backlog.sh): upload missing translated subtitle tracks — language by language in SUB_LANGS
    priority, each on every video (most-viewed first), at most --max tracks (400 units each; the rest waits for
    tomorrow). Builds subs-<lang>.srt from dubs/<stem>.json. Uploaded tracks are recorded in SUBS_DONE (no list calls)."""
    import subprocess
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    y = yt(a.channel); ids = json.loads((ROOT / "dubs" / "ids.json").read_text())
    rec = json.loads(SUBS_DONE.read_text()) if SUBS_DONE.exists() else []
    stems = [p.stem for p in (ROOT / "dubs").glob("*.json") if p.stem in ids]
    views = {v["id"]: int(v["statistics"].get("viewCount", 0)) for i in range(0, len(stems), 50) for v in
             y.videos().list(part="statistics", id=",".join(ids[s] for s in stems[i:i + 50])).execute(num_retries=3)["items"]}
    stems.sort(key=lambda s: -views.get(ids[s], 0)); specs = {}; done = 0
    for l in SUB_LANGS:
        for stem in stems:
            spec = specs.setdefault(stem, json.loads((ROOT / "dubs" / f"{stem}.json").read_text(encoding="utf-8")))
            if l not in spec or f"{stem}:{l}" in rec: continue
            if done >= a.max: print(f"stopped at --max {a.max}"); return
            subprocess.run([sys.executable, str(ROOT / "tools" / "dub_subs.py"), f"dubs/{stem}.json", l], cwd=ROOT, check=True, capture_output=True)
            try:
                y.captions().insert(part="snippet", body={"snippet": {"videoId": ids[stem], "language": YT_LANG.get(l, l), "name": "", "isDraft": False}},
                                    media_body=MediaFileUpload(str(ROOT / "output" / stem / f"subs-{l}.srt"), mimetype="application/octet-stream")).execute(num_retries=3)
            except HttpError as e:
                if "quota" in str(e).lower(): print("quota used up — the rest tomorrow"); return
                raise
            rec.append(f"{stem}:{l}"); SUBS_DONE.write_text(json.dumps(rec, indent=0)); done += 1
            print(f"  ✅ {stem} {l}")
    print(f"all translated subtitles are up ({done} added)")


# ---------- fill: upload sheet → video ----------

def box(sheet, heading):
    m = re.search(rf"## {heading}.*?```\n(.*?)\n```", sheet, re.S)
    return m.group(1) if m else None


def setting(sheet, name):
    m = re.search(rf"^\|\s*\**{name}\**\s*\|\s*(.+?)\s*\|\s*$", sheet, re.M | re.I)
    return re.sub(r"\*", "", m.group(1)) if m else ""


def find(stem, suffix):
    hits = sorted((ROOT / "videos").glob(f"{stem}*{suffix}"))
    return hits[0] if hits else None


# owner 2026-10-17: fa ur tr id fr · 2026-10-18: the same 13 languages as the subtitles (priority order)
LOC_LANGS = ["hi", "ur", "id", "bn", "tr", "fa", "ms", "fr", "ru", "de", "so", "sw", "es"]
LOC_NATIVE_CHECK = {"fa", "ur", "bn", "so", "sw"}
# most generic first — removed one by one only when the new tags would not fit in YouTube's 500 characters
LOC_GENERIC = ["shorts", "language learning", "اموزش زبان عربی از صفر", "تعليم عربي للاجانب",
               "تعليم اللغة العربية لغير الناطقين بها", "learn arabic", "arabic for beginners", "learn arabic online",
               "arabic language", "arabic lessons", "تعلم اللغة العربية", "تعلم العربية من الصفر", "arabic phrases",
               "arabic phrases for beginners", "دروس العربية", "arabic vocabulary", "syrian arabic",
               "modern standard arabic", "levantine arabic", "arabic phrases levantine", "استماع لهجات عربية",
               "arabic conversation for beginners"]
# shared search tags of the top languages (owner 2026-10-18: hi ur id bn tr fa ms; ms = "belajar bahasa arab" too)
LOC_TAGS = ["آموزش زبان عربی", "آموزش زبان عربی از صفر", "زبان عربی", "عربی سیکھیں", "arapça öğren",
            "belajar bahasa arab", "apprendre l'arabe", "अरबी सीखें", "আরবি শিখুন", "arabi seekhein"]
# still over 500 after LOC_GENERIC: these language tags go next (covered by a longer tag, or not a top language)
LOC_LAST = ["زبان عربی", "آموزش زبان عربی", "apprendre l'arabe", "محادثة بالعربية",   # + near-duplicates
            "where are you from in arabic language", "countries in arabic language"]


def localize(a):
    """Translated titles + descriptions (videos.update part=snippet,localizations). Dry run unless --apply.
    Text per video in tools/localizations.json: {"<id>": {"name": …, "fa": [title, opener], …}}. Each localized
    description = the opener + the English description's links/hashtags part (from the first ▶️/🔔/🌍 line) unchanged.
    Keeps the English title/description, merges existing localizations (never deletes one), adds the shared tags."""
    data = json.loads((ROOT / "tools" / "localizations.json").read_text(encoding="utf-8"))
    ids = [a.video] if a.video else list(data)
    y = yt(a.channel); results = {}
    for vid in ids:
        if vid not in data:
            sys.exit(f"{vid}: no translations in tools/localizations.json")
        v = y.videos().list(part="snippet,localizations", id=vid).execute(num_retries=3)["items"][0]
        sn, locs = v["snippet"], dict(v.get("localizations") or {})
        lines = sn["description"].split("\n")
        start = next((i for i, l in enumerate(lines) if l.startswith(("▶️", "🔔", "🌍", "#"))), len(lines))
        tail = "\n".join(lines[start:]).strip()
        base = getattr(a, "base_tags", None) or []
        tags = list(sn.get("tags", []))
        tags += [t for t in base if t.lower() not in {x.lower() for x in tags}]
        added = [t for t in LOC_TAGS if t.lower() not in {x.lower() for x in tags}]
        chars = lambda ts: sum(len(t) + (2 if " " in t else 0) for t in ts) + len(ts) - 1
        dropped = []   # owner (2026-10-17): remove the most generic tags, one by one, until all new tags fit
        for g in LOC_GENERIC:
            if chars(tags + added) <= 500:
                break
            hit = next((x for x in tags if x.lower() == g.lower()), None)
            if hit:
                tags.remove(hit); dropped.append(hit)
        for g in LOC_LAST:
            if chars(tags + added) <= 500:
                break
            for lst in (added, tags):
                hit = next((x for x in lst if x.lower() == g.lower()), None)
                if hit:
                    lst.remove(hit); dropped.append(hit)
        new_tags = tags + added
        tag_chars = chars(new_tags)
        if dropped:
            print(f"tags removed (most generic first): {dropped}")
        print(f"\n=== {data[vid]['name']} ({vid}) — {sn['title']}")
        langs = [l for l in LOC_LANGS if l in data[vid]]   # whatever this video has (old entries: 5 languages)
        for lang in langs:
            ttl, opener = data[vid][lang]
            if len(ttl) > 100:
                sys.exit(f"{vid} {lang}: title over 100 characters")
            desc = opener + ("\n\n" + tail if tail else "")
            flag = "  ⚠️ needs native check" if lang in LOC_NATIVE_CHECK else ""
            print(f"[{lang}]{flag}\n  title: {ttl}\n  description:\n    " + desc.replace("\n", "\n    "))
            locs[lang] = {"title": ttl, "description": desc}
        print(f"tags: +{len(added)} → {len(new_tags)} tags, {tag_chars} chars" + ("  ⚠️ over 500" if tag_chars > 500 else ""))
        if not a.apply:
            continue
        if tag_chars > 500:
            results[vid] = "failed (tags over 500 chars)"; continue
        body = {"id": vid, "snippet": {"title": sn["title"], "description": sn["description"], "categoryId": sn["categoryId"],
                                       "tags": new_tags, "defaultLanguage": "en",
                                       "defaultAudioLanguage": sn.get("defaultAudioLanguage", "en")},
                "localizations": locs}
        try:
            y.videos().update(part="snippet,localizations", body=body).execute(num_retries=3)
            for _ in range(6):   # YouTube shows new localizations with a delay (17 Oct: empty right after the update)
                time.sleep(10)
                back = y.videos().list(part="localizations", id=vid).execute()["items"][0].get("localizations", {})
                if all(lang in back for lang in langs):
                    break
            results[vid] = {lang: ("done" if back.get(lang, {}).get("title") == data[vid][lang][0] else "failed") for lang in langs}
        except Exception as e:
            results[vid] = f"failed ({str(e)[:120]})"
    if a.apply:
        print("\nRESULTS"); [print(vid, data[vid]["name"], r) for vid, r in results.items()]
    else:
        print("\ndry run — nothing changed. Add --apply to publish.")


def resolve_video(y, ref):
    """'title:<draft name>' → the id of the upload with that title (a fresh upload is named after its file), so a
    fill can be queued before the id is known (owner 2026-10-18). Anything else is returned as an id."""
    if not ref.startswith("title:"):
        return ref
    norm = lambda t: re.sub(r"^day ?\d+ ", "", re.sub(r"[\s_\-]+", " ", t.strip().lower()))   # YouTube turns "v1-listen-carefully.mp4" into "v1 listen carefully"; a "day34-" hand-over prefix is ignored (29 Nov)
    want = norm(ref[6:])
    up = y.channels().list(part="contentDetails", mine=True).execute(num_retries=3)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = y.playlistItems().list(part="snippet", playlistId=up, maxResults=50).execute(num_retries=3)["items"]
    hit = [i["snippet"]["resourceId"]["videoId"] for i in items if norm(i["snippet"]["title"]) == want]
    if len(hit) != 1:
        sys.exit(f"{ref}: found {len(hit)} uploads with that title")
    return hit[0]


def adopt_localizations(stem, vid):
    """Move a video's 13-language titles from localizations-pending.json (keyed by stem) to localizations.json (by id)."""
    pend_f = ROOT / "tools" / "localizations-pending.json"
    if not pend_f.exists(): return
    pend = json.loads(pend_f.read_text(encoding="utf-8"))
    if stem not in pend: return
    loc_f = ROOT / "tools" / "localizations.json"; loc = json.loads(loc_f.read_text(encoding="utf-8"))
    loc[vid] = pend.pop(stem)
    loc_f.write_text(json.dumps(loc, ensure_ascii=False, indent=1), encoding="utf-8")
    pend_f.write_text(json.dumps(pend, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  13-language titles for {stem} → {vid}")


def fill(a):
    sheet_file = find(a.stem, "-upload.md")
    if not sheet_file:
        sys.exit(f"no upload sheet for {a.stem}")
    sheet = sheet_file.read_text(encoding="utf-8")
    if a.video.startswith("title:"):
        a.video = resolve_video(yt(a.channel), a.video)
        print(f"  {a.stem}: upload found → {a.video}")
    if a.apply:
        adopt_localizations(a.stem, a.video)
        # translated subtitles: the 20:30 job only covers videos listed in dubs/ids.json (Days 21–25 and x07 were
        # missed until 28 Oct) → register every filled video that has its dubs/<stem>.json
        full = sheet_file.name[: -len("-upload.md")]
        ids_f = ROOT / "dubs" / "ids.json"; ids = json.loads(ids_f.read_text())
        if (ROOT / "dubs" / f"{full}.json").exists() and ids.get(full) != a.video:
            ids[full] = a.video; ids_f.write_text(json.dumps(ids, indent=1))
            print(f"  translated subtitles: {full} → {a.video} (dubs/ids.json)")
        elif not (ROOT / "dubs" / f"{full}.json").exists():
            print(f"  ⚠️ no dubs/{full}.json yet → no translated subtitles until it's written")
    desc_file = find(a.stem, "-description.txt")
    title = box(sheet, "Title")
    desc = desc_file.read_text(encoding="utf-8").strip() if desc_file else box(sheet, "Description")
    tags = [t.strip() for t in (box(sheet, "Tags") or "").split(",") if t.strip()]
    ai = setting(sheet, "AI use").lower().startswith("yes")
    playlist = setting(sheet, "Playlist")
    files = dict(re.findall(r"\*\*(Thumbnail|File to upload):\*\*[^`]*`([^`]+)`", sheet))
    thumb = ROOT / files["Thumbnail"] if "Thumbnail" in files else None
    srt = next(iter(re.findall(r"`(output/[^`]+captions-upload\.srt)`", sheet)), None)

    y = yt(a.channel)
    v = y.videos().list(part="snippet,status", id=a.video).execute(num_retries=3)["items"]
    if not v:
        sys.exit(f"video {a.video} not found on this channel")
    v = v[0]
    snip = dict(v["snippet"], title=title, description=desc, tags=tags, categoryId=EDUCATION,
                defaultLanguage="en", defaultAudioLanguage="en")
    snip.pop("thumbnails", None), snip.pop("localized", None)
    status = {k: v["status"][k] for k in ("privacyStatus", "embeddable", "license", "publicStatsViewable")
              if k in v["status"]}
    status.update(selfDeclaredMadeForKids=False, containsSyntheticMedia=ai, embeddable=True)
    if a.publish_at == "next":   # the day after the latest video, same time of day
        a.publish_at, last = next_slot(y, exclude=a.video)
        print(f"  latest video goes out {last:%Y-%m-%d %H:%M} UTC → this one {a.publish_at}")
    if a.publish_at and not a.publish_at.endswith("Z") and "+" not in a.publish_at[10:]:
        # Oslo wall-clock time ("2026-10-26 17:00"): converted here, so summer/winter time can't shift it
        # (2026-10-16: v02 was given 15:00Z = 16:00 Oslo on the day the clocks changed)
        import datetime as _dt
        from zoneinfo import ZoneInfo
        local = _dt.datetime.fromisoformat(a.publish_at.replace("T", " ")).replace(tzinfo=ZoneInfo("Europe/Oslo"))
        a.publish_at = local.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print(f"  Oslo {local:%Y-%m-%d %H:%M} = {a.publish_at}")
    if a.publish_at and dt.datetime.strptime(a.publish_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc) <= dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=2):
        # the time has passed (e.g. a queued fill ran late after the laptop slept): publish now instead of failing
        print(f"  ⚠️ {a.publish_at} has passed — publishing now"); a.publish_at = None
        status.pop("publishAt", None); status.update(privacyStatus="public")
    if a.publish_at:
        status.update(privacyStatus="private", publishAt=a.publish_at)

    print(f"{sheet_file.name} → {a.video} ({v['snippet']['title']})")
    print(f"  title: {title}\n  description: {len(desc)} chars · tags: {len(tags)} · category Education · English")
    print(f"  not made for kids · AI label: {'Yes' if ai else 'No'}"
          + (f" · scheduled {a.publish_at}" if a.publish_at else f" · stays {status['privacyStatus']}"))
    print(f"  thumbnail: {thumb.name if thumb and thumb.exists() else '—'} · captions: {srt or '—'} · playlist: {playlist or '—'}")
    if not a.apply:
        print("dry run — add --apply to write it")
        return
    from googleapiclient.http import MediaFileUpload
    y.videos().update(part="snippet,status", body={"id": a.video, "snippet": snip, "status": status}).execute(num_retries=3)
    print("  ✅ details + settings")
    if thumb and thumb.exists():
        y.thumbnails().set(videoId=a.video, media_body=MediaFileUpload(str(thumb))).execute(num_retries=3)
        print("  ✅ thumbnail")
    if srt and (ROOT / srt).exists():
        existing = y.captions().list(part="snippet", videoId=a.video).execute(num_retries=3)["items"]
        if not any(c["snippet"]["language"] == "en" and c["snippet"]["trackKind"] == "standard" for c in existing):
            y.captions().insert(part="snippet", body={"snippet": {"videoId": a.video, "language": "en",
                                                                  "name": "English", "isDraft": False}},
                                media_body=MediaFileUpload(str(ROOT / srt), mimetype="application/octet-stream")).execute(num_retries=3)
            print("  ✅ English captions")
        else:
            print("  = English captions already there")
    elif "Short Short · Upload sheet" in sheet:   # owner 2026-12-01: short Shorts = light fill, captions are burned in
        print("  – no caption track (short Short: burned-in captions; saves 450 quota units)")
    else:   # 2026-11-17 (x10): the sheet's srt didn't exist and the fill skipped the captions without a word
        print(f"  ⚠️ NO English captions uploaded: {srt or 'no srt in the sheet'} not found — run tools/upload_captions.py first")
    # several playlists: "30 Days to Your First Arabic Conversation + Full Arabic Lessons for Beginners" (owner 2026-11-15:
    # every long video also goes into Full Arabic Lessons for Beginners)
    names = [re.sub(r"\s*\(.*?\)\s*$", "", p.strip("* ")).strip() for p in re.split(r"\s\+\s|;", playlist)] if playlist else []
    pls = y.playlists().list(part="snippet", mine=True, maxResults=50).execute(num_retries=3)["items"] if names else []
    for name in names:
        pl = next((p for p in pls if p["snippet"]["title"].lower() == name.lower()), None)
        if pl is None:
            print(f"  ⚠️ playlist '{name}' not found — create it in Studio once, then re-run")
        else:
            inside = y.playlistItems().list(part="contentDetails", playlistId=pl["id"], maxResults=50).execute(num_retries=3)["items"]
            if a.video not in {i["contentDetails"]["videoId"] for i in inside}:
                y.playlistItems().insert(part="snippet", body={"snippet": {
                    "playlistId": pl["id"], "resourceId": {"kind": "youtube#video", "videoId": a.video}}}).execute(num_retries=3)
                print(f"  ✅ added to playlist '{name}'")
            else:
                print(f"  = already in playlist '{name}'")
    # priorities 1+2 (owner 2026-10-18): 13-language titles/descriptions + top-language tags, in the same go
    if a.video in json.loads((ROOT / "tools" / "localizations.json").read_text(encoding="utf-8")):
        # pass the sheet tags: a read right after the update can still return the old (tag-less) snippet, and
        # localize would then write back only its 10 language tags (Day 21, 2026-10-23: all 22 tags lost)
        localize(argparse.Namespace(video=a.video, apply=True, channel=a.channel, base_tags=tags))
    else:
        print("  ⚠️ no translated titles yet: add this video to tools/localizations.json (13 languages), then run localize")
    # the Instagram refill finds Shorts only by this line (upload-handover); a queued fill writes it itself (29 Nov)
    sheet_now = sheet_file.read_text(encoding="utf-8")
    if "Uploaded + filled by Claude" not in sheet_now:
        lines = sheet_now.split("\n")
        k = next((i for i, l in enumerate(lines) if l.startswith("**Thumbnail:**")), 3)
        lines.insert(k + 1, f"> ✅ **Uploaded + filled by Claude** — video id `{a.video}`")
        sheet_file.write_text("\n".join(lines), encoding="utf-8")
        print(f"  ✅ sheet marked uploaded ({sheet_file.name})")
    print("Left for Studio (no API): Education Type = Concept overview, Level = Beginner\n"
          "  · Automatic chapters ✅, places ❌, concepts ❌ · Parts: end screen/cards/quiz.\n"
          "  After it goes live (desktop notification): pin the comment + set Related video.")


def niche(a):
    """What already gets views in our niche (source: learning/notes/…-numuw-academy): top videos for each query,
    most-viewed first, with views/day so old evergreen hits and fresh risers both show. ~100 quota units per query."""
    y = yt(a.channel)
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for q in a.queries:
        r = y.search().list(part="snippet", q=q, type="video", order="viewCount", maxResults=a.max,
                            publishedAfter=since, relevanceLanguage="en").execute(num_retries=3)
        ids = [i["id"]["videoId"] for i in r.get("items", [])]
        if not ids:
            continue
        vs = y.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids)).execute(num_retries=3)["items"]
        print(f"== {q}  (published in the last {a.days} days)")
        now = dt.datetime.now(dt.timezone.utc)
        for v in vs:
            views = int(v["statistics"].get("viewCount", 0))
            age = max(1, (now - dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))).days)
            sec = seconds(v["contentDetails"]["duration"])
            kind = "Short" if sec <= 180 else f"{sec // 60} min"
            print(f"{views:>9,}  {views // age:>7,}/day  {kind:>6}  {v['snippet']['channelTitle'][:22]:<22}  {v['snippet']['title'][:80]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channel", default="arabic", help="token name: arabic (default) or spanish")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login").set_defaults(fn=login)
    sub.add_parser("videos").set_defaults(fn=videos)
    p = sub.add_parser("stats"); p.add_argument("--days", type=int, default=28); p.add_argument("--json", action="store_true"); p.set_defaults(fn=stats)
    p = sub.add_parser("retention"); p.add_argument("video"); p.set_defaults(fn=retention)
    p = sub.add_parser("search-terms"); p.add_argument("--days", type=int, default=28); p.set_defaults(fn=search_terms)
    p = sub.add_parser("comments"); p.add_argument("--max", type=int, default=50); p.set_defaults(fn=comments)
    sub.add_parser("audit").set_defaults(fn=audit)
    sub.add_parser("clean-playlists").set_defaults(fn=clean_playlists)
    p = sub.add_parser("niche"); p.add_argument("queries", nargs="+"); p.add_argument("--days", type=int, default=365); p.add_argument("--max", type=int, default=10); p.set_defaults(fn=niche)
    p = sub.add_parser("captions"); p.add_argument("video"); p.add_argument("--replace"); p.set_defaults(fn=captions)
    p = sub.add_parser("subtitle"); p.add_argument("video"); p.add_argument("lang"); p.add_argument("srt"); p.set_defaults(fn=subtitle)
    p = sub.add_parser("subtitle-backlog"); p.add_argument("--max", type=int, default=12); p.set_defaults(fn=subtitle_backlog)
    sub.add_parser("pending-comments").set_defaults(fn=pending_comments)
    sub.add_parser("channel-about").set_defaults(fn=channel_about)
    sub.add_parser("channel-pdf-link").set_defaults(fn=channel_pdf_link)
    p = sub.add_parser("reply"); p.add_argument("parent"); p.add_argument("text"); p.set_defaults(fn=reply)
    p = sub.add_parser("post-comments"); p.add_argument("--days", type=int, default=3); p.set_defaults(fn=post_comments)
    p = sub.add_parser("localize"); p.add_argument("video", nargs="?"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=localize)
    p = sub.add_parser("title"); p.add_argument("video"); p.add_argument("title"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=title)
    p = sub.add_parser("fill"); p.add_argument("stem"); p.add_argument("video")
    p.add_argument("--publish-at", help="ISO time, or 'next' = the day after the latest video"); p.add_argument("--apply", action="store_true"); p.set_defaults(fn=fill)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
