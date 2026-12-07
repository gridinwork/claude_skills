# Рендер концевого узла в системе G: blender -b file --python render_tool.py -- префикс размер виды(через запятую) [центр x:y:z в G] [xray] [fov]
import bpy, sys, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--")+1:]
prefix, size = a[0], float(a[1]); views = a[2].split(",")
ctr_g = Vector([float(v) for v in a[3].split(":")]) if len(a) > 3 and a[3] != "-" else Vector((0, 8, 40))
flags = a[4:] if len(a) > 4 else []
sc = bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith("Метки"): c.hide_viewport = True; c.hide_render = True
    if c.name.startswith("Каркас"): c.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("URDF_", "hole_")): o.hide_render = True
if "fov" in flags:
    for o in bpy.data.objects:
        if o.name.startswith(("Поле_зрения", "Луч_лазера")):
            o.hide_render = False; o.display_type = "SOLID"
            for m in o.modifiers: m.show_render = True
for ob in bpy.data.objects:
    if ob.name.startswith(("Граница_", "Дуга_", "Круг_", "Предел_", "Размер_", "Подпись")): ob.hide_render = True
for nm in ("Стол", "Объект", "Траектория_TCP"):
    ob = bpy.data.objects.get(nm)
    if ob and "table" not in flags: ob.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True
sc.display.shading.show_xray = "xray" in flags; sc.display.shading.xray_alpha = 0.35
sc.render.resolution_x = 1400; sc.render.resolution_y = 1000
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sc.display.shading.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.clip_end = 10000; cam.data.type = "ORTHO"
for k, v in (a[i].split("=") for i in range(len(a)) if "=" in a[i]):
    bpy.data.objects["УПРАВЛЕНИЕ_суставами"][k] = float(v)
bpy.context.view_layer.update()
G = bpy.data.objects["Концевой_узел_G"].matrix_world
V = {"front": ((0, 0, 1), (0, 1, 0)), "side": ((1, 0, 0), (0, 1, 0)), "sideL": ((-1, 0, 0), (0, 1, 0)), "top": ((0, 1, 0), (0, 0, 1)), "back": ((0, -1, 0), (0, 0, 1)),
     "iso": ((1, 0.6, 0.7), (0, 1, 0)), "iso2": ((-1, 0.6, 0.7), (0, 1, 0)), "iso3": ((1, 0.5, -0.8), (0, 1, 0)), "iso4": ((-0.7, 0.5, 0.9), (0, 1, 0)),
     "lowfront": ((0, -0.5, 1), (0, 1, 0))}
for v in views:
    d, u = V[v]
    dirw = (G.to_3x3() @ Vector(d)).normalized(); upw = (G.to_3x3() @ Vector(u)).normalized()
    ctr = G @ ctr_g
    cam.location = ctr + dirw * 1200
    z = dirw; x = upw.cross(z).normalized(); y = z.cross(x)
    cam.rotation_euler = Matrix(((x.x, y.x, z.x), (x.y, y.y, z.y), (x.z, y.z, z.z))).to_euler()
    cam.data.ortho_scale = size
    cam.data.clip_start = 1200 - size * 0.9; cam.data.clip_end = 1200 + size * 0.9
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}_{v}.png"
    bpy.ops.render.render(write_still=True)
