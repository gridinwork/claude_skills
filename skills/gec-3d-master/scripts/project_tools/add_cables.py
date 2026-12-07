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
    o["model_file"] = path.replace("\\", "/").split("/")[-1]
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
imp(H + "ee_mb_power_module.stl", "ee_Плата_питания_ESP32-CAM-MB", (0.10, 0.25, 0.55, 1), g)
imp(H + "ee_microusb_plug.stl", "ee_Штекер_microUSB", (0.75, 0.75, 0.78, 1), g)
# сборщик кабелей убран 23.10.2026: на ухе плиты вытянутая бобышка под стяжку (в самой плите)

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

# Кабель-каналы (цепь, гофра, скобы) убраны 21.10.2026: провода заканчиваются на бобышке под стяжку на ухе плиты, трасса по манипулятору будет определена позже.

# --- вернуть управление ---
if c.animation_data: c.animation_data.action = act
for k, v in saved.items(): c[k] = v
c.update_tag(); sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("CABLES_ADDED")
