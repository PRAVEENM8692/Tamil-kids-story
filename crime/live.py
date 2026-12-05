"""Tamil crime channel: a live "crime stories marathon" made from the channel's own finished videos.
For each case in CASES: its first Short (as a teaser, on a blurred 16:9 frame), then the full episode. An "அடுத்து" (up next) card shows
in the last seconds of every item. The items are encoded once to the same 720p/30 fps format, joined, and pushed to YouTube Live over RTMP.
The broadcast starts and stops by itself (enableAutoStart / enableAutoStop) and is kept as a video afterwards (archived streams count as
watch hours). Env: CASES (comma list), MINUTES (target length), PRIVACY (private|unlisted|public), TITLE, YT_CLIENT_ID/SECRET/REFRESH_TOKEN.
Step "prepare" fetches and encodes; step "stream" creates the broadcast and streams."""
import datetime, json, os, re, subprocess, sys, time
import requests

W, H, FPS = 1280, 720, 30
WORK = "live"; os.makedirs(WORK, exist_ok=True)
CASES = [c.strip() for c in (os.environ.get("CASES") or "").split(",") if c.strip()]
MINUTES = float(os.environ.get("MINUTES") or 60)
UPNEXT = 12.0      # seconds of the "up next" card at the end of each item

def run(*a, **k): return subprocess.run(list(a), check=True, **k)
def dur(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)
def title(case):
    t = json.load(open(f"crime/{case}/youtube.json", encoding="utf-8"))["title"]
    return re.sub(r"\s*\|\s*EP\s*\d+\s*$", "", t).strip()
def fetch(branch, dest):
    os.makedirs(dest, exist_ok=True)
    r = subprocess.run(f"git fetch -q --depth 1 origin {branch} && git --work-tree={dest} checkout FETCH_HEAD -- . && git reset -q", shell=True)
    return r.returncode == 0

def ass(path, text, d):
    a = max(0.0, d - UPNEXT)
    def ts(x): return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"
    open(path, "w", encoding="utf-8").write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: N,Noto Sans Tamil,30,&H00FFFFFF,&H00FFFFFF,&H50101010,&H50101010,1,0,0,0,100,100,0,0,3,12,0,1,40,40,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,{ts(a)},{ts(d)},N,,0,0,0,,{{\\fad(400,300)}}{{\\c&H40D6FF&}}அடுத்து:{{\\c&HFFFFFF&}} {text}
