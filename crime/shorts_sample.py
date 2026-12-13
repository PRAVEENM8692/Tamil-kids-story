"""Sample of the NEW full-screen portrait Short style (1080x1920): the 16:9 picture is cropped to fill the whole screen with a slow pan, small stylish glowing caption that fills word by word, small hook line on top, logo bottom-right.
python crime/shorts_sample.py VIDEO SRT START DUR OUT FONT COLORSET  (COLORSET: gold | cyan)"""
import re, subprocess, sys
VIDEO, SRT, START, DUR, OUT, FONT, CS = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5], sys.argv[6], sys.argv[7]
HOOK = sys.argv[8] if len(sys.argv) > 8 else "அந்த 8 வயது குழந்தை எங்கே?"
FONTSDIR = "/usr/share/fonts/truetype/noto"
col = {"gold": ("&H0000E0FF&", "&H00F0F0F0&", "&H000090FF&"), "cyan": ("&H00FFE000&", "&H00F0F0F0&", "&H00FF9000&")}[CS]   # BGR: filled colour, unfilled colour, glow
def tsec(s): h, m, r = s.split(":"); sec, ms = r.split(","); return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
def ts(x): h, r = divmod(x, 3600); m, r = divmod(r, 60); return f"{int(h)}:{int(m):02d}:{r:05.2f}"
caps = [(tsec(a), tsec(b), t.strip().replace("\n", " ")) for a, b, t in re.findall(r"\d+\n(\S+) --> (\S+)\n(.*?)(?=\n\n|\Z)", open(SRT, encoding="utf-8").read(), re.S)]
def wrap(words, width=24):      # balanced 2-3 lines
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > width: lines.append(cur); cur = []
        cur.append(w)
    lines.append(cur); return lines
ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: cap,{FONT},50,{col[0]},{col[1]},{col[2]},&H80000000&,1,1,0,0,100,100,0.5,0,1,3,2,2,90,90,430,1
Style: hook,{FONT},56,{col[1]},{col[1]},{col[2]},&H80000000&,1,1,0,0,100,100,0.5,0,1,3,2,8,80,80,170,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,{ts(0)},{ts(3.2)},hook,,0,0,0,,{{\\fad(200,400)\\blur2}}{HOOK}
"""
for a, b, t in caps:
    if b < START or a > START + DUR: continue
    a2, b2 = max(a, START) - START, min(b, START + DUR) - START
    words = t.split(); tot = sum(len(w) + 1 for w in words); lines = wrap(words); out = []
    for ln in lines:
        out.append("".join(f"{{\\kf{max(1, int(round((b - a) * 100 * (len(w) + 1) / tot)))}}}{w} " for w in ln).rstrip())
    ass += f"Dialogue: 0,{ts(a2)},{ts(b2)},cap,,0,0,0,,{{\\fad(120,120)\\blur3}}" + "\\N".join(out) + "\n"
open("/tmp/s.ass", "w", encoding="utf-8").write(ass)
fc = ("[0:v]scale=-2:1920:flags=lanczos,unsharp=5:5:0.8:3:3:0.4,"
      "crop=1080:1920:x='(iw-1080)/2+150*sin(2*PI*t/10)':y=0,eq=contrast=1.06:saturation=1.1,vignette=PI/5[bg];"
      "[1:v]scale=220:-1,format=rgba,colorchannelmixer=aa=0.5[lg];[bg][lg]overlay=W-w-40:H-h-300,"
      f"ass=/tmp/s.ass:fontsdir={FONTSDIR},format=yuv420p[v]")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(START), "-t", str(DUR), "-i", VIDEO, "-i", "assets/channel_logo.png", "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-af", "afade=t=in:d=0.3,afade=t=out:st=%.2f:d=0.5" % (DUR - 0.5), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", OUT], check=True)
print("done", OUT)
