# blender -b PAROL6_assembly.blend --python fix_j6_mount.py
# Правило владельца: у всех 3 редукторов CM36 посадочные отверстия - 4 шт. на квадрате 20x20 мм (резьба M3, по диагонали, как у отверстий мотора 31x31).
# J2 (держатель) сделан fix_holder_gearbox.py, J3 (Upper_arm) уже стоит на квадрате 19,8; здесь J6: пластина запястья wrist x 228,1..233,1 - старые 4 отверстия крестом (R17,5) заделать,
# сделать 4 новых на квадрате 20 (потайные под M3x10 csk, головка заподлицо с наружной гранью x=233,1), винты поставить на новые места.
import bpy, json, os, subprocess, tempfile, sys
import numpy as np
from mathutils import Vector, Matrix
BASE = "G:/GEC/PAROL/3D"; HW = BASE + "/CAD/STL/hardware/"
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
w = bpy.data.objects["wrist"]; Mw = w.matrix_world.copy()
ev = w.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
V = np.array([tuple(Mw @ v.co) for v in me.vertices], float); F = np.array([tuple(t.vertices) for t in me.loop_triangles], int); ev.to_mesh_clear()
CY, CZ, X0, X1 = 0.0, 334.0, 228.1, 233.1
OLD = [(0.0, 316.5), (-17.5, 334.0), (0.0, 351.5), (17.5, 334.0)]
NEW = [(sy * 10.0, CZ + sz * 10.0) for sy in (-1, 1) for sz in (-1, 1)]
job = dict(old=OLD, new=NEW, x0=X0, x1=X1)
tmp = tempfile.mkdtemp(prefix="j6_"); fi = os.path.join(tmp, "i.npz"); fo = os.path.join(tmp, "o.npz")
np.savez(fi, job=json.dumps(job), v=V, f=F)
r = subprocess.run(["python", "-X", "utf8", BASE + "/tools/j6_cut.py", fi, fo], capture_output=True, text=True); print(r.stdout.strip()[-400:], r.stderr.strip()[-300:])
with np.load(fo) as z: ok = int(z["ok"]); nv = z["v"]; nf = z["f"]
assert ok == 1, "резка wrist не удалась"
Mi = Mw.inverted()
nm = bpy.data.meshes.new("wrist_gb20"); nm.from_pydata([tuple(Mi @ Vector(p)) for p in nv.tolist()], [], [tuple(f) for f in nf.tolist()]); nm.update()
for mat in w.data.materials: nm.materials.append(mat)
w.data = nm
# --- винты: 4 новых M3x10 csk, головка заподлицо с наружной гранью ---
def mesh_of(name):
    before = set(bpy.data.objects); bpy.ops.wm.stl_import(filepath=HW + name + ".stl")
    t = [o for o in bpy.data.objects if o not in before][0]; m_ = t.data; m_.name = name; bpy.data.objects.remove(t, do_unlink=True); return m_
m10 = mesh_of("screw_M3x10_csk")
olds = [bpy.data.objects[n] for n in ("Болт_M3x8_wrist", "Болт_M3x8_wrist.002", "Болт_M3x8_wrist.003", "Болт_M3x6_wrist")]
bpy.context.view_layer.update()
names = []
for i, (o, (y, z)) in enumerate(zip(olds, NEW)):
    R = o.matrix_world.to_3x3().normalized().to_4x4()
    o.data = m10; o.matrix_world = Matrix.Translation((X1, y, z)) @ R
    o.name = "Болт_M3x10_wrist_gb" + ("" if i == 0 else ".%03d" % i)
    o["hardware_model"] = "screw_M3x10_csk"; o["model_file"] = "screw_M3x10_csk.stl"; o["kit"] = 1; names.append((o.name, (X1, y, z)))
bpy.context.view_layer.update()
SF = BASE + "/tools/screw_final.json"; d = json.load(open(SF, encoding="utf-8"))
d = [x for x in d if x["name"] not in ("Болт_M3x8_wrist", "Болт_M3x8_wrist.002", "Болт_M3x8_wrist.003", "Болт_M3x6_wrist")]
for n, p in names:
    d.append(dict(name=n, axis=0, type="M3", L=10, head=[round(p[0], 2), round(p[1], 2), round(p[2], 2)], dir=[-1.0, 0.0, 0.0], parent="wrist", seg=[], status="слепое", final=10.5, kit="M3x10_csk", tip=12.0, rec=10, rec_type="M3"))
json.dump(d, open(SF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("SCREWS", names)
bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
print("J6_SAVED")
