"""Thumbnail base pictures with FLUX.2 (reference images, no text). Writes out/thumb_<model>_<i>.jpg"""
import base64, io, json, os, urllib.request, urllib.error
from PIL import Image
ID, TOK = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
PROMPT = os.environ["PROMPT"]; REFS = [u for u in os.environ.get("IMAGES", "").split(",") if u.strip()]
MODELS = [m for m in (os.environ.get("MODELS") or "flux-2-dev,flux-2-klein-9b").split(",") if m]
os.makedirs("out", exist_ok=True)
imgs = [urllib.request.urlopen(u.strip(), timeout=60).read() for u in REFS][:4]
def call(model, seed):
    b = "----bndx9"; out = b""
    def field(k, v): return f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    out += field("prompt", PROMPT) + field("width", "1280") + field("height", "720") + field("seed", str(seed))
    for i, d in enumerate(imgs):
        out += f'--{b}\r\nContent-Disposition: form-data; name="input_image_{i}"; filename="r{i}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + d + b"\r\n"
    out += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{ID}/ai/run/@cf/black-forest-labs/{model}", out,
        {"Authorization": "Bearer " + TOK, "Content-Type": f"multipart/form-data; boundary={b}"})
    return base64.b64decode(json.load(urllib.request.urlopen(req, timeout=300))["result"]["image"])
for m in MODELS:
    for s in (1, 2):
        try:
            Image.open(io.BytesIO(call(m, s))).convert("RGB").save(f"out/thumb_{m}_{s}.jpg", quality=92); print("OK", m, s)
        except urllib.error.HTTPError as e: print("FAIL", m, s, e.code, e.read()[:300])
        except Exception as e: print("FAIL", m, s, str(e)[:300])
