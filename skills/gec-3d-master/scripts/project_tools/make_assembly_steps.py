# Пошаговая сборка PAROL6: блоки 1..6 по очереди (основание+J1, J2, J3, J4, J5, J6+захват). Внутри блока: корпус -> латунные вставки -> подшипники ->
# валы/шкивы -> мотор -> штекер -> редуктор/муфты -> ремень/натяжители -> датчики -> крышки -> винты и гайки. Затем блок надевается на предыдущие.
# blender -b PAROL6_assembly.blend --python make_assembly_steps.py -- [MAXBLOCK=6]
# Результат: PAROL6_assembly_steps.blend (+ tools/assembly_steps_manifest.json). Сборку PAROL6_assembly.blend не трогает.
import bpy, math, json, sys, re, collections, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0, "G:/GEC/PAROL/3D/tools")
import bolt_palette as BP

BASE = "G:/GEC/PAROL/3D"
OUT = BASE + "/PAROL6_assembly_steps.blend"
MAXBLOCK = 7
MINBLOCK = 1      # блоки ниже MINBLOCK показываются собранными (серое основание), без шагов
for a in sys.argv:
    if a.startswith("MAXBLOCK="): MAXBLOCK = int(a.split("=")[1])
    if a.startswith("MINBLOCK="): MINBLOCK = int(a.split("=")[1])
FPS = 24
MOVE = 22                 # кадров на движение одной детали
STEP_PAUSE = 10
sc = bpy.context.scene
sc.render.fps = FPS

# ---------------- подготовка сцены ----------------
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6", "Прогиб_пальца"): c[k] = 0.0
c["Захват_раскрытие"] = 100.0
for o in bpy.data.objects:
    if o.animation_data and o.name != "УПРАВЛЕНИЕ_суставами":
        if o.animation_data.action and not o.animation_data.drivers: o.animation_data_clear()
        elif o.animation_data.action: o.animation_data.action = None
HIDE_COL = ("Детали_STL (не размещены)", "Каркас_URDF", "Метки_отверстий", "Обход поля (анимация)", "Рабочее поле стола (рельс)", "Старый пневмозахват (заменён)", "Стол с тисками (поворотный)", "Смена инструмента (ER11)", "Рельсовая ось J0")
for col in bpy.data.collections:
    if col.name.startswith(HIDE_COL): col.hide_viewport = True; col.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith(("Подпись", "Поле_зрения", "Луч_лазера", "Траектория", "Объект", "Место_", "Граница_", "Круг_", "Предел_", "Рабочее_поле", "Дуга_", "Размер_", "Рабочий_объём", "Контур_слоя", "Поле_стола", "Рамка_стола", "hole_", "URDF_", "Стол", "rail_", "Рельс_")) or o.type != "MESH":
        o.hide_viewport = True; o.hide_render = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

ROOT = {"base_link": 1, "J_L1": 2, "J_L2": 3, "J_L3": 4, "J_L4": 5, "J_L5": 6, "J_L6": 7, "Концевой_узел_G": 7}
ROOTOBJ = {2: "J_L1", 3: "J_L2", 4: "J_L3", 5: "J_L4", 6: "J_L5", 7: "J_L6"}
TITLES = {1: "Блок 1: основание (корпус, электроника, опора J1)", 2: "Блок 2: башня (ось J1, мотор и подшипники J2)", 3: "Блок 3: верхнее плечо (ось J2)", 4: "Блок 4: локоть (ось J3, выходной шкив J4 с ремнём)",
          5: "Блок 5: предплечье (ось J4, мотор J5 и ремень J5)", 6: "Блок 6: запястье (ось J5, мотор и редуктор J6)", 7: "Блок 7: ось J6 и концевой захват"}
BLOCK_OVERRIDE = {"J4_output_pulley": 4, "J4_bearing_backplate": 4}   # выходной шкив J4 и его крышка собираются в локте (блок 4)
def block_of(o):
    p = o
    while p:
        if p.name in BLOCK_OVERRIDE: return BLOCK_OVERRIDE[p.name]
        if p.name in ROOT: return ROOT[p.name]
        p = p.parent
    return None
EE_PRINTED = set()
try:
    EE_PRINTED = {x["name"] for x in json.load(open(BASE + "/CAD/end_effector_catalog.json", encoding="utf-8")) if x.get("printed")}
except Exception as e:
    print("catalog", e)

def hm_of(o): return str(o.get("hardware_model", "") or "")
def is_printed(o):
    if o.get("source_file") or o.get("printed"): return True
    mf = str(o.get("model_file", "") or "").replace(".stl", "")
    return mf in EE_PRINTED
def is_screw(o):
    hm = hm_of(o); n = o.name
    return hm.startswith(("screw_", "grub_")) or n.startswith(("Болт_", "ee_Винт", "ee_screw")) or bool(re.search(r"(_scr\d*|_scr_s\d+)$", n))
COVER = re.compile(r"cover|lid|plate|backplate|stopper|clamp|jaw|pad|pinion|wire|Скоба|Накладка|Губка", re.I)
def kind_of(o):
    hm = hm_of(o); n = o.name
    if is_screw(o): return "screw"
    if n.endswith("_plug"): return "plug"
    if hm.startswith("insert_"): return "insert"
    if hm.startswith("ee_nut") or hm.startswith("ee_washer") or "nut" in str(o.get("model_file", "")) or "washer" in str(o.get("model_file", "")): return "nut"
    if hm.startswith("bearing_AXK"): return "thrust"
    for pref, k in (("bearing_", "bearing"), ("motor_", "motor"), ("gearbox_", "gearbox"), ("coupler_", "coupler"), ("pulley_", "pulley"), ("belt_", "belt"), ("sensor_", "sensor")):
        if hm.startswith(pref): return k
    if is_printed(o):
        if n.startswith(("Ролик", "Проставка")): return "tensioner"
        if re.search(r"pulley|shaft", n, re.I): return "pshaft"
        if COVER.search(n): return "cover"
        return "part"
    return "hw"

