# blender -b X.blend --python shot_gripper.py -- PREFIX
import bpy, sys, math, json
from mathutils import Vector, Matrix
pre = sys.argv[sys.argv.index("--") + 1]
OUT = "G:/GEC/PAROL/3D/screenshots/grip/"
import os; os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1","J2","J3","J4","J5","J6","J0","Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 0.0
for o in bpy.data.objects:
    if o.animation_data and o.name != "УПРАВЛЕНИЕ_суставами" and not o.animation_data.drivers: o.animation_data_clear()
bpy.context.view_layer.update()
G = bpy.data.objects["Концевой_узел_G"]
def under(o):
    p = o.parent
    while p:
        if p == G: return True
        p = p.parent
    return False
parts = [o for o in bpy.data.objects if o.type == "MESH" and under(o) and not o.hide_viewport]
def mf(o): return str(o.get("model_file", "")).replace(".stl", "")
COL = {"ee_pinion_m1_z12": (1.0, 0.45, 0.0, 1), "ee_jaw_B": (0.1, 0.55, 0.95, 1), "ee_jaw_A": (0.1, 0.75, 0.35, 1), "ee_jaw_A_carrier": (0.1, 0.75, 0.35, 1), "ee_finger_A_floating": (0.9, 0.2, 0.7, 1),
       "ee_servo_MG90_feedback": (0.03, 0.03, 0.04, 1), "ee_spring_A": (0.9, 0.1, 0.1, 1), "ee_spring_seat": (0.9, 0.1, 0.1, 1), "ee_grub_M3x8": (0.9, 0.1, 0.1, 1), "ee_pad_A": (0.9, 0.8, 0.1, 1), "ee_pad_B": (0.9, 0.8, 0.1, 1),
       "ee_base_plate_servo_camera_mount": (0.80, 0.80, 0.84, 1)}
keep = set(COL)
for o in bpy.data.objects:
    if o.type == "MESH": o.hide_render = True
for o in parts:
    k = mf(o)
    if k in keep: o.hide_render = False; o.color = COL[k]
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects.get("Camera"); cam.parent = None; cam.animation_data_clear(); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 10; cam.data.clip_end = 20000
MG = G.matrix_world
def shoot(name, ldir, center_l, ext, up_l=(0, 0, 1), xray=False, res=(1100, 900)):
    sh.show_xray = xray; sh.xray_alpha = 0.3
    d = (MG.to_3x3() @ Vector(ldir)).normalized(); ctr = MG @ Vector(center_l)
    cam.location = ctr + d * 3000; cam.rotation_euler = (-d).to_track_quat("-Z", "Z" if abs(d.z) < 0.9 else "Y").to_euler()
    up = (MG.to_3x3() @ Vector(up_l)).normalized()
    # выровнять «верх» кадра по заданному направлению
    q = (-d).to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    cam.data.ortho_scale = ext; sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = OUT + "%s_%s.png" % (pre, name); bpy.ops.render.render(write_still=True)
# 1. вид сбоку вдоль оси Y: серво, шестерня и рейки на одном уровне; плита полупрозрачная
shoot("a_side", (0, -1, 0), (0, 0, 28), 100, xray=True)
# 2. вид с торца +X: проём для проводов
shoot("b_end", (1, 0, 0), (6, 0, 15), 60, xray=False)
# 3. общий вид под углом
shoot("c_iso", (-0.6, -0.8, 0.5), (5, 0, 32), 130, xray=False)
print("SHOT_OK")
