# Добавляет в PAROL6_assembly.blend концевой узел: серво-захват + ESP32-CAM + VL53L1X. Можно запускать повторно (старая версия удаляется).
# blender -b PAROL6_assembly.blend --python add_end_effector.py
import bpy, math, sys
from mathutils import Matrix, Vector

BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
CTRL = "УПРАВЛЕНИЕ_суставами"
PROP = "Захват_раскрытие"       # 0 = закрыт, 100 = полностью открыт
TRAVEL = 14.7                    # ход каждой губки при 100 %
R_PITCH = 6.0
import json
PR = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))
CAM_C = Vector(PR["CAM_C"]); CAM_TILT = math.radians(PR["CAM_TILT"])
LS = PR["LASER"]
WALL_BOLTS = [tuple(h) for h in PR["WALL_BOLTS"]]
SERVO_TAB_HOLES = [(-5.5 - 13.9, 0.0), (-5.5 + 13.9, 0.0)]
TAB_TOP_Z = 5.0 + 16.0 + 2.5
COLS = "Концевой узел J6 (серво-захват, камера, лазер)"
COL_OLD = "Старый пневмозахват (заменён)"
G_NAME = "Концевой_узел_G"

sc = bpy.context.scene
bpy.context.view_layer.update()

# --- удалить предыдущую версию ---
for c in list(bpy.data.collections):
    if c.name in (COLS, COL_OLD):
        for o in list(c.objects):
            if o.name.startswith(("ee_", "Губка", "Накладка", "Шестерня", G_NAME, "Поле_", "Луч_", "Палец_", "Пружина_", "Упор_", "Винт_регулировки")):
                bpy.data.objects.remove(o, do_unlink=True)
for o in list(bpy.data.objects):
    if o.name.startswith(("ee_", "Губка_", "Накладка_", "Шестерня_захвата", G_NAME, "Поле_зрения", "Луч_лазера", "Палец_", "Пружина_", "Упор_", "Винт_регулировки")):
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name == COLS and not c.objects:
        bpy.data.collections.remove(c)

col = bpy.data.collections.get(COLS) or bpy.data.collections.new(COLS)
if COLS not in sc.collection.children.keys():
    sc.collection.children.link(col)

def mat(name, rgba, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgba
    m.diffuse_color = rgba
    return m

def imp(path, name, rgba, parent, collection=col):
    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]
    o.name = name
    for c in list(o.users_collection):
        c.objects.unlink(o)
    collection.objects.link(o)
    o.parent = parent
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.data.materials.append(mat("EE_" + name, rgba))
    o.color = rgba
    o["model_file"] = path.replace("\\", "/").split("/")[-1]
    return o

# --- система G: центр посадочной плоскости держателя, Z от робота, поворот 180° вокруг X относительно J6 ---
j6 = bpy.data.objects["J_L6"]
g = bpy.data.objects.new(G_NAME, None)
g.empty_display_type = "ARROWS"; g.empty_display_size = 30
col.objects.link(g)
g.parent = j6
g.matrix_parent_inverse = Matrix.Identity(4)
g.matrix_basis = Matrix.Translation((0, 0, -74.5)) @ Matrix.Rotation(math.pi, 4, "X")
bpy.context.view_layer.update()

