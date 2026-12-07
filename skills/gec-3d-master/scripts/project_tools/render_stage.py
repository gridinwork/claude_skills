import bpy, math, sys
from mathutils import Vector
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
prefix = args[0] if args else "stage"
sc = bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name: c.hide_viewport = True; c.hide_render = True
    if c.name.startswith("Каркас"): c.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
sc.display.shading.show_cavity = True
sc.render.resolution_x = 1600; sc.render.resolution_y = 1100
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.display.render_aa = "8"
sc.view_settings.view_transform = "Standard"
sc.display.shading.background_type = "WORLD"
objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and "hole_" not in o.name and not any(c.hide_render for c in o.users_collection)]
pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3))); mx = Vector((max(p[i] for p in pts) for i in range(3)))
ctr = (mn + mx) / 2; size = max((mx - mn))
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.clip_end = 10000
cam.data.type = "ORTHO"
def shot(az, el, name, scale=1.15):
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = ctr + d * size * 3
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = size * scale
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}_{name}.png"
    bpy.ops.render.render(write_still=True)
shot(35, 25, "iso"); shot(0, 0, "front"); shot(90, 0, "side"); shot(0, 89, "top")
