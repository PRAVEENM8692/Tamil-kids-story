"""Create (public) the playlist of a multi-part case and add its videos in part order. Safe to run again: an existing playlist with the same title is reused, items already in it are skipped. Nothing is deleted.
Env: CASE (folder with youtube.json -> playlist.title / playlist.description), SERIES (key in crime/series.json), PRIVACY (default public)."""
import json, os, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}); r.raise_for_status()
H = {"Authorization": "Bearer " + r.json()["access_token"]}
pl = json.load(open(f"crime/{os.environ['CASE']}/youtube.json", encoding="utf-8"))["playlist"]
parts = json.load(open("crime/series.json", encoding="utf-8")).get(os.environ.get("SERIES", ""), {}).get("parts", [])
have, tok = {}, None
while True:
    d = requests.get(f"{API}/playlists", headers=H, params={"part": "snippet", "mine": "true", "maxResults": 50, **({"pageToken": tok} if tok else {})}, timeout=60).json()
    if "error" in d: raise SystemExit(f"cannot read playlists: {d['error']}")
    for it in d.get("items", []): have[it["snippet"]["title"]] = it["id"]
    tok = d.get("nextPageToken")
    if not tok: break
pid = have.get(pl["title"])
if not pid:
    c = requests.post(f"{API}/playlists", headers=H, params={"part": "snippet,status"}, timeout=60, json={"snippet": {"title": pl["title"], "description": pl["description"], "defaultLanguage": "ta"}, "status": {"privacyStatus": os.environ.get("PRIVACY") or "public"}})
    if c.status_code >= 400: raise SystemExit(f"create failed: {c.status_code} {c.text[:300]}")
    pid = c.json()["id"]; print("created:", pl["title"])
else: print("exists:", pl["title"])
print("PLAYLIST_ID", pid); print("PLAYLIST_URL https://www.youtube.com/playlist?list=" + pid)
cur, tok = set(), None
while True:
    d = requests.get(f"{API}/playlistItems", headers=H, params={"part": "contentDetails", "playlistId": pid, "maxResults": 50, **({"pageToken": tok} if tok else {})}, timeout=60).json()
    cur |= {i["contentDetails"]["videoId"] for i in d.get("items", [])}
    tok = d.get("nextPageToken")
    if not tok: break
for v in parts:
    if v in cur: print("already in:", v); continue
    a = requests.post(f"{API}/playlistItems", headers=H, params={"part": "snippet"}, timeout=60, json={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": v}}})
    print("added", v, a.status_code, "" if a.status_code < 400 else a.text[:200])
