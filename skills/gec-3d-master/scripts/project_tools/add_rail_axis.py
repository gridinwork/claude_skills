# Рельсовая ось J0: два вала Ø12 с подшипниками LM12LUU, ШВП 1605, мотор NEMA17, печатные плиты и блоки. Робот (base_link) на каретке, ползунок J0 (мм) двигает по X и крутит винт.
# blender -b PAROL6_assembly.blend --python add_rail_axis.py   (можно повторно; после gen_rail_axis.py)
import bpy, json, math
from mathutils import Matrix, Vector
BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/11_Рельсовая_ось_J0/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
PR = json.load(open("G:/GEC/PAROL/3D/CAD/rail_axis_params.json"))
COLN = "Рельсовая ось J0 (1 м)"; CAR = "Рельс_каретка_J0"; CTRL = "УПРАВЛЕНИЕ_суставами"
TMIN, TMAX = PR["TRAVEL"]
AX = PR["AX_Z"]; SHY = PR["SH_Y"]; PLT = PR["PL_T"]
sc = bpy.context.scene

for o in list(bpy.data.objects):
    if o.name.startswith(("rail_", "RL_", CAR, "Подставка_", "Рельс_Болт_", "Рельс_Гайка_", "Двигатель_рельса")):
        bpy.data.objects.remove(o, do_unlink=True)
old = bpy.data.collections.get(COLN)
if old: bpy.data.collections.remove(old)
col = bpy.data.collections.new(COLN); sc.collection.children.link(col)

def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba; m.diffuse_color = rgba
    return m
def imp(path, name, rgba, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]; o.name = name
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
    o.data.materials.append(mat("RL_" + name.split("_")[0], rgba)); o.color = rgba
    o["model_file"] = path.replace("\\", "/").split("/")[-1]
    if parent: o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4)
    o.rotation_euler = rot; o.location = loc
    return o

car = bpy.data.objects.new(CAR, None); car.empty_display_type = "ARROWS"; car.empty_display_size = 60; col.objects.link(car)
c = bpy.data.objects[CTRL]
c["J0"] = 0.0
bpy.context.view_layer.update()
try: c.id_properties_ui("J0").update(min=TMIN, max=TMAX, soft_min=TMIN, soft_max=TMAX, description="Ход робота по рельсу, мм (0 = исходное положение)")
except Exception as e: print("ui", e)
def driver(obj, path, idx, expr):
    fc = obj.driver_add(path, idx); d = fc.driver; d.type = "SCRIPTED"; d.expression = expr
    v = d.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"; v.targets[0].id = c; v.targets[0].data_path = '["J0"]'
driver(car, "location", 0, "v")

silver = (0.72, 0.74, 0.78, 1); dark = (0.12, 0.12, 0.14, 1); steel = (0.3, 0.3, 0.35, 1); nutc = (0.7, 0.7, 0.72, 1)
orange = (0.95, 0.55, 0.1, 1); yellow = (0.95, 0.75, 0.2, 1); teal = (0.1, 0.62, 0.58, 1)
R = math.radians
SK = PR["SH_L"] / 2 - PR["SK_T"] / 2          # центр опоры SK12 по |x|
BKC = PR["BKX"] + 12.5                          # центр BK10/BF10 по |x|
# --- неподвижное ---
imp(H + "rail_base_board.stl", "rail_основа", (0.62, 0.52, 0.38, 1))
for i, sy in enumerate((-SHY, SHY)):
    imp(H + "rail_shaft_d12_L1000.stl", "rail_вал_%d" % (i + 1), silver, loc=(0, sy, AX))
    for j, sx in enumerate((-SK, SK)):
        imp(H + "rail_support_SK12.stl", "rail_опора_SK12_%d_%d" % (i + 1, j + 1), (0.2, 0.3, 0.55, 1), loc=(sx, sy, AX))
screw = imp(H + "rail_ballscrew_SFU1605.stl", "rail_ШВП_1605", (0.55, 0.57, 0.6, 1), loc=(0, 0, AX))
driver(screw, "rotation_euler", 0, "v/%.3f*6.283185" % PR["SC_PITCH"])
imp(H + "rail_support_BK10_BF10.stl", "rail_опора_BF10", (0.2, 0.3, 0.55, 1), loc=(-BKC, 0, AX))
imp(H + "rail_support_BK10_BF10.stl", "rail_опора_BK10", (0.2, 0.3, 0.55, 1), loc=(BKC, 0, AX))
imp(H + "rail_coupler_14x10.stl", "rail_муфта_14x10", (0.65, 0.65, 0.7, 1), loc=(PR["COUP_X0"], 0, AX))
XF = PR["GB_XF"]
def gbw(x, y, z): return (XF - z, y, AX + x)      # точка из системы редуктора (z вдоль вала, к -X) в мир
RY = (0, R(-90), 0)
gb = imp(H + "gearbox_PLE60_NEMA23.stl", "rail_редуктор_PLE60", (0.55, 0.57, 0.6, 1), loc=(XF, 0, AX), rot=RY)
gb["hardware_model"] = "gearbox_PLE60_NEMA23"
mot = imp(H + "motor_NEMA23_L56.stl", "Двигатель_рельса_NEMA23", dark, loc=gbw(0, 0, -PR["GB_L"]), rot=RY)
mot["hardware_model"] = "motor_NEMA23_L56"
imp(P + "rail_motor_bracket.stl", "rail_кронштейн_редуктора", orange)
for k, (hx, hy) in enumerate(PR["GB_HOLES"]):
    imp(H + "screw_M5x20.stl", "Рельс_Болт_M5_редуктор_%d" % (k + 1), steel, loc=gbw(hx, hy, 8.0), rot=RY)
