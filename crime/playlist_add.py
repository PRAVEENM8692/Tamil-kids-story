"""Add one video to one of my playlists (by exact title). Env: VIDEO_ID, PLAYLIST_TITLE. Idempotent."""
import os, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
r.raise_for_status(); H = {"Authorization": "Bearer " + r.json()["access_token"]}
vid, title = os.environ["VIDEO_ID"], os.environ["PLAYLIST_TITLE"]
pid, tok = None, None
while not pid:
    d = requests.get(f"{API}/playlists", headers=H, params={"part": "snippet", "mine": "true", "maxResults": 50, **({"pageToken": tok} if tok else {})}, timeout=60).json()
    pid = next((i["id"] for i in d.get("items", []) if i["snippet"]["title"] == title), None); tok = d.get("nextPageToken")
    if not tok: break
print("playlist id:", pid)
if pid:
    a = requests.post(f"{API}/playlistItems", headers=H, params={"part": "snippet"}, timeout=60, json={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    print("playlist add:", a.status_code, "" if a.status_code < 400 else a.text[:300])
