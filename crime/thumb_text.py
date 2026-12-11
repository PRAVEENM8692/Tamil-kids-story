"""Overlay a Tamil headline (exact spelling, real Noto Sans Tamil via raqm) on a base thumbnail picture."""
import os, io, urllib.request
from PIL import Image, ImageDraw, ImageFont, features
assert features.check("raqm"), "raqm missing"
BASE, L1, L2 = os.environ["BASE"], os.environ["LINE1"], os.environ.get("LINE2", "")
FONT = "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"
if not os.path.exists(FONT): FONT = "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf"
im = Image.open(io.BytesIO(urllib.request.urlopen(BASE, timeout=60).read())).convert("RGB").resize((1280, 720))
sh = Image.new("L", (1280, 720), 0); d0 = ImageDraw.Draw(sh)
for y in range(300): d0.line([(0, y), (1280, y)], fill=int(190 * (1 - y / 300)))
im.paste((0, 0, 0), mask=sh); d = ImageDraw.Draw(im)
f = ImageFont.truetype(FONT, 118, layout_engine=ImageFont.Layout.RAQM)
y = 20
for t, col in ((L1, (255, 255, 255)), (L2, (255, 212, 0))):
    if not t: continue
    w = d.textlength(t, font=f); d.text(((1280 - w) / 2, y), t, font=f, fill=col, stroke_width=11, stroke_fill=(0, 0, 0)); y += 135
os.makedirs("out", exist_ok=True); im.save("out/thumb_final.jpg", quality=93); print("saved")
