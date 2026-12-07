# Аудит винтов: для каждого винта сборки лучом вдоль стержня измеряет, сколько материала он прижимает и куда упирается.
# blender -b PAROL6_assembly.blend --python audit_screws.py  ->  screw_audit.json
import bpy, json, math, collections
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT = "G:/GEC/PAROL/3D/tools/screw_audit.json"
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6", "J0", "Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 100.0
for o in bpy.data.objects:
    if o.animation_data and o.name != "УПРАВЛЕНИЕ_суставами":
        if o.animation_data.action and not o.animation_data.drivers: o.animation_data_clear()
HIDE_COL = ("Детали_STL (не размещены)", "Каркас_URDF", "Метки_отверстий", "Обход поля", "Рабочее поле", "Старый пневмозахват", "Стол с тисками", "Смена инструмента")
for col in bpy.data.collections:
    if col.name.startswith(HIDE_COL): col.hide_viewport = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
STAGES = ["Концевой_узел_G", "J_L6", "J_L5", "J_L4", "J_L3", "J_L2", "J_L1", "base_link"]
AX = {"Концевой_узел_G": 6, "J_L6": 6, "J_L5": 5, "J_L4": 4, "J_L3": 3, "J_L2": 2, "J_L1": 1, "base_link": 1}
def axis_of(o):
    p = o.parent
    while p:
        if p.name in AX: return AX[p.name]
        if p.name.startswith(("СТОЛ_", "Рельс_каретка")): return None
        p = p.parent
    return None
def is_screw(o):
    mf = str(o.get("model_file", "")) + str(o.get("hardware_model", ""))
    return o.name.startswith("Болт_") or "screw" in mf
solids, screws = [], []
for o in bpy.data.objects:
    if o.type != "MESH" or not o.visible_get(): continue
    if o.name.startswith(("hole_", "URDF_", "Подпись")): continue
    if axis_of(o) is None: continue
    (screws if is_screw(o) else solids).append(o)
verts, polys, owner = [], [], []
for o in solids:
    ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
    b = len(verts); verts += [M @ v.co for v in me.vertices]
    me.calc_loop_triangles()
    for t in me.loop_triangles: polys.append((b + t.vertices[0], b + t.vertices[1], b + t.vertices[2])); owner.append(o)
    ev.to_mesh_clear()
tree = BVHTree.FromPolygons(verts, polys)
def kind(o):
    h = str(o.get("hardware_model", ""))
    if "source_file" in o: return "печатная"
    for k in ("motor", "gearbox", "pulley", "coupler", "bearing", "sensor"):
        if h.startswith(k): return k
    return "покупная:" + h
res = []
for s in screws:
    ev = s.evaluated_get(dg); M = ev.matrix_world
    nm = str(s.get("model_file", s.get("hardware_model", "")))
    if not nm: continue
    import re
    m = re.search(r"screw_(M\d)x(\d+)", nm)
    if not m: continue
    t, L = m.group(1), int(m.group(2))
    d = (M.to_3x3() @ Vector((0, 0, -1))).normalized()
    p0 = M.translation.copy()
    u = d.cross(Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))).normalized(); v = d.cross(u)
    rad = {"M2": 2.0, "M3": 2.9, "M4": 3.4, "M5": 4.0}.get(t, 3.0)
    best = None
    for k in range(8):
        ang = k * math.pi / 4
        start = p0 - d * 0.6 + (u * math.cos(ang) + v * math.sin(ang)) * rad
        hits = []; pos = start
        for _ in range(40):
            h = tree.ray_cast(pos, d, 400.0)
            if h[0] is None: break
            dist = (h[0] - start).length
            hits.append((dist - 0.6, h[1], owner[h[2]].name))
            pos = h[0] + d * 0.02
            if dist > L + 40: break
        ivs = []; cur = None
        for dist, n, on in hits:
            if n.dot(d) < 0 and cur is None: cur = [dist, on]
            elif n.dot(d) >= 0 and cur is not None: ivs.append([cur[0], dist, cur[1]]); cur = None
        if cur is not None: ivs.append([cur[0], L + 40, cur[1]])
        ivs = [i for i in ivs if i[1] > 0.3 and i[0] < L + 6]
        tot = sum(min(i[1], L + 6) - max(i[0], 0) for i in ivs)
        if best is None or tot > best[0]: best = (tot, ivs)
    ivs = best[1] if best else []
    res.append(dict(name=s.name, axis=axis_of(s), type=t, L=L, head=[round(x, 1) for x in p0], dir=[round(x, 2) for x in d],
                    parent=s.parent.name if s.parent else "", seg=[(round(a, 1), round(b_, 1), o1, kind(bpy.data.objects[o1])) for a, b_, o1 in ivs]))
json.dump(res, open(OUT, "w", ensure_ascii=False and None or "utf-8") if False else open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("AUDIT_OK", len(res))
