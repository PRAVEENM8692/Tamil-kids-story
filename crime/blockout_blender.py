# Blender block-out for every scene: crude clay-style 3D layout + cinematic camera angle.
# Renders frame A (start of the camera move) and frame B (end) per shot -> out/NN_a.png, NN_b.png
import bpy, sys, json, math, random, os
case = sys.argv[sys.argv.index("--") + 1]
only = {int(x) for x in (sys.argv[sys.argv.index("--") + 2] if len(sys.argv) > sys.argv.index("--") + 2 else "").split(",") if x}
data = json.load(open(f"crime/{case}/scenes.json"))
os.makedirs("out", exist_ok=True)

def mat(rgb, emit=0):
    m = bpy.data.materials.new("m"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = emit
    return m
M = {}
def get(name, rgb, emit=0):
    if name not in M: M[name] = mat(rgb, emit)
    return M[name]
def put(obj, m): obj.data.materials.append(m); return obj
def box(loc, sc, m):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object; o.scale = sc; return put(o, m)
def cyl(loc, r, h, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot); return put(bpy.context.object, m)
def ball(loc, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=16, ring_count=8); return put(bpy.context.object, m)
def cone(loc, r, h, m):
    bpy.ops.mesh.primitive_cone_add(radius1=r, depth=h, location=loc); return put(bpy.context.object, m)

def tiger(x, y, rot=0):
    o = get("tiger", (0.8, 0.35, 0.05)); d = get("dark", (0.05, 0.04, 0.03))
    parts = [box((x, y, 0.8), (0.9, 0.3, 0.35), o), ball((x + 1.05, y, 0.95), 0.3, o)]
    for dx in (-0.6, 0.6):
        for dy in (-0.2, 0.2): parts.append(cyl((x + dx, y + dy, 0.35), 0.1, 0.7, o))
    parts.append(cyl((x - 1.3, y, 0.9), 0.06, 1.0, d, (0, 1.2, 0)))
    for i in range(5): parts.append(box((x - 0.5 + i * 0.25, y, 1.16), (0.03, 0.31, 0.02), d))
    return parts
def person(x, y, rgb):
    m = get("p%s" % str(rgb), rgb); s = get("skin", (0.45, 0.3, 0.2))
    cyl((x, y, 0.85), 0.22, 1.2, m); ball((x, y, 1.62), 0.16, s)
def cage(x, y, w=3, d=2, h=2):
    m = get("iron", (0.12, 0.12, 0.13))
    for i in range(9):
        t = i / 8
        cyl((x - w / 2 + w * t, y - d / 2, h / 2), 0.03, h, m); cyl((x - w / 2 + w * t, y + d / 2, h / 2), 0.03, h, m)
    for t in (0, 1): cyl((x - w / 2 + w * t, y, h / 2), 0.03, h, m)
    box((x, y, h), (w / 2, d / 2, 0.03), m); box((x, y, 0.02), (w / 2, d / 2, 0.02), m)
def tree(x, y, s=1):
    cyl((x, y, 1.5 * s), 0.25 * s, 3 * s, get("trunk", (0.18, 0.1, 0.05))); cone((x, y, 4.2 * s), 1.6 * s, 3.6 * s, get("leaf", (0.07, 0.22, 0.08)))
def wall(x, y, w=16, h=3, rot=0):
    o = box((x, y, h / 2), (w / 2, 0.25, h / 2), get("wall", (0.55, 0.53, 0.5))); o.rotation_euler[2] = rot
def gate(x, y):
    m = get("iron", (0.12, 0.12, 0.13))
    box((x - 2.2, y, 1.6), (0.3, 0.3, 1.6), get("wall", (0.55, 0.53, 0.5))); box((x + 2.2, y, 1.6), (0.3, 0.3, 1.6), get("wall", (0.55, 0.53, 0.5)))
    for i in range(9): cyl((x - 1.9 + i * 0.475, y, 1.4), 0.04, 2.8, m)
def vehicle(x, y, big=False, rot=0):
    m = get("van", (0.8, 0.8, 0.78)); l = 2.6 if big else 1.8
    box((x, y, 1.0), (l, 0.9, 0.7), m); box((x + l * 0.55, y, 1.7), (l * 0.45, 0.85, 0.5), get("glass", (0.1, 0.15, 0.2)))
    for dx in (-l * 0.6, l * 0.6):
        for dy in (-0.9, 0.9): cyl((x + dx, y + dy, 0.35), 0.35, 0.2, get("dark", (0.05, 0.04, 0.03)), (math.pi / 2, 0, 0))
def drone(x, y, z):
    m = get("dark", (0.05, 0.04, 0.03)); box((x, y, z), (0.3, 0.3, 0.06), m)
    for dx in (-0.4, 0.4):
        for dy in (-0.4, 0.4): cyl((x + dx, y + dy, z + 0.08), 0.18, 0.02, m)
def elephant(x, y):
    m = get("ele", (0.35, 0.35, 0.37))
    box((x, y, 1.9), (1.6, 0.8, 1.0), m); box((x + 1.8, y, 2.2), (0.6, 0.5, 0.6), m); cyl((x + 2.4, y, 1.4), 0.2, 1.8, m)
    for dx in (-1.1, 1.1):
        for dy in (-0.5, 0.5): cyl((x + dx, y + dy, 0.7), 0.3, 1.4, m)
def screens(x, y):
    for i in range(4):
        for j in range(2): box((x - 1.5 + i * 1.0, y, 1.2 + j * 0.8), (0.45, 0.04, 0.3), get("scr", (0.3, 0.7, 0.9), 4))
    box((x, y + 0.4, 0.4), (2.4, 0.5, 0.4), get("desk", (0.2, 0.2, 0.2)))

def build(shot):
    bpy.ops.wm.read_factory_settings(use_empty=True); M.clear()
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 10
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.view_settings.view_transform = "Standard"
    txt = (shot["scene"] + " " + " ".join(shot.get("chars", []))).lower(); mood = shot["mood"].lower()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    col = (0.04, 0.08, 0.12) if "blue" in mood or "teal" in mood else (0.18, 0.05, 0.04) if "red" in mood else (0.35, 0.28, 0.15) if "gold" in mood or "warm" in mood else (0.12, 0.12, 0.12)
    w.node_tree.nodes["Background"].inputs[0].default_value = (*col, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 2.0
    bpy.ops.object.light_add(type="SUN", rotation=(0.8, 0.2, 0.6)); bpy.context.object.data.energy = 2.5
    ground = get("ground", tuple(c * 0.5 + 0.06 for c in col)); bpy.ops.mesh.primitive_plane_add(size=120); put(bpy.context.object, ground)
    rnd = random.Random(shot["n"])
    has = lambda *ws: any(k in txt for k in ws)
    # layout
    subject = (0, 0, 1.0)
    if has("tiger") or "TIGER" in shot.get("chars", []):
        tiger(0, 0); subject = (0.5, 0, 0.9)
    elif has("cage", "lock", "bars"):
        cage(0, 0); subject = (0, 0, 1.0)
    elif has("van", "truck", "bus", "vehicle", "jeep"):
        vehicle(0, 0, has("truck", "bus")); subject = (0, 0, 1.0)
    elif has("elephant", "kumki"):
        elephant(0, 0); subject = (0.5, 0, 1.8)
    elif has("screen", "monitor", "control room", "cctv"):
        screens(0, 2); subject = (0, 2, 1.5)
    elif has("gate", "wall"):
        gate(0, 0); subject = (0, 0, 1.4)
    else:
        subject = (0, 0, 1.2)
    if "tiger" in txt and has("cage", "caged"): cage(0.4, 0, 4, 2.6, 2.2)
    n_people = 0
    for c in shot.get("chars", []):
        if c == "TIGER": continue
        rgb = {"OFFICER": (0.25, 0.3, 0.15), "VET": (0.85, 0.85, 0.8), "DRIVER": (0.5, 0.4, 0.25), "WORKER": (0.3, 0.3, 0.5), "COP": (0.6, 0.5, 0.3)}.get(c, (0.4, 0.4, 0.4))
        person(-2.2 + n_people * 1.2, -3.0 - n_people * 0.3, rgb); n_people += 1
    if has("officers", "personnel", "team", "commando", "soldiers", "crowd", "villagers"):
        for i in range(8): person(-5 + i * 1.4, -4 - rnd.random() * 3, (0.25, 0.3, 0.15))
    if has("elephant", "kumki") and subject != (0.5, 0, 1.8): elephant(6, 5)
    if has("drone"): drone(1, 2, 5); drone(-3, 4, 7)
    if has("wall", "campus", "boundary", "fence"): wall(0, 8)
    if has("gate") and not has("tiger"): gate(5, 6)
    if has("road", "highway", "street", "divider"):
        box((0, 0, 0.01), (40, 3.5, 0.01), get("road", (0.08, 0.08, 0.09))); box((0, 0, 0.12), (40, 0.12, 0.1), get("wall", (0.55, 0.53, 0.5)))
    aerial = has("drone", "aerial", "canopy", "top-down", "overhead")
    forest = has("forest", "jungle", "trees", "undergrowth", "bush", "trail", "camera trap", "night", "dawn", "dusk") or not has("room", "office", "lab", "control")
    # camera
    shot_t = shot["shot"]; cam_t = shot.get("cam", "").lower()
    dist, h, lens = {"closeup": (2.6, 1.0, 50), "extreme closeup": (1.4, 0.9, 50), "wide": (13, 3, 28), "medium": (6, 1.6, 35), "low": (5, 0.25, 24),
                     "top": (3, 15, 30), "pov": (4, 1.6, 30), "over": (4, 1.9, 40), "silhouette": (9, 0.6, 35), "establishing": (15, 4, 25)}.get(shot_t, (7, 1.8, 32))
    if "top" in shot_t or "aerial" in txt or "overhead" in txt: dist, h, lens = 3, 24, 30
    az = math.radians(rnd.choice([-40, -20, 20, 40, 65, -65]) if shot_t not in ("pov",) else 0) + math.pi * 1.5
    if shot['n'] in (17, 28, 44): az += 1.3; dist *= 1.6
    def place(d, hh, lat=0.0):
        return (subject[0] + math.cos(az) * d + lat * math.cos(az + math.pi / 2), subject[1] + math.sin(az) * d + lat * math.sin(az + math.pi / 2), hh)
    a = [dist, h, 0.0]; b = [dist, h, 0.0]
    if "push" in cam_t or "forward" in cam_t or "zoom in" in cam_t: a[0], b[0] = dist * 1.35, dist * 0.8
    elif "pull" in cam_t or "back" in cam_t: a[0], b[0] = dist * 0.8, dist * 1.35
    elif "crane up" in cam_t or "rise" in cam_t: a[1], b[1] = h * 0.6, h * 1.9
    elif "crane down" in cam_t: a[1], b[1] = h * 1.9, h * 0.6
    elif "tilt up" in cam_t: a[1], b[1] = h * 0.4, h * 1.3
    elif "tilt down" in cam_t: a[1], b[1] = h * 1.5, h * 0.7
    elif "pan" in cam_t or "track" in cam_t or "orbit" in cam_t or "arc" in cam_t: a[2], b[2] = -dist * 0.35, dist * 0.35
    else: a[0], b[0] = dist * 1.12, dist * 0.92
    far = max(a[0], b[0]); cx, cy = math.cos(az), math.sin(az)
    def clear(x, y):  # keep trees out of the subject area and the camera corridor
        if math.hypot(x - subject[0], y - subject[1]) < 4.5: return False
        t = max(0, min(far + 2, (x - subject[0]) * cx + (y - subject[1]) * cy))
        return math.hypot(x - subject[0] - t * cx, y - subject[1] - t * cy) > 3.5
    if aerial:
        for i in range(160):
            x, y = rnd.uniform(-25, 25), rnd.uniform(-25, 25)
            if math.hypot(x - subject[0], y - subject[1]) > 4.5: tree(x, y, rnd.uniform(0.8, 1.4))
    elif forest:
        k = 0
        while k < 34:
            x, y = rnd.uniform(-28, 28), rnd.uniform(-28, 28)
            if clear(x, y): tree(x, y, rnd.uniform(0.8, 1.5)); k += 1
    bpy.ops.object.empty_add(location=subject); tgt = bpy.context.object
    cam = bpy.data.cameras.new("c"); cam.lens = lens; co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    tc = co.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    for tag, p in (("a", a), ("b", b)):
        co.location = place(p[0], p[1], p[2]); bpy.context.view_layer.update()
        sc.render.filepath = f"out/{shot['n']:02d}_{tag}.png"; bpy.ops.render.render(write_still=True)

for s in data["shots"]:
    if only and s["n"] not in only: continue
    try: build(s); print("ok", s["n"], flush=True)
    except Exception as e: print("FAILED", s["n"], repr(e), flush=True)
