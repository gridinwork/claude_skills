# Анимация разборки PAROL6: каждая ось по очереди, начиная с самой дальней (захват -> J6 -> J5 -> J4 -> J3 -> J2 -> J1 -> основание).
# На каждом этапе детали разъезжаются в стороны на месте, камера держит их несколько секунд с подписью, затем набор уезжает в ряд справа от робота.
# blender -b PAROL6_assembly.blend --python make_disassembly.py   (сохраняет отдельный файл PAROL6_disassembly.blend, сборку не трогает)
import bpy, math, json, sys
from mathutils import Vector, Matrix

OUT = "G:/GEC/PAROL/3D/PAROL6_disassembly.blend"
LIST_OUT = "G:/GEC/PAROL/3D/Разборка_состав.md"
FPS = 24
STAGE_SEC = 7.0                       # секунд на одну ось
T = int(FPS * STAGE_SEC)
SPREAD = 1.9                          # во сколько раз разъезжаются детали внутри набора
LANE_Y, LANE_Z = 520.0, 120.0
sc = bpy.context.scene
sc.render.fps = FPS

# --- подготовка: нулевая поза, снять анимацию, спрятать лишнее ---
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1", "J2", "J3", "J4", "J5", "J6", "J0", "Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 100.0
for o in bpy.data.objects:
    if o.animation_data and o.name != "УПРАВЛЕНИЕ_суставами":
        if o.animation_data.action and not o.animation_data.drivers: o.animation_data_clear()
        elif o.animation_data.action: o.animation_data.action = None
bpy.context.view_layer.update()
HIDE_COL = ("Детали_STL (не размещены)", "Каркас_URDF", "Метки_отверстий", "Обход поля (анимация)", "Рабочее поле стола (рельс)", "Старый пневмозахват (заменён)", "Стол с тисками (поворотный)", "Смена инструмента (ER11)")
for col in bpy.data.collections:
    if col.name.startswith(HIDE_COL):
        col.hide_viewport = True; col.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("Подпись", "Поле_зрения", "Луч_лазера", "Траектория", "Объект", "Место_", "Граница_", "Круг_", "Предел_", "Рабочее_поле", "Дуга_", "Размер_", "Рабочий_объём", "Контур_слоя", "Поле_стола", "Рамка_стола", "hole_", "URDF_")):
        o.hide_viewport = True; o.hide_render = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

STAGES = [("Концевой_узел_G", "Захват: серво MG90, камера ESP32-CAM, дальномер, губки"), ("J_L6", "Ось J6: запястье и держатель захвата"), ("J_L5", "Ось J5"),
          ("J_L4", "Ось J4: предплечье"), ("J_L3", "Ось J3: локоть"), ("J_L2", "Ось J2: верхнее плечо"), ("J_L1", "Ось J1: башня"), ("base_link", "Основание и электроника")]
order = [s[0] for s in STAGES]
def stage_of(o):
    p = o.parent
    while p:
        if p.name in order: return order.index(p.name)
        if p.name.startswith(("СТОЛ_", "Рельс_каретка")) and p.name != "base_link": return None
        p = p.parent
    return None
groups = [[] for _ in STAGES]
for o in bpy.data.objects:
    if o.type != "MESH" or o.hide_viewport or o.hide_render: continue
    if not o.visible_get(): continue
    k = stage_of(o)
    if k is not None: groups[k].append(o)
def bbox_center(o):
    ev = o.evaluated_get(dg); M = ev.matrix_world
    pts = [M @ Vector(v) for v in ev.bound_box]
    return sum(pts, Vector()) / 8.0
print("STAGES", [(STAGES[i][0], len(g)) for i, g in enumerate(groups)])

# --- геометрия разъезда ---
info = []
cursor = 700.0
for k, g in enumerate(groups):
    cent = [bbox_center(o) for o in g]
    ctr = sum(cent, Vector()) / max(1, len(cent))
    disp = []
    for i, p in enumerate(cent):
        v = p - ctr
        if v.length < 15.0:
            v = Vector((math.cos(i * 2.4), math.sin(i * 2.4), 0.6 + 0.4 * math.sin(i))).normalized() * 15.0
        disp.append(v * (SPREAD - 1.0) + v.normalized() * 8.0)
    rad = max([(cent[i] - ctr + disp[i]).length for i in range(len(g))] + [60.0]) + 30.0
    lane = Vector((cursor - rad, LANE_Y, LANE_Z)); cursor -= 2 * rad + 90.0
    info.append(dict(ctr=ctr, disp=disp, rad=rad, lane=lane))

# --- ключи деталей ---
F0 = [1 + k * T for k in range(len(STAGES))]
END = 1 + len(STAGES) * T
OUTRO = 150
LAST = END + OUTRO
ph = (int(T * 0.22), int(T * 0.64), int(T * 0.90))    # конец разъезда, начало отъезда, конец отъезда
def key_loc(o, f, loc, interp="BEZIER"):
    o.location = loc; o.keyframe_insert("location", frame=f)
