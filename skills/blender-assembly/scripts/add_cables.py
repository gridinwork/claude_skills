# Крепёж и кабели концевого узла PAROL6: вставки в держателе, плата питания ESP32-CAM-MB, колодка и розетка лазера, жгуты, сборщик, гофра по манипулятору со скобами.
# Запускать после add_end_effector.py:  blender -b PAROL6_assembly.blend --python add_cables.py
import bpy, math, json, bmesh
from mathutils import Matrix, Vector

BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
PR = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))
CTRL = "УПРАВЛЕНИЕ_суставами"
sc = bpy.context.scene
c = bpy.data.objects[CTRL]
g = bpy.data.objects["Концевой_узел_G"]
col = [x for x in bpy.data.collections if x.name.startswith("Концевой узел")][0]
KEEP_NAMES = ("Кабель_", "Гофра_", "Цепь_", "Хомут_", "Переход_", "Гофра_наконечник", "Скоба_", "Втулка_", "ee_Кабельный", "ee_Плата_питания", "ee_Розетка", "ee_Штекер", "Вставка_M3", "Вырез_")

# --- удалить прошлую версию ---
for o in list(bpy.data.objects):
    if o.name.startswith(KEEP_NAMES) or o.name.startswith(("Опора_гофры", "Опора_цепи")):
        bpy.data.objects.remove(o, do_unlink=True)
for cu in list(bpy.data.curves):
    if cu.users == 0: bpy.data.curves.remove(cu)

def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba
    m.diffuse_color = rgba
    return m

def imp(path, name, rgba, parent):
    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]
    o.name = name
    for cc in list(o.users_collection): cc.objects.unlink(o)
    col.objects.link(o)
    o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4)
    o.data.materials.append(mat("EE_" + name, rgba)); o.color = rgba
    return o

# --- нулевая поза без ключей для расчёта положений ---
act = c.animation_data.action if c.animation_data else None
saved = {k: c[k] for k in ("J1", "J2", "J3", "J4", "J5", "J6")}
if c.animation_data: c.animation_data.action = None
def set_pose(v=0.0):
    for k in saved: c[k] = v
    c.update_tag(); bpy.context.view_layer.update()
set_pose(0.0)
dg = bpy.context.evaluated_depsgraph_get()
def W(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

teal = (0.10, 0.62, 0.58, 1)
# --- детали в системе G ---
coll = imp(P + "ee_cable_collector.stl", "ee_Кабельный_сборщик", teal, g)
imp(H + "ee_mb_power_module.stl", "ee_Плата_питания_ESP32-CAM-MB", (0.10, 0.25, 0.55, 1), g)
imp(H + "ee_microusb_plug.stl", "ee_Штекер_microUSB", (0.75, 0.75, 0.78, 1), g)
# винты сборщика: 2 × M3x12 (используем модель M3x14)
for i, sy in enumerate((6.2, -6.2)):
    s = imp(H + "screw_M3x12.stl", "ee_Винт_M3x12_сборщик_%d" % (i + 1), (0.3, 0.3, 0.35, 1), g)
    s.location = (-38.0, sy, 5.0 + 3.0)

# (вставки и отверстия в держателе не нужны: крепление через стенку W1 болтами M4, см. add_end_effector.py)
holder = bpy.data.objects["Pneumatic_gripper_holder"]
for m_ in list(holder.modifiers):
    if m_.name.startswith("вставки"): holder.modifiers.remove(m_)

# --- провода (в системе G) ---
def wire(name, pts, radius, rgba):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = radius; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for p, bp in zip(pts, sp.bezier_points):
        bp.co = Vector(p); bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu); col.objects.link(o)
    o.parent = g; o.matrix_parent_inverse = Matrix.Identity(4)
    o.data.materials.append(mat("EE_" + name, rgba)); o.color = rgba
    return o
R = PR["ROUTES"]
wire("Кабель_серво_3 провода", R["servo"], 1.3, (1.0, 0.5, 0.1, 1))
for nm_, pts_, col_ in zip(("VIN", "GND", "SCL", "SDA"), R["laser_wires"], ((0.9, 0.1, 0.1, 1), (0.05, 0.05, 0.05, 1), (0.95, 0.8, 0.1, 1), (0.15, 0.7, 0.25, 1))):
    wire("Кабель_лазер_%s" % nm_, pts_, 0.5, col_)
wire("Кабель_лазер_жгут_4 провода", R["laser"], 1.6, (0.12, 0.12, 0.14, 1))
wire("Кабель_питание_USB", R["usb"], 1.8, (0.95, 0.95, 0.95, 1))

