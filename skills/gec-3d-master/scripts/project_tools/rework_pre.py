# blender -b PAROL6_assembly.blend --python rework_pre.py
# Правки 26.11.2026 (замечания владельца): 1) шкив J1 развёрнут (ступица к мотору) и ремень J1 опущен на уровень венца 96T (z 60..70.5, центр 65.25);
# 2) под концевиком sw_J2 вырезан карман (концевик врезался в блокер); 3) защита ремня J1_belt_cover_rework разделена на 3 части: левая, правая, у шкива двигателя
# (вставляются сбоку, крепятся своими винтами к башне).
import bpy, json, os, subprocess, tempfile, math
import numpy as np
from mathutils import Vector, Matrix
BASE = "G:/GEC/PAROL/3D"
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
RING_C = 65.25

# ---------- 1. шкив и ремень J1 ----------
pl = bpy.data.objects["J1_pulley15"]; M0 = pl.matrix_world.copy()
ev = pl.evaluated_get(dg); me = ev.to_mesh(); zs = [(M0 @ v.co).z for v in me.vertices]; ev.to_mesh_clear()
zmid = (min(zs) + max(zs)) / 2.0
cx, cy = M0.translation.x, M0.translation.y
# ось шкива вертикальна; переворот на 180 градусов вокруг горизонтальной оси через центр шкива, затем сдвиг зубьев на центр венца
Cpt = Vector((cx, cy, zmid))
Rf = Matrix.Translation(Cpt) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Translation(-Cpt)
teeth_c_old = 71.0; teeth_c_new = 2 * zmid - teeth_c_old
D = Matrix.Translation(Vector((0, 0, RING_C - teeth_c_new))) @ Rf
movers = [pl] + [o for o in bpy.data.objects if o.name.startswith("Болт_grub") and "J1_pulley15" in o.name]
for o in movers: o.matrix_world = D @ o.matrix_world.copy()
belt = bpy.data.objects["J1_belt"]; bm = belt.matrix_world.copy()
ev = belt.evaluated_get(dg); me = ev.to_mesh(); bz = [(bm @ v.co).z for v in me.vertices]; ev.to_mesh_clear()
dz = RING_C - (min(bz) + max(bz)) / 2.0
belt.matrix_world = Matrix.Translation(Vector((0, 0, dz))) @ bm
bpy.context.view_layer.update()
print("PULLEY teeth center", teeth_c_new, "->", RING_C, "belt dz", round(dz, 2))

# ---------- общие функции резки ----------
def world_mesh(o):
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); Mw = o.matrix_world.copy()
    V = np.array([tuple(Mw @ v.co) for v in m.vertices], dtype=float); m.calc_loop_triangles(); F = np.array([tuple(t.vertices) for t in m.loop_triangles], dtype=int); e.to_mesh_clear()
    return V, F, Mw
def run(job, arrays):
    tmp = tempfile.mkdtemp(prefix="rw_"); fi = os.path.join(tmp, "i.npz"); fo = os.path.join(tmp, "o.npz")
    np.savez(fi, job=json.dumps(job), **arrays)
    r = subprocess.run(["python", "-X", "utf8", BASE + "/tools/rework_cut.py", fi, fo], capture_output=True, text=True)
    print(r.stdout.strip()[-300:], r.stderr.strip()[-200:])
    with np.load(fo) as z: return {k: z[k] for k in z.files}

# ---------- 2. карман под концевик sw_J2 ----------
sw = bpy.data.objects["sw_J2"]; blk = bpy.data.objects["J1_turret_rework_blocker"]
Vs, Fs, _ = world_mesh(sw); lo = Vs.min(axis=0); hi = Vs.max(axis=0)
V, F, Mw = world_mesh(blk)
res = run(dict(op="pocket", lo=list(lo - 0.4), hi=list(hi + np.array([0.4, 0.0, 0.4])), plus_y_keep=float(hi[1])), dict(v=V, f=F))
if int(res["ok"]) == 1:
    Mi = Mw.inverted(); nm = bpy.data.meshes.new("J1_turret_rework_blocker_sw")
    nm.from_pydata([tuple(Mi @ Vector(p)) for p in res["v"].tolist()], [], [tuple(f) for f in res["f"].tolist()]); nm.update()
    for mat in blk.data.materials: nm.materials.append(mat)
    blk.data = nm; print("SW pocket cut")

# ---------- 3. защита ремня на 3 части ----------
cov = bpy.data.objects["J1_belt_cover_rework"]
V, F, Mw = world_mesh(cov)
res = run(dict(op="split3", x_cut=8.0, y_cut=96.0), dict(v=V, f=F))
if int(res["ok"]) == 1:
    Mi = Mw.inverted()
    for tag, key in (("левая", "a"), ("правая", "b"), ("у_шкива", "c")):
        nm = bpy.data.meshes.new("J1_belt_cover_" + tag)
        nm.from_pydata([tuple(Mi @ Vector(p)) for p in res["v" + key].tolist()], [], [tuple(f) for f in res["f" + key].tolist()]); nm.update()
        for mat in cov.data.materials: nm.materials.append(mat)
        o = cov.copy(); o.data = nm; o.name = "J1_belt_cover_" + tag
        for col in cov.users_collection: col.objects.link(o)
        o["part_of"] = "J1_belt_cover_rework"
        print("COVER part", o.name, len(nm.polygons))
    newp = bpy.data.objects["J_L1"]
    for ch in list(cov.children):
        mw = ch.matrix_world.copy(); ch.parent = newp; ch.matrix_parent_inverse = newp.matrix_world.inverted(); ch.matrix_world = mw
    bpy.data.objects.remove(cov, do_unlink=True)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
print("PRE_SAVED")
