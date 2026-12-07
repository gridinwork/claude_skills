# Рендер картинок и данных для инструкции по сборке: для каждой оси (1…6) общий вид, разнесённый вид и миниатюры всех деталей.
# Пластик для 3D-печати рисуется ОДНИМ цветом (оранжевый), покупные детали синевато-серым, прочее серым.
# blender -b PAROL6_assembly.blend --python render_manual.py   -> G:/GEC/PAROL/3D/manual_render/*.png и manual_data.json
import bpy, json, math, os, sys
from mathutils import Vector, Matrix
OUT = "G:/GEC/PAROL/3D/manual_render"
os.makedirs(OUT + "/parts", exist_ok=True)
EE_CAT = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_catalog.json", encoding="utf-8"))
EE_PRINTED = set(x["name"] for x in EE_CAT if x.get("printed"))
ORANGE = (0.95, 0.50, 0.08, 1); HW = (0.38, 0.52, 0.72, 1); GHOST = (0.84, 0.84, 0.87, 1)
sc = bpy.context.scene

c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6", "J0", "Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 100.0
for o in bpy.data.objects:
    if o.animation_data and o.name != "УПРАВЛЕНИЕ_суставами" and not o.animation_data.drivers: o.animation_data_clear()
HIDE_COL = ("Детали_STL (не размещены)", "Каркас_URDF", "Метки_отверстий", "Обход поля (анимация)", "Рабочее поле стола (рельс)", "Старый пневмозахват (заменён)", "Стол с тисками (поворотный)", "Смена инструмента (ER11)", "Рельсовая ось J0")
for col in bpy.data.collections:
    if col.name.startswith(HIDE_COL): col.hide_viewport = True; col.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("Подпись", "Поле_зрения", "Луч_лазера", "Траектория", "Объект", "Место_", "Граница_", "Круг_", "Предел_", "Рабочее_поле", "Дуга_", "Размер_", "Рабочий_объём", "Контур_слоя", "Поле_стола", "Рамка_стола", "hole_", "URDF_", "Стол")):
        o.hide_viewport = True; o.hide_render = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

ORDER = ["Концевой_узел_G", "J_L6", "J_L5", "J_L4", "J_L3", "J_L2", "J_L1", "base_link"]
AXIS = {"Концевой_узел_G": 6, "J_L6": 6, "J_L5": 5, "J_L4": 4, "J_L3": 3, "J_L2": 2, "J_L1": 1, "base_link": 1}
def axis_of(o):
    p = o.parent
    while p:
        if p.name in AXIS: return AXIS[p.name]
        if p.name.startswith(("СТОЛ_", "Рельс_каретка")) and p.name != "base_link": return None
        p = p.parent
    return None
def key_of(o):
    if "source_file" in o: return os.path.splitext(os.path.basename(o["source_file"]))[0], True
    mf = o.get("model_file")
    if mf:
        k = os.path.splitext(mf)[0]; return k, (k in EE_PRINTED)
    hm = o.get("hardware_model")
    if hm: return hm, False
    return o.name, False
parts = []
for o in bpy.data.objects:
    if o.type != "MESH" or o.hide_viewport or o.hide_render or not o.visible_get(): continue
    a = axis_of(o)
    if a is None: continue
    k, pr = key_of(o)
    parts.append(dict(obj=o, axis=a, key=k, printed=pr))
print("PARTS", len(parts))
def bb(o):
    ev = o.evaluated_get(dg); M = ev.matrix_world
    pts = [M @ Vector(v) for v in ev.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx
BB = {id(p["obj"]): bb(p["obj"]) for p in parts}

# --- рендер ---
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True; sh.show_xray = False
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects.get("Camera"); cam.parent = None; cam.animation_data_clear(); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 10; cam.data.clip_end = 20000
def view(center, extent, az=-35.0, el=24.0, res=(1100, 800)):
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)), -math.cos(math.radians(el)) * math.cos(math.radians(az)), math.sin(math.radians(el))))
    cam.location = center + d * 4000; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = extent; sc.render.resolution_x, sc.render.resolution_y = res
def shot(path): sc.render.filepath = path; bpy.ops.render.render(write_still=True)
allobjs = [p["obj"] for p in parts]
extra = [o for o in bpy.data.objects if o.type in ("CURVE", "FONT", "MESH") and not o.hide_render and id(o) not in set(id(x) for x in allobjs)]
for o in extra: o.hide_render = True
def show_only(objs):
    s = set(id(o) for o in objs)
    for o in allobjs: o.hide_render = id(o) not in s