# ---------------- геометрия ----------------
_cache = {}
def mesh_world(o):
    if o.name in _cache: return _cache[o.name]
    ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
    v = [M @ x.co for x in me.vertices]; me.calc_loop_triangles(); t = [tuple(l.vertices) for l in me.loop_triangles]
    ev.to_mesh_clear()
    _cache[o.name] = (v, t); return v, t
def tree_of(objs):
    V, T = [], []
    for o in objs:
        v, t = mesh_world(o); b = len(V); V += v; T += [(a + b, bb + b, cc + b) for a, bb, cc in t]
    return BVHTree.FromPolygons(V, T) if T else None
def bbox_c(o):
    ev = o.evaluated_get(dg); M = ev.matrix_world; pts = [M @ Vector(v) for v in ev.bound_box]
    return sum(pts, Vector()) / 8.0, max((pts[i] - pts[j]).length for i in range(8) for j in range(8))
import numpy as _np
_npc = {}
def overlap_translated(o, vec, tree):
    if tree is None: return 0
    v, t = mesh_world(o)
    if not t: return 0
    if o.name not in _npc: _npc[o.name] = _np.array([tuple(p) for p in v], dtype=float)
    vv = (_npc[o.name] + _np.array(tuple(vec), dtype=float)).tolist()
    return len(BVHTree.FromPolygons(vv, t).overlap(tree))
SAMPLES = (0.9, 0.7, 0.5, 0.35, 0.22, 0.12)
def choose_dir_sweep(objs, tree, D):
    """Правило сборки: деталь (или жёсткая группа) должна дойти до места БЕЗ пересечений с уже стоящим. Проверяются шесть кадров пути в 6-12 направлениях и три длины пути."""
    M = objs[0].evaluated_get(dg).matrix_world.to_3x3()
    axes = ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
    cands = []
    for d in [(M @ Vector(a)).normalized() for a in axes] + [Vector(a) for a in axes]:
        if all(d.dot(e) < 0.98 for e in cands): cands.append(d)
    best = None
    n0 = sum(overlap_translated(o, Vector((0, 0, 0)), tree) for o in objs)    # пересечения в посадочном положении (посадка с натягом) допустимы
    for mult in (1.0, 1.7, 2.6):
        for d in cands:
            n = 0
            for f in SAMPLES:
                n += max(0, sum(overlap_translated(o, d * D * mult * f, tree) for o in objs) - n0 - 30)
                if best is not None and n > best[0] and n > 0: break
            if best is None or n < best[0]: best = (n, d, mult)
            if n == 0: return d * D * mult, 0
    return best[1] * D * best[2], best[0]
def choose_dir(o, tree, D):
    M = o.evaluated_get(dg).matrix_world.to_3x3()
    axes = ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
    cands = []
    for d in [(M @ Vector(a)).normalized() for a in axes] + [Vector(a) for a in axes]:
        if all(d.dot(e) < 0.98 for e in cands): cands.append(d)
    best, bs = None, None
    for i, d in enumerate(cands):
        n = sum(overlap_translated(o, d * D * f, tree) for f in (0.35, 0.7, 1.0))
        if bs is None or n < bs: best, bs = d, n
        if n == 0 and i < 2: break
    return best, bs
def local_delta(o, wvec):
    Mp = (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3() if o.parent else Matrix.Identity(3)
    return Mp.inverted() @ wvec

# ---------------- блоки ----------------
blocks = collections.defaultdict(list)
for o in bpy.data.objects:
    if o.type != "MESH" or o.hide_viewport or o.hide_render or not o.visible_get(): continue
    b = block_of(o)
    if b is None or b > MAXBLOCK: continue
    blocks[b].append(o)
print("BLOCKS", {k: len(v) for k, v in blocks.items()})

SCR = {}
try:
    for x in json.load(open(BASE + "/tools/screw_final.json", encoding="utf-8")): SCR[x["name"]] = x
except Exception as e:
    print("screw_final", e)
def import_mesh(path, name):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before][0]
    me = new.data; me.name = name; bpy.data.objects.remove(new, do_unlink=True)
    return me
ins_mesh = import_mesh(BASE + "/CAD/STL/hardware/insert_M3_brass_3p6x4.stl", "insert_M3")
col_steps = bpy.data.collections.get("Сборка_шаги") or bpy.data.collections.new("Сборка_шаги")
if col_steps.name not in [c_.name for c_ in sc.collection.children]: sc.collection.children.link(col_steps)
INS_SCALE = 1.0
inserts = collections.defaultdict(list)
ins_holder = {}
bpy.context.view_layer.update()
for b, objs in list(blocks.items()):
    for o in list(objs):
        if kind_of(o) != "screw" or o.get("kit"): continue
        info = SCR.get(o.name)
        if not info or not info["seg"] or info["type"] != "M3": continue
        last = info["seg"][-1]
        holder = bpy.data.objects.get(last[2])
        if holder is None or not is_printed(holder) or hm_of(holder): continue
        Mw = o.evaluated_get(dg).matrix_world
        zdir = (Mw.to_3x3() @ Vector((0, 0, 1))).normalized()
        pos = Mw.translation - zdir * float(max(0.0, last[0]))
        ins = bpy.data.objects.new("Вставка_M3_" + o.name[-24:], ins_mesh)
        col_steps.objects.link(ins)
        mw = Matrix.Translation(pos) @ Mw.to_3x3().normalized().to_4x4() @ Matrix.Scale(INS_SCALE, 4)
        ins.parent = holder
        bpy.context.view_layer.update()
        ins.matrix_parent_inverse = holder.matrix_world.inverted()
        ins.matrix_world = mw
        ins["hardware_model"] = "insert_M3_brass_3p6x4"
        inserts[b].append(ins); ins_holder[ins.name] = holder
        objs.append(ins)
bpy.context.view_layer.update()

