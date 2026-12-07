# blender -b PAROL6_assembly.blend --python fasten_base.py -- 1     (номер блока; по умолчанию 1 = основание)
# Крепёж блока по набору владельца: только M3 (потай 90 / круглая головка), латунные вставки M3 Ø3,6x4 (отверстие Ø3,6 глубиной 10) в печатных держателях,
# где держатель тоньше 6 мм - карман под шестигранную гайку M3. Режет в деталях проходные Ø3,4, потайные фаски, отверстия под вставки и карманы.
import bpy, json, math, os, re, subprocess, sys, tempfile, shutil, collections
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, "G:/GEC/PAROL/3D/tools")
BASE = "G:/GEC/PAROL/3D"; HW = BASE + "/CAD/STL/hardware/"
BLK = int(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else 1
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
ROOT = {"base_link": 1, "J_L1": 2, "J_L2": 3, "J_L3": 4, "J_L4": 5, "J_L5": 6, "J_L6": 7, "Концевой_узел_G": 7}
def block_of(o):
    p = o
    while p:
        if p.name in ROOT: return ROOT[p.name]
        p = p.parent
    return None
SCR = {x["name"]: x for x in json.load(open(BASE + "/tools/screw_final.json", encoding="utf-8"))}
def kit(final):
    f = float(final)
    if f <= 6: return "csk", 6, 7.5, "M3x6_csk"
    if f <= 8: return "csk", 8, 9.5, "M3x8_csk"
    if f <= 10.5: return "csk", 10.5, 12.0, "M3x10_csk"
    if f <= 12: return "rnd", 12, 12.0, "M3x12_rnd"
    if f <= 15: return "csk", 15, 16.5, "M3x15_csk"
    if f <= 20: return "rnd", 20, 20.0, "M3x20_rnd"
    if f <= 25: return "rnd", 25, 25.0, "M3x25_rnd"
    return "rnd", 35, 35.0, "M3x35_rnd"
_ms = {}
def mesh_of(name):
    if name in _ms: return _ms[name]
    before = set(bpy.data.objects); bpy.ops.wm.stl_import(filepath=HW + name + ".stl")
    t = [o for o in bpy.data.objects if o not in before][0]; me = t.data; me.name = name; bpy.data.objects.remove(t, do_unlink=True); _ms[name] = me; return me
def printed(o): return bool(o) and bool(o.get("source_file") or o.get("printed")) and not str(o.get("hardware_model", ""))
col = bpy.data.collections.get("Вставки и гайки M3") or bpy.data.collections.new("Вставки и гайки M3")
if col.name not in [x.name for x in bpy.context.scene.collection.children]: bpy.context.scene.collection.children.link(col)
from mathutils.bvhtree import BVHTree
_bv = {}
def bvh(o):
    if o.name not in _bv:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world; v = [M @ x.co for x in me.vertices]; me.calc_loop_triangles(); t = [tuple(l.vertices) for l in me.loop_triangles]; ev.to_mesh_clear()
        _bv[o.name] = BVHTree.FromPolygons(v, t)
    return _bv[o.name]
PR = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_viewport and block_of(o) == BLK and printed(o)]
def ray_segs(head, zd, depth):
    out = []
    for h in PR:
        t = bvh(h); org = head + zd * 0.6; hits = []; cur = org; tot = 0.0
        for _ in range(12):
            loc, nrm, idx, dist = t.ray_cast(cur, -zd)
            if loc is None: break
            tot += dist; hits.append(tot - 0.6); cur = loc - zd * 0.02; tot += 0.02
            if tot > depth + 2: break
        for i in range(0, len(hits) - 1, 2):
            if hits[i] < depth: out.append((max(hits[i], 0.0), hits[i + 1], h.name, "печатная"))
        if len(hits) % 2 == 1 and hits[-1] < depth: out.append((max(hits[-1], 0.0), 80.0, h.name, "печатная"))
    out.sort(key=lambda x: x[0]); return out