for k, g in enumerate(groups):
    inf = info[k]; f0 = F0[k]
    park = inf["lane"] - inf["ctr"]
    for i, o in enumerate(g):
        base = o.location.copy()
        M = (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3()
        Mi = M.inverted()
        d_spread = Mi @ inf["disp"][i]
        d_all = Mi @ (inf["disp"][i] + park)
        o.location = base; o.keyframe_insert("location", frame=1)
        key_loc(o, f0, base)
        key_loc(o, f0 + ph[0], base + d_spread)
        key_loc(o, f0 + ph[1], base + d_spread)
        key_loc(o, f0 + ph[2], base + d_all)
        key_loc(o, LAST, base + d_all)
        o.location = base
    for o in g:
        if o.animation_data and o.animation_data.action:
            for fc in o.animation_data.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "BEZIER"

# --- камера и цель ---
tgt = bpy.data.objects.new("Разборка_цель", None); tgt.empty_display_type = "SPHERE"; tgt.empty_display_size = 20; bpy.context.collection.objects.link(tgt)
cam = bpy.data.objects.get("Camera") or bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
if cam.name not in bpy.context.scene.objects: bpy.context.collection.objects.link(cam)
cam.parent = tgt; cam.matrix_parent_inverse = Matrix.Identity(4); cam.animation_data_clear()
cam.data.type = "PERSP"; cam.data.lens = 35; cam.data.clip_start = 5; cam.data.clip_end = 30000
sc.camera = cam
AZ, EL = math.radians(-35.0), math.radians(24.0)
def cam_local(dist):
    d = Vector((math.cos(EL) * math.sin(AZ), -math.cos(EL) * math.cos(AZ), math.sin(EL)))
    return d * dist, (-d).to_track_quat("-Z", "Y").to_euler()
_, cam.rotation_euler = cam_local(100.0)
def key_cam(f, tpos, dist):
    tgt.location = tpos; tgt.keyframe_insert("location", frame=f)
    cam.location = cam_local(dist)[0]; cam.keyframe_insert("location", frame=f)
for k in range(len(STAGES)):
    inf = info[k]; f0 = F0[k]; dist = max(520.0, inf["rad"] * 3.0)
    ctr, lane = inf["ctr"], inf["lane"]
    key_cam(f0, ctr, dist); key_cam(f0 + ph[1], ctr, dist); key_cam(f0 + ph[2], lane, dist)
    nxt = info[k + 1] if k + 1 < len(STAGES) else None
    if nxt:
        key_cam(f0 + T - 14, lane, dist)
# финальный план: все наборы в ряд
xs = [i["lane"].x for i in info]; cx = 0.5 * (min(xs) + max(xs)) - 100.0
key_cam(END, info[-1]["lane"], max(520.0, info[-1]["rad"] * 3.0))
key_cam(END + OUTRO - 20, Vector((cx, LANE_Y, LANE_Z)), (max(xs) - min(xs)) * 1.05 + 900.0)
key_cam(LAST, Vector((cx, LANE_Y, LANE_Z)), (max(xs) - min(xs)) * 1.05 + 900.0)
for ob in (tgt, cam):
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
# --- подписи (дети камеры, по одной на этап) ---
col = bpy.context.collection
def mk_text(name, body, f_on, f_off, dist, size_frac=0.036):
    t = bpy.data.curves.new(name, "FONT"); t.body = body; t.align_x = "LEFT"; t.align_y = "TOP"
    o = bpy.data.objects.new(name, t); col.objects.link(o)
    z0 = 0.5 * dist; W = 36.0 / 35.0 * z0; H = W * 9.0 / 16.0
    t.size = H * size_frac * 1.15; o.parent = cam; o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = (-0.47 * W, 0.44 * H, -z0)
    m = bpy.data.materials.get("Подпись_разборки") or bpy.data.materials.new("Подпись_разборки"); m.diffuse_color = (0.05, 0.05, 0.1, 1)
    o.data.materials.append(m)
    for prop in ("hide_viewport", "hide_render"):
        setattr(o, prop, True); o.keyframe_insert(prop, frame=1)
        setattr(o, prop, True); o.keyframe_insert(prop, frame=max(1, f_on - 1))
        setattr(o, prop, False); o.keyframe_insert(prop, frame=f_on)
        setattr(o, prop, False); o.keyframe_insert(prop, frame=f_off - 1)
        setattr(o, prop, True); o.keyframe_insert(prop, frame=f_off)
        setattr(o, prop, True); o.keyframe_insert(prop, frame=LAST + 1)
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
    return o
for k, (nm, label) in enumerate(STAGES):
    dist = max(520.0, info[k]["rad"] * 3.0)
    mk_text("Подпись_этап_%d" % (k + 1), "Этап %d из %d: %s\nдеталей в наборе: %d" % (k + 1, len(STAGES), label, len(groups[k])), F0[k], F0[k] + T, dist)
mk_text("Подпись_финал", "Все наборы после разборки (справа налево: захват … основание)", END, LAST + 1, (max(xs) - min(xs)) * 1.05 + 900.0, 0.03)
sc.frame_start, sc.frame_end = 1, LAST
sc.frame_set(1)

# --- состав по этапам ---
import collections
with open(LIST_OUT, "w", encoding="utf-8") as f:
    f.write("# Состав по этапам разборки (имена объектов в Blender)\n\nПорядок: от самой дальней оси к основанию. Это детали, видимые в сборке: напечатанные, покупные и крепёж.\n")
    for k, (nm, label) in enumerate(STAGES):
        f.write("\n## Этап %d: %s (%d объектов)\n\n" % (k + 1, label, len(groups[k])))
        cnt = collections.Counter()
        for o in groups[k]:
            n = o.name
            base = n.rsplit(".", 1)[0] if n.rsplit(".", 1)[-1].isdigit() else n
            if base.startswith("Болт_"): base = "Болты и гайки крепления"
            cnt[base] += 1
        for n, v in sorted(cnt.items()): f.write("- %s%s\n" % (n, (" ×%d" % v) if v > 1 else ""))
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("DISASSEMBLY_OK", LAST, round(LAST / FPS, 1), "s")