teal = (0.10, 0.62, 0.58, 1); cyan = (0.15, 0.75, 0.95, 1); white = (0.92, 0.92, 0.9, 1); black = (0.08, 0.08, 0.09, 1)
steel = (0.30, 0.30, 0.35, 1)
base = imp(P + "ee_base_plate_servo_camera_mount.stl", "ee_Плита_лоток_камеры", teal, g)
ja = imp(P + "ee_jaw_A_carrier.stl", "Губка_А", cyan, g)
fa = imp(P + "ee_finger_A_floating.stl", "Палец_А_плавающий", (0.35, 0.85, 1.0, 1), ja)
sp = imp(H + "ee_spring_A.stl", "Пружина_пальца_А", (0.85, 0.85, 0.2, 1), ja)
seat = imp(P + "ee_spring_seat.stl", "Упор_пружины", white, ja)
grub = imp(H + "ee_grub_M3x8.stl", "Винт_регулировки_пружины", steel, ja)
jb = imp(P + "ee_jaw_B.stl", "Губка_Б", cyan, g)
pin = imp(P + "ee_pinion_m1_z12.stl", "Шестерня_захвата", white, g)
pa = imp(P + "ee_pad_A.stl", "Накладка_А", black, fa)
pb = imp(P + "ee_pad_B.stl", "Накладка_Б", black, jb)
servo = imp(H + "ee_servo_MG90_feedback.stl", "ee_Серво_MG90", (0.12, 0.25, 0.70, 1), g)
cam = imp(H + "ee_esp32cam_OV2640.stl", "ee_ESP32-CAM", (0.05, 0.20, 0.12, 1), g)
las = imp(H + "ee_vl53l0x_GY530_module.stl", "ee_VL53L0X_GY530", (0.50, 0.10, 0.55, 1), g)
wclamp = imp(P + "ee_wire_clamp.stl", "ee_Скоба_проводов_лазера", (0.10, 0.62, 0.58, 1), g)
# винты
for o_ in (pa, pb):
    o_["материал"] = "TPU 95A (гибкий)"
for (parent_, sx_, sy_, rot_) in ((fa, 1.0, 2.0, -math.pi / 2), (jb, -1.0, -2.0, math.pi / 2)):
    for k_, zz_ in enumerate((PR["PAD_Z"][0] + 5.0, PR["PAD_Z"][1] - 5.0)):
        s_ = imp(H + "ee_screw_M2x4.stl", "ee_Винт_M2x4_накладка_%s_%d" % ("А" if parent_ is fa else "Б", k_ + 1), steel, parent_)
        s_.matrix_basis = Matrix.Translation((sx_, sy_, zz_)) @ Matrix.Rotation(rot_, 4, "Y")
