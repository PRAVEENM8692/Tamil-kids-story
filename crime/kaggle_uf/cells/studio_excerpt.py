def fill_defaults(graph):
    """Adds required inputs this notebook does not set, with the node's own default."""
    def fill(node, specs, prefix=""):
        for name, spec in specs.items():
            key = prefix + name
            kind, meta = spec[0], (spec[1] if len(spec) > 1 else {})
            options = meta.get("options") or []
            if key not in node["inputs"]:
                if "default" in meta:
                    node["inputs"][key] = meta["default"]
                elif isinstance(kind, list) and kind:
                    node["inputs"][key] = kind[0]
                elif options:
                    node["inputs"][key] = options[0].get("key") if isinstance(options[0], dict) else options[0]
                else:
                    raise RuntimeError(f"{node['class_type']}: required input '{key}' has no default")
            for option in options:          # dynamic combos (SaveVideo.format) carry inputs of their own
                if isinstance(option, dict) and option.get("key") == node["inputs"][key]:
                    fill(node, option.get("inputs", {}).get("required", {}), key + ".")
    for node in graph.values():
        fill(node, OBJECT_INFO[node["class_type"]]["input"].get("required", {}))
    return graph

def build_graph(prompt, width, height, frames, steps, seed, first=None, last=None, attention="int8",
                prefix="ultra_fast_h3/video"):
    """The pi-H3 authors' DWD workflow (2 or 4 steps), with the TheBuildAI two-GPU engine after the model patches."""
    cond = {"clip": ["clip", 0], "vae": ["vae", 0], "prompt": prompt, "width": int(width), "height": int(height),
            "length": int(frames)}
    g = {
        "unet": ("UNETLoader", {"unet_name": DIT, "weight_dtype": "default"}),
        "clip": ("CLIPLoader", {"clip_name": TEXT_ENCODER, "type": "minimax"}),
        "vae": ("VAELoader", {"vae_name": VIDEO_VAE}),
        "avae": ("VAELoader", {"vae_name": AUDIO_VAE}),
        "adapter": ("Load LakonLab Adapter", {"model": ["unet", 0], "adapter_name": ADAPTERS[steps], "adapter_strength": 1.0}),
        "shift": ("MiniMaxH3SigmaShift", {"model": ["adapter", 0], "shift_video": 12.0, "shift_audio": 3.0}),
        "engine": ("TBA H3 Engine", {"model": ["shift", 0], "unet_name": DIT, "fp16_guard": True,
                                     "gpu0_heads": GPU0_HEADS, "gpu0_ffn": GPU0_FFN, "attention": attention}),
    }
    if first:
        g["first"] = ("LoadImage", {"image": first})
        cond["first_frame"] = ["first", 0]
    if last:
        g["last"] = ("LoadImage", {"image": last})
        cond["last_frame"] = ["last", 0]
    g.update({
        "cond": ("MiniMaxH3ImageToVideo", cond),
        "sigmas": ("pi-Flow Scheduler", {"model": ["engine", 0], "steps": int(steps), "min_raw_t": 0.0,
                                         "max_raw_t": MAX_RAW_T[steps], "final_step_size_scale": FINAL_STEP_SIZE_SCALE}),
        "guider": ("BasicGuider", {"model": ["engine", 0], "conditioning": ["cond", 0]}),
        "sampler": ("KSamplerSelect", {"sampler_name": "euler"}),
        "noise": ("RandomNoise", {"noise_seed": int(seed)}),
        "sample": ("SamplerCustomAdvanced", {"noise": ["noise", 0], "guider": ["guider", 0], "sampler": ["sampler", 0],
                                             "sigmas": ["sigmas", 0], "latent_image": ["cond", 1]}),
        "frames": ("DWD Decode", {"samples": ["sample", 0]}),
        "audio": ("VAEDecodeAudio", {"samples": ["sample", 0], "vae": ["avae", 0]}),
        "aguard": ("TBA Audio Guard", {"audio": ["audio", 0]}),
        "video": ("CreateVideo", {"images": ["frames", 0], "audio": ["aguard", 0], "fps": 24.0}),
        "save": ("TBA Fast Save Video", {"video": ["video", 0], "filename_prefix": prefix, "preset": "veryfast"}),
    })
    return fill_defaults({k: {"class_type": c, "inputs": dict(i)} for k, (c, i) in g.items()})


def build_prompt(scene, sound="", music=""):
    return (f"integrated_multimodal_description: [Shot 1] {scene.strip()}\n\n"
            f"overall_soundscape: {(sound or '').strip() or 'N/A'}\n\n"
            f"non_diegetic_music: {(music or '').strip() or 'N/A'}")

