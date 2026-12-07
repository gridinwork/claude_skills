# Добавляет в PAROL6_assembly.blend поворотно-наклонный стол с моторными тисками перед манипулятором (середина хода рельса).
# Слайдеры на пустышке «СТОЛ_управление»: Стол_поворот (yaw, ±45°), Стол_наклон (0…90°), Стол_вращение (360°), Тиски_А и Тиски_Б (мм, 0…75).
# blender -b PAROL6_assembly.blend --python add_work_table.py   (после gen_work_table.py; можно повторно)
import bpy, json, math
from mathutils import Matrix, Vector
BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/14_Стол_с_тисками/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
CAT = json.load(open("G:/GEC/PAROL/3D/CAD/work_table_catalog.json", encoding="utf-8"))
PR = json.load(open("G:/GEC/PAROL/3D/CAD/rail_axis_params.json"))
XT, YT = 0.5 * (PR["TRAVEL"][0] + PR["TRAVEL"][1]), 330.0      # центр стола в мире: середина хода рельса, 330 мм от оси рельса
ZT = PR["TABLE_Z"] + 15.0                                        # низ основания на полу
COLN = "Стол с тисками (поворотный)"
ZA = CAT["ZA"]
sc = bpy.context.scene

for o in list(bpy.data.objects):
    if o.name.startswith(("wtx_", "wt_", "СТОЛ_")): bpy.data.objects.remove(o, do_unlink=True)
old = bpy.data.collections.get(COLN)
if old: bpy.data.collections.remove(old)
col = bpy.data.collections.new(COLN); sc.collection.children.link(col)

def mat(rgba):
    n = "WT_%d%d%d" % tuple(int(c * 9) for c in rgba[:3])
    m = bpy.data.materials.get(n) or bpy.data.materials.new(n)
    m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba; m.diffuse_color = rgba
    return m
root = bpy.data.objects.new("СТОЛ_корень", None); root.empty_display_type = "ARROWS"; root.empty_display_size = 60; col.objects.link(root)
root.location = (XT, YT, ZT); bpy.context.view_layer.update()
RW = root.matrix_world.copy()
ctrl = bpy.data.objects.new("СТОЛ_управление", None); ctrl.empty_display_type = "PLAIN_AXES"; ctrl.empty_display_size = 30; col.objects.link(ctrl)
ctrl.location = (XT, YT, ZT + 5.0); ctrl.parent = root; ctrl.matrix_parent_inverse = Matrix.Identity(4); ctrl.location = (0, 0, 5)
for k, (v, lo, hi, d) in {"Стол_поворот": (0.0, -45.0, 45.0, "Поворот стола вокруг вертикали, градусы"), "Стол_наклон": (0.0, 0.0, 90.0, "Наклон платформы 0…90°, градусы"),
                          "Стол_вращение": (0.0, -360.0, 360.0, "Вращение платформы вокруг своей оси, градусы"), "Тиски_А": (0.0, 0.0, 75.0, "Раскрытие губки A, мм"), "Тиски_Б": (0.0, 0.0, 75.0, "Раскрытие губки B, мм")}.items():
    ctrl[k] = v
    try: ctrl.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi, description=d)
    except Exception as e: print("ui", e)

rest = {"root": RW}
def pivot(name, parent, piv, props):
    e = bpy.data.objects.new(name, None); e.empty_display_type = "SPHERE"; e.empty_display_size = 12; col.objects.link(e)
    base = Matrix.Translation(piv)
    prest = rest[parent.name if parent is not root else "root"]
    e.parent = parent; e.matrix_parent_inverse = prest.inverted() @ RW if parent is not root else Matrix.Identity(4)
    e.matrix_basis = base
    rest[name] = RW @ base
    return e
def drv(e, path, idx, expr, prop):
    fc = e.driver_add(path, idx); d = fc.driver; d.type = "SCRIPTED"; d.expression = expr
    v = d.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"; v.targets[0].id = ctrl; v.targets[0].data_path = '["%s"]' % prop
