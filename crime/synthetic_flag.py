"""Mark existing videos as 'altered or synthetic content' (YouTube AI disclosure). Env: VIDEO_IDS (comma separated). Keeps privacy and schedule."""
import os, requests
API = "https://www.googleapis.com/youtube/v3"
r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                  "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}); r.raise_for_status()
H = {"Authorization": "Bearer " + r.json()["access_token"]}
for vid in (v.strip() for v in os.environ["VIDEO_IDS"].split(",") if v.strip()):
    g = requests.get(f"{API}/videos", headers=H, params={"part": "status", "id": vid}, timeout=60).json()
    if not g.get("items"): print(vid, "not found"); continue
    st = g["items"][0]["status"]
    new = {k: st[k] for k in ("privacyStatus", "publishAt", "selfDeclaredMadeForKids", "embeddable", "license", "publicStatsViewable") if k in st}
    new["containsSyntheticMedia"] = True
    u = requests.put(f"{API}/videos", headers=H, params={"part": "status"}, json={"id": vid, "status": new}, timeout=90)
    print(vid, "before:", st.get("privacyStatus"), st.get("publishAt"), "| update:", u.status_code, u.text[:200] if u.status_code >= 400 else "ok")
    c = requests.get(f"{API}/videos", headers=H, params={"part": "status", "id": vid}, timeout=60).json()["items"][0]["status"]
    print(vid, "after:", c.get("privacyStatus"), c.get("publishAt"), "synthetic:", c.get("containsSyntheticMedia"))