def set_color(p, mode):
    p["obj"].color = ORANGE if p["printed"] else HW
    if mode == "ghost": p["obj"].color = GHOST
def extent_center(ps, pad=1.25, minext=40.0):
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for p in ps:
        a, b = BB[id(p["obj"])]
        mn = Vector((min(mn.x, a.x), min(mn.y, a.y), min(mn.z, a.z))); mx = Vector((max(mx.x, b.x), max(mx.y, b.y), max(mx.z, b.z)))
    ext = max((mx - mn).length, minext) * pad
    return (mn + mx) / 2, ext

data = dict(axes={}, parts={})
# 1. общий вид и карта осей
for p in parts: set_color(p, "own")
show_only(allobjs)
ctr, ext = extent_center(parts, 1.1)
view(ctr, ext, res=(1400, 1000)); shot(OUT + "/overview.png")
AX_COL = {1: (0.35, 0.55, 0.85, 1), 2: (0.95, 0.60, 0.20, 1), 3: (0.35, 0.75, 0.40, 1), 4: (0.85, 0.35, 0.35, 1), 5: (0.65, 0.45, 0.80, 1), 6: (0.90, 0.80, 0.25, 1)}
for p in parts: p["obj"].color = AX_COL[p["axis"]]
shot(OUT + "/axis_map.png")
for p in parts: set_color(p, "own")

