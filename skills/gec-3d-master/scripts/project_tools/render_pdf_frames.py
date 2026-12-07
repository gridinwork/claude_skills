# blender -b PAROL6_blocks1-3_assembly_animation.blend --python render_pdf_frames.py -- OUTPREFIX WIDTH f1,f2,...
# как render_assembly_frames.py, но без экранной подписи (подпись в PDF) и без сдвига кадра под текст
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
pre, W = a[0], int(a[1]); frames = [int(x) for x in a[2].split(",")]
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = False; sh.show_xray = False
sc.render.resolution_x, sc.render.resolution_y = W, int(W * 9 / 16); sc.render.resolution_percentage = 100
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
cam = sc.camera; cam.data.shift_y = 0.0; cam.data.lens = float(os.environ.get("LENS", "35"))
for o in bpy.data.objects:
    if o.name.startswith("Подпись"): o.hide_render = True; o.hide_viewport = True
os.makedirs(os.path.dirname(pre), exist_ok=True)
import math
from mathutils import Vector
DIR = Vector((-0.55, -0.75, 0.45)).normalized()
def aim(f):
    pts = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or o.hide_viewport: continue
        if o.name.startswith(("hole_", "URDF_", "Стол", "rail_", "Рельс", "Метка", "Подпись", "Поле_", "Луч")): continue
        if not o.visible_get(): continue
        M = o.matrix_world; pts += [M @ Vector(c) for c in o.bound_box]
    if not pts: return
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (lo + hi) / 2
    q = (-DIR).to_track_quat("-Z", "Z"); R = q.to_matrix(); rt = R @ Vector((1, 0, 0)); up = R @ Vector((0, 1, 0))
    ex = max(abs((p - ctr).dot(rt)) for p in pts); ey = max(abs((p - ctr).dot(up)) for p in pts); ez = max(abs((p - ctr).dot(DIR)) for p in pts)
    hx = math.atan(18.0 / cam.data.lens); hy = math.atan(18.0 / cam.data.lens * 9 / 16)
    d = max(ex / math.tan(hx), ey / math.tan(hy)) * 1.02 + ez
    cam.parent = None; cam.animation_data_clear(); cam.constraints.clear()
    cam.location = ctr + DIR * d; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q
    cam.data.clip_start = 5; cam.data.clip_end = 30000
for f in frames:
    sc.frame_set(f); bpy.context.view_layer.update()
    # анимацию камеры снимаем после установки кадра, чтобы hide/location деталей считались на этом кадре
    aim(f); bpy.context.view_layer.update()
    sc.render.filepath = "%s%05d.png" % (pre, f); bpy.ops.render.render(write_still=True)
print("RENDER_OK", len(frames))