for k, (hx, hy) in enumerate(PR["MOT_HOLES"]):
    imp(H + "screw_M5x16.stl", "Рельс_Болт_M5_мотор_%d" % (k + 1), steel, loc=gbw(hx, hy, -60.0), rot=RY)
for k, (hx, hy) in enumerate(PR["MBR_FOOT_HOLES"]):
    imp(H + "screw_M5x20.stl", "Рельс_Болт_M5_кронштейн_пол_%d" % (k + 1), steel, loc=(hx, hy, PR["TABLE_Z"] + 8.0))
# --- каретка (едет с роботом) ---
imp(P + "rail_plate_A_robot_base.stl", "rail_плита_А_под_основание", orange, car)
imp(P + "rail_plate_B_electronics.stl", "rail_плита_Б_под_электронику", yellow, car)
imp(P + "rail_nut_bracket.stl", "rail_кронштейн_гайки", teal, car)
imp(H + "rail_ballnut_SFU1605.stl", "rail_гайка_ШВП", (0.75, 0.7, 0.3, 1), car, loc=(PR["NUT_X0"], 0, AX))
for i, bx in enumerate(PR["BLK_X"]):
    for j, sy in enumerate((-SHY, SHY)):
        imp(P + "rail_bearing_block.stl", "rail_блок_подшипника_%d_%d" % (i + 1, j + 1), teal, car, loc=(bx, sy, AX))
        imp(H + "rail_linear_bearing_LM12LUU.stl", "rail_подшипник_LM12LUU_%d_%d" % (i + 1, j + 1), (0.6, 0.62, 0.66, 1), car, loc=(bx, sy, AX))
        for k, (hx, hy) in enumerate(PR["BLK_HOLES"]):
            imp(H + "screw_M4x20.stl", "Рельс_Болт_M4_блок_%d_%d_%d" % (i + 1, j + 1, k + 1), steel, car, loc=(bx + hx, sy + hy, -4.2))
for k, (x, y) in enumerate(PR["BR_TAB_HOLES"]):
    imp(H + "screw_M4x16.stl", "Рельс_Болт_M4_кронштейн_гайки_%d" % (k + 1), steel, car, loc=(x, y, -PLT - 8.0), rot=(math.pi, 0, 0))
for k in range(4):
    a = R(45 + 90 * k); cy, cz = PR["NUT_PCD"] / 2 * math.cos(a), AX + PR["NUT_PCD"] / 2 * math.sin(a)
    imp(H + "screw_M5x25.stl", "Рельс_Болт_M5_гайка_ШВП_%d" % (k + 1), steel, car, loc=(PR["NUT_X0"] + 10.0, cy, cz), rot=(0, R(90), 0))
    imp(H + "rail_nut_M5.stl", "Рельс_Гайка_M5_гайка_ШВП_%d" % (k + 1), nutc, car, loc=(PR["BR_X0"], cy, cz), rot=(0, R(90), 0))
for i, (x, y) in enumerate(PR["SEAM_BOLTS"]):
    imp(H + "screw_M4x12.stl", "Рельс_Болт_M4_стык_%d" % (i + 1), steel, car, loc=(x, y, -4.0))
    imp(H + "ee_nut_M4.stl", "Рельс_Гайка_M4_стык_%d" % (i + 1), nutc, car, loc=(x, y, -PLT + 0.1))

# робот садится на плиту: убрать прежние винты на отверстиях основания и поставить M5×16
for o in list(bpy.data.objects):
    if o.name.startswith("Болт_") and o.parent:
        t = o.matrix_world.translation
        if abs(abs(t.y) - 52.5) < 1.0 and min(abs(t.x - x) for x in (-40, 0, 40)) < 1.0 and -1 < t.z < 12:
            bpy.data.objects.remove(o, do_unlink=True)
for i, (x, y) in enumerate(PR["BASE_HOLES"]):
    imp(H + "screw_M5x16.stl", "Рельс_Болт_M5_основание_%d" % (i + 1), steel, car, loc=(x, y, 9.3))

bl = bpy.data.objects["base_link"]
bl.parent = None; bl.matrix_parent_inverse = Matrix.Identity(4); bl.location = (0, 0, 0); bl.rotation_euler = (0, 0, 0)
bl.parent = car; bl.matrix_parent_inverse = Matrix.Identity(4)
bpy.context.view_layer.update()
tcp = bpy.data.objects.get("TCP_захвата"); g = bpy.data.objects.get("Концевой_узел_G")
if tcp and g:
    tcp.parent = g; tcp.matrix_parent_inverse = Matrix.Identity(4); tcp.location = (0.0, 0.0, sum(json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))["PAD_Z"]) / 2.0)
tz = PR["TABLE_Z"]
tb = bpy.data.objects.get("Стол")
if tb:
    if "rail_sx0" not in tb: tb["rail_sx0"] = tb.scale.x; tb["rail_x0"] = tb.location.x
    tb.location.z = tz - 1.0; tb.scale.x = tb["rail_sx0"] * 1.4; tb.location.x = tb["rail_x0"] + 60.0
gm = mat("RL_подставка", (0.55, 0.55, 0.58, 1))
for nm, (x0, x1, y0, y1) in (("Подставка_A", (330.0, 390.0, -30.0, 30.0)), ("Подставка_B", (-30.0, 30.0, -390.0, -330.0))):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.active_object; o.name = nm
    for cc in list(o.users_collection): cc.objects.unlink(o)
    col.objects.link(o)
    o.scale = (x1 - x0, y1 - y0, -tz - 1.0); o.location = ((x0 + x1) / 2, (y0 + y1) / 2, tz / 2 - 0.5)
    o.data.materials.append(gm); o.color = (0.55, 0.55, 0.58, 1)
c.update_tag(); sc.frame_set(1); bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("RAIL_ADDED")
