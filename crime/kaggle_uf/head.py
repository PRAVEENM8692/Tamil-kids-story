# Kaggle free-GPU kernel: MiniMax H3 + pi-H3 (2 steps) + TheBuildAI two-GPU engine on ComfyUI, headless (no web page).
# Built from the MIT notebook "Ultra Fast MiniMax H3" (free-ai-notebooks, TheBuildAI). Cells are inlined by build_kernel.py.
# Models are cached in the Kaggle dataset <user>/h3-uf-models: first run downloads (~42 GB) and uploads it in the background,
# later runs just mount it.
import os, sys, json, time, glob, shutil, subprocess, threading, uuid, random, signal
os.environ["KAGGLE_KERNEL_RUN_TYPE"] = "script"      # the notebook's cell 1 patches get_ipython() when this is "Batch"
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)
cfg = {}  # __CFG__
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True)
RES = {}
def save_res(): json.dump(RES, open(f"{OUT}/result.json", "w"), indent=1)
DS_SLUG = "h3-uf-models"
