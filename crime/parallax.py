"""2.5D parallax: depth map (Depth Anything V2 small) + Blender camera move per picture. Env: CASE, NUMS (comma list), SECS."""
import os, subprocess, sys
from pathlib import Path
CASE, NUMS, SECS = os.environ["CASE"], [n.strip() for n in os.environ["NUMS"].split(",")], float(os.environ.get("SECS", "4"))
src, work, out = Path("pics"), Path("work"), Path("out"); work.mkdir(exist_ok=True); out.mkdir(exist_ok=True)
from transformers import pipeline
from PIL import Image
pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
for n in NUMS:
    im = Image.open(src / f"{int(n):02d}.jpg").convert("RGB")
    d = pipe(im)["depth"].convert("L").resize(im.size)
    d.save(work / f"{int(n):02d}_depth.png"); im.save(work / f"{int(n):02d}.jpg")
    print("depth ok", n, flush=True)
for i, n in enumerate(NUMS):
    n = f"{int(n):02d}"
    r = subprocess.run(["blender", "-b", "-P", "crime/parallax_blender.py", "--", str(work / f"{n}.jpg"), str(work / f"{n}_depth.png"), str(work / n), str(SECS), str(i)], capture_output=True, text=True)
    print(r.stdout[-600:], r.stderr[-600:], flush=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "24", "-i", str(work / n) + "_%04d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(work / f"{n}.mp4")], check=True)
lst = work / "list.txt"; lst.write_text("".join(f"file '{int(n):02d}.mp4'\n" for n in NUMS))
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out / "parallax_test.mp4")], check=True)