""")

def encode(src, out, upnext):
    d = dur(src); a = f"{out}.ass"
    vf = (f"[0:v]fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24,eq=brightness=-0.25[bg];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")
    if upnext: ass(a, upnext, d); vf += f",ass={a}"
    run("ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf + ",format=yuv420p[v]", "-map", "[v]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "veryfast", "-b:v", "3000k", "-maxrate", "3000k", "-bufsize", "6000k", "-g", str(FPS * 2), "-keyint_min", str(FPS * 2),
        "-sc_threshold", "0", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", out)
    return d

def prepare():
    items = []      # (file, label)
    total = 0.0
    for case in CASES:
        if not fetch(f"video-{case}", f"src/{case}") or not os.path.exists(f"src/{case}/{case}.mp4"):
            print(f"skip {case}: no finished video"); continue
        name = title(case)
        if fetch(f"shorts-{case}", f"src/{case}-shorts"):
            sh = sorted(f for f in os.listdir(f"src/{case}-shorts") if f.endswith(".mp4"))
            if sh: items.append((f"src/{case}-shorts/{sh[0]}", name, True)); total += dur(items[-1][0])
        items.append((f"src/{case}/{case}.mp4", name, False)); total += dur(items[-1][0])
        print(f"+ {case}: {name}  (total {total / 60:.1f} min)")
        if total >= MINUTES * 60: break
    if not items: raise SystemExit("no videos found for the live stream")
    with open(f"{WORK}/list.txt", "w") as lf:
        for k, (src, name, short) in enumerate(items):
            # a Short (teaser) points to its own full episode; an episode points to the next case
            card = None if k + 1 == len(items) else (f"முழு வீடியோ – {name}" if short else items[k + 1][1])
            out = f"{WORK}/i{k:02d}.mp4"; encode(src, out, card)
            lf.write(f"file '{os.path.abspath(out)}'\n")
    json.dump([{"label": n, "src": s, "short": sh} for s, n, sh in items], open(f"{WORK}/items.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"ready: {len(items)} items, {total / 60:.1f} min")

def token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                      "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}); r.raise_for_status()
    return r.json()["access_token"]

def api(method, path, T, **kw):
    r = requests.request(method, f"https://www.googleapis.com/youtube/v3/{path}", headers={"Authorization": f"Bearer {T}"}, timeout=60, **kw)
    if r.status_code >= 300: raise SystemExit(f"YouTube API {path}: {r.status_code} {r.text[:600]}")
    return r.json()

def stream():
    T = token()
    items = json.load(open(f"{WORK}/items.json", encoding="utf-8"))
    eps = []
    for it in items:
        if not it["short"] and it["label"] not in eps: eps.append(it["label"])
    ttl = os.environ.get("TITLE") or "தமிழ் க்ரைம் கதைகள் மாரத்தான் | நேரலை"
    desc = ("தமிழ் க்ரைம் கதைகள் – தொடர் நேரலை. இன்றைய வழக்குகள்:\n" + "\n".join(f"• {e}" for e in eps) +
            "\n\nஒவ்வொரு வழக்கும் போலீஸ் எப்படி துப்பு துலக்கியது என்ற முழு கதை. சேனலை சப்ஸ்கிரைப் செய்யுங்கள்!\n#tamilcrime #crimestory #tamil")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    b = api("POST", "liveBroadcasts?part=snippet,status,contentDetails", T, json={
        "snippet": {"title": ttl[:100], "description": desc[:4900], "scheduledStartTime": now},
        "status": {"privacyStatus": os.environ.get("PRIVACY") or "private", "selfDeclaredMadeForKids": False},
        "contentDetails": {"enableAutoStart": True, "enableAutoStop": True, "enableDvr": True, "recordFromStart": True,
                           "latencyPreference": "normal", "enableEmbed": True}})
    s = api("POST", "liveStreams?part=snippet,cdn,contentDetails", T, json={
        "snippet": {"title": f"marathon {now}"}, "cdn": {"ingestionType": "rtmp", "resolution": "720p", "frameRate": "30fps"},
        "contentDetails": {"isReusable": False}})
    api("POST", f"liveBroadcasts/bind?id={b['id']}&part=id,contentDetails&streamId={s['id']}", T)
    ing = s["cdn"]["ingestionInfo"]; url = f"{ing['ingestionAddress']}/{ing['streamName']}"
    print(f"broadcast: https://youtu.be/{b['id']}  ({os.environ.get('PRIVACY') or 'private'})")
    open(f"{WORK}/broadcast.txt", "w").write(b["id"])
    t0 = time.time()
    run("ffmpeg", "-v", "warning", "-re", "-f", "concat", "-safe", "0", "-i", f"{WORK}/list.txt", "-c", "copy", "-f", "flv", url)
    print(f"stream pushed for {(time.time() - t0) / 60:.1f} min")
    time.sleep(20)       # auto-stop ends the broadcast once the stream goes quiet; then it is kept as a video
    T = token()          # the first token has expired after an hour-long stream
    st = api("GET", f"liveBroadcasts?part=status&id={b['id']}", T)["items"][0]["status"]
    print("broadcast status:", st.get("lifeCycleStatus"), "| privacy:", st.get("privacyStatus"))

if __name__ == "__main__":
    {"prepare": prepare, "stream": stream}[sys.argv[1]]()
