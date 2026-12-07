# Размещение неразмещённых крышек: берём лучший кандидат регистрации и проверяем по совпадению отверстий с отверстиями уже стоящих деталей.
# blender -b PAROL6_assembly.blend --python place_covers.py -- [apply]
import bpy, json, math, sys
import numpy as np
from mathutils import Vector, Matrix
apply = "apply" in sys.argv
AUDIT = json.load(open("G:/GEC/PAROL/3D/tools/holes_audit.json", encoding="utf-8"))
REG = json.load(open("G:/GEC/PAROL/3D/tools/registration3.json", encoding="utf-8"))
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
c.update_tag(); bpy.context.view_layer.update()
def W(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
def holes_world(rel, M):
    out = []
    for h in AUDIT[rel]["holes"]:
        if not (1.7 <= h["d"] <= 4.6): continue
        mid = (h["h0"] + h["h1"]) / 2; ax = h["axis"]
        if ax == "z": loc, ld = (h["c1"], h["c2"], mid), (0, 0, 1)
        elif ax == "x": loc, ld = (mid, h["c1"], h["c2"]), (1, 0, 0)
        else: loc, ld = (h["c1"], mid, h["c2"]), (0, 1, 0)
        out.append((M @ Vector(loc), (M.to_3x3() @ Vector(ld)).normalized(), h["d"]))
    return out
placed = [o for o in bpy.data.objects if o.type == "MESH" and "source_file" in o and not any(("не размещены" in cc.name or "Старый" in cc.name) for cc in o.users_collection)]
ref = []
for p in placed:
    ref += holes_world(p["source_file"], W(p))
print("reference holes", len(ref))
unp = [o for o in bpy.data.objects if o.type == "MESH" and "source_file" in o and any("не размещены" in cc.name for cc in o.users_collection)]
for o in unp:
    rel = o["source_file"]; r = REG.get(rel)
    if not r or rel not in AUDIT: print("COVER", rel, "нет кандидата"); continue
    T = Matrix(r["T"]); n = len(AUDIT[rel]["holes"])
    hs = holes_world(rel, T); m = 0
    for (P, a, d) in hs:
        if any((P - Q).length < 1.2 and abs(a.dot(b)) > 0.97 for (Q, b, _) in ref): m += 1
    print("COVER", rel, "frac", round(r["frac"], 2), "link", r["link"], "holes", len(hs), "matches", m)
    if apply and len(hs) and m >= max(1, math.ceil(0.5 * len(hs))) and r["frac"] >= 0.35:
        jt = bpy.data.objects["J_" + {"base_link": "base", "L1": "L1", "L2": "L2", "L3": "L3", "L4": "L4", "L5": "L5", "L6": "L6"}[r["link"]]] if r["link"] != "base_link" else bpy.data.objects["base_link"]
        for cc in list(o.users_collection): cc.objects.unlink(o)
        [x for x in bpy.data.collections if x.name.startswith("Детали_STL (размещены")][0].objects.link(o)
        o.matrix_world = T; bpy.context.view_layer.update()
        o.parent = jt; o.matrix_parent_inverse = W(jt).inverted()
        o["placement"] = "holes-check"
        print("   PLACED", rel)
if apply:
    bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