jobs = collections.defaultdict(list); report = collections.Counter(); flags = []
def is_target(o):
    if o.type != "MESH" or o.get("kit") or block_of(o) != BLK or o.hide_viewport: return False
    hm = str(o.get("hardware_model", "") or "")
    return o.name.startswith("Болт_") or (hm.startswith("screw_M3") or hm.startswith("screw_M4"))
screws = [o for o in bpy.data.objects if is_target(o)]
print("SCREWS", len(screws))
KITS = [(7.5, "csk", 6, "M3x6_csk"), (9.5, "csk", 8, "M3x8_csk"), (12.0, "csk", 10.5, "M3x10_csk"), (12.0, "rnd", 12, "M3x12_rnd"), (16.5, "csk", 15, "M3x15_csk"), (20.0, "rnd", 20, "M3x20_rnd"), (25.0, "rnd", 25, "M3x25_rnd"), (35.0, "rnd", 35, "M3x35_rnd")]
def pick_insert(a, wall_end):
    # вставка (4 мм) на глубине si >= a; винт: si+4 <= L <= si+6 (выступ за вставку не более 2 мм)
    for L, mode, T, key in KITS:
        si = a
        while si + 4.0 <= wall_end + 0.01:
            if si + 4.0 - 0.01 <= L <= si + 6.0 + 0.01: return (L, mode, T, key, si)
            si += 0.5
    return None
def pick_nut(a, end):
    # гайка (2.4) в шестигранном кармане, открытом наружу (со стороны выхода): sn в [end-6, end-2.6]; винт L = sn+2.4+e, e<=2
    for L, mode, T, key in KITS:
        sn = end - 2.6
        while sn >= max(a + 1.0, end - 6.0) - 0.01:
            e = L - (sn + 2.4)
            if -0.01 <= e <= 2.01: return (L, mode, T, key, sn)
            sn -= 0.5
    return None