def cut_insert_holes():
    import subprocess, numpy as np, tempfile
    byh = collections.defaultdict(list)
    for b_, lst in inserts.items():
        for ins in lst: byh[ins_holder[ins.name]].append(ins)
    tmp = tempfile.mkdtemp(prefix="holes_")
    for holder, lst in byh.items():
        if holder.type != "MESH": continue
        ev = holder.evaluated_get(bpy.context.evaluated_depsgraph_get()); me_ = ev.to_mesh(); Mh = holder.matrix_world.copy()
        V = np.array([tuple(Mh @ v.co) for v in me_.vertices], dtype=float); me_.calc_loop_triangles(); Fc = np.array([tuple(t.vertices) for t in me_.loop_triangles], dtype=int); ev.to_mesh_clear()
        H = []
        for ins in lst:
            Mi = ins.matrix_world; dd = -(Mi.to_3x3().normalized() @ Vector((0, 0, 1)))
            H.append(list(Mi.translation) + list(dd))
        fi = os.path.join(tmp, "in.npz"); fo = os.path.join(tmp, "out.npz")
        np.savez(fi, v=V, f=Fc, h=np.array(H, dtype=float))
        r = subprocess.run(["python", "-X", "utf8", BASE + "/tools/holes_cut.py", fi, fo], capture_output=True, text=True)
        print("HOLES", holder.name, len(lst), r.stdout.strip()[-120:], r.stderr.strip()[-200:])
        if not os.path.exists(fo): continue
        o2 = np.load(fo)
        if int(o2["ok"]) != 1: continue
        Minv = Mh.inverted()
        nm = bpy.data.meshes.new(holder.data.name + "_holes")
        nm.from_pydata([tuple(Minv @ Vector(p)) for p in o2["v"].tolist()], [], [tuple(f) for f in o2["f"].tolist()]); nm.update()
        for mat in holder.data.materials: nm.materials.append(mat)
        holder.data = nm
cut_insert_holes()
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
_cache.clear()

def desc(o):
    hm = hm_of(o); n = o.name
    if n.endswith("_plug"): return "штекер JST-PH 4P с проводами"
    if hm.startswith("bearing_NSK"):
        m = re.search(r"NSK_(\w+)_(\d+x\d+x\d+)", hm); return ("подшипник NSK %s %s" % (m.group(1), m.group(2).replace("x", "×"))) if m else "подшипник NSK"
    if hm.startswith("bearing_ball"):
        m = re.search(r"_(\d+)_(\d+x\d+x\d+)", hm); return ("подшипник %s (%s)" % (m.group(1), m.group(2).replace("x", "×"))) if m else "подшипник"
    if hm.startswith("bearing_AXK"): return "упорный подшипник AXK3552 35×52×4"
    if hm.startswith("motor_"):
        m = re.search(r"L(\d+)_([\w\-]+)", hm); return ("шаговый двигатель NEMA17 L%s (%s), гнездо разъёма сзади" % (m.group(1), m.group(2))) if m else "двигатель NEMA17"
    if hm.startswith("gearbox_"): return "редуктор CM36 (выходной вал Ø8)"
    if hm.startswith("coupler_"): return "муфта Ø8 (фланец Ø32, ступица Ø16)"
    if hm.startswith("pulley_"):
        m = re.search(r"(\d+)T_bore(\d+)", hm); return ("шкив HTD3M %sT, отверстие Ø%s (стопорный винт M3)" % (m.group(1), m.group(2))) if m else "шкив"
    if hm.startswith("belt_"):
        m = re.search(r"-(\d+)-", hm); return "ремень HTD3M %s, ширина 6 мм" % (m.group(1) if m else "")
    if hm.startswith("sensor_limit"): return "концевик ZW12-3"
    if hm.startswith("sensor_inductive"): return "индуктивный датчик " + ("M5" if "M5" in hm else "Ø4×30" if "D4" in hm else "")
    return re.sub(r"\.\d+$", "", n).replace("_", " ")

ORDER = [("bearing", "Запрессовать подшипники"), ("thrust", "Уложить упорный подшипник AXK3552 (35×52, шайба-игольчатый сепаратор-шайба) на ось J2: упор между башней и верхним плечом"), ("pshaft", "Установить валы и печатные шкивы"), ("motor", "Установить двигатели (гнездо разъёма наружу, запас 22 мм под штекер)"),
         ("plug", "Подключить штекеры двигателей (JST-PH 4P)"), ("gearbox", "Установить редукторы"), ("coupler", "Надеть муфты"), ("pulley", "Закрепить шкивы на валах двигателей"),
         ("belt", "Надеть ремни"), ("tensioner", "Поставить ролики-натяжители (подшипник 693, винт M3×12 в латунную вставку)"), ("sensor", "Установить датчики и концевики"),
         ("hw", "Установить электронику и прочие покупные детали"), ("part", "Установить остальные печатные детали"), ("cover", "Закрыть крышками"), ("nut", "Гайки и шайбы")]
def screw_label(o):
    k = BP.norm(hm_of(o)) if hm_of(o) else None
    if not k:
        m = re.search(r"(M\d)x(\d+)", o.name); k = (m.group(1) + "x" + m.group(2)) if m else "M3x8"
    return k
def screw_group(o):
    k = screw_label(o)
    if k.startswith("grub"): return ("g", "Установочные винты (стопорные) шкивов и муфт")
    d = k.split("x")[0]; L = int(re.search(r"x(\d+)", k).group(1))
    if d == "M3": return ("a" if L <= 10 else "b", "Винты M3 " + ("короткие (до 10 мм)" if L <= 10 else "длинные (12 мм и больше)"))
    if d == "M4": return ("c", "Винты M4 (внимание: в наличии только M3)")
    return ("d", "Винты M2 (внимание: в наличии только M3)")

COL_PRINT = (0.96, 0.55, 0.12, 1); COL_HW = (0.55, 0.64, 0.76, 1); COL_MOTOR = (0.14, 0.14, 0.17, 1); COL_PLUG = (1.0, 0.92, 0.2, 1); COL_BELT = (0.04, 0.04, 0.05, 1); GHOST = (0.80, 0.82, 0.86, 1); COL_INS = (0.95, 0.75, 0.15, 1)
def base_color(o, k):
    if k == "screw": return BP.rgba(screw_label(o)) if screw_label(o) in BP.COLOR else (0.8, 0.2, 0.2, 1)
    if k == "insert": return COL_INS
    if k in ("bearing", "thrust", "gearbox", "coupler", "pulley", "sensor", "hw", "nut"): return COL_HW
    if k == "motor": return COL_MOTOR
    if k == "plug": return COL_PLUG
    if k == "belt": return COL_BELT
    return COL_PRINT

