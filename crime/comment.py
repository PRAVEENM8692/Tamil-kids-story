"""Post one top-level comment on one of the channel's videos. Env: VIDEO_ID, TEXT (YouTube key env as in upload.py). Pinning is not possible through the API (the owner pins it in Studio)."""
import os, requests
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
if r.status_code >= 400: raise SystemExit(f"key refused: {r.status_code}")
H = {"Authorization": "Bearer " + r.json()["access_token"]}
c = requests.post("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet", headers=H, timeout=60, json={"snippet": {"videoId": os.environ["VIDEO_ID"], "topLevelComment": {"snippet": {"textOriginal": os.environ["TEXT"]}}}})
print("comment:", c.status_code, c.text[:300])
if c.status_code >= 400: raise SystemExit(1)
