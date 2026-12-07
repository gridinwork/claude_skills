# blender -b PAROL6_assembly.blend --python make_motion_demo.py -- OUT.blend [ratio]
# Демо движений манипулятора: рельс J0, суставы J1-J6, захват, стол (поворот/наклон/вращение/тиски), затем совместное движение.
# Основная модель НЕ сохраняется; результат облегчён (decimate) и пишется в OUT.blend. Пределы суставов в модели не заданы - диапазоны демонстрационные.
import bpy, sys, math
a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; RATIO = float(a[1]) if len(a) > 1 else 0.2
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]; t = bpy.data.objects["СТОЛ_управление"]
for o in (c, t):
    if o.animation_data: o.animation_data_clear()
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6", "Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 100.0
for k in ("Стол_поворот", "Стол_наклон", "Стол_вращение", "Тиски_А", "Тиски_Б"): t[k] = 0.0

def key(o, prop, pts):
    for f, v in pts:
        o[prop] = float(v); o.keyframe_insert('["%s"]' % prop, frame=f)
    fc = o.animation_data.action.fcurves
    for q in fc:
        if q.data_path == '["%s"]' % prop:
            for kp in q.keyframe_points: kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
def swing(o, prop, f0, vals, step=30, hold=0):
    pts = [(f0, 0)]; f = f0
    for v in vals: f += step; pts.append((f, v))
    return pts, f
S = {}
# 1. рельс
p, e = swing(c, "J0", 60, [425, -330, 0], 60); key(c, "J0", [(1, 0)] + p)
# 2. суставы по очереди
f = e + 20
for prop, vals in (("J1", [120, -120, 0]), ("J2", [-50, 35, 0]), ("J3", [-70, 50, 0]), ("J4", [90, -90, 0]), ("J5", [70, -70, 0]), ("J6", [180, -180, 0])):
    p, e2 = swing(c, prop, f, vals, 30); key(c, prop, [(1, 0)] + p if prop == "J1" else [(1, 0)] + p); f = e2 + 10
# 3. захват
key(c, "Захват_раскрытие", [(1, 100), (f, 100), (f + 30, 0), (f + 60, 100)]); key(c, "Прогиб_пальца", [(1, 0), (f, 0), (f + 60, 4), (f + 90, 0)]); f += 100
# 4. стол
tf = f
key(t, "Стол_поворот", [(1, 0), (tf, 0), (tf + 40, 40), (tf + 100, -40), (tf + 140, 0)])
key(t, "Стол_наклон", [(1, 0), (tf + 150, 0), (tf + 220, 90), (tf + 290, 0)])
key(t, "Стол_вращение", [(1, 0), (tf + 300, 0), (tf + 420, 360), (tf + 430, 360)])
key(t, "Тиски_А", [(1, 0), (tf + 440, 0), (tf + 480, 75), (tf + 520, 0)]); key(t, "Тиски_Б", [(1, 0), (tf + 440, 0), (tf + 480, 75), (tf + 520, 0)])
f = tf + 540
# 5. совместное движение
cf = f
key(c, "J0", [(cf, 0), (cf + 120, 300), (cf + 240, -200), (cf + 330, 0)])
key(c, "J1", [(cf, 0), (cf + 80, 60), (cf + 160, -60), (cf + 240, 90), (cf + 330, 0)])
key(c, "J2", [(cf, 0), (cf + 100, -40), (cf + 200, 20), (cf + 330, 0)])
key(c, "J3", [(cf, 0), (cf + 100, -50), (cf + 220, 30), (cf + 330, 0)])
key(c, "J5", [(cf, 0), (cf + 120, 50), (cf + 240, -50), (cf + 330, 0)])
key(c, "J6", [(cf, 0), (cf + 330, 360)])
key(t, "Стол_наклон", [(cf, 0), (cf + 110, 45), (cf + 220, 20), (cf + 330, 0)])
key(t, "Стол_вращение", [(cf, 0), (cf + 330, 180)])
END = cf + 360
sc.frame_start, sc.frame_end, sc.render.fps = 1, END, 30
print("END", END, "tf", tf, "cf", cf)

# ---- убрать лишнее ----
hide_cols = ("Метки_отверстий", "Детали_STL (не размещены)", "Каркас_URDF", "Обход поля", "Старый пневмозахват", "Электроника")
for col in bpy.data.collections:
    if col.name.startswith(hide_cols): col.hide_viewport = True; col.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("Объект", "Рабочий_объём", "Траектория", "Контур_слоя")): o.hide_viewport = True; o.hide_render = True
for o in list(bpy.data.objects):
    if o.type in ("MESH", "CURVE") and (o.hide_viewport or (o.users_collection and all(cc.hide_viewport for cc in o.users_collection))):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
# ---- облегчение ----
n0 = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
for o in list(bpy.data.objects):
    if o.type == "MESH" and len(o.data.polygons) > 8000:
        if o.data.users > 1: o.data = o.data.copy()
        md = o.modifiers.new("dec", "DECIMATE"); md.ratio = RATIO if len(o.data.polygons) > 40000 else max(RATIO, 0.3)
        for q in bpy.context.view_layer.objects: q.select_set(False)
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        try: bpy.ops.object.modifier_apply(modifier="dec")
        except Exception as ex: print("dec fail", o.name, ex)
bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
print("POLY", n0, "->", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"))

# ---- камера и вид ----
from mathutils import Vector
cam = bpy.data.objects["Camera"]; cam.parent = None
if cam.animation_data: cam.animation_data_clear()
for k in list(cam.constraints): cam.constraints.remove(k)
cam.data.type = "PERSP"; cam.data.lens = 28; cam.data.clip_start = 20; cam.data.clip_end = 30000
ctr = Vector((50, 0, 120)); dirn = Vector((-0.55, -0.85, 0.5)).normalized()
cam.location = ctr + dirn * 1550; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-dirn).to_track_quat("-Z", "Y")
sc.camera = cam; sc.frame_set(1)
for w in bpy.context.window_manager.windows:
    for ar in w.screen.areas:
        if ar.type == "VIEW_3D":
            for sp in ar.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "SOLID"; sp.shading.light = "STUDIO"; sp.shading.color_type = "OBJECT"; sp.shading.show_cavity = False
                    sp.overlay.show_overlays = False; sp.region_3d.view_perspective = "CAMERA"; sp.clip_end = 30000
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("MOTION_OK", OUT)
