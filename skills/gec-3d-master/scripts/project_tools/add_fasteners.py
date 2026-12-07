# Винты на ВСЕ отверстия сборки: отверстия печатных деталей (holes_audit.json) и покупных деталей (моторы, редукторы, шкивы, муфты).
# Соосные отверстия разных деталей объединяются в один винт (прижимаемая деталь + деталь с резьбой).
# blender -b PAROL6_assembly.blend --python add_fasteners.py   (после add_end_effector.py и add_cables.py)
import bpy, math, json, collections
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
AUDIT = json.load(open("G:/GEC/PAROL/3D/tools/holes_audit.json", encoding="utf-8"))
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
act = c.animation_data.action if c.animation_data else None
saved = {k: c[k] for k in ("J1", "J2", "J3", "J4", "J5", "J6")}
if c.animation_data: c.animation_data.action = None
for k in saved: c[k] = 0.0
c.update_tag(); bpy.context.view_layer.update()
def W(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

COLN = "Крепёж по отверстиям STL (приблизительно)"
for o in list(bpy.data.objects):
    if o.name.startswith("Болт_"): bpy.data.objects.remove(o, do_unlink=True)
col = bpy.data.collections.get(COLN) or bpy.data.collections.new(COLN)
if COLN not in sc.collection.children.keys(): sc.collection.children.link(col)

LENS = {"M2": [4, 5, 6, 8, 10, 12], "M3": [6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40], "M4": [8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 50]}
tmpl = {}
def template(key):
    if key not in tmpl:
        before = set(bpy.data.objects.keys())
        bpy.ops.wm.stl_import(filepath=H + key + ".stl")
        o = [x for x in bpy.data.objects if x.name not in before][0]
        me = o.data; me.name = "ME_" + key
        m = bpy.data.materials.get("HW_screw") or bpy.data.materials.new("HW_screw")
        m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.30, 0.35, 1); m.diffuse_color = (0.30, 0.30, 0.35, 1)
        me.materials.append(m)
        bpy.data.objects.remove(o, do_unlink=True)
        tmpl[key] = me
    return tmpl[key]

def hidden_col(o):
    return any(("Старый" in cc.name or "не размещены" in cc.name or cc.name.startswith(("Метки", "Каркас"))) for cc in o.users_collection)

# --- объекты: печатные детали и оборудование ---
parts = [o for o in bpy.data.objects if o.type == "MESH" and "source_file" in o and not hidden_col(o)]
hw = [o for o in bpy.data.objects if o.type == "MESH" and str(o.get("hardware_model", "")).startswith(("motor_", "gearbox_", "pulley_", "coupler_")) and not o.name.startswith(("rail_", "Двигатель_рельса", "tc_"))]
solids = [o for o in bpy.data.objects if o.type == "MESH" and (("source_file" in o and not hidden_col(o)) or str(o.get("hardware_model", "")).startswith(("motor_", "gearbox_", "pulley_", "coupler_", "bearing_", "sensor_")))]

# --- существующие винты (не дублировать) ---
existing = []
for o in bpy.data.objects:
    if o.type == "MESH" and not o.name.startswith("Болт_") and (str(o.get("hardware_model", "")).startswith("screw") or str(o.get("model_file", "")).startswith(("screw", "ee_screw", "grub"))):
        M = W(o); pts = [M @ Vector(b) for b in o.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))) - Vector((2.2,) * 3)
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))) + Vector((2.2,) * 3)
        existing.append((mn, mx))
def near_existing(p):
    return any(mn.x <= p.x <= mx.x and mn.y <= p.y <= mx.y and mn.z <= p.z <= mx.z for mn, mx in existing)

