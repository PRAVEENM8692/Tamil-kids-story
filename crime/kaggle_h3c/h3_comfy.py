# Kaggle free-GPU test: MiniMax H3 through ComfyUI (v0.43.0) + ComfyUI-GGUF (molbal fork), same graph as MiniMax-H3-Studio.
# ComfyUI offloads layers to CPU RAM by itself, so one T4 can run the whole model. cfg["instances"] = how many ComfyUI
# servers run side by side (one per T4); each takes every n-th clip.
import subprocess, os, sys, time, json, glob, shutil, urllib.request, urllib.parse, threading, uuid
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)
def sh(cmd, **kw):
    log("$", cmd[:300]); return subprocess.run(cmd, shell=True, **kw)
cfg = {}  # __CFG__
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True)
res = {}
def save(): json.dump(res, open(f"{OUT}/result.json", "w"), indent=1)
res["gpu"] = subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", shell=True, capture_output=True, text=True).stdout.strip()
sh("free -g; df -h /kaggle/working /tmp | head -5")
NG = len([l for l in res["gpu"].splitlines() if l.strip()])
N = max(1, min(int(cfg.get("instances", 1)), NG))

# 1) ComfyUI + GGUF node (molbal fork loads the GGUF text encoder; MiniMax H3 arch added to IMG_ARCH_LIST if missing)
tb = time.time()
sh("cd /tmp && git clone -q --depth 1 --branch v0.43.0 https://github.com/Comfy-Org/ComfyUI.git comfy || git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git comfy")
sh("cd /tmp/comfy && grep -v -i -E '^(torch|torchvision|torchaudio)([=<>~ ]|$)' requirements.txt > /tmp/req.txt; pip install -q -r /tmp/req.txt 2>&1 | tail -3")
sh("cd /tmp/comfy/custom_nodes && git clone -q --depth 1 https://github.com/molbal/ComfyUI-GGUF.git && pip install -q gguf 2>&1 | tail -1")
lp = "/tmp/comfy/custom_nodes/ComfyUI-GGUF/loader.py"
if os.path.exists(lp):
    s = open(lp).read()
    if '"minimax_h3"' not in s and "IMG_ARCH_LIST = {" in s:
        open(lp, "w").write(s.replace("IMG_ARCH_LIST = {", 'IMG_ARCH_LIST = {"minimax_h3", ', 1)); log("patched IMG_ARCH_LIST")
res["setup_sec"] = round(time.time() - tb); save()

# 2) models
M = "/tmp/comfy/models"; td = time.time()
sh(f"{sys.executable} -m pip install -q -U huggingface_hub")
from huggingface_hub import hf_hub_download
from concurrent.futures import ThreadPoolExecutor
F = {
  "unet": ("molbal/MiniMax-H3-GGUF", "minimax_h3_fl2va_pruned_fp8_Q4_0.gguf", "unet"),
  "te":   ("realrebelai/MiniMax-H3_GGUFs", "qwen3vl-32B-MiniMax-H3-Q2_K.gguf", "text_encoders"),   # llama.cpp-format Qwen3-VL TE (leejet file is sd.cpp format, ComfyUI-GGUF rejects it)
  "vae":  ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_fp16.safetensors", "vae"),
  "avae": ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors", "vae"),
  "lora": ("Comfy-Org/MiniMax-H3", "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "loras"),
  "cn":   ("Comfy-Org/MiniMax-H3", "model_patches/minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors", "model_patches"),
}
P = {}
def dl(k):
    repo, fn, sub = F[k]; d = f"{M}/{sub}"; os.makedirs(d, exist_ok=True)
    p = hf_hub_download(repo, fn, local_dir="/tmp/hfdl"); dst = f"{d}/{os.path.basename(fn)}"
    if not os.path.exists(dst): os.symlink(p, dst)
    return os.path.basename(fn)
with ThreadPoolExecutor(6) as ex:
    futs = {k: ex.submit(dl, k) for k in F}
    for k, f in futs.items():
        try: P[k] = f.result(); log("got", k, P[k])
        except Exception as e: log("download failed", k, e)
res["download_sec"] = round(time.time() - td); save()
if "unet" not in P or "te" not in P: res["error"] = "model download failed"; save(); sys.exit(1)

# 3) start ComfyUI servers, one per T4
procs = []
for i in range(N):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(i), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    lf = open(f"/tmp/comfy_{i}.log", "w")
    procs.append(subprocess.Popen([sys.executable, "main.py", "--listen", "127.0.0.1", "--port", str(8188 + i), "--lowvram", "--disable-smart-memory", "--reserve-vram", "3.5", "--disable-auto-launch"], cwd="/tmp/comfy", env=env, stdout=lf, stderr=subprocess.STDOUT))
def up(port):
    for _ in range(240):
        try: urllib.request.urlopen(f"http://127.0.0.1:{port}/system_stats", timeout=2); return True
        except Exception: time.sleep(2)
    return False
for i in range(N):
    ok = up(8188 + i); log("comfy", i, "up" if ok else "NOT UP")
    if not ok: sh("tail -40 /tmp/comfy_%d.log" % i); shutil.copy(f"/tmp/comfy_{i}.log", OUT); res["error"] = "comfy did not start"; save(); sys.exit(1)

W, H = cfg.get("w", 832), cfg.get("h", 480); FR = cfg.get("frames", 97)
def graph(prompt, seed, te_mode, image, control=""):
    g = {
      "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": P["unet"]}},
      "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": P["lora"], "strength_model": 1}},
      "4": {"class_type": "VAELoader", "inputs": {"vae_name": P["vae"]}},
      "5": {"class_type": "VAELoader", "inputs": {"vae_name": P["avae"]}},
      "6": {"class_type": "MiniMaxH3ImageToVideo", "inputs": {"clip": ["3", 0], "vae": ["4", 0], "prompt": prompt, "width": W, "height": H, "length": FR, "first_frame": ["20", 0]}},
      "7": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
      "8": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
      "9": {"class_type": "BasicScheduler", "inputs": {"model": ["2", 0], "scheduler": "simple", "steps": 8, "denoise": 1}},
      "10": {"class_type": "BasicGuider", "inputs": {"model": ["2", 0], "conditioning": ["6", 0]}},
      "11": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["7", 0], "guider": ["10", 0], "sampler": ["8", 0], "sigmas": ["9", 0], "latent_image": ["6", 1]}},
      "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["4", 0]}},
      "13": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["11", 0], "vae": ["5", 0]}},
      "14": {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "audio": ["13", 0], "fps": 24}},
      "15": {"class_type": "SaveVideo", "inputs": {"video": ["14", 0], "filename_prefix": "h3c/clip", "format": "auto", "codec": "auto"}},
      "20": {"class_type": "LoadImage", "inputs": {"image": image}},
    }
    if control:   # petti / reference video -> Fun ControlNet (edges), no turbo LoRA, 20 steps (as in MiniMax-H3-Studio)
        g["30"] = {"class_type": "ModelPatchLoader", "inputs": {"name": P["cn"]}}
        g["31"] = {"class_type": "LoadVideo", "inputs": {"file": control}}
        g["32"] = {"class_type": "GetVideoComponents", "inputs": {"video": ["31", 0]}}
        g["33"] = {"class_type": "MiniMaxH3FunControlNetApply", "inputs": {"model": ["1", 0], "model_patch": ["30", 0], "vae": ["4", 0], "strength": 0.6, "start_percent": 0.0, "end_percent": 0.5, "control_video": ["32", 0]}}
        g["9"]["inputs"]["model"] = ["33", 0]; g["9"]["inputs"]["steps"] = 20
        g["10"]["inputs"]["model"] = ["33", 0]
    g["3"] = ({"class_type": "CLIPLoaderGGUF", "inputs": {"clip_name": P["te"], "type": "minimax"}} if te_mode == "gguf"
              else {"class_type": "CLIPLoader", "inputs": {"clip_name": P["te"], "type": "minimax", "device": "default"}})
    return g
