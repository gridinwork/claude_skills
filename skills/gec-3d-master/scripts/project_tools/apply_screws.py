# Применяет стандартные длины винтов (screw_final.json) к сборке: меняет меш, свойство model_file и имя объекта.
import bpy, json, re
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
R = {x["name"]: x for x in json.load(open("G:/GEC/PAROL/3D/tools/screw_final.json", encoding="utf-8"))}
cache = {}
def mesh(key):
    if key not in cache:
        before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=H + key + ".stl")
        o = [x for x in bpy.data.objects if x.name not in before][0]; me = o.data; me.name = "ME_" + key
        m = bpy.data.materials.get("HW_screw")
        if m: me.materials.append(m)
        bpy.data.objects.remove(o, do_unlink=True); cache[key] = me
    return cache[key]
n = 0
for name, x in R.items():
    o = bpy.data.objects.get(name)
    if not o or not x["changed"]: continue
    key = "screw_%sx%d" % (x["type"], x["final"])
    old = o.data
    if o.data.materials and cache.get(key) is None: pass
    me = mesh(key)
    if not me.materials and old.materials: me.materials.append(old.materials[0])
    o.data = me
    for p in ("model_file", "hardware_model"):
        if p in o and "screw" in str(o[p]): o[p] = key + (".stl" if str(o[p]).endswith(".stl") else "")
    o["длина_до_правки"] = x["L"]; o["правка_длины"] = x["basis"]
    nn = re.sub(r"M(\d)x\d+", "M%dx%d" % (int(x["type"][1]), x["final"]), o.name, count=1)
    if nn != o.name and nn not in bpy.data.objects: o.name = nn
    n += 1
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("APPLIED", n)