clamp = imp(P + "ee_wall_clamp_inner.stl", "ee_Планка_стенки_внутр", (0.15, 0.55, 0.50, 1), g)
Y_HEAD = PR["WALL_Y"][1] + 0.1 + PR["TAB_T"] - 3.3        # низ головки в углублении лапы
for i, (x, z) in enumerate(WALL_BOLTS):
    s = imp(H + "ee_screw_M4x12.stl", "ee_Винт_M4x12_стенка_%d" % (i + 1), steel, g)
    s.matrix_basis = Matrix.Translation((x, Y_HEAD, z)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    n_ = imp(H + "ee_nut_M4.stl", "ee_Гайка_M4_%d" % (i + 1), (0.7, 0.7, 0.72, 1), g)
    n_.matrix_basis = Matrix.Translation((x, PR["WALL_Y"][0] - 6.0 + 0.2, z)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
for i, (x, y) in enumerate(SERVO_TAB_HOLES):
    s = imp(H + "ee_screw_M2x8.stl", "ee_Винт_M2x8_серво_%d" % (i + 1), steel, g)
    s.location = (x, y, TAB_TOP_Z)
for i, (sx, sy) in enumerate(LS["screws"]):
    s = imp(H + "screw_M3x6.stl", "ee_Винт_M3x6_лазер_%d" % (i + 1), steel, g)
    s.location = (sx, sy, LS["board_top"])
for i, fx in enumerate(LS["clamp_feet"]):
    s = imp(H + "screw_M2x10.stl", "ee_Винт_M2x10_скоба_%d" % (i + 1), steel, g)
    s.location = (fx, LS["clamp_y"], 37.5)

# шестерня: шайба и винт M2×6 на вал серво
wsh = imp(H + "ee_washer_M2_d6.stl", "ee_Шайба_шестерни", (0.8, 0.8, 0.82, 1), pin); wsh.location = (0, 0, 35.0)
scp = imp(H + "ee_screw_M2x6.stl", "ee_Винт_M2x6_шестерня", steel, pin); scp.location = (0, 0, 35.5)

# --- вспомогательные фигуры: поле зрения камеры и луч лазера ---
def wire_mesh(name, verts, faces, rgba):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = g; o.matrix_parent_inverse = Matrix.Identity(4)
    o.display_type = "WIRE"; o.hide_render = True
    wf = o.modifiers.new("рёбра", "WIREFRAME"); wf.thickness = 0.7; wf.use_replace = True; wf.show_viewport = False; wf.show_render = False
    o.data.materials.append(mat("EE_" + name, rgba)); o.color = rgba
    return o

Rt = Matrix.Rotation(CAM_TILT, 3, "X")
w_dir = Rt @ Vector((0, 0, 1)); u_dir = Vector((1, 0, 0)); v_dir = Rt @ Vector((0, 1, 0))
apex = CAM_C + w_dir * 8.8
Lf = 160.0; hw = Lf * math.tan(math.radians(26.0)); hh = Lf * math.tan(math.radians(20.0))
ctr = apex + w_dir * Lf
cs = [ctr + u_dir * sx * hw + v_dir * sy * hh for sx in (-1, 1) for sy in (-1, 1)]
fov = wire_mesh("Поле_зрения_камеры", [apex] + [cs[0], cs[1], cs[3], cs[2]], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (1, 2, 3, 4)], (0.1, 0.5, 1.0, 1))
las_apex = Vector(LS["apex"])
Ll = 200.0; rr = Ll * math.tan(math.radians(12.5))    # VL53L0X: поле около 25°
ring = [las_apex + Vector((rr * math.cos(a), rr * math.sin(a), Ll)) for a in [2 * math.pi * k / 24 for k in range(24)]]
faces = [(0, 1 + k, 1 + (k + 1) % 24) for k in range(24)]
beam = wire_mesh("Луч_лазера_VL53L0X", [las_apex] + ring, faces, (1.0, 0.1, 0.1, 1))

# --- управление раскрытием ---
c = bpy.data.objects[CTRL]
c[PROP] = 60.0
try:
    c.id_properties_ui(PROP).update(min=0.0, max=100.0, soft_min=0.0, soft_max=100.0, description="0 = закрыт, 100 = полностью открыт")
except Exception as e:
    print("ui", e)

def driver(obj, path, index, expr):
    fc = obj.driver_add(path, index)
    d = fc.driver; d.type = "SCRIPTED"; d.expression = expr
    v = d.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"
    v.targets[0].id = c; v.targets[0].data_path = '["%s"]' % PROP
driver(ja, "location", 0, "%.6f*v" % (TRAVEL / 100.0))
driver(jb, "location", 0, "%.6f*v" % (-TRAVEL / 100.0))
PROP2 = "Прогиб_пальца"
c[PROP2] = 0.0
try:
    c.id_properties_ui(PROP2).update(min=0.0, max=PR["DEFL_MAX"], soft_min=0.0, soft_max=PR["DEFL_MAX"], description="Сжатие пружины подпружиненного пальца, мм")
except Exception as e:
    print("ui", e)
def driver2(obj, path, index, expr):
    fc = obj.driver_add(path, index)
    d = fc.driver; d.type = "SCRIPTED"; d.expression = expr
    v = d.variables.new(); v.name = "d"; v.type = "SINGLE_PROP"
    v.targets[0].id = c; v.targets[0].data_path = '["%s"]' % PROP2
driver2(fa, "location", 0, "d")
# пружина: начало в упоре, масштаб по X
sp.data.transform(Matrix.Translation((-PR["SP_SEAT0"], 0, 0))); sp.location = (PR["SP_SEAT0"], 0, 0)
Ls = PR["SP_SEAT0"] - PR["SHOULDER_BACK"]
driver2(sp, "scale", 0, "(%.3f-d)/%.3f" % (Ls, Ls))
driver(pin, "rotation_euler", 2, "%.6f*v" % (-(TRAVEL / R_PITCH) / 100.0))

# --- заменённые детали пневмозахвата прячем ---
old = bpy.data.collections.get(COL_OLD) or bpy.data.collections.new(COL_OLD)
if COL_OLD not in sc.collection.children.keys():
    sc.collection.children.link(old)
for nm in ("Gripper_ARMS", "vacuum_gripper_holder"):
    o = bpy.data.objects.get(nm)
    if o:
        for cc in list(o.users_collection):
            cc.objects.unlink(o)
        old.objects.link(o)
old.hide_viewport = True; old.hide_render = True

bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("END_EFFECTOR_ADDED")
