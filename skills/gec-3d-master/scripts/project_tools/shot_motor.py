# blender -b X.blend --python shot_motor.py -- PREFIX [J2_motor J4_motor ...]
# Скриншоты мотора с гнездом разъёма и ответным штекером в окружении печатных деталей.
import bpy, sys, math, os
from mathutils import Vector, Matrix
args = sys.argv[sys.argv.index("--") + 1:]
pre = args[0]
names = args[1:] or ["J1_motor", "J2_motor", "J3_motor", "J4_motor", "J5_motor", "J6_motor"]
OUT = "G:/GEC/PAROL/3D/screenshots/motors/"
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6", "J0", "Прогиб_пальца", "Захват_раскрытие"):
    if k in c.keys(): c[k] = 0.0
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects.get("Camera"); cam.parent = None; cam.animation_data_clear(); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 10; cam.data.clip_end = 20000

def ok(o):
    if o.type != "MESH": return False
    if o.name.startswith(("hole_", "Метка", "Подпись", "Поле_", "Луч")): return False
    return bool(o.get("source_file") or o.get("hardware_model") or o.get("model_file"))
allm = [o for o in bpy.data.objects if ok(o)]

def shoot(m, tag, d_local, ext, xray, res=(1100, 900)):
    th = float(m.get("connector_theta", 0))
    Mw = m.evaluated_get(dg).matrix_world
    R = Matrix.Rotation(math.radians(th), 3, "Z")
    L = float(str(m.get("hardware_model")).split("_L")[1].split("_")[0])
    cn_local = R @ Vector((0, 21.15 + 8, -L + 4))
    ctr = Mw @ cn_local
    d = (Mw.to_3x3() @ (R @ Vector(d_local))).normalized()
    near = []
    for o in allm:
        oe = o.evaluated_get(dg)
        bb = [oe.matrix_world @ Vector(v) for v in o.bound_box]
        mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
        mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
        inside = all(mn[i] - 30 < ctr[i] < mx[i] + 30 for i in range(3))
        dist = ((mn + mx) / 2 - ctr).length
        isnear = inside or dist < 130
        screwlike = o.name.startswith(("Болт", "screw_")) and dist > 90
        o.hide_render = not (isnear and not screwlike)
        if o == m: o.color = (0.12, 0.12, 0.14, 1)
        elif "_plug" in o.name: o.color = (1.0, 0.95, 0.2, 1)
        elif o.get("source_file"): o.color = (0.80, 0.82, 0.90, 1)
        elif o.name.startswith(("Болт", "screw_")): o.color = (0.85, 0.2, 0.2, 1)
        else: o.color = (0.55, 0.62, 0.70, 1)
    sh.show_xray = xray; sh.xray_alpha = 0.28
    cam.location = ctr + d * 3000
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = ext
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = OUT + "%s_%s_%s.png" % (pre, m.name, tag)
    bpy.ops.render.render(write_still=True)

for n in names:
    m = bpy.data.objects[n]
    shoot(m, "a_conn", (0, 1, 0.05), 150, False)             # смотрим на гнездо снаружи
    shoot(m, "b_iso", (0.7, 0.8, 0.5), 170, False)
    shoot(m, "c_xray", (0.7, 0.8, 0.5), 170, True)           # сквозь детали, чтобы видеть мотор внутри
print("SHOT_OK")
