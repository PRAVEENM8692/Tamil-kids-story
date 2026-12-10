"""Tamil crime story channel: put a story video together from the pictures, the narration and the background music.
Inputs (folders): PICS (NN.jpg), VOICE (NN_name.mp3 per script section), script + plan in crime/<NAME>/. Output: out/<NAME>.mp4 (1280x720).
On-screen tags (names, dates, places, clue list, verdict) are drawn with libass, timed from where their cue words fall in the script."""
import json, os, re, subprocess, sys
from PIL import Image, ImageFilter

NAME = os.environ.get("NAME") or "alavandar"
D = f"crime/{NAME}"
PICS, VOICE = os.environ.get("PICS") or "pics", os.environ.get("VOICE") or "voice"
BGM = os.environ.get("BGM") or "assets/crime_bgm.mp3"
FONT = os.environ.get("FONT") or "Noto Sans Tamil"
W, H, FPS, GAP = 1280, 720, 30, 0.45      # GAP = silence between script sections
WORK = "work"; os.makedirs(WORK, exist_ok=True); os.makedirs("out", exist_ok=True)

def run(*a): subprocess.run(list(a), check=True)
def dur(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)

secs = [(m.group(1), m.group(2).strip().replace(" ", "_"), m.group(3).strip())
        for m in re.finditer(r"^## (\d+) ([^\n]*)\n(.*?)(?=^## |\Z)", open(f"{D}/script.txt", encoding="utf-8").read(), re.S | re.M)]
plan = json.load(open(f"{D}/plan.json", encoding="utf-8"))

# ---- timing: where each section starts, and where a cue phrase falls inside it (by its position in the text)
start, t = {}, 0.0
for num, name, text in secs:
    f = f"{VOICE}/{num}_{name}.mp3"; d = dur(f); start[num] = (t, d, text, f); t += d + GAP
TOTAL = t - GAP
def when(num, cue, frac=None):
    s, d, text, _ = start[num]
    if frac: return s + d * frac
    if not cue: return s
    i = text.find(cue)
    if i < 0: raise SystemExit(f"cue not found in section {num}: {cue}")
    return s + d * i / max(1, len(text))