BYPOS = [x for x in SCR.values() if x.get("head")]
def seg_owner_ok(segs): return all(bpy.data.objects.get(n_) is not None for _, _, n_, _ in segs)
for o in screws:
    info = SCR.get(o.name)
    if not info:
        hp = o.evaluated_get(dg).matrix_world.translation
        best = min(BYPOS, key=lambda x: (Vector(x["head"]) - hp).length) if BYPOS else None
        if best is not None and (Vector(best["head"]) - hp).length < 0.8: info = dict(best); SCR[o.name] = info; report["найден_по_позиции"] += 1
    if not info: report["нет_в_screw_final"] += 1; continue
    if "grub" in o.name: continue
    mm_ = re.match(r"Болт_M\dx(\d+)", o.name) or re.match(r"screw_M\dx(\d+)", str(o.get("hardware_model", "") or ""))
    if mm_: info["final"] = float(mm_.group(1))
    Mw = o.evaluated_get(dg).matrix_world.copy(); zd = (Mw.to_3x3() @ Vector((0, 0, 1))).normalized(); head = Mw.translation.copy()
    segs = [(float(a_), float(b_), n_, kd) for a_, b_, n_, kd in (info.get("seg") or [])]
    old = o.name
    if (not segs) or (not seg_owner_ok(segs)):
        segs = ray_segs(head, zd, float(info["final"]) + 1.0)
        if segs: report["сегменты_лучом"] += 1
    lh = bpy.data.objects.get(segs[-1][2]) if segs else None
    choice = None; role = None
    if segs and printed(lh):
        a_, b_ = segs[-1][0], segs[-1][1]; wall = b_ - a_
        if wall >= 6.0:
            choice = pick_insert(a_, b_); role = "insert"
        else:
            choice = pick_nut(a_, b_) if b_ < 79 else None; role = "nut"
        if choice is None:
            flags.append((old, "нет подходящей длины в наборе (выступ <=2 мм): держатель %.1f..%.1f" % (a_, b_)))
            L_, mode_, T_, key_ = next(((L, m_, T, k) for L, m_, T, k in KITS if L >= a_ + 4.0), KITS[-1]); choice = (L_, mode_, T_, key_, a_); role = role + "_fallback"
    if choice is None:
        L_, mode_, T_, key_ = next(((L, m_, T, k) for L, m_, T, k in KITS if L >= float(info["final"]) - 0.01), KITS[-1])
        if float(info["final"]) > 35: flags.append((old, "нужно %s, в наборе максимум 35" % info["final"]))
        choice = (L_, mode_, T_, key_, None)
    L_, mode, T, key, sx = choice
    if segs:
        for i, (a_, b_, n_, kd) in enumerate(segs):
            h = bpy.data.objects.get(n_)
            if not printed(h): continue
            islast = (i == len(segs) - 1)
            if i == 0 and mode == "csk": jobs[h.name].append(dict(t="csk", p=list(head), u=list(-zd)))
            if not islast:
                jobs[h.name].append(dict(t="cyl", p=list(head - zd * (a_ - 0.5)), u=list(-zd), r=1.7, a=0.0, b=(min(b_, 60.0) - a_) + 1.0))
        if printed(lh) and role and role.startswith("insert"):
            a_, b_ = segs[-1][0], segs[-1][1]; si = sx
            if si > a_ + 0.01: jobs[lh.name].append(dict(t="cyl", p=list(head - zd * (a_ - 0.5)), u=list(-zd), r=1.7, a=0.0, b=(si - a_) + 0.6))
            pos = head - zd * si
            jobs[lh.name].append(dict(t="cyl", p=list(pos + zd * 0.5), u=list(-zd), r=1.8, a=0.0, b=min(10.0, b_ - si) + 0.5))
            ins = bpy.data.objects.new("Вставка_M3_" + old[5:], mesh_of("insert_M3_brass_3p6x4"))
            col.objects.link(ins); ins.parent = lh; bpy.context.view_layer.update(); ins.matrix_parent_inverse = lh.matrix_world.inverted()
            ins.matrix_world = Matrix.Translation(pos) @ Mw.to_3x3().normalized().to_4x4()
            ins["hardware_model"] = "insert_M3_brass_3p6x4"; ins["model_file"] = "insert_M3_brass_3p6x4.stl"; ins["auto_ins"] = 1; ins.color = (0.95, 0.75, 0.15, 1); report["вставка"] += 1
        elif printed(lh) and role and role.startswith("nut"):
            a_, end = segs[-1][0], segs[-1][1]
            if end >= 79: flags.append((old, "нет данных о конце детали-держателя"))
            else:
                sn = sx
                jobs[lh.name].append(dict(t="cyl", p=list(head - zd * (a_ - 0.5)), u=list(-zd), r=1.7, a=0.0, b=(end - a_) + 1.0))
                jobs[lh.name].append(dict(t="hex", p=list(head - zd * (end + 0.5)), u=list(zd), h=(end - sn) + 0.5))
                nut = bpy.data.objects.new("Гайка_M3_" + old[5:], mesh_of("nut_M3_hex"))
                col.objects.link(nut); nut.parent = lh; bpy.context.view_layer.update(); nut.matrix_parent_inverse = lh.matrix_world.inverted()
                nut.matrix_world = Matrix.Translation(head - zd * sn) @ Mw.to_3x3().normalized().to_4x4()
                nut["hardware_model"] = "nut_M3_hex"; nut["model_file"] = "nut_M3_hex.stl"; nut["auto_ins"] = 1; nut.color = (0.55, 0.64, 0.76, 1); report["гайка_карман"] += 1
        elif segs and not printed(lh): report["держатель_не_печатный"] += 1
    else: report["нет_данных_сегментов"] += 1
    o.data = mesh_of("screw_" + key); o["hardware_model"] = "screw_" + key; o["model_file"] = "screw_" + key + ".stl"; o["kit"] = 1
    if old.startswith("Болт_"):
        rest = old.split("_", 2)[2] if old.count("_") >= 2 else old
        o.name = "Болт_" + key.replace("_csk", "").replace("_rnd", "") + "_" + rest
    info.update(name=o.name, type="M3", final=T, L=T, kit=key, tip=round(L_, 1)); SCR[o.name] = info
    report["винт_" + key] += 1