inplan = {id(o) for L in blocks.values() for o in L}
for o in bpy.data.objects:
    if o.type == "MESH" and id(o) not in inplan and not o.name.startswith(("Подпись", "плашка")) and o.name != "Подпись_плашка":
        if o.name in ("Сборка_цель",): continue
        o.hide_viewport = True; o.hide_render = True
# ===================== ПРОХОД 1: анализ (ключей ещё нет) =====================
manifest = []
PATH_REPORT = []
plan = {}
installed_prev = []
STATIC = []
for b in sorted(blocks):
    objs = blocks[b]
    if b < MINBLOCK:
        STATIC += objs; STATIC += inserts[b]; installed_prev += objs + list(inserts[b]); continue
    kinds = {o.name: kind_of(o) for o in objs}
    for ins in inserts[b]: kinds[ins.name] = "insert"
    for o_ in objs:
        if hm_of(o_) == "nut_M3_hex": kinds[o_.name] = "insert"
    printed = [o for o in objs if kinds[o.name] in ("part", "cover", "pshaft")]
    diag = {o.name: bbox_c(o)[1] for o in printed}
    cand = [o for o in printed if kinds[o.name] == "part"] or printed
    bpar = [o.parent for o in objs if kinds[o.name] in ("bearing", "thrust") and o.parent in printed]
    frame_parts = [bpar[0]] if bpar else ([max(cand, key=lambda o: diag[o.name])] if cand else [])
    if b == 1:
        for o in frame_parts: kinds[o.name] = "frame"
    cents = [bbox_c(o)[0] for o in objs if kinds[o.name] not in ("screw", "insert")]
    ctr = sum(cents, Vector()) / max(1, len(cents))
    root = bpy.data.objects.get(ROOTOBJ.get(b, "")) if b >= 2 else None
    joff = Vector((0, 0, 0))
    if root is not None:
        prev_tree = tree_of(installed_prev) if installed_prev else None
        Mr = root.evaluated_get(dg).matrix_world.to_3x3()
        best = None
        for a_ in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
            d = (Mr @ Vector(a_)).normalized()
            n = sum(overlap_translated(o, d * 160.0, prev_tree) for o in frame_parts) if prev_tree else 0
            if best is None or n < best[0]: best = (n, d)
        joff = Vector((0, 0, 0))
    steps = [dict(key="intro", title=TITLES[b], objs=[])]
    ins_by_holder = collections.defaultdict(list)
    for o in objs:
        if kinds[o.name] == "insert":
            h = ins_holder.get(o.name) or o.parent
            ins_by_holder[h.name if h else "?"].append(o)
    ELEM_ORDER = ["bearing", "thrust", "pshaft", "part", "motor", "plug", "gearbox", "coupler", "pulley", "belt", "tensioner", "sensor", "hw", "cover", "nut"]
    GROUPABLE = ("hw", "nut", "tensioner", "sensor")
    elems = []
    for o in frame_parts: elems.append([o])
    for k_ in ELEM_ORDER:
        lst_ = [o for o in objs if kinds[o.name] == k_ and o not in frame_parts]
        if k_ in GROUPABLE:
            gd = collections.OrderedDict()
            for o in lst_: gd.setdefault((desc(o), o.parent.name if o.parent else ""), []).append(o)
            elems += list(gd.values())
        else:
            elems += [[o] for o in lst_]
    PRE_FIRST = {4: ["38_pulley_J3"], 6: ["HTD3_48_J5_pulley"]}   # блок 5: сначала выходной шкив J4 в локоть и его фиксация, потом J5_part на шкив
    pre_ = PRE_FIRST.get(b, [])
    if pre_:
        elems = [g for n_ in pre_ for g in elems if g[0].name == n_] + [g for g in elems if g[0].name not in pre_]
    mot_groups = {g[0].name: g for g in elems if kinds[g[0].name] == "motor"}
    _ne = []
    for g in elems:
        if kinds[g[0].name] == "plug" and g[0].parent is not None and g[0].parent.name in mot_groups:
            mot_groups[g[0].parent.name].extend(g); continue      # правило: разъём с проводами всегда на моторе (одна жёсткая деталь)
        _ne.append(g)
    elems = _ne
    # правило: двигатель + редуктор собираются в узел вне детали (4 винта), затем узел ставится целиком
    mg = {}
    gb_names = {g[0].name for g in elems if kinds[g[0].name] == "gearbox"}
    for g in elems:
        if kinds[g[0].name] == "motor" and g[0].name.endswith("motor"):
            gbo = bpy.data.objects.get(g[0].name[:-len("motor")] + "gearbox")
            if gbo is not None and gbo.name in gb_names:
                scr_ = [o for o in objs if kinds[o.name] == "screw" and gbo.name in o.name and SCR.get(o.name) and SCR[o.name].get("seg") and {sg_[2] for sg_ in SCR[o.name]["seg"]} == {gbo.name}]
                mg[g[0].name] = dict(gb=gbo, screws=scr_)
    mg_gb = {v["gb"].name for v in mg.values()}
    mg_scr = {o.name for v in mg.values() for o in v["screws"]}
    elem_idx = {}
    for i_, g_ in enumerate(elems):
        for o in g_: elem_idx[o.name] = i_
    scr_of = collections.defaultdict(list)
    _bv_cache = {}
    for o in objs:
        if kinds[o.name] != "screw" or o.name in mg_scr: continue
        info = SCR.get(o.name); owners = set()
        if info and info.get("seg"): owners = {sg_[2] for sg_ in info["seg"]}
        if o.parent: owners.add(o.parent.name)
        idxs = [elem_idx[n_] for n_ in owners if n_ in elem_idx]
        Mws = o.evaluated_get(dg).matrix_world; zds = (Mws.to_3x3() @ Vector((0, 0, 1))).normalized(); hp0 = Mws.translation + zds * 0.6
        rid = []
        _m = re.match(r"screw_M\dx(\d+)(?:_(csk|rnd))?", hm_of(o)); _T = float(_m.group(1)) if _m else 10.0
        SLEN = (_T + 1.5 if (_m and _m.group(2) == "csk") else _T)
        pts_ = [Mws.translation - zds * t_ for t_ in [0.2 + k_ * 1.0 for k_ in range(int(SLEN))] + [max(0.2, SLEN - 0.3)]]
        for i2, g2 in enumerate(elems):
            if not is_printed(g2[0]): continue
            if g2[0].name not in _bv_cache:
                v2, t2 = mesh_world(g2[0]); _bv_cache[g2[0].name] = BVHTree.FromPolygons(v2, t2) if t2 else None
            bv_ = _bv_cache[g2[0].name]
            if bv_ is None: continue
            for pt_ in pts_:
                loc, nrm, ix, dd = bv_.find_nearest(pt_)
                if loc is not None and dd < 1.7: rid.append(i2); break
        if rid: idxs = rid
        _fz = o.get("fastens")
        if _fz and _fz in elem_idx: idxs = [elem_idx[_fz]]       # винты крепления редуктора к держателю - после установки узла
        if not idxs:
            hp = o.evaluated_get(dg).matrix_world.translation; bestd = None
            for i2, g2 in enumerate(elems):
                if not is_printed(g2[0]): continue
                v2, t2 = mesh_world(g2[0])
                if not t2: continue
                loc, nrm, ix, dd = BVHTree.FromPolygons(v2, t2).find_nearest(hp)
                if loc is not None and (bestd is None or dd < bestd[0]): bestd = (dd, i2)
            if bestd: idxs = [bestd[1]]
        scr_of[max(idxs) if idxs else len(elems) - 1].append(o)
    def nm(o): return re.sub(r"\.\d+$", "", o.name).replace("_", " ")
    for i_, g_ in enumerate(elems):
        e0 = g_[0]; k_ = kinds[e0.name]
        ins_l = [i for o in g_ for i in ins_by_holder.get(o.name, [])]
        if ins_l:
            steps.append(dict(key="insert", pre=list(g_), title="Вставки в деталь «%s»: латунные вставки M3 Ø3,6×4 (впаять паяльником в отверстие Ø3,6 глубиной 10 мм) и гайки M3 (в шестигранные карманы): %d шт." % (nm(e0), len(ins_l)), objs=ins_l))
        if i_ == 0 and k_ == "frame":
            steps.append(dict(key="frame", title="Основная печатная деталь: «%s» (на стол, остальное будет добавляться по очереди)" % nm(e0), objs=[]))
        else:
            where = (" в «%s»" % nm(e0.parent)) if (e0.parent is not None and k_ in ("bearing", "thrust", "motor", "gearbox", "sensor", "hw", "pulley", "belt", "coupler", "plug")) else ""
            cnt_ = (" ×%d" % len(g_)) if len(g_) > 1 else ""
            if b == 4 and e0.name == "38_pulley_J3":
                steps.append(dict(key=k_, title="Сначала: вставить выходной шкив J3 «38 pulley J3» в верхнее плечо (зубья шкива внутри ремня J3); локоть будет надет на него следующим шагом", objs=list(g_)))
                continue
            if b == 6 and e0.name == "HTD3_48_J5_pulley":
                steps.append(dict(key=k_, title="Сначала: вставить выходной шкив J5 «HTD3 48 J5 pulley» в предплечье (в подшипник, зубья шкива в ремне J5); запястье будет надето на него следующим шагом", objs=list(g_)))
                continue
            if b == 4 and e0.name == "J4_output_pulley":
                steps.append(dict(key=k_, title="Вставить выходной шкив J4 «J4 output pulley» в локоть (в подшипники локтя, зубья шкива внутри ремня J4); фиксируется крышкой с левой стороны", objs=list(g_)))
                sl = scr_of.get(i_, [])
                if sl:
                    cn_ = collections.Counter(BP.pretty(screw_label(o)).replace("Винт ", "") for o in sl)
                    steps.append(dict(key="screw", title="Закрепить винтами (%s): %s" % (nm(e0), ", ".join("%s ×%d" % (k2, v2) for k2, v2 in sorted(cn_.items()))), objs=sl))
                continue
            if k_ == "motor" and e0.name in mg:
                gbo = mg[e0.name]["gb"]; msc = mg[e0.name]["screws"]; holder_ = gbo.parent
                steps.append(dict(key="motor", mgrole="S1", mgkey=e0.name, title="Узел двигатель + редуктор, шаг 1: двигатель %s уже с разъёмом JST-PH 4P и проводами" % desc(e0), objs=list(g_)))
                steps.append(dict(key="gearbox", mgrole="S2", mgkey=e0.name, title="Узел двигатель + редуктор, шаг 2: надеть редуктор CM36 на двигатель (вал Ø8 в вал редуктора)", objs=[gbo]))
                if msc: steps.append(dict(key="screw", mgrole="S3", mgkey=e0.name, title="Узел двигатель + редуктор, шаг 3: скрепить винтами M3 ×%d (по квадрату 31 мм)" % len(msc), objs=list(msc)))
                steps.append(dict(key="motor", mgrole="S4", mgkey=e0.name, title="Установить узел «двигатель + редуктор» целиком в «%s» (путь без пересечений со стенками)" % (nm(holder_) if holder_ is not None else "?"), objs=list(g_) + [gbo] + list(msc)))
                sl = scr_of.get(i_, [])
                continue
            if k_ == "gearbox" and e0.name in mg_gb:
                sl = scr_of.get(i_, [])
                if sl:
                    cn_ = collections.Counter(BP.pretty(screw_label(o)).replace("Винт ", "") for o in sl)
                    steps.append(dict(key="screw", title="Закрепить узел «двигатель + редуктор» в «%s» винтами (4 винта по квадрату 20 мм): %s" % (nm(e0.parent), ", ".join("%s ×%d" % (k2, v2) for k2, v2 in sorted(cn_.items()))), objs=sl))
                continue
            steps.append(dict(key=k_, title="Установить: %s%s%s%s" % (desc(e0) if k_ not in ("part", "cover", "pshaft") else "печатная деталь «%s»" % nm(e0), cnt_, where, (" (вместе с разъёмом и проводами)" if (k_ == "motor" and len(g_) > 1) else "")), objs=list(g_)))
        sl = scr_of.get(i_, [])
        if sl:
            cn_ = collections.Counter(BP.pretty(screw_label(o)).replace("Винт ", "") for o in sl)
            steps.append(dict(key="screw", title="Закрепить винтами (%s): %s" % (nm(e0), ", ".join("%s ×%d" % (k2, v2) for k2, v2 in sorted(cn_.items()))), objs=sl))
    if False: steps.append(dict(key="join", title="Надеть блок %d на блок %d вдоль оси сустава" % (b, b - 1), objs=[]))
    tree = tree_of(installed_prev + (frame_parts if b == 1 else []))
    installed = list(installed_prev) + (frame_parts if b == 1 else [])
    offs = {}
    ptree = tree_of([o for o in installed if is_printed(o)])
    deferred = []
    for st in steps:
        k = st["key"]; objs_ = st["objs"]
        if not objs_: continue
        st["path"] = "ok"; nbad_total = 0
        role = st.get("mgrole")
        if role in ("S1", "S2", "S3"): deferred.append(st); continue
        if role == "S4":
            g = list(objs_); D = max(60.0, min(135.0, max(bbox_c(o)[1] for o in g) * 0.8 + 45.0))
            vec, nb = choose_dir_sweep(g, tree, D)
            for o in g: offs[o.name] = vec
            if nb: nbad_total += 1; PATH_REPORT.append(dict(block=b, step=st["title"][:80], obj=g[0].name + "+" + g[-1].name, status="путь_пересекает_стоящее", hits=nb))
            st["path"] = ("bad:%d" % nbad_total) if nbad_total else "ok"
            gbo_ = mg[st["mgkey"]]["gb"]; mot_ = bpy.data.objects[st["mgkey"]]
            axv = (bbox_c(gbo_)[0] - bbox_c(mot_)[0]); ma = max(range(3), key=lambda i_: abs(axv[i_])); ax = Vector((0, 0, 0)); ax[ma] = 1.0 if axv[ma] > 0 else -1.0
            for d_ in deferred:
                d_["start"] = {}; d_["dest"] = {}
                for o in d_["objs"]:
                    if d_["mgrole"] == "S1": d_["start"][o.name] = vec; d_["dest"][o.name] = vec
                    elif d_["mgrole"] == "S2": d_["start"][o.name] = vec + ax * 45.0; d_["dest"][o.name] = vec
                    else:
                        zd_ = (o.evaluated_get(dg).matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
                        d_["start"][o.name] = vec + zd_ * 38.0; d_["dest"][o.name] = vec
            deferred = []
            installed += [o for o in objs_ if o not in installed]; tree = tree_of(installed)
            continue
        if k in ("screw", "insert"):
            for o in objs_:
                zd = (o.evaluated_get(dg).matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
                L_ = 38.0 if k == "screw" else 34.0
                # правило: болт/вставка идёт строго по своей оси к отверстию и снаружи (со стороны головки), на постоянном расстоянии от места
                tgt = ptree if k == "screw" else (tree_of([ins_holder[o.name]]) if o.name in ins_holder else ptree)
                n_out = sum(overlap_translated(o, zd * L_ * f, tgt) for f in (0.9, 0.6, 0.35)) if tgt is not None else 0
                if n_out == 0: offs[o.name] = zd * L_
                else:
                    n_in = sum(overlap_translated(o, -zd * L_ * f, tgt) for f in (0.9, 0.6, 0.35)) if tgt is not None else 0
                    if k == "insert" and n_in == 0: offs[o.name] = -zd * L_      # вставка/гайка симметрична: заходит с той стороны, где путь свободен
                    else:
                        offs[o.name] = zd * L_; nbad_total += 1
                        PATH_REPORT.append(dict(block=b, step=st["title"][:70], obj=o.name, status=("болт_с_внутренней_стороны" if n_in == 0 else "путь_заблокирован"), hits=n_out))
            if nbad_total: st["path"] = "bad:%d" % nbad_total
        else:
            g = list(objs_)
            D = max(60.0, min(135.0, max(bbox_c(o)[1] for o in g) * 0.8 + 45.0))
            if k == "motor" and len(g) > 1:
                vec, nb = choose_dir_sweep(g, tree, D)
                for o in g: offs[o.name] = vec
            else:
                for o in g:
                    vec, nb = choose_dir_sweep([o], tree, max(60.0, min(135.0, bbox_c(o)[1] * 0.8 + 45.0)))
                    offs[o.name] = vec
                    if nb: nbad_total += 1; PATH_REPORT.append(dict(block=b, step=st["title"][:70], obj=o.name, status="путь_пересекает_стоящее", hits=nb))
            if k == "motor" and len(g) > 1 and nb: nbad_total += 1; PATH_REPORT.append(dict(block=b, step=st["title"][:70], obj=g[0].name, status="путь_пересекает_стоящее", hits=nb))
            if nbad_total: st["path"] = "bad:%d" % nbad_total
        installed += st["objs"]
        if st["objs"]:
            tree = tree_of(installed)
            if any(is_printed(o) for o in st["objs"]): ptree = tree_of([o for o in installed if is_printed(o)])
    for st in steps:
        if not st["objs"]: continue
        pts = [bbox_c(o)[0] for o in st["objs"]]
        c0 = sum(pts, Vector()) / len(pts)
        if st.get("pre"): c0 = c0 + offs.get(st["pre"][0].name, Vector())
        r0 = max([((p + offs.get(o.name, Vector())) - c0).length for p, o in zip(pts, st["objs"])] + [(p - c0).length for p in pts] + [30.0])
        st["focus"] = (c0 + (offs.get(st["objs"][0].name, Vector()) * 0.2), r0)
    rad = 80.0
    for o in objs:
        if kinds[o.name] in ("screw", "insert", "frame"): continue
        rad = max(rad, ((bbox_c(o)[0] - ctr) + offs.get(o.name, Vector())).length)
    for o in frame_parts: rad = max(rad, (bbox_c(o)[0] - ctr).length + bbox_c(o)[1] * 0.4)
    plan[b] = dict(objs=objs, kinds=kinds, steps=steps, offs=offs, joff=joff, ctr=ctr, dist=max(560.0, rad * 3.7), root=root, frame_parts=frame_parts)
    installed_prev += objs
    print("PLAN block", b, "objects", len(objs), "steps", [(s_["key"], len(s_["objs"])) for s_ in steps])
final_ctr = sum([bbox_c(o)[0] for o in installed_prev if kind_of(o) not in ("screw",)], Vector()) / max(1, len(installed_prev))
LD = {}
for b, p in plan.items():
    for o in p["objs"]:
        if o.name in p["offs"]: LD[o.name] = local_delta(o, p["offs"][o.name])
    if p["root"] is not None: LD["__root%d" % b] = local_delta(p["root"], p["joff"])

# ===================== ПРОХОД 2: ключи =====================
def kf_vis(o, f, visible):
    for prop in ("hide_viewport", "hide_render"):
        setattr(o, prop, not visible); o.keyframe_insert(prop, frame=f)
def kf_loc(o, f, loc): o.location = loc; o.keyframe_insert("location", frame=f)
cam_tgt = bpy.data.objects.new("Сборка_цель", None); cam_tgt.empty_display_type = "SPHERE"; cam_tgt.empty_display_size = 15; sc.collection.objects.link(cam_tgt)
cam = bpy.data.objects.get("Camera") or bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
if cam.name not in sc.objects: sc.collection.objects.link(cam)
cam.parent = cam_tgt; cam.matrix_parent_inverse = Matrix.Identity(4); cam.animation_data_clear()
cam.data.type = "PERSP"; cam.data.lens = 35; cam.data.clip_start = 5; cam.data.clip_end = 30000; sc.camera = cam
def cam_loc(dist, az_deg, el_deg=24.0):
    az, el = math.radians(az_deg), math.radians(el_deg)
    d = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    return d * dist, (-d).to_track_quat("-Z", "Y").to_euler()
def key_cam(f, tpos, dist, az):
    cam_tgt.location = tpos; cam_tgt.keyframe_insert("location", frame=f)
    l, r = cam_loc(dist, az); cam.location = l; cam.rotation_euler = r
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
txt_mat = bpy.data.materials.get("Подпись_сборки") or bpy.data.materials.new("Подпись_сборки"); txt_mat.diffuse_color = (0.02, 0.02, 0.08, 1)
bar_mat = bpy.data.materials.get("Подпись_плашка") or bpy.data.materials.new("Подпись_плашка"); bar_mat.diffuse_color = (1, 1, 1, 1)
SHIFT = 0.09
cam.data.shift_y = SHIFT                     # модель ниже центра кадра, сверху место под подпись
ZZ = 300.0                                   # глубина плашки и текста от камеры
WV = ZZ * 36.0 / 35.0; HV = WV * 9.0 / 16.0
Y_TOP = 0.5 * HV + SHIFT * WV
def _bar():
    me = bpy.data.meshes.new("плашка")
    y1, y0 = Y_TOP + 0.02 * HV, Y_TOP - 0.175 * HV
    x = 0.53 * WV
    me.from_pydata([(-x, y0, 0), (x, y0, 0), (x, y1, 0), (-x, y1, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("Подпись_плашка", me); col_steps.objects.link(o)
    o.parent = cam; o.matrix_parent_inverse = Matrix.Identity(4); o.location = (0, 0, -ZZ)
    o.data.materials.append(bar_mat); o.color = (1, 1, 1, 1)
    return o
BAR = None
texts = []
import textwrap
def mk_text(body, f_on, f_off, dist, size_frac=0.034):
    global BAR
    if BAR is None: BAR = _bar()
    lines = []
    for ln in body.split("\n"):
        lines += textwrap.wrap(ln, 78) or [""]
    body = "\n".join(lines[:5])
    t = bpy.data.curves.new("T", "FONT"); t.body = body; t.align_x = "LEFT"; t.align_y = "TOP"
    o = bpy.data.objects.new("Подпись_шаг_%03d" % (len(texts) + 1), t); col_steps.objects.link(o)
    t.size = HV * size_frac; o.parent = cam; o.matrix_parent_inverse = Matrix.Identity(4)
    zt = ZZ - 12.0; wt = zt * 36.0 / 35.0; ht = wt * 9.0 / 16.0; ytt = 0.5 * ht + SHIFT * wt
    o.location = (-0.485 * wt, ytt - 0.035 * ht, -zt)
    o.data.materials.append(txt_mat); o.color = (0.02, 0.02, 0.08, 1)
    kf_vis(o, 1, False); kf_vis(o, max(2, f_on), True); kf_vis(o, f_off, False)
    texts.append(o)
    return o

ORIG = {}; ORIGR = {}
for b in plan:
    for o in plan[b]["objs"]:
        ORIG[o.name] = o.location.copy(); ORIGR[o.name] = o.rotation_euler.copy()
for o in STATIC:
    o.color = GHOST
frame = 1
for b in sorted(plan):
    P = plan[b]; objs = P["objs"]; kinds = P["kinds"]; steps = P["steps"]; offs = P["offs"]
    joff, ctr, dist, root = P["joff"], P["ctr"], P["dist"], P["root"]
    F0 = frame
    for o in objs:
        k = kinds[o.name]
        o.color = base_color(o, "part" if k == "frame" else k)
        o.keyframe_insert("color", frame=1)
        kf_vis(o, 1, False)
    base_root_loc = root.location.copy() if root is not None else None
    if root is not None:
        kf_loc(root, 1, base_root_loc)
        if F0 > 2: kf_loc(root, F0 - 1, base_root_loc)
        kf_loc(root, F0, base_root_loc + LD["__root%d" % b])
    def show_obj(o, f_on):
        kf_vis(o, max(1, f_on - 1), False); kf_vis(o, f_on, True)
    for o in objs:
        k = kinds[o.name]
        if k in ("screw", "insert"): continue
        if k == "frame": show_obj(o, F0)
        if k != "frame":
            base = ORIG[o.name]
            kf_loc(o, 1, base + LD[o.name]); kf_loc(o, F0, base + LD[o.name])
    cap_total = len([s for s in steps if s["key"] != "intro"])
    f = F0; sidx = 0; join_f = None
    shown = {o.name for o in objs if kinds[o.name] == "frame"}
    for st in steps:
        k = st["key"]; lst = st["objs"]; n = len(lst)
        stagger = 4 if n <= 8 else (2 if n <= 25 else 1)
        dur = MOVE + stagger * max(0, n - 1) + STEP_PAUSE + (30 if k == "intro" else 8)
        if k == "join": dur = 70 + STEP_PAUSE
        if k != "intro": sidx += 1
        if k == "intro":
            cnt = collections.Counter(kinds[o.name] for o in objs)
            body = "%s\nДетали устанавливаются по одной: сначала основная деталь, затем вставки M3, подшипники и прочие детали, после каждой её винты.\nПечатных: %d, покупных: %d, винтов: %d, вставок: %d" % (
                st["title"], cnt["frame"] + cnt["part"] + cnt["cover"] + cnt["pshaft"] + cnt["tensioner"],
                sum(v for kk, v in cnt.items() if kk in ("bearing", "motor", "gearbox", "coupler", "pulley", "belt", "sensor", "hw", "plug", "nut")), cnt["screw"], cnt["insert"])
        elif k == "join":
            body = "Блок %d, шаг %d из %d: %s" % (b, sidx, cap_total, st["title"])
        else:
            if k == "screw": cn = collections.Counter(BP.pretty(screw_label(o)).replace("Винт ", "").replace("Установочный ", "уст. ") for o in lst)
            elif k == "insert": cn = collections.Counter()
            else: cn = collections.Counter(desc(o) for o in lst)
            items = ", ".join("%s%s" % (nm, (" ×%d" % v) if v > 1 else "") for nm, v in sorted(cn.items())[:9])
            body = "Блок %d, шаг %d из %d: %s" % (b, sidx, cap_total, st["title"]) + ("\n" + items if items else "")
        mk_text(body, f, f + dur, dist)
        manifest.append(dict(block=b, step=sidx, key=k, title=st["title"], frame=f, frames=dur, n=n, text=body, path=st.get("path", "ok")))
        sc.timeline_markers.new("Б%d.%s" % (b, "винты" if k == "screw" else k), frame=f)
        t0 = f + (30 if k == "intro" else 6)
        if k not in ("intro", "join") and st.get("focus"):
            fc_, fr_ = st["focus"]
            fd = min(dist, max(380.0, 2.7 * fr_ + 260.0))
            key_cam(f + 4, fc_ + (joff if root is not None else Vector()), fd, -40.0 + 20.0 * sidx / max(1, cap_total))
        if k == "join":
            join_f = f
            kf_loc(root, f, base_root_loc + LD["__root%d" % b]); kf_loc(root, f + 8, base_root_loc + LD["__root%d" % b]); kf_loc(root, f + 60, base_root_loc)
        for h_ in st.get("pre", []):
            if h_.name not in shown: show_obj(h_, f + 1); shown.add(h_.name)
        for i, o in enumerate(lst):
            ts = t0 + i * stagger; te = ts + MOVE
            base = ORIG[o.name]
            if k in ("insert", "screw"): show_obj(o, ts)
            elif o.name not in shown: show_obj(o, ts); shown.add(o.name)
            _st = st.get("start", {}).get(o.name); _ds = st.get("dest", {}).get(o.name)
            kf_loc(o, ts, base + (local_delta(o, _st) if _st is not None else LD[o.name])); kf_loc(o, te, base + (local_delta(o, _ds) if _ds is not None else Vector((0, 0, 0))))
            if k == "screw":
                # правило: болт вращается только вокруг СВОЕЙ оси (R0 @ Rz), без учёта эйлеровых осей родителя; закручивание по ходу вперёд (по часовой со стороны головки)
                r0 = ORIGR[o.name].copy(); R0 = r0.to_matrix(); prev_e = r0.copy(); tst = ts + int(MOVE * 0.4); NSP = 8
                o.rotation_euler = r0; o.keyframe_insert("rotation_euler", frame=ts)
                for j_ in range(NSP + 1):
                    th_ = 4.0 * math.pi * (1.0 - j_ / NSP)
                    e_ = (R0 @ Matrix.Rotation(th_, 3, "Z")).to_euler(r0.order, prev_e); prev_e = e_
                    o.rotation_euler = e_; o.keyframe_insert("rotation_euler", frame=int(round(tst + (te - tst) * j_ / NSP)))
                o.rotation_euler = r0; o.keyframe_insert("rotation_euler", frame=te)
            o.location = base
        f += dur
    END_B = f + 20
    key_cam(F0, ctr + joff, dist, -42.0)
    if join_f is not None:
        key_cam(join_f + 8, ctr + joff, dist, -30.0); key_cam(join_f + 62, ctr, dist, -22.0)
    key_cam(END_B, ctr, max(480.0, dist * 0.62), -18.0)
    for o in objs:
        k = kinds[o.name]
        o.color = base_color(o, "part" if k == "frame" else k)
        o.keyframe_insert("color", frame=END_B)
        o.color = GHOST; o.keyframe_insert("color", frame=END_B + 1)
    manifest.append(dict(block=b, step=0, key="end", title="блок собран", frame=END_B, frames=20, n=0, text=""))
    frame = END_B + 22
    print("BLOCK", b, "frames", F0, "->", END_B)

f_final = frame
mk_text(("Сборка завершена: блоки 1–%d" % MAXBLOCK) if MINBLOCK <= 1 else ("Блок %d установлен на собранные блоки 1–%d" % (MAXBLOCK, MINBLOCK - 1)), f_final, f_final + 200, 1100.0)
key_cam(f_final, final_ctr, 1100.0, -42.0); key_cam(f_final + 190, final_ctr, 1100.0, 20.0)
for ob in bpy.data.objects:
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path in ("hide_viewport", "hide_render", "color"):
                for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
sc.frame_start, sc.frame_end = 1, f_final + 200
sc.frame_set(1)
sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = False
json.dump(manifest, open(BASE + "/tools/assembly_steps_manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(PATH_REPORT, open(BASE + "/tools/assembly_path_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("PATH_REPORT", len(PATH_REPORT), collections.Counter(x["status"] for x in PATH_REPORT))
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("ASSEMBLY_OK", sc.frame_end, round(sc.frame_end / FPS, 1), "s")
