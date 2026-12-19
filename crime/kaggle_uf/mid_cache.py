# ---- model cache: use the Kaggle dataset when it is mounted ----
CACHED = False
_dirs = [d for d in glob.glob(f"/kaggle/input/*{DS_SLUG}*") if os.path.isdir(d)]
if _dirs:
    _have = {}
    for _root, _ds, _fs in os.walk(_dirs[0]):
        for _f in _fs: _have[_f] = os.path.join(_root, _f)
    if all(Path(f[2]).name in _have and os.path.getsize(_have[Path(f[2]).name]) == f[4] for f in FILES):
        for repo, rev, rel, sub, size, digest in FILES:
            t = COMFY_HOME / "models" / sub / Path(rel).name
            t.parent.mkdir(parents=True, exist_ok=True)
            if t.exists() or t.is_symlink(): t.unlink()
            t.symlink_to(_have[Path(rel).name])
        CACHED = True
        log("models mounted from dataset", _dirs[0])
RES["models_cached"] = CACHED; save_res()
