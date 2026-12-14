# Kaggle free-GPU test: MiniMax H3 (pruned FL2VA, GGUF Q4_K_M) image-to-video through stable-diffusion.cpp.
# Text encoder stays on CPU RAM, transformer offloads to the 16 GB T4. Tries the 8-step turbo LoRA first,
# falls back to plain sampling if the LoRA does not load.
import subprocess, os, sys, time, json, glob, shutil, urllib.request
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)
def sh(cmd, **kw):
    log("$", cmd[:300]); return subprocess.run(cmd, shell=True, **kw)

cfg = {}  # __CFG__
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True)
M = "/kaggle/tmp/models" if os.path.isdir("/kaggle/tmp") else "/tmp/models"; os.makedirs(M, exist_ok=True)
res = {"gpu": subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", shell=True, capture_output=True, text=True).stdout.strip()}
log("GPU", res["gpu"]); sh("free -g; df -h /kaggle/tmp /tmp /kaggle/working 2>/dev/null")
def save(): json.dump(res, open(f"{OUT}/result.json", "w"), indent=1)

# 1) build sd-cli with CUDA (T4 = sm_75, P100 = sm_60)
tb = time.time()
# Cached build: if a Kaggle dataset with a prebuilt sd-cli is attached, skip the ~55 min CUDA build.
cached = glob.glob("/kaggle/input/**/sd-cli", recursive=True)
if cached:
    os.makedirs("/tmp/sdbin", exist_ok=True); shutil.copy(cached[0], "/tmp/sdbin/sd-cli"); os.chmod("/tmp/sdbin/sd-cli", 0o755)
    CLI = "/tmp/sdbin/sd-cli"; res["build_sec"] = 0; res["cached_build"] = True; log("using cached build", cached[0])
else:
  sh("cd /tmp && git clone -q --depth 1 https://github.com/leejet/stable-diffusion.cpp sd && cd sd && git submodule update -q --init --depth 1 ggml", check=True)
  arch = "60" if "P100" in res["gpu"] else "75"
  # Kaggle's CUDA toolkit has no libcuda stub, so CMake cannot make CUDA::cuda_driver: point it at the driver library.
  libs = subprocess.run("ls /usr/local/cuda/lib64/stubs/libcuda.so /usr/lib/x86_64-linux-gnu/libcuda.so* /usr/local/nvidia/lib64/libcuda.so* /usr/lib64-nvidia/libcuda.so* 2>/dev/null; find / -name 'libcuda.so*' -not -path '/proc/*' 2>/dev/null | head -5", shell=True, capture_output=True, text=True).stdout.split()
  log("libcuda candidates", libs)
  os.makedirs("/tmp/cudastub", exist_ok=True)
  DRV = ""
  if libs:
      if not os.path.exists("/tmp/cudastub/libcuda.so"): os.symlink(libs[0], "/tmp/cudastub/libcuda.so")
      DRV = "-DCUDA_cuda_driver_LIBRARY=/tmp/cudastub/libcuda.so"
  sh("nvcc --version | tail -2")
  r = sh(f"cd /tmp/sd && cmake -B build -DSD_CUDA=ON -DSD_CUDA_CUTLASS_PATH= {DRV} -DCMAKE_CUDA_ARCHITECTURES={arch} -DSD_WEBP=OFF -DSD_WEBM=OFF -DSD_OPENSSL=OFF -DCMAKE_BUILD_TYPE=Release > /tmp/cmake.log 2>&1 && cmake --build build --target sd-cli -j4 > /tmp/build.log 2>&1")
  if r.returncode:
      sh("tail -60 /tmp/cmake.log; tail -80 /tmp/build.log 2>/dev/null"); res["error"] = "sd.cpp CUDA build failed"; save(); sys.exit(1)
  CLI = glob.glob("/tmp/sd/build/bin/sd-cli*")[0]; res["build_sec"] = round(time.time() - tb); log("built", CLI)
  os.makedirs("/kaggle/working/sdbin", exist_ok=True); shutil.copy(CLI, "/kaggle/working/sdbin/sd-cli")  # saved so it can become a dataset
devs = [l.split("\t")[0].strip() for l in subprocess.run(f"{CLI} --list-devices", shell=True, capture_output=True, text=True).stdout.splitlines() if l.strip()]
log("devices", devs); res["devices"] = devs
gpus = [d for d in devs if "cuda" in d.lower()]
# Two T4s on Kaggle: text encoder on the second card, video model on the first. One card: text encoder on CPU.
BACKEND = f"--backend te={gpus[1]},diffusion={gpus[0]},vae={gpus[0]}" if len(gpus) > 1 else "--backend te=cpu"
res["backend"] = BACKEND

# 2) download weights (about 30 GB) in parallel with hf_transfer-free plain HTTP
sh(f"{sys.executable} -m pip install -q -U huggingface_hub")
from huggingface_hub import hf_hub_download
td = time.time()
F = {
  "dit":  ("molbal/MiniMax-H3-Turbo-GGUF", "minimax_h3_fl2v_turbo_4step_v1.0_768p_Q4_0.gguf"),
  "te":   ("leejet/MiniMax-H3-GGUF", "qwen3vl_32b_minimax_h3-Q2_K_M.gguf"),
  "vae":  ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_fp16.safetensors"),
  "avae": ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors"),
}
P = {}
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex:
    futs = {k: ex.submit(hf_hub_download, repo, fn, local_dir=M) for k, (repo, fn) in F.items()}
    for k, f in futs.items():
        try: P[k] = f.result(); log("got", k, round(os.path.getsize(P[k]) / 2**30, 2), "GiB")
        except Exception as e: log("download failed", k, e)
res["download_sec"] = round(time.time() - td); save()


W, H = cfg.get("w", 832), cfg.get("h", 480)
FR = cfg.get("frames", 97)
clips = cfg.get("clips") or []
helptxt = subprocess.run(f"{CLI} --help", shell=True, capture_output=True, text=True).stdout
MM = "--mmap" if "--mmap" in helptxt else ""
res["mmap_flag"] = bool(MM); log("mmap flag:", bool(MM))
def cmd_for(c, backend, extra):
    img = f"/tmp/{c['name']}.jpg"; urllib.request.urlretrieve(c["image_url"], img)
    prompt = c["prompt"].replace('"', "'")
    avi = f"/tmp/{c['name']}_t4.avi"
    return (f'{CLI} -M vid_gen --diffusion-model {P["dit"]} --llm {P["te"]} --vae {P["vae"]} --audio-vae {P["avae"]} '
            f'{backend} {extra} --diffusion-fa --cfg-scale 1.0 -W {W} -H {H} --fps 24 --video-frames {FR} --steps 4 '
            f'--rng cpu --seed 42 -v -p "{prompt}" -i {img} -o {avi} > /tmp/{c["name"]}_t4.log 2>&1'), avi
def finish(c, avi):
    outs = sorted(glob.glob(avi.replace(".avi", "*.avi")) + glob.glob(avi.replace(".avi", "*.mp4")), key=os.path.getmtime)
    if outs:
        sh(f'ffmpeg -nostdin -loglevel error -y -i {outs[-1]} -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac {OUT}/{c["name"]}.mp4'); return True
    return False
def freemem(): sh("free -g | head -2; nvidia-smi --query-gpu=memory.used --format=csv,noheader")

# Phase S: one clip, turbo 4-step, normal two-card layout (text encoder on card 2) -> time per clip
if clips and cfg.get("serial_all"):      # batch mode: every clip one after the other, turbo 4-step, normal two-card layout
    res["batch"] = {}
    for c in clips:
        cmd, avi = cmd_for(c, BACKEND, "--offload-to-cpu"); tc = time.time()
        r = sh(cmd); sec = round(time.time() - tc)
        ok = r.returncode == 0 and finish(c, avi)
        res["batch"][c["name"]] = {"sec": sec, "ok": bool(ok)}; log("clip done", c["name"], sec, ok)
        if not ok: shutil.copy(f"/tmp/{c['name']}_t4.log", OUT); sh(f"tail -30 /tmp/{c['name']}_t4.log")
        save()
    clips = clips[:1]
elif clips:
    c = clips[0]; cmd, avi = cmd_for(c, BACKEND, "--offload-to-cpu"); tc = time.time()
    r = sh(cmd); sec = round(time.time() - tc)
    ok = r.returncode == 0 and finish(c, avi)
    res["S_serial_turbo4"] = {"clip": c["name"], "sec": sec, "ok": bool(ok)}; log("S done", sec, ok)
    if not ok: shutil.copy(f"/tmp/{c['name']}_t4.log", OUT); sh(f"tail -30 /tmp/{c['name']}_t4.log")
    save()

# Phase P: two clips at the same time, one per card, text encoder in CPU RAM (shared via mmap if the flag exists)
if len(clips) >= 3 and len(gpus) > 1:
    jobs = []
    for i, c in enumerate(clips[1:3]):
        be = f"--backend te=cpu,diffusion={gpus[i]},vae={gpus[i]}"
        cmd, avi = cmd_for(c, be, MM); jobs.append((c, avi, cmd))
    tc = time.time()
    procs = [subprocess.Popen(cmd, shell=True) for c, avi, cmd in jobs]
    for k, p in enumerate(procs):
        if k == 0: time.sleep(5)
    t_each = {}
    while any(p.poll() is None for p in procs):
        time.sleep(20)
        for (c, avi, cmd), p in zip(jobs, procs):
            if p.poll() is not None and c["name"] not in t_each: t_each[c["name"]] = round(time.time() - tc)
        if int(time.time() - tc) % 120 < 20: freemem()
    wall = round(time.time() - tc)
    oks = {}
    for (c, avi, cmd), p in zip(jobs, procs):
        o = p.returncode == 0 and finish(c, avi); oks[c["name"]] = bool(o)
        if not o: shutil.copy(f"/tmp/{c['name']}_t4.log", OUT); sh(f"tail -30 /tmp/{c['name']}_t4.log")
    res["P_parallel_turbo4"] = {"wall_sec": wall, "each_sec": t_each, "ok": oks}; log("P done", wall, oks)
    save()
sh("nvidia-smi; free -g")
log("all done"); save()