# --- гибкий кабелеукладчик 18×37 по манипулятору: переход от сборщика, хомуты на звеньях, петли в шарнирах, переход в основании ---
CH = PR["CH"]; OFF = CH["PAD_T"] + CH["OH"] / 2          # ось цепи над поверхностью
j6 = bpy.data.objects["J_L6"]
Gm = W(g)
def at_g(p): return Gm @ Vector(p)
SKIP = ("URDF_", "hole_", "Стол", "Объект", "Поле_", "Луч_", "Вырез_", "Кабель_", "Гофра_", "Скоба_", "Цепь_", "Хомут_", "Переход_", "ee_", "Губка", "Палец", "Пружина", "Упор", "Накладка", "Шестерня", "Винт", "Вставка", "Метка", "Опора_")
def joint_of(o):
    while o is not None:
        if o.name.startswith("J_L") or o.name == "base_link": return o
        o = o.parent
    return None
def cast(origin, direction, maxd=3000.0):
    o = Vector(origin); d = Vector(direction).normalized()
    for _ in range(12):
        ok, loc, nor, idx, obj, mtx = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), o, d, distance=maxd)
        if not ok: return None
        if obj.type == "MESH" and not obj.original.name.startswith(SKIP):
            return loc, nor, obj.original
        o = loc + d * 0.05
    return None
def frame(origin, xdir, zdir):
    z = Vector(zdir).normalized(); x = Vector(xdir); x = (x - z * x.dot(z)).normalized(); y = z.cross(x).normalized()
    return Matrix(((x.x, y.x, z.x, origin.x), (x.y, y.y, z.y, origin.y), (x.z, y.z, z.z, origin.z), (0, 0, 0, 1)))

# кольцо держателя: нормаль и положение оси цепи
ok, loc, nor, idx, hobj, mtx = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), at_g((-90.0, 0.0, -31.0)), (Gm.to_3x3() @ Vector((1, 0, 0))).normalized(), distance=200.0)
lg = Gm.inverted() @ loc; ng = (Gm.to_3x3().inverted() @ nor).normalized()
cx = lg.x + ng.x * OFF

# станции на звеньях
stations = []
for x in (190.0, 130.0, 60.0):
    r = cast((x, 0.0, 900.0), (0, 0, -1));  stations.append(r) if r else print("нет сверху", x)
for z in (285.0, 215.0, 150.0, 100.0):
    for dy in (0.0, 12.0, -12.0, 24.0, -24.0, 36.0):
        r = cast((-400.0, dy, z), (1, 0, 0))
        if r: stations.append(r); break
rb = cast((-30.0, 0.0, 900.0), (0, 0, -1))
print("станций", len(stations), "основание", bool(rb))
base_loc, base_nor, base_obj = rb

def pin_empty(name, world_p, jnt):
    e = bpy.data.objects.new(name, None); e.empty_display_size = 2; e.empty_display_type = "PLAIN_AXES"
    col.objects.link(e); e.parent = jnt; e.matrix_parent_inverse = W(jnt).inverted(); e.location = world_p
    return e

pts = []      # (мировая точка, звено, нормаль)
pts.append((at_g((cx, 0.0, -56.0)), j6, None))
pts.append((at_g((cx, 0.0, -68.0)), j6, None))
for (loc_, nor_, obj_) in stations:
    pts.append((loc_ + nor_.normalized() * OFF, joint_of(obj_), nor_.normalized()))
pts.append((base_loc + base_nor.normalized() * (OFF + 45.0), joint_of(base_obj), base_nor.normalized()))
final = []
for i, (p, jn, nn) in enumerate(pts):
    final.append((p, jn))
    if i + 1 < len(pts) and pts[i + 1][1] != jn and i >= 1:
        n1 = nn if nn is not None else Vector((0, 0, 1)); n2 = pts[i + 1][2] if pts[i + 1][2] is not None else n1
        final.append(((p + pts[i + 1][0]) * 0.5 + (n1 + n2).normalized() * 40.0, jn))   # петля запаса R≥48

