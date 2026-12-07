"""Рендер узлов с подсветкой и подписями деталей (Workbench, без окна).
cfg (json): out, res, focus[имена], context[имена серым], colors{имя:[r,g,b]}, dir[x,y,z] (откуда смотрим), ortho (мм),
center[x,y,z], labels{имя:[x,y,z]|None}, pose{J1..J6}.  Вызов: blender -b scene --python shots.py -- cfg.json
Подписи наносит shots_annot.py (PIL, системный Python) по файлу <out>.json с пиксельными координатами."""
import bpy, sys, json, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
cfg = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
sc = bpy.context.scene
c = bpy.data.objects.get("УПРАВЛЕНИЕ_суставами")
if c is not None:
    if c.animation_data: c.animation_data.action = None
    for k in ("J1","J2","J3","J4","J5","J6"): c[k] = float(cfg.get("pose", {}).get(k, 0.0))
    c.update_tag()
bpy.context.view_layer.update()
def find(n):
    o = bpy.data.objects.get(n)
    if o is None: raise KeyError(n)
    return o
for n, v in cfg.get("move", {}).items():
    o = bpy.data.objects[n]; mw = o.matrix_world.copy(); mw.translation = mw.translation + Vector(v); o.matrix_world = mw
def _cut(name, box):
    import bmesh
    o = bpy.data.objects[name]; cu = bpy.data.objects.new("cut_tmp", bpy.data.meshes.new("cut_tmp")); sc.collection.objects.link(cu)
    x0, x1, y0, y1, z0, z1 = box; bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts); bm.to_mesh(cu.data); bm.free()
    md = o.modifiers.new("cut", 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; md.object = cu
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.remove(md); o.data = me; bpy.data.objects.remove(cu)
for n, box in cfg.get("cut", {}).items():
    for bx in (box if isinstance(box[0], list) else [box]): _cut(n, bx)
bpy.context.view_layer.update()
focus = set(cfg["focus"]); ctx = set(cfg.get("context", []))
for t in [n for n in ctx if n.startswith("tree:")]:  # "tree:J_L2" - все видимые детали ветки, кроме "hide"
    ctx.discard(t)
    def _walk(o):
        for ch in o.children:
            if ch.type == 'MESH' and ch.visible_get(): ctx.add(ch.name)
            _walk(ch)
    _walk(bpy.data.objects[t[5:]])
ctx -= set(cfg.get("hide", []))
for o in bpy.data.objects:
    if o.type in ('CAMERA','LIGHT','EMPTY'): continue
    if o.name in focus or o.name in ctx:
        o.hide_viewport = False; o.hide_render = False; o.hide_set(False)
        col = cfg["colors"].get(o.name, [0.75, 0.75, 0.75] if o.name in ctx else [0.6, 0.6, 0.6])
        o.color = (*col, 1.0)
    else:
        o.hide_render = True; o.hide_viewport = True
sc.render.engine = 'BLENDER_WORKBENCH'
sc.render.resolution_x, sc.render.resolution_y = cfg.get("res", [1400, 1000])
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'OBJECT'; sh.show_cavity = True; sh.show_object_outline = True
if sc.world is None: sc.world = bpy.data.worlds.new("w")
sc.world.color = (1, 1, 1)
sh.background_type = 'WORLD'
sh.show_xray = bool(cfg.get("xray")); sh.xray_alpha = cfg.get("xray_alpha", 0.35)
sc.view_settings.view_transform = 'Standard'
cam_d = bpy.data.cameras.new("shotcam"); cam = bpy.data.objects.new("shotcam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.type = 'ORTHO' if cfg.get("ortho") else 'PERSP'
ctr = Vector(cfg["center"]); d = Vector(cfg["dir"]).normalized()
dist = 2000
cam.location = ctr + d * dist
cam.rotation_euler = (-d).to_track_quat('-Z', cfg.get("up", 'Z')).to_euler()
cam_d.clip_end = 10000
if cfg.get("ortho"): cam_d.ortho_scale = cfg["ortho"]
else: cam_d.lens = 50
bpy.context.view_layer.update()
out = cfg["out"]; sc.render.filepath = out; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
pts = {}
for name, p in cfg.get("labels", {}).items():
    if p is None:
        o = find(name); dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg)
        bb = [e.matrix_world @ Vector(b) for b in e.bound_box]; p = sum(bb, Vector()) / 8
    uv = world_to_camera_view(sc, cam, Vector(p)); pts[name] = [uv.x * sc.render.resolution_x, (1 - uv.y) * sc.render.resolution_y]
if cfg.get("report"):
    import numpy as np; sys.path.insert(0, __import__("os").path.dirname(__file__)); import asm_plus as P
    from mathutils.bvhtree import BVHTree
    def _d(n):
        o = find(n); dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); m = e.to_mesh(); M = e.matrix_world.copy()
        v = np.array([tuple(M @ x.co) for x in m.vertices]); m.calc_loop_triangles(); f = [tuple(t.vertices) for t in m.loop_triangles]; e.to_mesh_clear()
        return v, f, BVHTree.FromPolygons([tuple(x) for x in v], f)
    for a, b in cfg["report"]:
        va, fa, ta = _d(a); vb, fb, tb = _d(b); n, dep = P.pair_depth(va, fa, ta, vb, fb, tb)
        print("REPORT", a, "|", b, "пар пересечения:", n, "зазор: %.2f" % P.min_gap_between(va, ta, vb, tb), flush=True)
json.dump(pts, open(out + ".json", "w", encoding="utf-8"), ensure_ascii=False)
print("SHOT_OK", out)
