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
  "dit":  ("leejet/MiniMax-H3-GGUF", "minimax_h3_fl2va_pruned-Q4_K_M.gguf"),
  "te":   ("leejet/MiniMax-H3-GGUF", "qwen3vl_32b_minimax_h3-Q2_K_M.gguf"),
  "vae":  ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_fp16.safetensors"),
  "avae": ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors"),
  "lora": ("Comfy-Org/MiniMax-H3", "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"),
}
P = {}
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(5) as ex:
    futs = {k: ex.submit(hf_hub_download, repo, fn, local_dir=M) for k, (repo, fn) in F.items()}
    for k, f in futs.items():
        try: P[k] = f.result(); log("got", k, round(os.path.getsize(P[k]) / 2**30, 2), "GiB")
        except Exception as e: log("download failed", k, e)
res["download_sec"] = round(time.time() - td); save()
os.makedirs(f"{M}/loras", exist_ok=True)
if "lora" in P: shutil.copy(P["lora"], f"{M}/loras/turbo8.safetensors")

W, H = cfg.get("w", 832), cfg.get("h", 480)
FR = cfg.get("frames", 97)
clips = cfg.get("clips") or []
base = (f'{CLI} -M vid_gen --diffusion-model {P["dit"]} --llm {P["te"]} --vae {P["vae"]} --audio-vae {P["avae"]} '
        f'{BACKEND} --offload-to-cpu --diffusion-fa --cfg-scale 1.0 -W {W} -H {H} --fps 24 --video-frames {FR} '
        f'--rng cpu --seed 42 -v')
turbo_ok = None
for c in clips:
    name = c["name"]; img = f"/tmp/{name}.jpg"
    urllib.request.urlretrieve(c["image_url"], img)
    prompt = c["prompt"].replace('"', "'")
    tries = []
    if turbo_ok is not False and "lora" in P:
        tries.append(("turbo8", f'{base} --lora-model-dir {M}/loras --steps 8 -p "<lora:turbo8:1> {prompt}"'))
    tries.append(("plain20", f'{base} --steps 20 -p "{prompt}"'))
    for tag, cmd in tries:
        tc = time.time(); avi = f"/tmp/{name}_{tag}.avi"
        r = sh(f'{cmd} -i {img} -o {avi} > /tmp/{name}_{tag}.log 2>&1')
        sec = round(time.time() - tc)
        outs = sorted(glob.glob(f"/tmp/{name}_{tag}*.avi") + glob.glob(f"/tmp/{name}_{tag}*.mp4"), key=os.path.getmtime)
        if r.returncode == 0 and outs:
            mp4 = f"{OUT}/{name}.mp4"
            sh(f'ffmpeg -nostdin -loglevel error -y -i {outs[-1]} -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac {mp4}')
            res[name] = {"mode": tag, "sec": sec, "frames": FR, "size": f"{W}x{H}"}
            if tag == "turbo8": turbo_ok = True
            log(name, "done", tag, sec, "s"); break
        sh(f"tail -40 /tmp/{name}_{tag}.log"); shutil.copy(f"/tmp/{name}_{tag}.log", OUT)
        res[name] = {"mode": tag, "FAILED": True, "sec": sec}
        if tag == "turbo8": turbo_ok = False
    save()
sh("nvidia-smi; free -g")
log("all done"); save()
