# blender -b PAROL6_assembly.blend --python render_axes_colored.py
# Робот без рельса и стола, каждая ось своим цветом; ремни чёрные. Виды: две стороны + сквозной (xray).
import bpy, math, os
from mathutils import Vector
OUT = "G:/GEC/PAROL/3D/screenshots/axes/"; os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6", "Прогиб_пальца", "Захват_раскрытие"):
    if k in c.keys(): c[k] = 0.0
c["J0"] = 0.0
bpy.context.view_layer.update()
COL = {0: (0.62, 0.64, 0.68, 1), 1: (0.25, 0.45, 0.85, 1), 2: (0.98, 0.55, 0.10, 1), 3: (0.15, 0.68, 0.28, 1),
       4: (0.88, 0.18, 0.18, 1), 5: (0.62, 0.30, 0.90, 1), 6: (0.95, 0.85, 0.10, 1)}
ROOT = {"J_L1": 1, "J_L2": 2, "J_L3": 3, "J_L4": 4, "J_L5": 5, "J_L6": 6, "Концевой_узел_G": 6, "base_link": 0}
def axis_of(o):
    p = o
    while p:
        if p.name in ROOT: return ROOT[p.name]
        p = p.parent
    return None
for o in bpy.data.objects:
    if o.type != "MESH":
        o.hide_render = True        # кривые рабочего поля, кабели, надписи
        continue
    ax = axis_of(o)
    bad = o.name.startswith(("hole_", "URDF_", "Метка", "Подпись", "Поле_", "Луч", "Граница", "Круг", "Рельс", "rail_", "Контур", "Рамка", "Траектория", "Рабочий", "Стол", "wt_", "tc_"))
    if ax is None or bad or o.hide_viewport:
        o.hide_render = True; continue
    o.hide_render = False
    hm = str(o.get("hardware_model", ""))
    o.color = (0.04, 0.04, 0.05, 1) if hm.startswith("belt_") else COL[ax]
    if o.name.startswith(("Болт", "screw_")) : o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects["Camera"]; cam.parent = None; cam.animation_data_clear(); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 50; cam.data.clip_end = 8000
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for o in bpy.data.objects:
    if o.type == "MESH" and not o.hide_render:
        M = o.evaluated_get(dg).matrix_world
        pts += [M @ Vector(v) for v in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
ctr = (mn + mx) / 2; ext = max((mx - mn).x, (mx - mn).y, (mx - mn).z) * 1.1
print("CTR", ctr, "EXT", ext)
sc.render.resolution_x, sc.render.resolution_y = 1500, 1100
def shoot(name, az, el, xray=False):
    sh.show_xray = xray; sh.xray_alpha = 0.35
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = ctr + d * 3000; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = ext
    sc.render.filepath = OUT + name + ".png"; bpy.ops.render.render(write_still=True)
shoot("ax_a_front", 35, 20)
shoot("ax_b_back", 215, 20)
shoot("ax_c_side", 90, 5)
shoot("ax_d_xray", 35, 20, True)
print("SHOT_OK")
