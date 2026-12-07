# blender -b file --python render_frames_ee.py -- префикс "кадр:вид:размер:cx:cy:cz[:fov]" ...
import bpy, sys, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--")+1:]
prefix = a[0]; jobs = [x for x in a[1:] if not x.startswith('pose=')]
pose = [x for x in a[1:] if x.startswith('pose=')]
sc = bpy.context.scene
if pose:
    cc = bpy.data.objects['УПРАВЛЕНИЕ_суставами']; cc.animation_data.action = None
    for k, v in zip(('J1','J2','J3','J4','J5','J6'), [float(t) for t in pose[0][5:].split(',')]): cc[k] = v
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith("Метки"): c.hide_viewport = True; c.hide_render = True
    if c.name.startswith("Каркас"): c.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("URDF_", "hole_")): o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True
sc.render.resolution_x = 1500; sc.render.resolution_y = 1000
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sc.display.shading.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.clip_end = 20000; cam.data.type = "ORTHO"
V = {"iso": (35, 25), "front": (0, 0), "side": (90, 0), "top": (0, 89), "iso2": (-35, 25), "iso3": (145, 25)}
for j in jobs:
    p = j.split(":"); f = int(p[0]); v = p[1]; size = float(p[2]); ctr = Vector((float(p[3]), float(p[4]), float(p[5])))
    fov = len(p) > 6 and p[6] == "fov"
    for o in bpy.data.objects:
        if o.name.startswith(("Поле_зрения", "Луч_лазера")):
            o.hide_render = not fov
            if fov:
                o.display_type = "SOLID"
                for m in o.modifiers: m.show_render = True
    if not pose: sc.frame_set(f)
    else: cc.update_tag()
    bpy.context.view_layer.update()
    az, el = V[v]
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = ctr + d * 3000
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = size
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}_f{f:03d}_{v}.png"
    bpy.ops.render.render(write_still=True)
