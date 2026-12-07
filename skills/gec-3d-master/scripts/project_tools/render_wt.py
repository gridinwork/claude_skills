# Рендер стола: blender -b file --python render_wt.py -- префикс "yaw,наклон,вращение,А,Б" [...] ; камера в мире вокруг центра стола
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
prefix = a[0]; opts = [x for x in a[1:] if x[:2] in ("C=","S=","V=")]; states = [x for x in a[1:] if x not in opts]
CEN = Vector((47, 250, 80)); SCL = 900; VIEWS = ((35, 25), (-60, 20))
for x in opts:
    if x[:2] == "C=": CEN = Vector([float(v) for v in x[2:].split(":")])
    if x[:2] == "S=": SCL = float(x[2:])
    if x[:2] == "V=": VIEWS = tuple(tuple(float(t) for t in p.split(":")) for p in x[2:].split(";"))
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
c["J0"] = 47.5
for o in bpy.data.objects:
    if o.name.startswith(("URDF_", "hole_", "Граница_", "Дуга_", "Круг_", "Предел_", "Размер_", "Подпись", "Поле_зрения", "Луч_лазера", "Рабочее_поле", "Траектория", "Поле_стола", "Рамка_стола", "Рабочий_объём", "Контур_слоя", "Объект", "Место_")): o.hide_render = True
for col in bpy.data.collections:
    if "не размещены" in col.name or col.name.startswith(("Метки", "Каркас")): col.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 1500, 1000
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = SCL; cam.data.clip_start = 100; cam.data.clip_end = 8000
ctrl = bpy.data.objects["СТОЛ_управление"]
for st in states:
    vals = [float(v) for v in st.split(",")]
    for k, v in zip(("Стол_поворот", "Стол_наклон", "Стол_вращение", "Тиски_А", "Тиски_Б"), vals): ctrl[k] = v
    bpy.context.view_layer.update()
    for az, el in VIEWS:
        d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
        cam.location = CEN + d * 3500; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = "G:/GEC/PAROL/3D/screenshots/%s_%s_%d.png" % (prefix, st.replace(",", "_"), az); bpy.ops.render.render(write_still=True)
