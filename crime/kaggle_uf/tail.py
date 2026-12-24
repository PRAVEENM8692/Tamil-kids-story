# ---- headless generation ----
import requests
from PIL import Image, ImageOps
BASE_URL = f"http://127.0.0.1:{PORT}"
INPUT_DIR = COMFY_HOME / "input"; INPUT_DIR.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", TBA_H3_FP16="1", HF_HOME=str(WORK_ROOT / "hf_cache"))
args = [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", str(PORT), "--preview-method", "none",
        "--disable-api-nodes", "--disable-auto-launch", "--use-ck-attention", "--disable-comfy-compiler",
        "--output-directory", str(GEN_DIR), "--temp-directory", str(TMP_DIR)]
SERVER = None; log_fp = None
def log_tail(n=60):
    try: return "\n".join(LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except Exception: return "(no log)"
def start_server():
    global SERVER, log_fp
    if SERVER is not None:
        try: SERVER.kill(); SERVER.wait(timeout=30)
        except Exception: pass
    log_fp = open(LOG_FILE, "a", encoding="utf-8")
    SERVER = subprocess.Popen(args, cwd=COMFY_HOME, env=env, stdout=log_fp, stderr=subprocess.STDOUT)
    t_srv = time.time()
    while True:
        if SERVER.poll() is not None: raise RuntimeError("ComfyUI exited:\n" + log_tail(100))
        try:
            if requests.get(BASE_URL + "/system_stats", timeout=10).status_code == 200: break
        except Exception: pass
        if time.time() - t_srv > 900: raise RuntimeError("ComfyUI not ready:\n" + log_tail(100))
        time.sleep(2)
    return time.time() - t_srv
t_srv = time.time()
_ = start_server()
log("ComfyUI ready", round(time.time() - t_srv), "s")
OBJECT_INFO = requests.get(BASE_URL + "/object_info", timeout=180).json()
NEEDED = ["UNETLoader", "CLIPLoader", "VAELoader", "LoadImage", "Load LakonLab Adapter", "MiniMaxH3SigmaShift",
          "MiniMaxH3ImageToVideo", "TBA H3 Engine", "pi-Flow Scheduler", "BasicGuider", "KSamplerSelect", "RandomNoise",
          "SamplerCustomAdvanced", "DWD Decode", "VAEDecodeAudio", "TBA Audio Guard", "CreateVideo", "TBA Fast Save Video"]
missing = [n for n in NEEDED if n not in OBJECT_INFO]
if missing: raise RuntimeError("missing nodes: " + ", ".join(missing) + "\n" + log_tail(80))

exec(open("/kaggle/working/_excerpt.py").read()) if False else None   # (excerpt is inlined by build_kernel.py below)
# @@EXCERPT@@

def keyframe(path, w, h, tag):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    img = ImageOps.fit(img, (int(w), int(h)), Image.LANCZOS)
    name = f"uf_{tag}_{uuid.uuid4().hex[:8]}.png"; img.save(INPUT_DIR / name); return name

def run_graph(graph, label, timeout=600):
    cid = uuid.uuid4().hex
    r = requests.post(BASE_URL + "/prompt", json={"prompt": graph, "client_id": cid}, timeout=60)
    if r.status_code != 200: raise RuntimeError("ComfyUI rejected the job: " + r.text[:1500])
    pid = r.json()["prompt_id"]; t = time.time(); last = 0
    while True:
        try: hist = requests.get(f"{BASE_URL}/history/{pid}", timeout=60).json()
        except requests.RequestException: hist = {}
        if pid in hist: break
        if SERVER.poll() is not None: raise RuntimeError("ComfyUI stopped (out of memory?):\n" + log_tail(40))
        if time.time() - t > timeout:
            try: requests.post(BASE_URL + "/interrupt", timeout=20)
            except Exception: pass
            raise TimeoutError(f"{label} stuck for {timeout}s")
        if time.time() - last > 60: last = time.time(); log(label, "running", round(time.time() - t), "s")
        time.sleep(2)
    st = hist[pid].get("status", {})
    if st.get("status_str") != "success":
        for name, data in st.get("messages", []):
            if name == "execution_error": raise RuntimeError(f"{data.get('node_type','?')}: {data.get('exception_message','?')}")
        raise RuntimeError("job failed:\n" + log_tail(40))
    items = hist[pid]["outputs"]["save"]; item = (items.get("images") or items.get("videos"))[0]
    return GEN_DIR / item.get("subfolder", "") / item["filename"], time.time() - t

W, H = int(cfg.get("w", 864)), int(cfg.get("h", 480))
FRAMES, STEPS = int(cfg.get("frames", 124)), int(cfg.get("steps", 2))
RES["settings"] = {"w": W, "h": H, "frames": FRAMES, "steps": STEPS}
# warm-up (prepares the engine so the first real clip is not slower)
tw = time.time()
wg = build_graph(build_prompt("A calm sea at sunset, slow waves.", "Gentle waves and a light breeze."), 512, 288, 22, 2, 0, prefix="uf_warmup/clip")
WARM_OK = False
for _try in range(2):
    try:
        run_graph(wg, "warm-up", timeout=420); WARM_OK = True; break
    except TimeoutError as e:
        log("WATCHDOG", str(e), "- restarting ComfyUI"); start_server()
shutil.rmtree(GEN_DIR / "uf_warmup", ignore_errors=True)
RES["warmup_sec"] = round(time.time() - tw); RES["warmup_ok"] = WARM_OK; save_res(); log("warm-up done" if WARM_OK else "warm-up skipped", RES["warmup_sec"], "s")

RES["clips"] = []
for c in cfg["clips"]:
    try:
        if c.get("image_url"):
            img = TMP_DIR / (c["name"] + ".jpg")
            with open(img, "wb") as f: f.write(requests.get(c["image_url"], timeout=120).content)
            kf = keyframe(img, W, H, "first")
        else:
            kf = None  # text-to-video test
        prompt = build_prompt(c["prompt"], "Quiet, natural ambience. No speech.")
        g = build_graph(prompt, W, H, FRAMES, STEPS, random.randint(0, 2**31 - 1), kf, None, "int8", prefix="uf_out/clip")
        try: path, sec = run_graph(g, c["name"], timeout=600)
        except TimeoutError as e:
            log("WATCHDOG", str(e), "- restarting ComfyUI and retrying once"); start_server()
            path, sec = run_graph(g, c["name"], timeout=900)
        shutil.copy2(path, f"{OUT}/{c['name']}.mp4")
        RES["clips"].append({"name": c["name"], "sec": round(sec), "frames": FRAMES, "ok": True}); log("clip", c["name"], "done in", round(sec), "s")
    except Exception as e:
        RES["clips"].append({"name": c["name"], "ok": False, "error": str(e)[:1500]}); log("clip failed", c["name"], str(e)[:500])
    save_res()
shutil.copy2(LOG_FILE, f"{OUT}/comfyui.log")
try: SERVER.terminate()
except Exception: pass
if UPLOAD_THREAD is not None:
    log("waiting for the dataset upload to finish..."); UPLOAD_THREAD.join()
RES["total_sec"] = round(time.time() - T0); save_res(); log("ALL DONE")
