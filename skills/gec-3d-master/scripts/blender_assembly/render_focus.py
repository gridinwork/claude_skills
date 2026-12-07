import bpy, math, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
prefix = a[0]; ctr = Vector((float(a[1]), float(a[2]), float(a[3]))); size = float(a[4]); xray = len(a) > 5 and a[5] == "xray"
views = a[6].split(",") if len(a) > 6 else ["iso", "front", "side", "top"]
sc = bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith("Метки"): c.hide_viewport = True; c.hide_render = True
    if c.name.startswith("Каркас"): c.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True
sc.display.shading.show_xray = xray; sc.display.shading.xray_alpha = 0.35
sc.render.resolution_x = 1600; sc.render.resolution_y = 1100
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sc.display.shading.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.clip_end = 10000; cam.data.type = "ORTHO"
V = {"iso": (35, 25), "front": (0, 0), "side": (90, 0), "top": (0, 89), "back": (180, 0), "iso2": (215, 25)}
for v in views:
    az, el = V[v]
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = ctr + d * 1500
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = size
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}_{v}.png"
    bpy.ops.render.render(write_still=True)
