# ---- first run: upload the models to a Kaggle dataset in the background (hard links, no copy) ----
def _upload_models():
    try:
        user = cfg["kaggle_user"]
        os.makedirs("/root/.kaggle", exist_ok=True)
        json.dump({"username": user, "key": cfg["kaggle_key"]}, open("/root/.kaggle/kaggle.json", "w"))
        os.chmod("/root/.kaggle/kaggle.json", 0o600)
        if str(cfg["kaggle_key"]).startswith("KGAT_"): os.environ["KAGGLE_API_TOKEN"] = cfg["kaggle_key"]
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "kaggle"], check=False)
        ds = WORK_ROOT / "ds_up"; shutil.rmtree(ds, ignore_errors=True); ds.mkdir(parents=True)
        for repo, rev, rel, sub, size, digest in FILES:
            os.link(COMFY_HOME / "models" / sub / Path(rel).name, ds / Path(rel).name)
        json.dump({"title": DS_SLUG, "id": f"{user}/{DS_SLUG}", "licenses": [{"name": "other"}]}, open(ds / "dataset-metadata.json", "w"))
        t = time.time()
        r = subprocess.run(["kaggle", "datasets", "create", "-p", str(ds)], capture_output=True, text=True)
        log("dataset upload finished in", round(time.time() - t), "s:", (r.stdout + r.stderr)[-400:])
        RES["dataset_upload"] = {"sec": round(time.time() - t), "rc": r.returncode, "msg": (r.stdout + r.stderr)[-400:]}
    except Exception as e:
        log("dataset upload failed:", repr(e)); RES["dataset_upload"] = {"error": repr(e)}
    save_res()
UPLOAD_THREAD = None
if not CACHED and cfg.get("kaggle_user"):
    UPLOAD_THREAD = threading.Thread(target=_upload_models, daemon=False); UPLOAD_THREAD.start()
RES["download_done_sec"] = round(time.time() - T0); save_res()
