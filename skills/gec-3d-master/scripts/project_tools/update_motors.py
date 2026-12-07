# Замена моделей NEMA17 на модели с гнездом разъёма + выбор ориентации гнезда по свободному месту.
# Запуск: blender --background PAROL6_assembly.blend --python update_motors.py -- [apply]
# Без apply - только отчёт (motors_clearance.json), сборка не сохраняется.
import bpy, bmesh, json, math, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

APPLY = "apply" in sys.argv
BASE = "G:/GEC/PAROL/3D"
P = json.load(open(BASE + "/CAD/motor_params.json", encoding="utf-8"))
HALF = P["S"] / 2
KW, KOUT, KB = P["KEEP_W"], P["KEEP_OUT"], P["KEEP_Z_BACK"]
CN_END = P["CN_Z_FROM_REAR"] + P["CN_H"]
STEP = 1.0

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

def is_blocker(o):
    if o.type != "MESH" or o.hide_get() or o.hide_viewport:
        return False
    n = o.name
    if n.startswith(("hole_", "Болт", "screw_", "ee_screw", "Метка", "Поле_", "Луч", "Подпись", "Траектория", "Рабочий", "Контур", "Рамка", "Граница", "Круг")):
        return False
    if "_plug" in n:
        return False
    return bool(o.get("source_file") or o.get("hardware_model") or o.get("model_file"))

motors = [o for o in bpy.data.objects if o.type == "MESH" and str(o.get("hardware_model", "")).startswith("motor_NEMA17")]
blockers = [o for o in bpy.data.objects if is_blocker(o) and o not in motors]
print("motors", len(motors), "blockers", len(blockers))

def build_bvh(objs):
    verts, polys, owner = [], [], []
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        M = oe.matrix_world
        base = len(verts)
        verts += [M @ v.co for v in me.vertices]
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            polys.append(tuple(base + i for i in t.vertices))
            owner.append(o.name)
        oe.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys, all_triangles=True), owner

def build_bvh_excluding(excl):
    return build_bvh([o for o in blockers if o not in excl] + [m for m in motors if m not in excl])

bvh_all, owner_all = build_bvh(blockers + motors)

def rot_z(theta):
    return Matrix.Rotation(math.radians(theta), 3, "Z")

def keepout_points(L, theta):
    R = rot_z(theta)
    tight, bend = [], []
    zr = -L
    x = -KW / 2
    while x <= KW / 2 + 1e-6:
        y = HALF + 0.3
        while y <= HALF + KOUT:
            z = zr - 1.0
            while z <= zr + CN_END + 3.0:
                tight.append(R @ Vector((x, y, z)))
                z += STEP
            z = zr - KB
            while z < zr - 1.0:
                bend.append(R @ Vector((x, y, z)))
                z += STEP
            y += STEP
        x += STEP
    return tight, bend

def inside_hits(M, pts, bvh, owner, skip_names):
    hits = {}
    n = 0
    for p in pts:
        w = M @ p
        loc, nor, idx, dist = bvh.find_nearest(w, 60.0)
        if loc is None:
            continue
        if owner[idx] in skip_names:
            continue
        if (w - loc).dot(nor) < 0:      # внутри материала
            n += 1
            hits[owner[idx]] = hits.get(owner[idx], 0) + 1
    return n, hits

report = {}
best = {}
for m in motors:
    L = int(round(-min(v.co.z for v in m.data.vertices) if False else float(str(m.get("hardware_model")).split("_L")[1].split("_")[0])))
    M = m.evaluated_get(dg).matrix_world
    rows = []
    for th in (0, 90, 180, 270):
        tp, bp = keepout_points(L, th)
        nt, ht = inside_hits(M, tp, bvh_all, owner_all, {m.name})
        nb, hb = inside_hits(M, bp, bvh_all, owner_all, {m.name})
        rows.append(dict(theta=th, tight=nt, bend=nb, tight_by=ht, bend_by=hb, total_tight_pts=len(tp), total_bend_pts=len(bp)))
        print(m.name, th, "tight", nt, "/", len(tp), ht, "bend", nb, "/", len(bp))
    report[m.name] = dict(L=L, rows=rows)
    b = min(rows, key=lambda r: (r["tight"], r["bend"]))
    best[m.name] = b["theta"]
report["best"] = best
json.dump(report, open(BASE + "/tools/motors_clearance.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("BEST", best)

def import_stl_mesh(path, theta, name):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before][0]
    me = new.data
    me.name = name
    me.transform(Matrix.Rotation(math.radians(theta), 4, "Z"))
    bpy.data.objects.remove(new, do_unlink=True)
    return me

if APPLY:
    for m in motors:
        hm = str(m.get("hardware_model"))
        L = report[m.name]["L"]
        th = best[m.name]
        me = import_stl_mesh(f"{BASE}/CAD/STL/hardware/{hm}.stl", th, hm + f".{m.name}.conn")
        old_cols = [(sl.material) for sl in m.material_slots]
        m.data = me
        for mat in old_cols:
            if mat:
                me.materials.append(mat)
        m["connector_theta"] = th
        pname = f"{m.name}_plug"
        old = bpy.data.objects.get(pname)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        pm = import_stl_mesh(f"{BASE}/CAD/STL/hardware/motor_plug_JST_L{L}.stl", th, f"motor_plug_JST_L{L}.{m.name}")
        po = bpy.data.objects.new(pname, pm)
        for c in m.users_collection:
            c.objects.link(po)
        po.parent = m
        po.matrix_parent_inverse = Matrix.Identity(4)
        po["hardware_model"] = f"motor_plug_JST_L{L}"
        mat = bpy.data.materials.get("plug_white") or bpy.data.materials.new("plug_white")
        mat.diffuse_color = (0.93, 0.93, 0.9, 1)
        po.data.materials.append(mat)
        po.color = (0.93, 0.93, 0.9, 1)
        print("applied", m.name, "theta", th)
    bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
    print("SAVED")
