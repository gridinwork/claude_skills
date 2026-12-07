"""Общие функции для Blender-скриптов (MANIFOLD-булевы операции, цилиндры, ступенчатые резаки)."""
import bpy, bmesh, math, os
N = 64
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def imp(path, name):
    bpy.ops.wm.stl_import(filepath=path); o = bpy.context.selected_objects[0]; o.name = name; return o
def move(o, dx, dy, dz):
    o.location = (o.location.x + dx, o.location.y + dy, o.location.z + dz)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True)
def _make(v, f, name):
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return ob
def stepped(cx, cy, rings):
    """тело вращения вокруг оси Z через (cx,cy): rings=[(z, r), ...] снизу вверх, торцы закрыты"""
    v, f = [], []
    for z, r in rings:
        for i in range(N): a = 2 * math.pi * i / N; v.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    bo = len(v); v.append((cx, cy, rings[0][0])); tp = len(v); v.append((cx, cy, rings[-1][0]))
    for k in range(len(rings) - 1):
        for i in range(N):
            j = (i + 1) % N; f.append((k * N + i, k * N + j, (k + 1) * N + j, (k + 1) * N + i))
    for i in range(N):
        j = (i + 1) % N; f += [(bo, j, i), (tp, (len(rings) - 1) * N + i, (len(rings) - 1) * N + j)]
    return _make(v, f, "s")
def cyl(cx, cy, r, z0, z1): return stepped(cx, cy, [(z0, r), (z1, r)])
def box(x0, x1, y0, y1, z0, z1):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return _make(v, f, "box")
def boolean(t, tool, op, delete=True):
    m = t.modifiers.new("b", "BOOLEAN"); m.operation = op; m.solver = "MANIFOLD"; m.object = tool
    bpy.context.view_layer.objects.active = t; bpy.ops.object.modifier_apply(modifier=m.name)
    if delete: bpy.data.objects.remove(tool, do_unlink=True)
def duplicate(o, name):
    c = o.copy(); c.data = o.data.copy(); c.name = name; bpy.context.scene.collection.objects.link(c); return c
def export(o, path):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
# профили отверстий
def csk(cx, cy, z_bot, z_top):
    """сквозное отверстие d3.19 с фаской 90° под потай; z_bot..z_top — толщина детали"""
    return stepped(cx, cy, [(z_bot - 0.5, 1.595), (z_top - 1.0, 1.595), (z_top + 1.0, 3.595)])
def setup_render(color_by_object=None):
    sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    w = bpy.data.worlds.new("w"); w.color = (1, 1, 1); sc.world = w; return sc
def shot(sc, path, loc, rot=(0, 0, 0), scale=14, res=(900, 900), persp=False, fov=30):
    cam = bpy.data.cameras.new("c"); cam.type = "PERSP" if persp else "ORTHO"
    if persp: cam.angle = math.radians(fov)
    else: cam.ortho_scale = scale
    co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; co.location = loc
    co.rotation_euler = [math.radians(a) for a in rot]
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = path
    bpy.ops.render.render(write_still=True); bpy.data.objects.remove(co)
def color(o, rgb):
    mt = bpy.data.materials.new(o.name); mt.diffuse_color = (*rgb, 1); o.data.materials.clear(); o.data.materials.append(mt)
    for p in o.data.polygons: p.material_index = 0
    o.color = (*rgb, 1)
