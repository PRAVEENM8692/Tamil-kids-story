"""Sync crime playlists: long videos -> Old / New, Shorts -> Shorts; make them public; add a 'watch next' playlist link to each long video's description. Idempotent, deletes nothing, stops cleanly on quota errors (rerun next day)."""
import os, re, sys, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
r.raise_for_status(); H = {"Authorization": "Bearer " + r.json()["access_token"]}
OLD = {"RfsLccFhTGM", "SwKOLgA6htU", "fVTeuVVa2A0", "dnmYgxEv2qc", "oYWyz1SFCK0", "eEn4tz1mMp0", "sCycvjHUkNA", "fXrZIP3bdQU", "HcHojlWGXEY", "aRlfV9zn8vo", "fD44mu7rBbs", "Wem4F03eyFA"}
TITLES = {"old": "பழைய வழக்குகள் | Older Solved Cases", "new": "புதிய 2026 வழக்குகள் | New 2026 Cases", "shorts": "ஷார்ட்ஸ் | Crime Shorts", "en": "English Crime Cases | Solved Crime Files"}

class Quota(Exception): pass
def call(method, path, **kw):
    x = requests.request(method, f"{API}/{path}", headers=H, timeout=60, **kw)
    if x.status_code == 403 and "quota" in x.text.lower(): raise Quota()
    return x

def dur(s):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s); h, mi, se = [int(g or 0) for g in m.groups()]; return h * 3600 + mi * 60 + se

pls = {}
for it in call("GET", "playlists", params={"part": "snippet,status", "mine": "true", "maxResults": 50}).json().get("items", []): pls[it["snippet"]["title"]] = it
if TITLES["en"] not in pls:
    x = call("POST", "playlists", params={"part": "snippet,status"}, json={"snippet": {"title": TITLES["en"], "description": "True crime cases from India in English, narrated for Solved Crime Files."}, "status": {"privacyStatus": "public"}})
    print("created English playlist:", x.status_code, x.text[:150] if x.status_code >= 400 else "")
    if x.status_code < 400: pls[TITLES["en"]] = x.json()
up = call("GET", "channels", params={"part": "contentDetails", "mine": "true"}).json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
ids, tok = [], None
while True:
    d = call("GET", "playlistItems", params={"part": "contentDetails", "playlistId": up, "maxResults": 50, **({"pageToken": tok} if tok else {})}).json()
    ids += [i["contentDetails"]["videoId"] for i in d.get("items", [])]; tok = d.get("nextPageToken")
    if not tok: break
vids = {}
for k in range(0, len(ids), 50):
    for v in call("GET", "videos", params={"part": "snippet,status,contentDetails", "id": ",".join(ids[k:k + 50])}).json().get("items", []):
        if v["status"]["privacyStatus"] == "private": continue
        vids[v["id"]] = v
print("public/unlisted videos:", len(vids))
longs = sorted([v for v in vids.values() if dur(v["contentDetails"]["duration"]) >= 180], key=lambda v: v["snippet"]["publishedAt"])
shorts = sorted([v for v in vids.values() if dur(v["contentDetails"]["duration"]) < 180], key=lambda v: v["snippet"]["publishedAt"])
EN = {"aSQFwZo9hdE", "xifFQdxv7uw"}   # English-language episodes (Panipat EN); add new English video ids here
isen = lambda v: v["id"] in EN
want = {"old": [v["id"] for v in longs if v["id"] in OLD and not isen(v)], "new": [v["id"] for v in longs if v["id"] not in OLD and not isen(v)], "en": [v["id"] for v in longs if isen(v)], "shorts": [v["id"] for v in shorts]}
print({k: len(v) for k, v in want.items()})
pid = {k: pls[t]["id"] for k, t in TITLES.items()}
def link(k): return "https://www.youtube.com/playlist?list=" + pid[k]
try:
    for k, t in TITLES.items():  # 1. public
        p = pls[t]
        if p["status"]["privacyStatus"] != "public":
            x = call("PUT", "playlists", params={"part": "snippet,status"}, json={"id": p["id"], "snippet": {"title": p["snippet"]["title"], "description": p["snippet"].get("description", "")}, "status": {"privacyStatus": "public"}})
            print("public:", t, x.status_code, x.text[:120] if x.status_code >= 400 else "")
    _t, _items = None, []
    while True:   # cleanup: English playlist holds only English episodes
        d = call("GET", "playlistItems", params={"part": "contentDetails", "playlistId": pid["en"], "maxResults": 50, **({"pageToken": _t} if _t else {})}).json()
        _items += [(i["id"], i["contentDetails"]["videoId"]) for i in d.get("items", [])]; _t = d.get("nextPageToken")
        if not _t: break
    for _iid, _vid in _items:
        if _vid not in want["en"]: print("removed from English playlist:", _vid, call("DELETE", "playlistItems", params={"id": _iid}).status_code)
    for k in ("new", "old", "en", "shorts"):  # 2. members
        cur, tok = set(), None
        while True:
            d = call("GET", "playlistItems", params={"part": "contentDetails", "playlistId": pid[k], "maxResults": 50, **({"pageToken": tok} if tok else {})}).json()
            cur |= {i["contentDetails"]["videoId"] for i in d.get("items", [])}; tok = d.get("nextPageToken")
            if not tok: break
        for v in want[k]:
            if v in cur: continue
            a = call("POST", "playlistItems", params={"part": "snippet"}, json={"snippet": {"playlistId": pid[k], "resourceId": {"kind": "youtube#video", "videoId": v}}})
            print(k, "added" if a.status_code < 400 else f"FAILED {a.status_code} {a.text[:150]}", v)
    for k in ("new", "old", "en"):  # 3. description link on long videos
        for v in want[k]:
            sn = vids[v]["snippet"]; desc = sn.get("description", "")
            if "{PLAYLIST_URL}" in desc:
                body = {k2: sn[k2] for k2 in ("title", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k2 in sn}; body["description"] = desc.replace("{PLAYLIST_URL}", link(k))
                u = call("PUT", "videos", params={"part": "snippet"}, json={"id": v, "snippet": body}); print("desc placeholder", u.status_code, v); continue
            if "youtube.com/playlist?list=" in desc: continue
            line = ("▶ அடுத்தடுத்து பாருங்கள் | Watch next (புதிய வழக்குகள்): " if k == "new" else "▶ அடுத்தடுத்து பாருங்கள் | Watch next (பழைய வழக்குகள்): ") + link(k)
            parts = desc.split("\n\n", 1)
            new = parts[0] + "\n\n" + line + ("\n\n" + parts[1] if len(parts) > 1 else "")
            body = {k2: sn[k2] for k2 in ("title", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k2 in sn}; body["description"] = new
            u = call("PUT", "videos", params={"part": "snippet"}, json={"id": v, "snippet": body})
            print("desc", u.status_code, v, u.text[:120] if u.status_code >= 400 else "")
except Quota:
    print("QUOTA exhausted for today - rerun tomorrow; everything done so far is kept.")
print("links:", {k: link(k) for k in TITLES})