cu = bpy.data.curves.new("Цепь_ось", "CURVE"); cu.dimensions = "3D"
sp = cu.splines.new("NURBS"); sp.points.add(len(final) - 1); sp.order_u = 4; sp.use_endpoint_u = True; sp.resolution_u = 16
axis = bpy.data.objects.new("Цепь_ось", cu); col.objects.link(axis)
for i, ((p, jn), bp) in enumerate(zip(final, sp.points)):
    bp.co = (p.x, p.y, p.z, 1.0)
    e = pin_empty("Опора_цепи_%02d" % i, p, jn)
    for k, ax in enumerate(("LOC_X", "LOC_Y", "LOC_Z")):
        fc = cu.driver_add("splines[0].points[%d].co" % i, k)
        d = fc.driver; d.type = "SCRIPTED"; d.expression = "v"
        v = d.variables.new(); v.name = "v"; v.type = "TRANSFORMS"
        v.targets[0].id = e; v.targets[0].transform_type = ax; v.targets[0].transform_space = "WORLD_SPACE"
axis.hide_render = True
axis.display_type = "WIRE"
# звено + Array(FIT_CURVE) + Curve
link = imp(H + "ee_chain_link_18x37.stl", "Цепь_18x37", (0.12, 0.12, 0.14, 1), g)
link.parent = None; link.matrix_parent_inverse = Matrix.Identity(4); link.matrix_basis = Matrix.Identity(4)
arr = link.modifiers.new("звенья", "ARRAY"); arr.fit_type = "FIT_CURVE"; arr.curve = axis
arr.use_relative_offset = True; arr.relative_offset_displace = (CH["P"] / CH["LEN"], 0, 0)
cm = link.modifiers.new("изгиб", "CURVE"); cm.object = axis; cm.deform_axis = "POS_X"

# переходник сборщик → цепь, на кольце держателя
ad = imp(P + "ee_chain_adapter_round_to_chain.stl", "Переход_гофра_цепь", (0.15, 0.55, 0.50, 1), g)
ad.matrix_basis = frame(Vector((cx, 0.0, -26.0)), (0, 0, -1), ng)
# короткая гофра Ø9 от сборщика к переходнику
sleeve = [(PR["COLL"][0], 0.0, -6.0), ((PR["COLL"][0] + cx) / 2.0, 0.0, -14.0), (cx, 0.0, -22.0)]
cs = bpy.data.curves.new("Гофра_Ø9", "CURVE"); cs.dimensions = "3D"; cs.bevel_depth = PR["SLEEVE_D"] / 2; cs.bevel_resolution = 4; cs.use_fill_caps = True
ss = cs.splines.new("NURBS"); ss.points.add(len(sleeve) - 1); ss.order_u = 4; ss.use_endpoint_u = True
for p_, bp in zip(sleeve, ss.points): bp.co = (p_[0], p_[1], p_[2], 1.0)
so = bpy.data.objects.new("Гофра_Ø9", cs); col.objects.link(so); so.parent = g; so.matrix_parent_inverse = Matrix.Identity(4)
so.data.materials.append(mat("EE_Гофра", (0.06, 0.06, 0.07, 1))); so.color = (0.06, 0.06, 0.07, 1)
# хомуты на звеньях
for i, (loc_, nor_, obj_) in enumerate(stations):
    jn = joint_of(obj_)
    nxt = stations[i + 1][0] if i + 1 < len(stations) else base_loc
    t = nxt - loc_
    o = imp(P + "ee_chain_clamp.stl", "Хомут_%02d" % (i + 1), teal, bpy.data.objects[jn.name])
    o.parent = jn; o.matrix_parent_inverse = W(jn).inverted(); o.matrix_basis = frame(loc_, t, nor_)
    o["joint"] = jn.name
# переход в основание
ea = imp(P + "ee_chain_adapter_round_to_chain.stl", "Переход_цепь_основание", teal, bpy.data.objects[joint_of(base_obj).name])
bn = base_nor.normalized(); zl = Vector((1, 0, 0)) if abs(bn.x) < 0.9 else Vector((0, 1, 0))
ea.parent = joint_of(base_obj); ea.matrix_parent_inverse = W(joint_of(base_obj)).inverted()
ea.matrix_basis = frame(base_loc + bn * 15.0, bn, zl)
json.dump(dict(clamps=len(stations), points=len(final), chain_len_mm=sum((final[i + 1][0] - final[i][0]).length for i in range(len(final) - 1)),
               chain="18x37 (предположение: 46×27 снаружи, шаг 30)"), open("G:/GEC/PAROL/3D/CAD/cable_route.json", "w"), indent=1)

# --- вернуть управление ---
if c.animation_data: c.animation_data.action = act
for k, v in saved.items(): c[k] = v
c.update_tag(); sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("CABLES_ADDED")