# ---- pictures: each one starts at its cue and stays until the next one
shots = sorted(((when(p["sec"], p.get("cue"), p.get("frac")), p["n"]) for p in plan["pictures"]))
def frame(n):
    """The whole square picture in the middle of a 16:9 frame, over a blurred, darkened copy of itself."""
    out = f"{WORK}/f{n:02d}.jpg"
    src = f"{PICS}/{n:02d}.jpg"
    if not os.path.exists(src): src = f"{D}/extra/{n:02d}.jpg"      # extra cards (e.g. the headphone card) live next to plan.json
    if not os.path.exists(src):      # a hand clip with no picture of its own: use the clip's first frame as the still
        cp = f"{os.environ.get('CLIPS') or 'clips'}/{n:02d}.mp4"; src = f"{WORK}/first{n:02d}.jpg"
        run("ffmpeg", "-v", "error", "-y", "-i", cp, "-frames:v", "1", src)
    im = Image.open(src).convert("RGB")
    if im.width > im.height * 1.5:          # a 16:9 picture (FLUX.2 klein): fill the whole frame, trimming the thin light border the model draws
        m = 14; im.crop((m, m, im.width - m, im.height - m)).resize((W, H), Image.LANCZOS).save(out, quality=92); return out
    bg = im.resize((W, W)).crop((0, (W - H) // 2, W, (W - H) // 2 + H)).filter(ImageFilter.GaussianBlur(28)).point(lambda v: int(v * 0.45))
    fg = im.resize((H, H)); bg.paste(fg, ((W - H) // 2, 0)); bg.save(out, quality=92); return out
with open(f"{WORK}/pics.txt", "w") as f:
    for k, (ts, n) in enumerate(shots):
        end = shots[k + 1][0] if k + 1 < len(shots) else TOTAL + 1.5
        f.write(f"file '{os.path.abspath(frame(n))}'\nduration {end - ts:.3f}\n")
    f.write(f"file '{os.path.abspath(frame(shots[-1][1]))}'\n")

# ---- camera motion + effects (plan.json "motion": true): every picture becomes a short clip with a slow push-in / pull-out / pan, and an optional
# plan "pictures" field "fx": zoomin | zoomout | panl | panr | shake | flash (white flash + push-in) | cctv (grey-green CCTV look) | paper (old newspaper look).
MOTION = bool(plan.get("motion"))
# ---- AI video clips made by hand (YouTube Create / Google Flow, free): CLIPS/NN.mp4 plays in place of picture NN (muted, the narration
# and BGM go on top). A clip shorter than its scene holds its last frame; a longer one is cut. Vertical clips sit over a blurred copy.
CLIPS = os.environ.get("CLIPS") or "clips"
HANDCLIPS = {int(f[:2]): f"{CLIPS}/{f}" for f in sorted(os.listdir(CLIPS)) if re.match(r"\d\d\.mp4$", f)} if os.path.isdir(CLIPS) else {}
if HANDCLIPS: print(f"hand-made AI clips: {sorted(HANDCLIPS)}")
USE_CLIPS = MOTION or bool(HANDCLIPS)
if USE_CLIPS:
    FX = {p["n"]: p.get("fx") for p in plan["pictures"] if p.get("fx")}
    cycle = ["zoomin", "panl", "zoomout", "panr"]
    with open(f"{WORK}/clips.txt", "w") as cf:
        for k, (ts, n) in enumerate(shots):
            end = shots[k + 1][0] if k + 1 < len(shots) else TOTAL + 1.5
            d = max(end - ts, 0.5); F = int(round(d * FPS)); fx = FX.get(n) or cycle[k % 4]
            out = f"{WORK}/c{k:03d}.mp4"
            if n in HANDCLIPS:
                cd = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", HANDCLIPS[n]]).decode().strip() or 0)
                if cd > 0 and cd < d - 0.05:    # owner's rule (2026-12-08): never loop or play backwards; slow the clip down (plain slow motion, frames blended so it stays smooth) to fill its scene
                    sl = min(8.0, d / cd)
                    pre = f"[0:v]fps={FPS},setpts={sl:.3f}*PTS,minterpolate=fps={FPS}:mi_mode=blend,setpts=PTS-STARTPTS[m];[m]"
                else: pre = f"[0:v]"
                zq = f"1+0.07*on/{F}" if k % 2 == 0 else f"1.07-0.07*on/{F}"
                fit = (f"{pre}fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24,eq=brightness=-0.25[bg];"
                       f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,tpad=stop_mode=clone:stop_duration={d:.2f},setsar=1,"
                       f"scale={W*2}:{H*2},zoompan=z='{zq}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p[v]")      # slow push-in / pull-out on top of the slowed clip, so it never looks stuck (owner 2026-12-10)
                run("ffmpeg", "-v", "error", "-y", "-i", HANDCLIPS[n], "-filter_complex", fit, "-map", "[v]", "-an",
                    "-frames:v", str(F), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out)
                cf.write(f"file '{os.path.abspath(out)}'\n"); continue
            if not MOTION: fx = "still"
            ctr = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            zp = {"zoomin": f"z='1+0.10*on/{F}':{ctr}", "zoomout": f"z='1.10-0.10*on/{F}':{ctr}",
                  "panl": f"z=1.10:x='(iw-iw/zoom)*(1-on/{F})':y='ih/2-(ih/zoom/2)'", "panr": f"z=1.10:x='(iw-iw/zoom)*on/{F}':y='ih/2-(ih/zoom/2)'",
                  "shake": f"z=1.08:x='iw/2-(iw/zoom/2)+26*sin(on*1.9)':y='ih/2-(ih/zoom/2)+18*cos(on*2.7)'",
                  "flash": f"z='1+0.14*on/{F}':{ctr}", "cctv": f"z='1+0.05*on/{F}':{ctr}", "paper": f"z='1+0.06*on/{F}':{ctr}",
                  "still": f"z=1:{ctr}"}[fx if fx in ("zoomin", "zoomout", "panl", "panr", "shake", "flash", "cctv", "paper", "still") else "zoomin"]
            post = {"flash": ",fade=t=in:st=0:d=0.30:color=white", "cctv": ",format=gray,format=rgb24,colorchannelmixer=rr=0.55:gg=1.0:bb=0.6,eq=contrast=1.25:brightness=-0.06,noise=alls=22:allf=t,vignette=PI/4",
                    "paper": ",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131:0:0:0:0:1,eq=contrast=1.1,noise=alls=14:allf=t,vignette=PI/3.5"}.get(fx, "")
            out = f"{WORK}/c{k:03d}.mp4"
            run("ffmpeg", "-v", "error", "-y", "-i", frame(n), "-vf", f"scale=2560:1440,zoompan={zp}:d={F}:s={W}x{H}:fps={FPS}{post},format=yuv420p",
                "-frames:v", str(F), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out)
            cf.write(f"file '{os.path.abspath(out)}'\n")
    print(f"motion clips: {len(shots)} ({sorted(set(v for v in FX.values()))})")

# ---- on-screen tags (ASS subtitles)
def ts(x): h = int(x // 3600); m = int(x % 3600 // 60); return f"{h}:{m:02d}:{x % 60:05.2f}"
ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: tag,{FONT},40,&H0000E6FF,&H0,&H28101010,&H0,1,0,0,0,100,100,0,0,3,10,0,1,40,40,46,1
Style: big,{FONT},52,&H00FFFFFF,&H0,&H20101010,&H0,1,0,0,0,100,100,0,0,3,14,0,2,80,80,70,1
Style: card,{FONT},48,&H00FFFFFF,&H0,&H18101010,&H0,1,0,0,0,100,100,0,0,3,22,0,5,120,120,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
for g in plan["tags"]:
    a = when(g["sec"], g.get("cue")) + g.get("delay", 0.3); b = min(a + g.get("for", 5.0), TOTAL)
    ass += f"Dialogue: 0,{ts(a)},{ts(b)},{g.get('style', 'tag')},,0,0,0,,{{\\fad(350,350)}}{g['text']}\n"
open(f"{WORK}/tags.ass", "w", encoding="utf-8").write(ass)

# ---- sound: narration (sections with a short gap), music looped quietly underneath
def declick(src, dst):
    """Every Gemini voice clip begins with a tiny loud click (about 10 ms, standing alone in silence). Silence such clicks:
    any burst shorter than 40 ms with at least 60 ms of silence on both sides. Real speech is never that short and that alone."""
    import numpy as np, wave
    sr = 24000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).copy(); hop = 60; n = len(x) // hop     # 2.5 ms frames
    on = np.sqrt((x[:n * hop].reshape(n, hop).astype(float) ** 2).mean(1)) > 60     # louder than about -55 dB
    runs, a = [], None
    for i, v in enumerate(on):
        if v and a is None: a = i
        if not v and a is not None: runs.append([a, i]); a = None
    if a is not None: runs.append([a, n])
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] < 4: merged[-1][1] = r[1]      # gaps under 10 ms belong to the same sound
        else: merged.append(r)
    import sys; sys.path.insert(0, 'crime'); import tts_clean
    cut = tts_clean.strip_all(x, sr)      # Gemini's loud noise burst at the end of every clip (the squeak)
    if np.abs(x[:int(sr * 0.04)]).max() > 1500: x[:int(sr * 0.04)] = 0; cut += 1     # the click at the very start of the file
    for k, (a, b) in enumerate(merged):
        before = a - merged[k - 1][1] if k else 10 ** 6; after = merged[k + 1][0] - b if k + 1 < len(merged) else 10 ** 6
        if (b - a) < 16 and before >= 24 and after >= 24 and np.abs(x[a * hop:b * hop]).max() > 1500:
            x[max(0, (a - 2) * hop):(b + 2) * hop] = 0; cut += 1
    with wave.open(dst, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
    return cut
ins, parts, clicks = [], [], 0
for k, (num, name, text) in enumerate(secs):
    clean = f"{WORK}/v{num}.wav"; clicks += declick(start[num][3], clean)
    ins += ["-i", clean]; parts.append(f"[{k}]aresample=44100,apad=pad_dur={GAP}[a{k}]")
n = len(secs)

# ---- music: one track per mood (crime-narration-sound-design skill). plan.json "music": [{"sec","cue","track":1-5,"from":seconds,"vol":1.0}], tracks in crime/assets/bgm/<N>_*.mp3.
# Each part is normalised to the same loudness, cut at its start second, looped if short, and the parts are joined with 2.5 s crossfades.
import glob
XF, TL = 2.5, TOTAL + 1.5
bgm_in = BGM; bgm_loop = True
if plan.get("music"):
    ms = sorted(((when(m["sec"], m.get("cue")), m) for m in plan["music"]), key=lambda x: x[0]); ms[0] = (0.0, ms[0][1])
    segs = []
    for k, (t0, m) in enumerate(ms):
        t1 = ms[k + 1][0] if k + 1 < len(ms) else TL
        d = t1 - t0 + (XF if k + 1 < len(ms) else 0); f = f"{WORK}/m{k}.wav"
        src = glob.glob(f"crime/assets/bgm/{m['track']}_*.mp3")[0]
        if m.get("seamless") and not os.path.exists(f"{WORK}/ext{m['track']}.wav"):      # a short track repeated with 3 s crossfades (no jump at the loop point)
            reps = 5; run("ffmpeg", "-v", "error", "-y", *sum([["-i", src] for _ in range(reps)], []), "-filter_complex",
                          ";".join(f"[{'x' + str(i - 1) if i > 1 else '0'}][{i}]acrossfade=d=3:c1=tri:c2=tri[x{i}]" for i in range(1, reps)), "-map", f"[x{reps - 1}]", f"{WORK}/ext{m['track']}.wav")
        if m.get("seamless"): src = f"{WORK}/ext{m['track']}.wav"
        run("ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", str(m.get("from", 0)), "-i", src, "-t", f"{d:.2f}", "-af",
            f"loudnorm=I=-14:TP=-2:LRA=20,volume={m.get('vol', 1.0)},aresample=44100,aformat=channel_layouts=stereo", f, )
        segs.append(f)
    if len(segs) == 1: os.replace(segs[0], f"{WORK}/music.wav")
    else:
        fcm, last = [], "0"
        for k in range(1, len(segs)):
            fcm.append(f"[{last}][{k}]acrossfade=d={XF}:c1=tri:c2=tri[x{k}]"); last = f"x{k}"
        run("ffmpeg", "-v", "error", "-y", *sum([["-i", f] for f in segs], []), "-filter_complex", ";".join(fcm), "-map", f"[{last}]", f"{WORK}/music.wav")
    bgm_in = f"{WORK}/music.wav"; bgm_loop = False
    print("music parts:", [(round(t0), m["track"], m.get("from", 0)) for t0, m in ms])
# near-silence dips before a twist: plan.json "dips": [{"sec","cue","for"}]
dipx = ""
for g in plan.get("dips", []):
    a = when(g["sec"], g.get("cue")) + g.get("delay", 0); b = a + g.get("for", 2.0)
    dipx += f",volume='1-0.95*clip(min((t-{a:.2f})/0.5,({b:.2f}-t)/0.5),0,1)':eval=frame"
# music swells at the peak moments (plan.json "swells": [{"sec","cue","for","gain"}]): the music rises by gain (e.g. 0.8 = +80%) and falls back
for g in plan.get("swells", []):
    a = when(g["sec"], g.get("cue")) + g.get("delay", 0); b = a + g.get("for", 6.0)
    dipx += f",volume='1+{g.get('gain', 0.8)}*clip(min((t-{a:.2f})/0.8,({b:.2f}-t)/1.2),0,1)':eval=frame"
# sound effects: plan.json "sfx": [{"sec","cue","clip","vol","delay"}]; the pop of the LIKE/SUBSCRIBE buttons is added automatically
sfx = [(when(x["sec"], x.get("cue")) + x.get("delay", 0), x["clip"], x.get("vol", 0.7)) for x in plan.get("sfx", [])]
if plan.get("button_pop", True):
    for b in plan.get("buttons", []):
        if b.get("clip") != "both": sfx.append((when(b["sec"], b.get("cue")) + 0.3, "pop", 0.55))
# SFX are OFF by default (he asked on 2026-11-29: no sound effects for now, to revisit later); set CRIME_SFX=1 to bring them back
if os.environ.get("CRIME_SFX") != "1": sfx = []
sfx = [x for x in sfx if os.path.exists(f"assets/sfx/{x[1]}.wav")]
sin, sparts = [], []
for k, (t0, clip, vol) in enumerate(sfx):
    sin += ["-i", f"assets/sfx/{clip}.wav"]; ms_ = int(t0 * 1000)
    sparts.append(f"[{n + 1 + k}]aresample=44100,aformat=channel_layouts=mono,volume={vol},adelay={ms_},apad[s{k}]")
mus = f"[{n}]" + ("aloop=loop=-1:size=2e9," if bgm_loop else "") + "aresample=44100"
def finish(base):      # mix the sound effects (not ducked) over the voice + music
    if not sfx: return base.replace("[vm]", "[out]")
    return base + ";" + ";".join(sparts) + ";[vm]" + "".join(f"[s{k}]" for k in range(len(sfx))) + f"amix=inputs={len(sfx) + 1}:duration=first:normalize=0:dropout_transition=0,alimiter=limit=0.94:level=false[out]"
if os.environ.get("RJ_VOICE", "1") != "0":
    # RJ-style studio voice (bass/presence/air EQ, de-esser, compressor, loudness) + radio ducking: the BGM dips while the
    # narrator speaks and comes back up in the pauses (crime/rj_voice.py). RJ_VOICE=0 brings back the old plain mix.
    sys.path.insert(0, "crime"); import rj_voice
    fc = ";".join(parts) + ";" + "".join(f"[a{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1,{rj_voice.chain(os.environ.get('RJ_PRESET', 'male'))},asplit=2[v][sc];" \
         f"{mus},volume={plan.get('bgm_volume', 0.07) * 1.6:.3f}{dipx},afade=t=in:d=2,afade=t=out:st={TOTAL - 2.5:.2f}:d=4[m];" \
         f"[m][sc]sidechaincompress=threshold=0.05:ratio=1.7:attack=400:release=1800:knee=8:makeup=1[md];[v][md]amix=inputs=2:duration=first:normalize=0[vm]"
else:
    fc = ";".join(parts) + ";" + "".join(f"[a{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1,highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=9[v];" \
         f"{mus},volume={plan.get('bgm_volume', 0.07)}{dipx},afade=t=in:d=2,afade=t=out:st={TOTAL - 2.5:.2f}:d=4[m];[v][m]amix=inputs=2:duration=first:normalize=0[vm]"
fc = finish(fc)
run("ffmpeg", "-v", "error", "-y", *ins, "-i", bgm_in, *sin, "-filter_complex", fc, "-map", "[out]", "-t", f"{TOTAL + 1.5:.2f}", "-ar", "44100", f"{WORK}/sound.wav")
print(f"sound effects placed: {len(sfx)}")

# ---- the video
run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{WORK}/{'clips' if USE_CLIPS else 'pics'}.txt", "-i", f"{WORK}/sound.wav",
    "-vf", f"fps={FPS},ass={WORK}/tags.ass,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", *([] if USE_CLIPS else ["-tune", "stillimage"]),
    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{WORK}/main.mp4")

# ---- Manim animations: full-frame clips laid over the pictures from their cue for their own length (plan.json "animations": [{"sec","cue","clip","for"}])
ANIM = os.environ.get("MANIM") or "manim"
anims = [a for a in plan.get("animations", []) if os.path.exists(f"{ANIM}/{a['clip']}.mp4")]
if anims:
    ins2, chain, last = [], [], "0:v"
    for k, a in enumerate(anims):
        t0 = when(a["sec"], a.get("cue")) + a.get("delay", 0.2); t1 = min(t0 + min(a.get("for", 99), dur(f"{ANIM}/{a['clip']}.mp4")), TOTAL)
        ins2 += ["-i", f"{ANIM}/{a['clip']}.mp4"]
        chain.append(f"[{k + 1}:v]setpts=PTS-STARTPTS+{t0:.3f}/TB,scale={W}:{H},format=yuv420p[an{k}];[{last}][an{k}]overlay=enable='between(t,{t0:.3f},{t1:.3f})':eof_action=pass:format=auto[o{k}]")
        last = f"o{k}"
    run("ffmpeg", "-v", "error", "-y", "-i", f"{WORK}/main.mp4", *ins2, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", f"{WORK}/main_anim.mp4")
    os.replace(f"{WORK}/main_anim.mp4", f"{WORK}/main.mp4"); print(f"manim clips used: {[a['clip'] for a in anims]}")

# ---- LIKE / SUBSCRIBE buttons in the bottom-left corner (clips made by crime/subbtn.py): plan.json "buttons": [{"sec","cue","clip":"like"|"sub"|"both"}]
BTNS = {"like": "assets/crime_like.mov", "sub": "assets/crime_sub.mov", "both": "assets/crime_subscribe.mov"}
btns = [b for b in plan.get("buttons", []) if os.path.exists(BTNS[b.get("clip", "both")])]
if btns:
    ins3, chain, last = [], [], "0:v"
    for k, b in enumerate(btns):
        f = BTNS[b.get("clip", "both")]; t0 = when(b["sec"], b.get("cue")) + b.get("delay", 0.0); t1 = min(t0 + dur(f), TOTAL + 1.0)
        ins3 += ["-i", f]
        chain.append(f"[{k + 1}:v]setpts=PTS-STARTPTS+{t0:.3f}/TB,format=argb[bt{k}];[{last}][bt{k}]overlay=x=40:y=H-h-20:enable='between(t,{t0:.3f},{t1:.3f})':eof_action=pass:format=auto[ob{k}]")
        last = f"ob{k}"
    run("ffmpeg", "-v", "error", "-y", "-i", f"{WORK}/main.mp4", *ins3, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", f"{WORK}/main_btn.mp4")
    os.replace(f"{WORK}/main_btn.mp4", f"{WORK}/main.mp4"); print(f"like/subscribe buttons shown {len(btns)} time(s)")

# ---- channel logo watermark, bottom-right corner, 50% see-through, for the whole video (owner 2026-11-28); LOGO_ON=0 switches it off
LOGO = "assets/channel_logo.png"
if os.path.exists(LOGO) and os.environ.get("LOGO_ON", "1") != "0":
    run("ffmpeg", "-v", "error", "-y", "-i", f"{WORK}/main.mp4", "-loop", "1", "-i", LOGO, "-filter_complex",
        f"[1:v]scale=256:-1,format=rgba,colorchannelmixer=aa=0.5[lg];[0:v][lg]overlay=x=W-w-22:y=H-h-18:shortest=1:format=auto[o]",
        "-map", "[o]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", f"{WORK}/main_logo.mp4")
    os.replace(f"{WORK}/main_logo.mp4", f"{WORK}/main.mp4"); print("logo watermark added")

# ---- channel intro (title clip, channel name, EPISODE card) right after the hook (script section 01)
if plan.get("episode"):
    import sys; sys.path.insert(0, "crime"); import intro
    intro.splice(f"{WORK}/main.mp4", start[secs[1][0]][0] - GAP / 2, f"out/{NAME}.mp4", plan["episode"], WORK, short=bool(plan.get("intro_short")))
else:
    os.replace(f"{WORK}/main.mp4", f"out/{NAME}.mp4")
print(f"clicks removed from the narration: {clicks}")
print(f"video: out/{NAME}.mp4  {dur(f'out/{NAME}.mp4'):.1f} s, {len(shots)} pictures, {len(plan['tags'])} tags")
