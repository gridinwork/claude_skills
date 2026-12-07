# Размещение крышек по отверстиям: перебор пар отверстий крышки и детали звена, жёсткое преобразование (Кабш), проверка пересечений и контакта.
# blender -b PAROL6_assembly.blend --python place_covers2.py -- [apply]
import bpy, json, math, sys, itertools
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
apply = "apply" in sys.argv
AUDIT = json.load(open("G:/GEC/PAROL/3D/tools/holes_audit.json", encoding="utf-8"))
REG = json.load(open("G:/GEC/PAROL/3D/tools/registration3.json", encoding="utf-8"))
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
c.update_tag(); bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
def W(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
def hole_list(rel):
    out = []
    for h in AUDIT[rel]["holes"]:
        if not (1.7 <= h["d"] <= 4.6): continue
        mid = (h["h0"] + h["h1"]) / 2; ax = h["axis"]
        if ax == "z": loc, ld = (h["c1"], h["c2"], mid), (0, 0, 1)
        elif ax == "x": loc, ld = (mid, h["c1"], h["c2"]), (1, 0, 0)
        else: loc, ld = (h["c1"], mid, h["c2"]), (0, 1, 0)
        out.append((np.array(loc), np.array(ld, float), h["d"]))
    return out
def cls(d): return 2 if d <= 2.4 else (3 if d <= 3.5 else 4)
placed = [o for o in bpy.data.objects if o.type == "MESH" and "source_file" in o and not any(("не размещены" in cc.name or "Старый" in cc.name) for cc in o.users_collection)]
solids = placed + [o for o in bpy.data.objects if o.type == "MESH" and str(o.get("hardware_model", "")).startswith(("motor_", "gearbox_", "pulley_", "coupler_", "bearing_"))]
bvhs = {o.name: BVHTree.FromObject(o, dg) for o in solids}
ref = []   # (owner, P, a, cls)
for p in placed:
    M = W(p)
    for (P, a, d) in hole_list(p["source_file"]):
        ref.append((p, np.array(M @ Vector(P)), np.array((M.to_3x3() @ Vector(a)).normalized()), cls(d)))
print("ref", len(ref))
Dv = Vector((0.577, 0.31, 0.754)).normalized()
def inside_any(q):
    for n, t in bvhs.items():
        o = q.copy(); k = 0
        for _ in range(30):
            loc, nor, idx, dist = t.ray_cast(o, Dv)
            if loc is None: break
            k += 1; o = loc + Dv * 0.01
        if k % 2 == 1: return True
    return False
def kabsch(A, B):
    ca, cb = A.mean(0), B.mean(0)
    Hm = (A - ca).T @ (B - cb)
    U, S, Vt = np.linalg.svd(Hm); d = np.sign(np.linalg.det(Vt.T @ U.T))
    Dm = np.diag([1, 1, d]); R = Vt.T @ Dm @ U.T
    return R, cb - R @ ca
import os
COVERS = json.loads(os.environ.get("COVERS", '{"UPPER_ARM/Upper_arm_wires_cover.STL": "L2", "SHOULDER/J2_limit_switch_cover.STL": "L2", "UPPER_ARM/J3_limit_switch_cover.STL": "L2"}'))
def joint_of(o):
    while o is not None:
        if o.name.startswith("J_L") or o.name == "base_link": return o
        o = o.parent
    return None
results = {}
for o in bpy.data.objects:
    if not (o.type == "MESH" and "source_file" in o and any("не размещены" in cc.name for cc in o.users_collection)): continue
    rel = o["source_file"]
    if rel not in COVERS: continue
    hc = hole_list(rel)
    if len(hc) == 0: print("COVER", rel, "нет отверстий"); continue
    if len(hc) == 1:
        link = COVERS[rel]
        cand_ref1 = [r for r in ref if (link == "any" or joint_of(r[0]).name == ("J_" + link if link != "base_link" else "base_link")) and r[3] == cls(hc[0][2])]
        me = o.data; verts = np.array([v.co[:] for v in me.vertices]); samp = verts[np.random.RandomState(1).choice(len(verts), min(300, len(verts)), replace=False)]
        P0, a0, d0 = hc[0]; best1 = None
        for (own, P1, a1, c1) in cand_ref1:
            for sgn in (1, -1):
                z = sgn * a1; x = np.cross(z, [0, 0, 1.0]) if abs(z[2]) < 0.9 else np.cross(z, [1.0, 0, 0]); x /= np.linalg.norm(x); y = np.cross(z, x)
                for ang in range(0, 360, 15):
                    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                    xr = ca * x + sa * y; yr = np.cross(z, xr)
                    Rt = np.array([xr, yr, z]).T                   # локальная ось a0 -> z
                    # поворот, переводящий a0 в z
                    v_ = np.cross(a0, z); s_ = np.linalg.norm(v_); c_ = float(np.dot(a0, z))
                    if s_ < 1e-8: R0 = np.eye(3) if c_ > 0 else np.diag([1, -1, -1])
                    else:
                        vx = np.array([[0, -v_[2], v_[1]], [v_[2], 0, -v_[0]], [-v_[1], v_[0], 0]]); R0 = np.eye(3) + vx + vx @ vx * ((1 - c_) / (s_ ** 2))
                    Rz = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
                    # поворот вокруг z (заданной оси отверстия) на ang
                    K = np.array([[0, -z[2], z[1]], [z[2], 0, -z[0]], [-z[1], z[0], 0]]); Ra = np.eye(3) + math.sin(math.radians(ang)) * K + (1 - math.cos(math.radians(ang))) * (K @ K)
                    R = Ra @ R0; t = P1 - R @ P0
                    pw = (R @ samp.T).T + t
                    pen = sum(1 for q in pw[::3] if inside_any(Vector(q)))
                    near = 0
                    for q in pw[::6]:
                        if any(bv.find_nearest(Vector(q), 1.2)[0] is not None for bv in bvhs.values()): near += 1
                    sc_ = (-pen, near)
                    if best1 is None or sc_ > best1[0]: best1 = (sc_, R, t)
        if best1 is None: print("COVER", rel, "нет решения (1 отверстие)"); continue
        (negpen, near), R, t = best1
        print("COVER", rel, "1 hole", "pen", -negpen, "near", near)
        if apply and -negpen <= 2 and near >= 8:
            Mw = Matrix(((*R[0], t[0]), (*R[1], t[1]), (*R[2], t[2]), (0, 0, 0, 1)))
            jt = bpy.data.objects["J_" + link]
            for cc in list(o.users_collection): cc.objects.unlink(o)
            [x for x in bpy.data.collections if x.name.startswith("Детали_STL (размещены")][0].objects.link(o)
            o.parent = None; o.matrix_world = Mw; bpy.context.view_layer.update()
            o.parent = jt; o.matrix_parent_inverse = W(jt).inverted(); o["placement"] = "1-hole+contact"
            print("   PLACED")
        continue
    link = COVERS[rel]
    cand_ref = [r for r in ref if (link == "any" or joint_of(r[0]).name == ("J_" + link if link != "base_link" else "base_link"))]
    me = o.data; verts = np.array([v.co[:] for v in me.vertices]); idxs = np.random.RandomState(1).choice(len(verts), min(400, len(verts)), replace=False); samp = verts[idxs]
    best = None
    pairs_c = list(itertools.combinations(range(len(hc)), 2)) if len(hc) >= 2 else [(0, 0)]
    for (i, j) in pairs_c[:6]:
        Pi, ai, di = hc[i]; Pj, aj, dj = hc[j]
        dij = np.linalg.norm(Pi - Pj)
        for (o1, P1, a1, c1) in cand_ref:
            if c1 != cls(di): continue
            for (o2, P2, a2, c2) in cand_ref:
                if c2 != cls(dj) or (P1 == P2).all(): continue
                if i == j: continue
                if abs(np.linalg.norm(P1 - P2) - dij) > 0.8: continue
                for s1 in (1, -1):
                    for s2 in (1, -1):
                        if abs(np.dot(ai, aj)) > 0.99 and np.sign(np.dot(ai, aj)) != np.sign(np.dot(s1 * a1, s2 * a2)) and abs(np.dot(a1, a2)) > 0.99: continue
                        A = np.array([Pi, Pj, Pi + ai * 5, Pj + aj * 5]); B = np.array([P1, P2, P1 + s1 * a1 * 5, P2 + s2 * a2 * 5])
                        R, t = kabsch(A, B)
                        err = np.abs((R @ A.T).T + t - B).max()
                        if err > 1.0: continue
                        # совпадения отверстий
                        m = 0
                        for (P, a, d) in hc:
                            Pw = R @ P + t; aw = R @ a
                            if any(np.linalg.norm(Pw - r[1]) < 1.2 and abs(np.dot(aw, r[2])) > 0.97 and r[3] == cls(d) for r in cand_ref): m += 1
                        if best is not None and m < best[0] - 0: continue
                        # пересечения и контакт
                        pw = (R @ samp.T).T + t
                        pen = sum(1 for q in pw[::4] if inside_any(Vector(q)))
                        score = (m, -pen)
                        if best is None or score > (best[0], -best[1]):
                            best = (m, pen, R, t)
    if best is None: print("COVER", rel, "нет решения"); continue
    m, pen, R, t = best
    print("COVER", rel, "holes", len(hc), "matches", m, "pen_samples", pen, "of", len(samp[::4]))
    results[rel] = (m, pen, R, t, len(hc), o)
    if apply and m >= len(hc) * 0.5 and pen <= int(os.environ.get('MAXPEN', '5')):
        Mw = Matrix(((*R[0], t[0]), (*R[1], t[1]), (*R[2], t[2]), (0, 0, 0, 1)))
        jt = bpy.data.objects["J_" + link] if link != "base_link" else bpy.data.objects["base_link"]
        for cc in list(o.users_collection): cc.objects.unlink(o)
        [x for x in bpy.data.collections if x.name.startswith("Детали_STL (размещены")][0].objects.link(o)
        o.parent = None; o.matrix_world = Mw; bpy.context.view_layer.update()
        o.parent = jt; o.matrix_parent_inverse = W(jt).inverted(); o["placement"] = "holes-match"
        print("   PLACED")
if apply: bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
