"""Delete ONE playlist by id (the playlist only, never its videos). Env: PLAYLIST_ID."""
import os, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}); r.raise_for_status()
H = {"Authorization": "Bearer " + r.json()["access_token"]}
pid = os.environ["PLAYLIST_ID"]
d = requests.get(f"{API}/playlists", headers=H, params={"part": "snippet", "id": pid}, timeout=60).json()
print("playlist:", [i["snippet"]["title"] for i in d.get("items", [])])
x = requests.delete(f"{API}/playlists", headers=H, params={"id": pid}, timeout=60)
print("delete:", x.status_code, x.text[:200])