# --- записи отверстий в мировых координатах ---
recs = []   # dict(owner, C, a, depth, d, hint, kind)
def add_rec(owner, loc, ldir, depth, d, kind, hint_local=None):
    M = W(owner)
    C = M @ Vector(loc); a = (M.to_3x3() @ Vector(ldir)).normalized()
    hint = (M.to_3x3() @ Vector(hint_local)).normalized() if hint_local else None
    recs.append(dict(owner=owner, C=C, a=a, depth=max(depth, 1.0), d=d, hint=hint, kind=kind))
for p in parts:
    rel = p["source_file"]
    if rel not in AUDIT: continue
    for h in AUDIT[rel]["holes"]:
        d = h["d"]
        if not (1.7 <= d <= 4.6): continue
        mid = (h["h0"] + h["h1"]) / 2; ax = h["axis"]
        if ax == "z": loc, ld = (h["c1"], h["c2"], mid), (0, 0, 1)
        elif ax == "x": loc, ld = (mid, h["c1"], h["c2"]), (1, 0, 0)
        else: loc, ld = (h["c1"], mid, h["c2"]), (0, 1, 0)
        add_rec(p, loc, ld, h["h1"] - h["h0"], d, "part")
GB_TOTAL, GB_PLATE = 32.5, 6.0
grubs = []   # (owner, loc, dir_out, type, L)
for o in hw:
    hm = str(o["hardware_model"])
    if hm.startswith("motor_"):
        for sx in (15.5, -15.5):
            for sy in (15.5, -15.5):
                add_rec(o, (sx, sy, -2.25), (0, 0, 1), 4.5, 3.0, "hw")
    elif hm.startswith("gearbox_"):
        for sx in (15.5, -15.5):
            for sy in (15.5, -15.5):
                add_rec(o, (sx, sy, GB_PLATE / 2), (0, 0, 1), GB_PLATE, 3.2, "hw")
        for ang in (45, 135, 225, 315):
            x, y = 14 * math.cos(math.radians(ang)), 14 * math.sin(math.radians(ang))
            add_rec(o, (x, y, GB_TOTAL - 3.0), (0, 0, 1), 6.0, 2.5, "hw")
            add_rec(o, (x, y, GB_TOTAL + 3.0), (0, 0, 1), 6.0, 3.2, "hw", hint_local=(0, 0, 1))   # прижимаемая деталь толщиной около 6 мм
    elif hm.startswith("coupler_"):
        grubs.append((o, (0, 9.0, 11.0), (0, 1, 0), "grub_M4x6"))
    elif hm.startswith("pulley_"):
        hub = 12.0 if "15T" in hm else 9.0
        grubs.append((o, (0, hub / 2, 15.0), (0, 1, 0), "grub_M3x4"))

# --- BVH для проверки «снаружи» ---
bvh = {}
for o in solids:
    bvh[o.name] = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
D = Vector((0.577, 0.31, 0.754)).normalized()
def inside_obj(name, q):
    t = bvh[name]; o = q.copy(); n = 0
    for _ in range(40):
        loc, nor, idx, dist = t.ray_cast(o, D)
        if loc is None: break
        n += 1; o = loc + D * 0.01
    return n % 2 == 1
def in_air(q):
    return not any(inside_obj(n, q) for n in bvh)

# --- кластеры соосных отверстий ---
n = len(recs); parent = list(range(n))
def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]; i = parent[i]
    return i
def coax(r1, r2):
    if abs(r1["a"].dot(r2["a"])) < 0.985: return False
    v = r2["C"] - r1["C"]; a = r1["a"]
    perp = (v - a * v.dot(a)).length
    if perp > 1.3: return False
    s = abs(v.dot(a)); return s <= (r1["depth"] + r2["depth"]) / 2 + 3.0
for i in range(n):
    for j in range(i + 1, n):
        if (recs[i]["C"] - recs[j]["C"]).length < 80 and coax(recs[i], recs[j]):
            parent[find(i)] = find(j)
clusters = collections.defaultdict(list)
for i in range(n): clusters[find(i)].append(recs[i])

