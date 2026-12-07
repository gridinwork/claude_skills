# blender -b X.blend --python shot_tensioner.py -- PREFIX
import bpy, sys, math, os
from mathutils import Vector, Matrix
pre = sys.argv[sys.argv.index("--") + 1]
OUT = "G:/GEC/PAROL/3D/screenshots/tensioner/"; os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"):
    if k in c.keys(): c[k] = 0.0
bpy.context.view_layer.update()
J5 = bpy.data.objects["J5_part"]
MW = J5.matrix_world
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects["Camera"]; cam.parent = None; cam.animation_data_clear(); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 10; cam.data.clip_end = 20000
ctr = MW @ Vector((68, 42.9, 78))
def show(names_pred):
    for o in bpy.data.objects:
        if o.type != "MESH": o.hide_render = True; continue
        o.hide_render = not names_pred(o)
def color(o):
    n = o.name
    if n == "J5_part": return (0.80, 0.82, 0.88, 1)
    if n == "J5_belt": return (0.05, 0.05, 0.06, 1)
    if n == "J5_belt_lid": return (0.55, 0.78, 0.95, 1)
    if n.startswith(("Ролик", "Проставка")): return (0.98, 0.50, 0.08, 1)
    if n.startswith("Вставка"): return (0.95, 0.75, 0.15, 1)
    if n.startswith("Подшипник"): return (0.55, 0.60, 0.70, 1)
    if n.startswith("Болт_M3x12_круглая"): return (0.85, 0.2, 0.2, 1)
    if "pulley" in n or "HTD3_48" in n: return (0.6, 0.6, 0.65, 1)
    return (0.6, 0.6, 0.65, 1)
def shoot(tag, dl, ext, lid=True, xray=False, res=(1500, 1000), up=(0, 1, 0), cl=None):
    keep = {"J5_part", "J5_belt", "J5_pulley12", "HTD3_48_J5_pulley", "J5_bearing"}
    show(lambda o: (o.name in keep) or (lid and o.name == "J5_belt_lid") or o.name.startswith(("Ролик", "Проставка", "Вставка", "Подшипник_693", "Болт_M3x12_круглая")))
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.hide_render: o.color = color(o)
    sh.show_xray = xray; sh.xray_alpha = 0.3
    R3 = MW.to_3x3()
    d = (R3 @ Vector(dl)).normalized()
    upw = (R3 @ Vector(up)).normalized()
    right = upw.cross(d).normalized(); upc = d.cross(right).normalized()
    M = Matrix(((right.x, upc.x, d.x), (right.y, upc.y, d.y), (right.z, upc.z, d.z)))
    cam.rotation_euler = M.to_euler()
    cam.location = (cl if cl else ctr) + d * 3000
    cam.data.ortho_scale = ext
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = OUT + f"{pre}_{tag}.png"; bpy.ops.render.render(write_still=True)
shoot("a_top_nolid", (0, 0, 1), 125, lid=False)
shoot("b_top_lid_xray", (0, 0, 1), 125, lid=True, xray=True)
rc = MW @ Vector((70.5, 60.2, 80))
shoot("c_iso_roller_nolid", (0.45, 0.35, 0.82), 55, lid=False, cl=rc, res=(1200, 1000))
shoot("d_iso_lid", (0.35, 0.8, 0.5), 150, lid=True, res=(1500, 1000))
print("SHOT_OK")