import bmesh
def blender_cut(h, jl):
    bm = bmesh.new()
    for j in jl:
        p = Vector(j["p"]); u = Vector(j["u"]).normalized(); rot = u.to_track_quat("Z", "Y").to_matrix().to_4x4()
        if j["t"] == "cyl": r1 = r2 = j["r"]; a0 = j["a"]; depth = j["b"] - j["a"]; seg = 24
        elif j["t"] == "hex": r1 = r2 = 5.7 / math.sqrt(3); a0 = j.get("a", 0.0); depth = j["h"]; seg = 6
        else: r1, r2, a0, depth, seg = 3.75, 1.7, -0.6, 2.05, 32
        T = Matrix.Translation(p + u * (a0 + depth / 2)) @ rot
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=depth, matrix=T)
    me = bpy.data.meshes.new("cutter"); bm.to_mesh(me); bm.free()
    cu = bpy.data.objects.new("cutter", me); bpy.context.scene.collection.objects.link(cu)
    md = h.modifiers.new("cut", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cu; md.solver = "FAST"
    bpy.context.view_layer.objects.active = h
    for o_ in bpy.context.view_layer.objects: o_.select_set(False)
    h.select_set(True); bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(cu, do_unlink=True)
tmp = tempfile.mkdtemp(prefix="fb_")
for hn, jl in jobs.items():
    h = bpy.data.objects[hn]; ev = h.evaluated_get(bpy.context.evaluated_depsgraph_get()); me_ = ev.to_mesh(); Mh = h.matrix_world.copy()
    V = np.array([tuple(Mh @ v.co) for v in me_.vertices], dtype=float); me_.calc_loop_triangles(); Fc = np.array([tuple(t.vertices) for t in me_.loop_triangles], dtype=int); ev.to_mesh_clear()
    fi, fo = os.path.join(tmp, "i.npz"), os.path.join(tmp, "o.npz")
    if os.path.exists(fo): os.remove(fo)
    np.savez(fi, v=V, f=Fc, jobs=json.dumps(jl))
    r = subprocess.run(["python", "-X", "utf8", BASE + "/tools/holes_cut2.py", fi, fo], capture_output=True, text=True)
    print("CUT", hn, len(jl), r.stdout.strip()[-80:], r.stderr.strip()[-150:])
    if not os.path.exists(fo): continue
    with np.load(fo) as z_: o2 = {k_: z_[k_] for k_ in z_.files}
    if int(o2["ok"]) != 1:
        try:
            blender_cut(h, jl); flags.append((hn, "сетка детали не герметична: вырезано булевым модификатором Blender (FAST)"))
        except Exception as e_:
            flags.append((hn, "булева операция не удалась: %s" % e_))
        continue
    Minv = Mh.inverted(); nm = bpy.data.meshes.new(h.data.name.split(".")[0] + "_kit")
    nm.from_pydata([tuple(Minv @ Vector(p)) for p in o2["v"].tolist()], [], [tuple(f) for f in o2["f"].tolist()]); nm.update()
    for mat in h.data.materials: nm.materials.append(mat)
    h.data = nm
json.dump(list(SCR.values()), open(BASE + "/tools/screw_final.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(dict(report=dict(report), flags=flags), open(BASE + "/tools/fasten_block%d.json" % BLK, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("REPORT", dict(report)); print("FLAGS", len(flags))
bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
print("SAVED")
