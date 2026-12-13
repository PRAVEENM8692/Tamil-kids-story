"""Upload one finished news Short (shorts/short.mp4 from branch shorts-<CASE>) as PRIVATE, with title/description/tags from crime/<CASE>/youtube.json."""
import json, os, requests
CASE = os.environ["CASE"]; API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
if r.status_code >= 400: raise SystemExit(f"key refused: {r.status_code}")
H = {"Authorization": "Bearer " + r.json()["access_token"]}
m = json.load(open(f"crime/{CASE}/youtube.json", encoding="utf-8"))
body = {"snippet": {"title": m["title"], "description": m["description"], "tags": m["tags"], "categoryId": "25", "defaultLanguage": "ta", "defaultAudioLanguage": "ta"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}}
f = "shorts/short.mp4"; size = os.path.getsize(f)
i = requests.post(f"https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", timeout=120, headers={**H, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"}, json=body)
if i.status_code >= 400: raise SystemExit(f"start refused: {i.status_code} {i.text[:300]}")
d = requests.put(i.headers["Location"], data=open(f, "rb"), headers={"Content-Type": "video/mp4"}, timeout=1800)
if d.status_code >= 400: raise SystemExit(f"upload failed: {d.status_code} {d.text[:300]}")
print(f"uploaded (private): https://youtu.be/{d.json()['id']}")
