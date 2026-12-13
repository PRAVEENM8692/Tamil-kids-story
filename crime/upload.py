"""Upload one crime-channel video to YouTube as PRIVATE, with thumbnail and the question comment.
Reads crime/<case>/youtube.json (title, description, tags, pinned_comment). Env: CASE (folder name, default alavandar), VIDEO (mp4 path), THUMB (jpg path).
Never makes the video public (the owner does that himself), never sets the 'altered / AI-generated content' flag, skips if a video with the same title exists."""
import json, os, requests

CASE = os.environ.get("CASE") or "alavandar"
VIDEO = os.environ.get("VIDEO") or f"out/{CASE}.mp4"
THUMB = os.environ.get("THUMB") or f"assets/crime_{CASE}_thumb.jpg"
meta = json.load(open(f"crime/{CASE}/youtube.json", encoding="utf-8"))
API = "https://www.googleapis.com/youtube/v3"

r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                  "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
if r.status_code >= 400: raise SystemExit(f"YouTube key refused: {r.status_code} {r.text[:200]}")
H = {"Authorization": "Bearer " + r.json()["access_token"]}

up = requests.get(f"{API}/channels", headers=H, params={"part": "contentDetails", "mine": "true"}, timeout=60).json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
page = None
while True:
    d = requests.get(f"{API}/playlistItems", headers=H, params={"part": "snippet", "playlistId": up, "maxResults": 50, **({"pageToken": page} if page else {})}, timeout=60).json()
    for it in d.get("items", []):
        if it["snippet"]["title"] == meta["title"]: raise SystemExit(f"already uploaded: https://youtu.be/{it['snippet']['resourceId']['videoId']} - nothing done")
    page = d.get("nextPageToken")
    if not page: break

PLID = None
if meta.get("playlist"):     # playlist block in youtube.json: the public playlist (made by crime/series_playlist.py) gives {PLAYLIST_URL}; the new video joins it after the upload
    tok = None
    while not PLID:
        d = requests.get(f"{API}/playlists", headers=H, params={"part": "snippet", "mine": "true", "maxResults": 50, **({"pageToken": tok} if tok else {})}, timeout=60).json()
        PLID = next((i["id"] for i in d.get("items", []) if i["snippet"]["title"] == meta["playlist"]["title"]), None)
        tok = d.get("nextPageToken")
        if not tok: break
    meta["description"] = meta["description"].replace("{PLAYLIST_URL}", (f"https://www.youtube.com/playlist?list={PLID}" if PLID else ""))
body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"], "categoryId": "22", "defaultLanguage": meta.get("lang", "ta"), "defaultAudioLanguage": meta.get("lang", "ta")},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True, **({"publishAt": os.environ["PUBLISH_AT"]} if os.environ.get("PUBLISH_AT") else {})}}   # PUBLISH_AT (RFC3339, e.g. 2026-12-06T19:30:00Z) = private now, goes public by itself at that time (only when the owner asks for a schedule)
size = os.path.getsize(VIDEO)
init = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", timeout=120,
                     headers={**H, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"}, json=body)
if init.status_code >= 400: raise SystemExit(f"upload start refused: {init.status_code} {init.text[:400]}")
done = requests.put(init.headers["Location"], data=open(VIDEO, "rb"), headers={"Content-Type": "video/mp4"}, timeout=1800)
if done.status_code >= 400: raise SystemExit(f"upload failed: {done.status_code} {done.text[:400]}")
vid = done.json()["id"]; print(f"uploaded (private): https://youtu.be/{vid}  size {size / 1e6:.1f} MB")

if os.path.exists(THUMB):
    t = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", headers={**H, "Content-Type": "image/jpeg"}, data=open(THUMB, "rb").read(), timeout=180)
    print("thumbnail:", t.status_code, "" if t.status_code < 400 else t.text[:300])
else: print("no thumbnail file yet; it is set later")

c = requests.post(f"{API}/commentThreads?part=snippet", headers=H, timeout=60, json={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": meta["pinned_comment"]}}}})
print("comment:", c.status_code, "" if c.status_code < 400 else c.text[:300])
print("privacy now:", requests.get(f"{API}/videos", headers=H, params={"part": "status", "id": vid}, timeout=60).json()["items"][0]["status"])

if os.path.exists(f"crime/{CASE}/subs_ta.srt"):     # Tamil + English subtitle tracks (crime/subs.py), when the episode has them
    import sys; sys.path.insert(0, "crime"); import captions; captions.H = H; captions.upload_captions(vid, CASE)

if PLID:
    a = requests.post(f"{API}/playlistItems", headers=H, params={"part": "snippet"}, timeout=60, json={"snippet": {"playlistId": PLID, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    print("playlist add:", a.status_code, "" if a.status_code < 400 else a.text[:200])