def run_one(port, c, te_mode):
    img = f"/tmp/comfy/input/{c['name']}.jpg"; urllib.request.urlretrieve(c["image_url"], img)
    ctl = ""
    if c.get("control_url"):   # edge video (canny) made from a reference clip, same size as the generation
        src = f"/tmp/{c['name']}_src.mp4"; urllib.request.urlretrieve(c["control_url"], src); ctl = f"{c['name']}_cam.mp4"
        sh(f'ffmpeg -nostdin -loglevel error -y -i {src} -an -vf "fps=24,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},edgedetect=low=0.08:high=0.22,format=yuv420p" -frames:v {FR} -c:v libx264 -crf 14 /tmp/comfy/input/{ctl}')
    body = json.dumps({"prompt": graph(c["prompt"].replace('"', "'"), 42, te_mode, f"{c['name']}.jpg", ctl), "client_id": str(uuid.uuid4())}).encode()
    try: r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/prompt", body, {"Content-Type": "application/json"}), timeout=60)
    except urllib.error.HTTPError as e: return None, e.read().decode()[:1500]
    pid = json.load(r)["prompt_id"]
    while True:
        time.sleep(10)
        h = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/history/{pid}", timeout=30)).get(pid)
        if h and h.get("status", {}).get("completed") is not None:
            if h["status"].get("status_str") == "error": return None, json.dumps(h["status"].get("messages", [])[-3:])[:1500]
            for o in h["outputs"].values():
                for v in o.get("images", []) + o.get("videos", []) + o.get("gifs", []):
                    p = f"/tmp/comfy/output/{v.get('subfolder','')}/{v['filename']}"
                    if p.endswith((".mp4", ".webm", ".avi", ".mkv")) and os.path.exists(p) and "_cam" not in v['filename'] and v.get('type','output') == 'output': return p, ""
            return None, "no video in outputs"
allclips = cfg.get("clips") or []
clips = [c for c in allclips if not c.get("control_url")]; ctlclips = [c for c in allclips if c.get("control_url")]
te_mode = "gguf"; lock = threading.Lock()
def worker(i, lst=None):
    global te_mode
    for c in (lst if lst is not None else clips[i::N]):
        tc = time.time(); mode = te_mode
        p, err = run_one(8188 + i, c, mode)
        if not p and i == 0 and mode == "gguf":      # first clip failed: look at the error, try the safetensors text encoder name
            log("gguf text encoder failed:", err[:400])
        res[c["name"]] = {"inst": i, "sec": round(time.time() - tc), "ok": bool(p), "err": err[:600] if not p else ""}
        if p: sh(f'ffmpeg -nostdin -loglevel error -y -i "{p}" -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac {OUT}/{c["name"]}.mp4')
        log(c["name"], "inst", i, res[c["name"]]); save()
tp = time.time()
ths = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
[t.start() for t in ths]; [t.join() for t in ths]
res["phase1_wall_sec"] = round(time.time() - tp); res["instances"] = N; save()
if ctlclips: worker(0, ctlclips)
for i in range(N): shutil.copy(f"/tmp/comfy_{i}.log", OUT)
sh("nvidia-smi; free -g"); log("all done"); res["total_sec"] = round(time.time() - t0); save()
for p in procs: p.terminate()