yaw = pivot("СТОЛ_yaw", root, (0, 0, 0), None); drv(yaw, "rotation_euler", 2, "v*0.0174533", "Стол_поворот")
tilt = pivot("СТОЛ_наклон", yaw, (0, 0, ZA), None); drv(tilt, "rotation_euler", 0, "v*0.0174533", "Стол_наклон")
spin = pivot("СТОЛ_вращение", tilt, (0, 0, ZA), None); drv(spin, "rotation_euler", 2, "v*0.0174533", "Стол_вращение")
jA = pivot("СТОЛ_губка_А", spin, (0, 0, ZA), None); drv(jA, "location", 0, "-v", "Тиски_А")
jB = pivot("СТОЛ_губка_Б", spin, (0, 0, ZA), None); drv(jB, "location", 0, "v", "Тиски_Б")
# location-драйвер добавляется к базовому (0,0,ZA): задать явно
for e in (jA, jB): e.location = (0, 0, ZA)
G = {"static": root, "yaw": yaw, "tilt": tilt, "spin": spin, "jawA": jA, "jawB": jB}
def put(path, name, rgba, group, basis=Matrix.Identity(4)):
    before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]; o.name = name
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o); o.data.materials.append(mat(rgba)); o.color = rgba
    par = G[group]
    o.parent = par
    o.matrix_parent_inverse = (rest[par.name].inverted() @ RW) if par is not root else Matrix.Identity(4)
    o.matrix_basis = basis
    return o
T = Matrix.Translation
def RX(a): return Matrix.Rotation(math.radians(a), 4, "X")
def RY(a): return Matrix.Rotation(math.radians(a), 4, "Y")
steel = (0.3, 0.3, 0.35, 1)
for p in CAT["parts"]:
    path = (P if p["kind"] == "printed" else H) + p["name"] + ".stl"
    o = put(path, p["name"], tuple(p["rgba"]), p["group"])
    o["model_file"] = p["name"] + ".stl"
# --- покупные экземпляры (моторы NEMA17 и винты) ---
MOT = H + "motor_NEMA17_L40_17HS44-01.stl"
for m in CAT["motors"]:
    pos = Vector(m["pos"]); sh = Vector(m["shaft"]).normalized()
    R = Vector((0, 0, 1)).rotation_difference(sh).to_matrix().to_4x4()
    b = T(pos) @ R
    put(MOT, m["name"], (0.12, 0.12, 0.14, 1), m["group"], b)
    scr = "screw_M3x14.stl" if m["plate_t"] > 6 else "screw_M3x10.stl"
    for a in (-15.5, 15.5):
        for c in (-15.5, 15.5):
            put(H + scr, m["name"].replace("мотор", "болт_M3") + "_%d%d" % (a > 0, c > 0), steel, m["group"], b @ T((a, c, m["plate_t"])))
# --- винты ---
UP0, UPT = CAT["UP_X0"], CAT["UP_T"]
for sx in (-1, 1):
    x0, x1 = (UP0, UP0 + UPT) if sx > 0 else (-UP0 - UPT, -UP0)
    for xx in (x0 + 4, x1 - 4):
        for sy in (-30.0, 30.0): put(H + "screw_M4x20.stl", "wtx_болт_M4_стойка_%d_%d_%d" % (sx, xx, sy), steel, "yaw", T((xx, sy, 28.0)))
    for xx in (150.0, 160.0):
        for sy in (-20.0, 20.0): put(H + "screw_M4x20.stl", "wtx_болт_M4_рычаг_%d_%d_%d" % (sx, xx, sy), steel, "tilt", T((sx * xx, sy, CAT["PLATE_TOP"])))
for sx in (-1, 1):
    for yy in (-60.0, 20.0): put(H + "screw_M4x12.stl", "wtx_болт_M4_тиски_%d_%d" % (sx, yy), steel, "spin", T((sx * 80.0, yy, ZA + 8.0)))
for xx, zz in ((-104.0, 12.0), (100.0, 12.0)):
    for yy in (-45.0, 45.0): put(H + "screw_M4x10.stl", "wtx_болт_M4_лапа_%d_%d" % (xx, yy), steel, "spin", T((xx, yy, ZA + zz)))
for yy in (-8.0, 8.0):
    for z_ in (20.0, 45.0): put(H + "screw_M4x16.stl", "wtx_болт_M4_дуга_%d_%d" % (yy, z_), steel, "spin", T((132.0, yy, ZA + z_)) @ RY(90))
sc.frame_set(sc.frame_current)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("WORKTABLE_ADDED", XT, YT, ZT)
