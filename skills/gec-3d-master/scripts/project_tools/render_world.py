# Рендер в мировой системе: blender -b file --python render_world.py -- префикс размер cx:cy:cz вид1,вид2 [J0=300 J1=..]  (вид = az:el в градусах)
import bpy, sys, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--")+1:]
prefix, size = a[0], float(a[1]); ctr = Vector([float(v) for v in a[2].split(":")]); views = a[3].split(",")
sc = bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith(("Метки", "Каркас")): c.hide_viewport = True; c.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("URDF_", "hole_", "Граница_", "Дуга_", "Круг_", "Предел_", "Размер_", "Подпись", "Поле_зрения", "Луч_лазера", "Рабочее_поле", "Траектория")): o.hide_render = True
if prefix.endswith("_nt"):
    bpy.data.objects["Стол"].hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.show_xray = False
sc.render.resolution_x = 1600; sc.render.resolution_y = 1000
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sh.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = size
FR = None
for kv in a[4:]:
    k, v = kv.split("=")
    if k == "F": FR = int(v)
    else: bpy.data.objects["УПРАВЛЕНИЕ_суставами"][k] = float(v)
if FR is not None: sc.frame_set(FR)
bpy.data.objects["УПРАВЛЕНИЕ_суставами"].update_tag(); bpy.context.view_layer.update()
for v in views:
    az, el = [float(t) for t in v.split(":")]
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = ctr + d * 3000; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = 100; cam.data.clip_end = 6000
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}_{v.replace(':','_')}.png"; bpy.ops.render.render(write_still=True)
