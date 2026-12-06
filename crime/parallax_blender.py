import bpy, sys, math
img, depth, prefix, secs, idx = sys.argv[sys.argv.index("--") + 1:]
secs, idx, fps = float(secs), int(idx), 24
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 4; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = 1280, 720, fps
sc.frame_start, sc.frame_end = 1, int(secs * fps)
sc.render.image_settings.file_format = "PNG"; sc.render.filepath = prefix + "_"
sc.view_settings.view_transform = "Standard"
# grid plane 16:9, displaced by depth (near = bright)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=112, size=1)
p = bpy.context.object; p.scale = (16 / 9 * 2, 2, 1)
bpy.ops.object.shade_smooth()
tex = bpy.data.textures.new("d", "IMAGE"); tex.image = bpy.data.images.load(depth)
m = p.modifiers.new("disp", "DISPLACE"); m.texture = tex; m.texture_coords = "UV"; m.strength = 0.5; m.mid_level = 0.0
mat = bpy.data.materials.new("m"); mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()
t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img)
e = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(t.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0]); p.data.materials.append(mat)
# camera: push in slowly with a small sideways arc; alternate direction per picture
cam = bpy.data.cameras.new("c"); cam.lens = 35; co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
s = 1 if idx % 2 == 0 else -1
co.rotation_euler = (0, 0, 0)
co.location = (-0.25 * s, 0, 3.3); co.keyframe_insert("location", frame=1)
co.location = (0.25 * s, 0, 2.7); co.keyframe_insert("location", frame=sc.frame_end)
try:
    for f in co.animation_data.action.fcurves:
        for k in f.keyframe_points: k.interpolation = "LINEAR"
except Exception as ex:
    print("keep default easing:", ex)
bpy.ops.render.render(animation=True)