# 2. по осям
for ax in range(1, 7):
    mine = [p for p in parts if p["axis"] == ax]
    upto = [p for p in parts if p["axis"] <= ax]
    for p in parts: p["obj"].color = (ORANGE if p["printed"] else HW) if p["axis"] == ax else GHOST
    show_only([p["obj"] for p in upto])
    ctr, ext = extent_center(mine, 1.9, 120.0)
    view(ctr, ext); shot(OUT + "/axis%d_assembled.png" % ax)
    # разнесённый вид
    for p in mine: set_color(p, "own")
    show_only([p["obj"] for p in mine])
    cent = {id(p["obj"]): sum(BB[id(p["obj"])], Vector()) / 2 for p in mine}
    ctr0 = sum(cent.values(), Vector()) / max(1, len(cent))
    saved = {}
    for i, p in enumerate(mine):
        o = p["obj"]; saved[id(o)] = o.location.copy()
        v = cent[id(o)] - ctr0
        if v.length < 15: v = Vector((math.cos(i * 2.4), math.sin(i * 2.4), 0.6)).normalized() * 15
        dw = v * 1.0 + v.normalized() * 12.0
        M = (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3().inverted()
        o.location = o.location + M @ dw
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    BBX = {id(p["obj"]): bb(p["obj"]) for p in mine}
    mn = Vector((min(BBX[k][0].x for k in BBX), min(BBX[k][0].y for k in BBX), min(BBX[k][0].z for k in BBX))); mx = Vector((max(BBX[k][1].x for k in BBX), max(BBX[k][1].y for k in BBX), max(BBX[k][1].z for k in BBX)))
    d_ = mx - mn; view((mn + mx) / 2, max(d_.x, d_.y, d_.z, 100.0) * 1.0); shot(OUT + "/axis%d_exploded.png" % ax)
    for p in mine: p["obj"].location = saved[id(p["obj"])]
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    data["axes"][ax] = dict(assembled="axis%d_assembled.png" % ax, exploded="axis%d_exploded.png" % ax)

# 2b. цветной крепёж: каждый типоразмер своим цветом (винты увеличены в 2,5 раза, чтобы были заметны)
sys.path.insert(0, "G:/GEC/PAROL/3D/tools")
import bolt_palette as BP
for p in parts: p["bolt"] = BP.norm(p["key"])
bolts_all = [p for p in parts if p["bolt"]]
data["bolts"] = {}
for p in bolts_all: data["bolts"].setdefault(p["bolt"], {}).setdefault(str(p["axis"]), 0); data["bolts"][p["bolt"]][str(p["axis"])] += 1
sh.show_xray = False
def bolt_shot(ax, name, az, el=24.0):
    mine = [p for p in parts if p["axis"] == ax]
    upto = [p for p in parts if p["axis"] <= ax]
    vis = []
    for p in upto:
        if p["bolt"]:
            if p["axis"] == ax: p["obj"].color = BP.rgba(p["bolt"]); vis.append(p)
        else:
            p["obj"].color = GHOST; vis.append(p)
    show_only([p["obj"] for p in vis])
    sc_save = {}
    for p in vis:
        if p["bolt"]: o = p["obj"]; sc_save[id(o)] = o.scale.copy(); o.scale = o.scale * 2.5
    bpy.context.view_layer.update()
    ctr, ext = extent_center(mine, 1.9, 120.0)
    view(ctr, ext, az=az, el=el); shot(OUT + "/" + name)
    for p in vis:
        if p["bolt"]: p["obj"].scale = sc_save[id(p["obj"])]
for ax in range(1, 7):
    bolt_shot(ax, "axis%d_bolts_a.png" % ax, -35.0); bolt_shot(ax, "axis%d_bolts_b.png" % ax, 145.0)
    data["axes"][ax]["bolts_a"] = "axis%d_bolts_a.png" % ax; data["axes"][ax]["bolts_b"] = "axis%d_bolts_b.png" % ax
sh.show_xray = False
for p in parts: set_color(p, "own")

# 3. миниатюры уникальных деталей (в собственных цветах: пластик оранжевый, покупное своим цветом из сцены)
uniq = {}
for p in parts:
    uniq.setdefault((p["key"], p["printed"]), p)
orig_col = {}
for (k, pr), p in uniq.items():
    o = p["obj"]
    fn = "parts/%s.png" % (("P_" if pr else "H_") + "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in k))
    o.color = ORANGE if pr else (0.55, 0.62, 0.74, 1)
    show_only([o]); a, b = BB[id(o)]
    view((a + b) / 2, max((b - a).length, 6.0) * 1.35, az=-40, el=28, res=(360, 360)); shot(OUT + "/" + fn)
    data["parts"]["%s|%d" % (k, pr)] = fn

# 3b. миниатюры печатных деталей, которых нет в сцене (из STL)
for key in ("ESTOP_TOP", "ESTOP_BOTTOM", "connectors_4_alu_profiles", "J2_cover", "J4_limiter"):
    path = None
    for dp, dn, fn in os.walk("G:/GEC/PAROL/3D/CAD/STL/printed_parts"):
        for f in fn:
            if f.lower() == key.lower() + ".stl": path = os.path.join(dp, f)
    if not path: continue
    show_only([])
    before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=path)
    o = [x for x in bpy.data.objects if x.name not in before][0]; o.color = ORANGE
    pts = [o.matrix_world @ Vector(v) for v in o.bound_box]
    a = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); b = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    o.location = o.location - (a + b) / 2
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(v) for v in o.bound_box]
    ext = max((max(p.x for p in pts) - min(p.x for p in pts)), (max(p.y for p in pts) - min(p.y for p in pts)), (max(p.z for p in pts) - min(p.z for p in pts)))
    view(Vector((0, 0, 0)), ext * 1.5, az=-40, el=28, res=(360, 360)); shot(OUT + "/parts/P_%s.png" % key)
    data["parts"]["%s|1" % key] = "parts/P_%s.png" % key
    bpy.data.objects.remove(o, do_unlink=True)
# 4. состав по осям + ближайшая печатная деталь для покупных
def dist(p, q):
    a1, b1 = BB[id(p["obj"])]; a2, b2 = BB[id(q["obj"])]
    d = Vector((max(a1.x - b2.x, a2.x - b1.x, 0), max(a1.y - b2.y, a2.y - b1.y, 0), max(a1.z - b2.z, a2.z - b1.z, 0)))
    return d.length
for ax in range(1, 7):
    mine = [p for p in parts if p["axis"] == ax]
    printed = [p for p in mine if p["printed"]]
    lst = {}
    for p in mine:
        e = lst.setdefault((p["key"], p["printed"]), dict(key=p["key"], printed=p["printed"], qty=0, names=[], near={}))
        e["qty"] += 1; e["names"].append(p["obj"].name)
        if not p["printed"] and printed and not p["key"].startswith(("screw_", "ee_screw_", "grub_", "ee_grub")):
            q = min(printed, key=lambda q: dist(p, q)); e["near"][q["key"]] = e["near"].get(q["key"], 0) + 1
    data["axes"][ax]["parts"] = list(lst.values())
json.dump(data, open(OUT + "/manual_data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("MANUAL_RENDER_OK")
