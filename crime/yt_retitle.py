"""Rename existing videos (keeps description, tags, category). Env: VIDEO_IDS (comma separated), TITLE_PREFIX (added in front of the title)."""
import os, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                  "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}); r.raise_for_status()
H = {"Authorization": "Bearer " + r.json()["access_token"]}
for vid in (v.strip() for v in os.environ["VIDEO_IDS"].split(",") if v.strip()):
    g = requests.get(f"{API}/videos", headers=H, params={"part": "snippet", "id": vid}, timeout=60).json()
    if not g.get("items"): print(vid, "not found"); continue
    sn = g["items"][0]["snippet"]; sn["title"] = (os.environ["TITLE_PREFIX"] + sn["title"])[:100]
    body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "categoryId") if k in sn} | ({"tags": sn["tags"]} if sn.get("tags") else {})}
    u = requests.put(f"{API}/videos", headers=H, params={"part": "snippet"}, json=body, timeout=90)
    print(vid, "retitle:", u.status_code, u.text[:200] if u.status_code >= 400 else "ok")
