# Рендер анимации в PNG-кадры (Workbench): blender -b PAROL6_assembly.blend --python render_anim.py -- папка шаг [az el size]
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
out, step = a[0], int(a[1]); az, el, size = (float(a[2]), float(a[3]), float(a[4])) if len(a) > 4 else (25.0, 38.0, 1750.0)
sc = bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith(("Метки", "Каркас")): c.hide_viewport = True; c.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("URDF_", "hole_", "Подпись", "Поле_зрения", "Луч_лазера")): o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = False; sh.show_xray = False
sc.render.resolution_x = 1280; sc.render.resolution_y = 720
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sh.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = size
d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
cam.location = Vector((47, 0, 60)) + d * 3000; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
cam.data.clip_start = 100; cam.data.clip_end = 6000
n = 0
for f in range(1, sc.frame_end + 1, step):
    sc.frame_set(f)
    sc.render.filepath = f"{out}/f{n:05d}.png"; bpy.ops.render.render(write_still=True); n += 1
print("ANIM_DONE", n)
