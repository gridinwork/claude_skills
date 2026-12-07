# Демонстрационная сцена интерфейса ТИ-64 (отдельный файл): сборка и разнесённый вид. blender -b --python build_interface_demo.py
import bpy, json, math
from mathutils import Matrix, Vector
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/13_Интерфейс_смены_насадок/"
H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
T = json.load(open("G:/GEC/PAROL/3D/CAD/tool_interface_params.json"))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m
def imp(path, name, rgba, loc=(0, 0, 0), rz=0.0):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]; o.name = name
    o.data.materials.append(mat("M_" + name, rgba)); o.color = rgba
    o.location = loc; o.rotation_euler = (0, 0, math.radians(rz))
    return o
def pol(r, a, z=0.0): return (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z)
steel = (0.7, 0.72, 0.78, 1); mg = (0.3, 0.3, 0.35, 1)
EX = 0.0   # разнос
def build(ex, dx):
    # мастер
    imp(P + "ti_master_base.stl", "мастер_база", (0.15, 0.45, 0.9, 1), (dx, 0, -ex * 2))
    for a in T["SPR_A"]: imp(H + "ti_spring_d6x10.stl", "пружина", steel, (dx + pol(T["R_SPR"], a)[0], pol(T["R_SPR"], a)[1], T["MB"][1] - 4.0 - ex * 1.2))
    x, y, _ = pol(T["HALL_R"], T["HALL_A"]); imp(H + "ti_hall_SS49E.stl", "датчик_Холла", (0.1, 0.1, 0.1, 1), (dx + x, y, T["MB"][1] - 3.0 - ex * 2))
    imp(P + "ti_master_float.stl", "мастер_плавающая", (0.15, 0.45, 0.9, 1), (dx, 0, -ex * 1.0))
    for a in T["BALL_A"]:
        bx, by, _ = pol(T["R_BALL"], a)
        for s in (-1, 1):
            ox = -math.sin(math.radians(a)) * s * T["PIN_DY"]; oy = math.cos(math.radians(a)) * s * T["PIN_DY"]
            imp(H + "ti_pin_d5.stl", "штифт", steel, (dx + bx + ox, by + oy, T["PIN_Z"] - ex * 1.0), a)
    for a in T["MAG_A"]: imp(H + "ti_magnet_10x4.stl", "магнит_М", mg, (dx + pol(T["R_MAG"], a)[0], pol(T["R_MAG"], a)[1], -4.0 - ex * 1.0))
    imp(H + "ti_pogo_block.stl", "pogo", (0.85, 0.7, 0.2, 1), (dx, 0, -ex * 1.0))
    # плита насадки
    imp(P + "ti_tool_plate.stl", "плита_насадки", (0.95, 0.5, 0.1, 1), (dx, 0, ex * 1.0))
    for a in T["BALL_A"]: imp(H + "ti_ball_d8.stl", "шар", steel, (dx + pol(T["R_BALL"], a)[0], pol(T["R_BALL"], a)[1], ex * 1.0))
    for a in T["MAG_A"]: imp(H + "ti_magnet_10x4.stl", "магнит_П", mg, (dx + pol(T["R_MAG"], a)[0], pol(T["R_MAG"], a)[1], ex * 1.0))
    imp(H + "ti_pad_board.stl", "площадки", (0.85, 0.7, 0.2, 1), (dx, 0, ex * 1.0))
build(0.0, -80.0); build(24.0, 80.0)
imp(P + "ti_dock_slot.stl", "стойка_паз", (0.8, 0.8, 0.82, 1), (-76.0, 0, 0), 0)
# рендер
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = 340; cam.data.clip_start = 10; cam.data.clip_end = 3000
for tag, az, el in (("a", 25, 30), ("b", 70, 8)):
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = Vector((0, 0, -30)) + d * 600; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/ti_demo_{tag}.png"; bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/tool_interface_demo.blend", compress=True)
print("DEMO_OK")
