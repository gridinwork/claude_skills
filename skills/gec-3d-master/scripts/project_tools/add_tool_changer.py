# Смена инструмента ER11: лоток с тремя подпружиненными гнёздами на плите Б каретки + шпиндель над гнездом (демонстрация). Едет вместе с кареткой.
# blender -b PAROL6_assembly.blend --python add_tool_changer.py   (после gen_tool_changer.py и gen_rail_axis.py; можно повторно)
import bpy, json, math
from mathutils import Matrix, Vector
BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/12_Смена_инструмента/"
PR_ = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/11_Рельсовая_ось_J0/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
T = json.load(open("G:/GEC/PAROL/3D/CAD/tool_changer_params.json"))
COLN = "Смена инструмента (ER11)"
sc = bpy.context.scene
car = bpy.data.objects["Рельс_каретка_J0"]
for o in list(bpy.data.objects):
    if o.name.startswith(("tc_", "ТС_")): bpy.data.objects.remove(o, do_unlink=True)
old = bpy.data.collections.get(COLN)
if old: bpy.data.collections.remove(old)
col = bpy.data.collections.new(COLN); sc.collection.children.link(col)
def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba; m.diffuse_color = rgba
    return m
def imp(path, name, rgba, loc=(0, 0, 0), rot=(0, 0, 0), sz=1.0, collection=col):
    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]; o.name = name
    for c in list(o.users_collection): c.objects.unlink(o)
    collection.objects.link(o)
    o.data.materials.append(mat("TC_%d%d%d" % tuple(int(c * 9) for c in rgba[:3]), rgba)); o.color = rgba
    o["model_file"] = path.replace("\\", "/").split("/")[-1]
    o.parent = car; o.matrix_parent_inverse = Matrix.Identity(4)
    o.rotation_euler = rot; o.location = loc; o.scale = (1, 1, sz)
    return o

# плита Б заменена версией с замком под лоток
rc = bpy.data.collections.get("Рельсовая ось J0 (1 м)")
ob = bpy.data.objects.get("rail_плита_Б_под_электронику")
if ob: bpy.data.objects.remove(ob, do_unlink=True)
imp(PR_ + "rail_plate_B_electronics.stl", "rail_плита_Б_под_электронику", (0.95, 0.75, 0.2, 1), collection=rc)

steel = (0.3, 0.3, 0.35, 1); nutc = (0.7, 0.7, 0.72, 1); silver = (0.72, 0.74, 0.78, 1)
imp(P + "tc_tray.stl", "tc_лоток", (0.95, 0.75, 0.2, 1))
PX = T["PX"]; PLT1 = T["PLT"][1]
for i, py in enumerate(T["PYS"]):
    n = i + 1
    imp(P + "tc_cup.stl", "tc_чашка_%d" % n, (0.95, 0.5, 0.1, 1), loc=(PX, py, 0))
    imp(P + "tc_top_plate.stl", "tc_пластина_%d" % n, (0.15, 0.45, 0.9, 1), loc=(PX, py, 0))
    imp(H + "tc_er11_tool_" + "ABC"[i] + ".stl", "tc_фреза_%s_%d" % ("ABC"[i], n), [(0.8, 0.8, 0.82, 1), (0.82, 0.7, 0.3, 1), (0.6, 0.85, 0.9, 1)][i], loc=(PX, py, 0))
    for k, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        x, y = PX + sx * T["SC"], py + sy * T["SC"]
        imp(H + "tc_spring.stl", "tc_пружина_%d_%d" % (n, k + 1), (0.55, 0.57, 0.6, 1), loc=(x, y, 0), sz=T["CUP"][0] / T["SP_FREE"])
        imp(H + "screw_M3x40.stl", "tc_болт_M3_%d_%d" % (n, k + 1), steel, loc=(x, y, PLT1))
        imp(H + "tc_nut_M3.stl", "tc_гайка_M3_%d_%d" % (n, k + 1), nutc, loc=(x, y, -9.3))
for i, (x, y) in enumerate(T["TC_BOLTS"]):
    imp(H + "screw_M4x12.stl", "tc_болт_M4_замок_%d" % (i + 1), steel, loc=(x, y, -4.0))
    imp(H + "ee_nut_M4.stl", "tc_гайка_M4_замок_%d" % (i + 1), nutc, loc=(x, y, -12.0 + 0.1))
sp = imp(H + "tc_spindle_ER11_300W.stl", "tc_шпиндель_300W", (0.2, 0.2, 0.24, 1), loc=(PX, T["PYS"][1], T["LIP_Z"] + 3.0 + 40.0))

# столкновения/соседи: что ещё лежит в зоне лотка
bpy.context.view_layer.update()
lo, hi = Vector((-272, -78, -14)), Vector((-168, 78, 190))
for o in bpy.data.objects:
    if o.type != "MESH" or o.name.startswith("tc_") or o.hide_viewport: continue
    bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))); mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    if all(mn[i] < hi[i] and mx[i] > lo[i] for i in range(3)) and mx.x - mn.x < 600: print("NEAR", o.name, [round(v) for v in mn], [round(v) for v in mx])
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("TOOLCHANGER_ADDED")