def frame(origin, zdir):
    z = zdir.normalized(); x = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix(((x.x, y.x, z.x, origin.x), (x.y, y.y, z.y, origin.y), (x.z, y.z, z.z, origin.z), (0, 0, 0, 1)))
def put(owner, key, origin, zdir, tag):
    o = bpy.data.objects.new("Болт_%s_%s" % (key.replace("screw_", ""), tag[:22]), template(key))
    col.objects.link(o)
    o.parent = owner; o.matrix_parent_inverse = W(owner).inverted(); o.matrix_basis = frame(origin, zdir)
    o["model_file"] = key + ".stl"; o["деталь"] = owner.name
    return o

stats = collections.Counter(); per_part = collections.defaultdict(collections.Counter); skipped = 0; nclust = 0
for cl in clusters.values():
    a = cl[0]["a"]; ref = cl[0]["C"]
    ivs = []
    for r in cl:
        s = (r["C"] - ref).dot(a) * (1 if r["a"].dot(a) > 0 else 1)
        ivs.append((s - r["depth"] / 2, s + r["depth"] / 2, r))
    smin = min(v[0] for v in ivs); smax = max(v[1] for v in ivs)
    mid = ref + a * ((smin + smax) / 2)
    if near_existing(mid): skipped += 1; continue
    dmin = min(r["d"] for r in cl); dmax = max(r["d"] for r in cl)
    typ = "M2" if dmin <= 2.4 else ("M3" if dmin <= 3.5 else "M4")
    extent = smax - smin
    single = len(cl) == 1
    need = extent + 4.0 if single else extent - 1.0
    L = next((l for l in LENS[typ] if l >= need), LENS[typ][-1])
    hints = [r["hint"] for r in cl if r["hint"] is not None]
    E = [ref + a * smax, ref + a * smin]; Dr = [a, -a]
    if hints:
        k = 0 if hints[0].dot(a) > 0 else 1
    else:
        air = [in_air(E[i] + Dr[i] * 0.8) for i in (0, 1)]
        if air[0] and not air[1]: k = 0
        elif air[1] and not air[0]: k = 1
        else:
            big = max(cl, key=lambda r: r["d"])
            k = 0 if (big["C"] - mid).dot(a) >= 0 else 1
    owner_head = max(cl, key=lambda r: ((r["C"] - E[k]).length * -1))["owner"]
    put(owner_head, f"screw_{typ}x{L}", E[k], Dr[k], owner_head.name)
    stats[(typ, L)] += 1; per_part[owner_head.name][(typ, L)] += 1; nclust += 1
for (o, loc, ld, key) in grubs:
    M = W(o); P = M @ Vector(loc); dr = (M.to_3x3() @ Vector(ld)).normalized()
    put(o, key, P, dr, o.name)
    per_part[o.name][(key, 1)] += 1

# --- учёт крепежа всей сборки ---
inv = collections.Counter()
for o in bpy.data.objects:
    mf = o.get("model_file") or o.get("hardware_model")
    if mf and o.type == "MESH":
        inv[str(mf).replace(".stl", "")] += 1
auto = collections.Counter()
for o in bpy.data.objects:
    if o.name.startswith("Болт_"): auto[str(o["model_file"]).replace(".stl", "")] += 1
json.dump(dict(auto=dict(auto), existing={k: v for k, v in inv.items() if not k.startswith("Болт")},
               per_part={k: {f"{t}x{l}" if isinstance(t, str) and not t.startswith("grub") else t: v for (t, l), v in d.items()} for k, d in per_part.items()},
               holes=len(recs), clusters=nclust, skipped=skipped),
          open("G:/GEC/PAROL/3D/CAD/fasteners_count.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("HOLES", len(recs), "CLUSTERS", nclust, "SKIPPED", skipped)
print("AUTO", dict(auto))
if c.animation_data: c.animation_data.action = act
for k, v in saved.items(): c[k] = v
c.update_tag(); sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("FASTENERS_ADDED")
