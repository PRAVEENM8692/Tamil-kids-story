# Kaggle GPU test: Wan 2.2 TI2V 5B (text->video and image->video), fp16 + CPU offload for T4/P100.
import subprocess, sys, time, json, os, traceback
t0 = time.time()
def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.35", "transformers", "accelerate", "ftfy", "imageio-ffmpeg"], check=True)
import torch
log("torch", torch.__version__, "gpu", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NONE")
from diffusers import WanPipeline, WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video, load_image
cfg = {}  # __CFG__
W, H = cfg.get("w", 832), cfg.get("h", 480)
FRAMES, STEPS = cfg.get("frames", 49), cfg.get("steps", 30)
PROMPT = cfg.get("prompt", "Comic book style, 1950s Madras street at night, a police inspector in khaki uniform with a torch walks slowly toward a dark old building, rain falling, light flickering, cinematic camera slowly pushing in, dramatic shadows")
NEG = "blurry, distorted face, extra limbs, text, watermark, low quality, static"
mid = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
dt = torch.float16
vae = AutoencoderKLWan.from_pretrained(mid, subfolder="vae", torch_dtype=torch.float32)
# picture mode loads ONLY the image-to-video pipeline (a second pipeline on top ran Kaggle out of RAM)
PIC_MODE = bool(cfg.get("clips"))
pipe = (WanImageToVideoPipeline if PIC_MODE else WanPipeline).from_pretrained(mid, vae=vae, torch_dtype=dt)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling(); pipe.vae.enable_slicing()   # VAE decode in tiles: keeps the 16 GB T4 from running out
except Exception as e:
    log("vae tiling not available:", e)
log("model loaded")
res = {"gpu": torch.cuda.get_device_name(0), "w": W, "h": H, "frames": FRAMES, "steps": STEPS}
os.makedirs("/kaggle/working/out", exist_ok=True)
# cfg["clips"] = [{"name": "sullan_01", "image_url": ..., "prompt": ...}, ...] animates episode pictures; otherwise the old t2v/i2v test
if cfg.get("clips"):
    jobs = [(c["name"], c["image_url"], c.get("prompt") or PROMPT) for c in cfg["clips"]]
else:
    jobs = [("t2v", None, PROMPT)] + ([("i2v", cfg["image_url"], PROMPT)] if cfg.get("image_url") else [])
i2v_pipe = None
for name, img, prompt in jobs:
    try:
        s = time.time()
        kw = dict(prompt=prompt, negative_prompt=NEG, height=H, width=W, num_frames=FRAMES,
                  num_inference_steps=STEPS, guidance_scale=5.0)
        run = pipe
        if img:
            kw["image"] = load_image(img).convert("RGB").resize((W, H))
            if PIC_MODE:
                run = pipe
            else:
                if i2v_pipe is None:
                    i2v_pipe = WanImageToVideoPipeline.from_pipe(pipe)
                    i2v_pipe.enable_model_cpu_offload()
                run = i2v_pipe
        if PIC_MODE:
            # Encode the text first, then push the 11 GB text encoder back to CPU: in image-to-video the VAE
            # runs before the transformer, so the offload hooks would otherwise keep both on the 16 GB T4.
            with torch.no_grad():
                pe, ne = run.encode_prompt(prompt, negative_prompt=NEG, do_classifier_free_guidance=True, device="cuda")
            run.maybe_free_model_hooks(); torch.cuda.empty_cache()
            kw.pop("prompt"); kw.pop("negative_prompt")
            kw["prompt_embeds"], kw["negative_prompt_embeds"] = pe, ne
        frames = run(**kw).frames[0]
        p = f"/kaggle/working/out/{name}.mp4"
        export_to_video(frames, p, fps=24)
        res[name] = round(time.time() - s, 1)
        log(name, "done in", res[name], "s")
        json.dump(res, open("/kaggle/working/out/result.json", "w"), indent=1)
    except Exception as e:
        traceback.print_exc()
        res[name] = "FAILED: " + str(e)[:300]
        e = None
    import gc; gc.collect(); torch.cuda.empty_cache()
res["total_s"] = round(time.time() - t0, 1)
json.dump(res, open("/kaggle/working/out/result.json", "w"), indent=1)
log(res)
