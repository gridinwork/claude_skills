# blender -b PAROL6_assembly.blend --python fix_j4_depth.py -- DX [save]
# Выходной шкив J4: зубья (канавка x 87.2-92.2, центр ~89.7) сдвинуть на центр ремня J4 (86.3): весь узел J_L4 (шкив, J5_part, крышки и всё дальше по цепи) на DX мм вдоль оси J4 (мировой X);
# детали, стоящие на локте (подшипники J4, крышка J4_bearing_backplate с винтами и вставками), остаются на месте.
import bpy, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index("--") + 1:]; DX = float(a[0]); BX = float(a[1]); SAVE = len(a) > 2 and a[2] == "save"
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
bpy.context.view_layer.update()
j = bpy.data.objects["J_L4"]
Mp = (j.parent.matrix_world @ j.matrix_parent_inverse).to_3x3()
j.location = j.location + Mp.inverted() @ Vector((DX, 0, 0)); bpy.context.view_layer.update()
KEEP = ("J4_bearing_backplate", "J4_bearingA", "J4_bearingB")
def keep_root(o):
    return any(o.name.startswith(k) or ("_" + k) in o.name for k in KEEP) and not o.name.startswith(("Вставка_M3_M3x10_J4_bearing_backplate",)) or o.name.startswith("Вставка_M3_M3x10_J4_bearing_backplate")
moved_back = []
for o in list(bpy.data.objects):
    # потомки J_L4
    p = o.parent; ok = False
    while p:
        if p == j: ok = True; break
        p = p.parent
    if not ok or o.type != "MESH": continue
    if keep_root(o) and not (o.parent and keep_root(o.parent)):
        o.matrix_world = Matrix.Translation((-DX, 0, 0)) @ o.matrix_world.copy(); moved_back.append(o.name)
for n in ("J4_bearingA", "J4_bearingB"):
    o = bpy.data.objects[n]; print("BEARING parent", n, o.parent.name if o.parent else None)
bb = bpy.data.objects["J4_belt"]; bb.matrix_world = Matrix.Translation((BX, 0, 0)) @ bb.matrix_world.copy()
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
def tree(o):
    e = o.evaluated_get(dg); m = e.to_mesh(); M = e.matrix_world.copy(); vs = [M @ v.co for v in m.vertices]; m.calc_loop_triangles(); ts = [tuple(t.vertices) for t in m.loop_triangles]; e.to_mesh_clear(); return BVHTree.FromPolygons(vs, ts)
el = tree(bpy.data.objects["Elbow_part"])
print("OVERLAP Elbow_part x J4_belt", len(tree(bpy.data.objects["J4_belt"]).overlap(el)))
for n in ("J4_output_pulley", "J5_part", "Elbow_lid_2", "J5_electronics_lid", "J5_belt_lid", "J4_bearing_backplate", "J4_bearingA", "J4_bearingB"):
    print("OVERLAP Elbow_part x", n, len(tree(bpy.data.objects[n]).overlap(el)))
pu = tree(bpy.data.objects["J4_output_pulley"])
for n in ("J4_bearingA", "J4_bearingB", "J4_belt", "J4_bearing_backplate", "J5_part"): print("OVERLAP pulley x", n, len(tree(bpy.data.objects[n]).overlap(pu)))
print("MOVED_BACK", moved_back[:12], len(moved_back))
if SAVE:
    bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True); print("J4_SAVED")
