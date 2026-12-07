# blender -b PAROL6_assembly.blend --python fix_holder_gearbox.py
# J1_turret_motor_holder: посадка редуктора CM36 - 4 отверстия на квадрате 20 мм (по диагонали, как у отверстий М3 на лицевой стороне редуктора), вместо прежних 4 на 35 мм (крестом).
# Крепёж: 4 круглых винта M3x20 (головка в карман, резьба в редуктор), старые M3x15 (по 35 мм) удаляются; 4 винта M3x10 J2_gearbox.004-.007 в толще пластика заменяются новыми.
import bpy, json, os, subprocess, tempfile
import numpy as np
from mathutils import Vector, Matrix
BASE = "G:/GEC/PAROL/3D"; HW = BASE + "/CAD/STL/hardware/"
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
bpy.context.view_layer.update()
h = bpy.data.objects["J1_turret_motor_holder"]; M = h.matrix_world.copy()
Y_FLOOR = 13.0; SQ = 20.0
me = h.data; me.calc_loop_triangles()
V = np.array([tuple(v.co) for v in me.vertices], float); F = np.array([tuple(t.vertices) for t in me.loop_triangles], int)
tmp = tempfile.mkdtemp(prefix="hc_"); fi = os.path.join(tmp, "i.npz"); fo = os.path.join(tmp, "o.npz")
np.savez(fi, job=json.dumps(dict(cx0=96.57, cz0=28.95, sq=SQ, y_floor=Y_FLOOR)), v=V, f=F)
r = subprocess.run(["python", "-X", "utf8", BASE + "/tools/holder_cut.py", fi, fo], capture_output=True, text=True); print(r.stdout.strip()[-500:], r.stderr.strip()[-200:])
with np.load(fo) as z: ok = int(z["ok"]); nv = z["v"]; nf = z["f"]; cx = float(z["cx"]) if ok else 96.65; cz = float(z["cz"]) if ok else 29.0
assert ok == 1, "резка не удалась"
np.savez(BASE + "/tools/holder_new_local.npz", v=nv, f=nf)
nm = bpy.data.meshes.new("J1_turret_motor_holder_gb20"); nm.from_pydata([tuple(p) for p in nv.tolist()], [], [tuple(f) for f in nf.tolist()]); nm.update()
for mat in me.materials: nm.materials.append(mat)
h.data = nm
print("HOLDER mesh replaced; hub local", cx, cz)
# --- винты ---
_ms = {}
def mesh_of(name):
    if name in _ms: return _ms[name]
    before = set(bpy.data.objects); bpy.ops.wm.stl_import(filepath=HW + name + ".stl")
    t = [o for o in bpy.data.objects if o not in before][0]; m_ = t.data; m_.name = name; bpy.data.objects.remove(t, do_unlink=True); _ms[name] = m_; return m_
olds = [o for o in bpy.data.objects if o.name.startswith("Болт_M3x15_J1_turret_motor_holder")]
for o in olds: bpy.data.objects.remove(o, do_unlink=True)
reuse = [bpy.data.objects["Болт_M3x10_J2_gearbox.00%d" % i] for i in (4, 5, 6, 7)]
corners = [M @ Vector((cx + sx * SQ / 2, Y_FLOOR, cz + sz * SQ / 2)) for sx in (-1, 1) for sz in (-1, 1)]
used = set(); names = []
for i, o in enumerate(reuse):
    p = o.matrix_world.translation; j = min((k for k in range(4) if k not in used), key=lambda k: (corners[k] - p).length); used.add(j)
    R = o.matrix_world.to_3x3().normalized().to_4x4()
    o.data = mesh_of("screw_M3x20_rnd")
    o.parent = h; bpy.context.view_layer.update(); o.matrix_parent_inverse = h.matrix_world.inverted()
    o.matrix_world = Matrix.Translation(corners[j]) @ R
    nn = "Болт_M3x20_J1_turret_motor_holder" + ("" if i == 0 else ".%03d" % i); o.name = nn; names.append((nn, corners[j]))
    o["hardware_model"] = "screw_M3x20_rnd"; o["model_file"] = "screw_M3x20_rnd.stl"; o["kit"] = 1
bpy.context.view_layer.update()
print("SCREWS", [(n, tuple(round(x, 2) for x in p)) for n, p in names])
# --- проверка: свободен ли карман/муфта ---
from mathutils.bvhtree import BVHTree
dg = bpy.context.evaluated_depsgraph_get()
def tree(o):
    e = o.evaluated_get(dg); m_ = e.to_mesh(); Mw = e.matrix_world.copy(); vs = [Mw @ v.co for v in m_.vertices]; m_.calc_loop_triangles(); ts = [tuple(t.vertices) for t in m_.loop_triangles]; e.to_mesh_clear()
    return BVHTree.FromPolygons(vs, ts)
tc = tree(bpy.data.objects["J2_coupler"]); th = tree(h)
for n, _ in names:
    t = tree(bpy.data.objects[n]); print("CHK", n, "coupler", len(t.overlap(tc)), "holder", len(t.overlap(th)))
# --- screw_final.json ---
SF = BASE + "/tools/screw_final.json"; d = json.load(open(SF, encoding="utf-8"))
d = [x for x in d if not x["name"].startswith("Болт_M3x15_J1_turret_motor_holder") and not x["name"].startswith("Болт_M4x14_J1_turret_motor_holder")]
d = [x for x in d if x["name"] not in ["Болт_M3x10_J2_gearbox.00%d" % i for i in (4, 5, 6, 7)]]
for n, p in names:
    d.append(dict(name=n, axis=1, type="M3", L=20, head=[round(p.x, 2), round(p.y, 2), round(p.z, 2)], dir=[0.0, -1.0, 0.0], parent="J1_turret_motor_holder", seg=[], status="слепое", final=20, kit="M3x20_rnd", tip=20.0, rec=20, rec_type="M3"))
json.dump(d, open(SF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
print("HOLDER_FIX_SAVED")
