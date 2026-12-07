# -*- coding: utf-8 -*-
"""
Blender Toolbox - из каких компонентов собираем.
  items(cat, in_stock)       - список компонентов (крепёж, гайки, вставки, подшипники, моторы, редукторы, шкивы, ремни, датчики...)
  get(id)                    - карточка: размеры, наличие, источник размеров, модель (STL), правила отверстий
  hole_for(id, purpose)      - размеры отверстия/кармана под компонент по текущему профилю допусков (asm_plus.set_profile)
  suggest_screw(stack, into) - какой винт из НАБОРА ВЛАДЕЛЬЦА подходит (нужную длину берёт только из того, что есть)
  add(id, name, location)    - вставить модель компонента в сцену Blender (с метками toolbox_id)
  place_in_hole(id, part, near, ...) - вставить компонент в отверстие детали сопряжением (соосность + глубина), вернёт DOF и зазор
  bom(objects)               - ведомость сцены по каталогу: что есть, чего нет в наличии, что не из набора владельца
  set_stock(id, qty, stock)  - обновить наличие (пишется в components/<id>.json)
  register(...)              - добавить новый компонент (замер владельца)
Каталог: catalog.json (правила) + components/<id>.json (по файлу на компонент) + models/*.stl.
"""
import json, os, re, struct, math, collections
import numpy as np
try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:                    # список, наличие, отверстия и подбор винта работают и без Blender
    bpy = None
try:
    import asm, asm_plus as P          # навык gec-assembly: профили допусков и сопряжения (нужны для place_in_hole)
except ImportError:
    asm = None
    class P:                           # без gec-assembly: профиль «точный» по умолчанию
        _profile = ["точный"]
        fits = dict(slide=0.10, press=0.0, motor=0.40, insert_hole_d=3.50)   # как профиль «точный» в gec-assembly
        @classmethod
        def profile(cls): return dict(fits=cls.fits)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMP = os.path.join(ROOT, "components")
_cat = {}

def load(force=False):
    if _cat and not force: return _cat
    d = json.load(open(os.path.join(ROOT, "catalog.json"), encoding="utf-8")); d["items"] = {}
    for fn in sorted(os.listdir(COMP)):
        if not fn.endswith(".json"): continue
        it = json.load(open(os.path.join(COMP, fn), encoding="utf-8"))
        if it.get("stl") and not os.path.isabs(it["stl"]): it["stl"] = os.path.join(ROOT, it["stl"])
        d["items"][it["id"]] = it
    _cat.clear(); _cat.update(d)
    return _cat

def items(cat=None, in_stock=None, text=None):
    out = []
    for it in load()["items"].values():
        if cat and it["category"] != cat: continue
        if in_stock is True and it["stock"] != "в наличии": continue
        if in_stock is False and it["stock"] == "в наличии": continue
        if text and text.lower() not in (it["id"] + " " + it["name"]).lower(): continue
        out.append(it)
    return out

def get(id):
    it = load()["items"].get(id)
    if it is None: raise KeyError("нет компонента %s (items() покажет список)" % id)
    return it

def _write(it):
    json.dump(it, open(os.path.join(COMP, it["id"] + ".json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    load(True)

def set_stock(id, qty=None, stock=None):
    it = json.load(open(os.path.join(COMP, id + ".json"), encoding="utf-8"))
    if qty is not None: it["qty"] = qty; it["stock"] = stock or ("в наличии" if qty > 0 else "нет в наличии")
    elif stock: it["stock"] = stock
    _write(it)

def register(id, category, name, dims, stl=None, stock="не подтверждено", source="замер владельца", note=""):
    """Добавить компонент: components/<id>.json, модель копируется в models/."""
    if not re.match(r"^[A-Za-z0-9_.-]+$", id): raise ValueError("id: только латиница, цифры, _ . -")
    if stl:
        import shutil
        dst = os.path.join(ROOT, "models", os.path.basename(stl))
        if os.path.abspath(stl) != os.path.abspath(dst): shutil.copy2(stl, dst)
        stl = "models/" + os.path.basename(stl)
    _write(dict(id=id, category=category, name=name, dims=dims, stl=stl, stock=stock, qty=None, source=source, note=note, use={}))


# ---------------------------------------------------------------- отверстия по профилю допусков
def hole_for(id, purpose=None):
    """
    Размеры отверстия/кармана под компонент (мм) по текущему профилю допусков.
    purpose: through | csk | cbore | insert | nut_pocket | bearing_seat | motor_pocket (по умолчанию - по типу компонента).
    """
    it = get(id); d = it["dims"]; f = P.profile()["fits"]; cat = it["category"]; pur = purpose or (it.get("use") or {}).get("hole") or (it.get("use") or {}).get("seat") or (it.get("use") or {}).get("pocket")
    if cat == "insert" or pur == "insert":
        dd = f["insert_hole_d"] if cat == "insert" else None
        if dd is None:                                         # установочный/резьбовой винт в готовую вставку: Ø3,6 как у вставки
            dd = f["insert_hole_d"]
        return dict(type="insert", diameter=round(dd, 2), depth=10.0 if cat == "insert" else round(d.get("total_len", 8) + 1.0, 1), note="владелец: Ø3,6, глубина 10 мм; профиль «%s»" % P._profile[0])
    if cat == "screw" or pur in ("through", "csk", "cbore"):
        thr = 2 * f["slide"] + 0.1; dia = d["d"] + thr
        if d.get("head") == "csk90": return dict(type="csk", through=round(dia, 2), csk_d=round(d["head_d"] + 0.3, 2), csk_angle=90, depth=round(d["head_h"], 2))
        if d.get("head") in ("round", "socket"): return dict(type="cbore", through=round(dia, 2), cbore_d=round(d["head_d"] + 0.4, 2), cbore_depth=round(d["head_h"] + 0.2, 2))
        return dict(type="through", through=round(dia, 2))
    if cat == "nut" or pur == "nut_pocket":
        return dict(type="nut_pocket", across_flats=round(d["af"] + 2 * f["slide"], 2), across_corners=round((d["af"] + 2 * f["slide"]) / math.cos(math.radians(30)), 2), depth=round(d["thickness"] + 0.3, 2), note="гайку можно впаять")
    if cat == "bearing" or pur == "bearing_seat":
        return dict(type="bearing_seat", diameter=round(d["od"] + 2 * f["press"], 2), depth=round(d["width"] + 0.2, 2), note="под запрессовку; для скольжения брать fit('slide')")
    if cat == "motor" or pur == "motor_pocket":
        return dict(type="motor_pocket", side=round(d["body"] + 2 * f["motor"], 2), pilot=round(d["pilot_d"] + 2 * f["slide"], 2), pilot_depth=round(d["pilot_h"] + 0.3, 2), length=round(d["length"] + 0.6, 2))
    raise ValueError("для %s правило отверстия не задано" % id)

# ---------------------------------------------------------------- подбор винта из набора владельца
THREAD_ENGAGE = dict(insert=5.7, nut=3.0, through_nut=3.0, tapped=6.0)      # зацепление резьбы (мм): вставка M3 5,7 (правило проекта), гайка ~ толщина+0,6

def suggest_screw(stack, into="insert", head="auto", only_stock=True, allow_longer=0.0):
    """
    stack - толщина прижимаемых слоёв (без вставки/гайки). into: insert (резьба в латунной вставке), nut (гайка M3 с обратной стороны).
    Возвращает подходящие винты из набора владельца по возрастанию длины: резьба >= stack + зацепление. head: 'csk' | 'round' | 'auto'.
    """
    need = stack + THREAD_ENGAGE["insert" if into == "insert" else "nut"]
    pool = [it for it in items("screw") if it["dims"].get("d") == 3.0 and it["dims"].get("head") in ("csk90", "round") and (it["stock"] == "в наличии" or not only_stock)]
    if head == "csk": pool = [x for x in pool if x["dims"]["head"] == "csk90"]
    if head == "round": pool = [x for x in pool if x["dims"]["head"] == "round"]
    ok = sorted([x for x in pool if x["dims"]["thread_len"] >= need - 1e-6], key=lambda x: x["dims"]["thread_len"])
    return dict(need_thread_mm=round(need, 2), options=[(x["id"], x["dims"]["thread_len"], x["dims"]["head"]) for x in ok[:4]],
                note=("нет винта подходящей длины в наборе: увеличить/уменьшить stack или докупить" if not ok else (("запас резьбы %.1f мм" % (ok[0]["dims"]["thread_len"] - need)) if ok else "")))

# ---------------------------------------------------------------- чтение STL без внешних библиотек
def read_stl(path):
    with open(path, "rb") as f: data = f.read()
    n = struct.unpack("<I", data[80:84])[0]
    if 84 + n * 50 == len(data):
        a = np.frombuffer(data, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=n, offset=84)
        T = a["v"].reshape(-1, 3, 3).astype(float)
    else:                                                                       # ASCII
        txt = data.decode("utf-8", "ignore"); vs = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", txt); T = np.array(vs, float).reshape(-1, 3, 3)
    V = T.reshape(-1, 3); uniq, inv = np.unique(np.round(V, 5), axis=0, return_inverse=True)
    return uniq, inv.reshape(-1, 3)

def add(id, name=None, location=(0, 0, 0), rotation=(0, 0, 0), collection=None):
    """Вставить модель компонента из STL в сцену. Объект получает метки toolbox_id, toolbox_cat, hardware_model; возвращает объект."""
    it = get(id)
    if not it.get("stl") or not os.path.exists(it["stl"]): raise FileNotFoundError("у компонента %s нет STL-модели (нужно создать генератором)" % id)
    V, F = read_stl(it["stl"]); me = bpy.data.meshes.new(name or id); me.from_pydata([tuple(v) for v in V.tolist()], [], [tuple(f) for f in F.tolist()]); me.update()
    o = bpy.data.objects.new(name or id, me); (collection or bpy.context.scene.collection).objects.link(o)
    o.location = location; o.rotation_euler = rotation
    o["toolbox_id"] = id; o["toolbox_cat"] = it["category"]; o["hardware_model"] = id
    return o


# ---------------------------------------------------------------- вставка в отверстие
def _shaft_of(obj, AM):
    """Ось компонента: цилиндр-вал по сетке, а если сетка с накаткой/многогранником его не даёт - собственная ось Z модели (в каталоге Z вдоль оси)."""
    sh = [c for c in AM.cylinders(obj) if c["kind"] == "shaft"]
    if sh: return max(sh, key=lambda c: c["length"])
    M = np.array(asm.wm(obj)); bb = np.array([M @ np.append(np.array(b), 1.0) for b in obj.bound_box])[:, :3]
    me = obj.data; V = np.array([tuple(v.co) for v in me.vertices]); ext = V.max(0) - V.min(0); cen = (V.max(0) + V.min(0)) / 2.0
    p = (M @ np.append(cen, 1.0))[:3]; n = M[:3, :3] @ np.array([0, 0, 1.0]); n /= np.linalg.norm(n)
    return dict(obj=obj.name, kind="shaft", r=float(max(ext[0], ext[1]) / 2.0), p=p.tolist(), n=n.tolist(), z0=float(V[:, 2].min()), z1=float(V[:, 2].max()), length=float(ext[2]), coverage=360, axis_local=2)


def place_in_hole(id, part, near, depth=None, from_side="auto", name=None):
    """
    Поставить компонент (болт/вставка/винт) в отверстие детали part, ближайшее к точке near (мир), соосно; глубина: depth - на сколько
    утопить конец вдоль оси относительно торца отверстия (None - торец компонента заподлицо с торцом отверстия).
    Осью компонента считается его собственная ось (по цилиндру). Возвращает dict(obj, dof_left, hole, fit_clearance).
    """
    import asm_mates as AM
    cyl = [c for c in AM.cylinders(part) if c["kind"] == "hole"]
    if not cyl: raise ValueError("в детали %s не найдено круглых отверстий" % part)
    nr = np.array(near); best = min(cyl, key=lambda c: np.linalg.norm(np.cross(nr - np.array(c["p"]), np.array(c["n"]))) + 0.001 * np.linalg.norm(nr - np.array(c["p"])))
    obj = add(id, name or id + "_в_" + part)
    shaft = _shaft_of(obj, AM)
    # начальная расстановка: ось компонента на ось отверстия
    nh = np.array(best["n"]); ns = np.array(shaft["n"]); R = np.eye(3)
    v = np.cross(ns, nh); c_ = float(np.dot(ns, nh))
    if np.linalg.norm(v) > 1e-9:
        vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); R = np.eye(3) + vx + vx @ vx * (1 - c_) / (np.linalg.norm(v) ** 2)
    elif c_ < 0: R = np.diag([1, -1, -1])
    M = np.array(asm.wm(obj)); Mn = np.eye(4); Mn[:3, :3] = R @ M[:3, :3]
    # сдвиг: центр оси компонента в центр отверстия
    pw = (np.array(Mn) @ np.append(np.linalg.inv(M) @ np.append(np.array(shaft["p"]), 1.0), 1.0))[:3] if False else None
    obj.matrix_world = Matrix(Mn.tolist()); bpy.context.view_layer.update()
    shaft = _shaft_of(obj, AM)
    obj.location = obj.location + Vector(np.array(best["p"]) - np.array(shaft["p"])); bpy.context.view_layer.update()
    shaft = _shaft_of(obj, AM)
    # сопряжение: соосность + торец (заподлицо) в МИРОВЫХ признаках; расстояние вдоль оси задаёт depth
    fitc = dict(hole=best, shaft=shaft, clearance=round(best["r"] - shaft["r"], 3))
    # выбрать торец отверстия, ближайший к головке/концу компонента
    hole_end = np.array(best["p"]) + nh * (best["length"] / 2.0); hole_end2 = np.array(best["p"]) - nh * (best["length"] / 2.0)
    sp = np.array(shaft["p"]); half = shaft["length"] / 2.0
    ends = [(hole_end, nh), (hole_end2, -nh)]
    e0, n0 = ends[0] if np.linalg.norm(sp - hole_end) < np.linalg.norm(sp - hole_end2) else ends[1]
    sn = np.array(shaft["n"]); sn = sn if np.dot(sn, n0) >= 0 else -sn
    tip_pt = sp + sn * half                                                      # конец компонента, смотрящий наружу из отверстия
    mates = AM.mate_concentric(fitc)[:1]
    mates.append(dict(type="plane_distance", value=float(-(depth or 0.0)) if depth is not None else 0.0, a=dict(obj=None, p=e0.tolist(), n=n0.tolist()),
                      b=dict(obj=obj.name, p=AM._to_local(obj.name, tip_pt), n=AM._dir_local(obj.name, n0)), opposed=False, name="торец у торца отверстия"))
    r = asm.solve_mates(obj.name, mates); st = AM.status(obj.name, mates)
    return dict(obj=obj, dof_left=r["dof_left"], residual=r["residual"], hole_r=best["r"], shaft_r=shaft["r"], fit_clearance=fitc["clearance"], mates=mates, status=st)


# ---------------------------------------------------------------- ведомость сцены
def _classify(name):
    """по имени объекта: ('screw', d, L) | ('insert', ...) | ('nut', ...) | None"""
    m = re.match(r"Болт_M(\d)x([\d.]+)", name)
    if m: return ("screw", int(m.group(1)), float(m.group(2)))
    m = re.match(r"Вставка_M(\d)", name)
    if m: return ("insert", int(m.group(1)), None)
    m = re.match(r"Гайка_M(\d)", name)
    if m: return ("nut", int(m.group(1)), None)
    return None

def bom(objects=None):
    """
    Ведомость сборки по каталогу. Для винтов по длине проверяется набор владельца (потай 6/8/10,5/15; круглая головка 12/20/25/35).
    Возвращает dict: lines (по позициям), not_in_set (что не из набора), counts.
    """
    objs = objects or [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_viewport]
    cnt = collections.Counter(); tags = collections.Counter(); lines = {}
    set_len = {3: {6, 8, 10.5, 15, 12, 20, 25, 35}}
    not_set = collections.Counter()
    for o in objs:
        tid = o.get("toolbox_id")
        if tid: cnt[tid] += 1; continue
        c = _classify(o.name)
        if c is None:
            hm = str(o.get("hardware_model", "") or "")
            if hm in load()["items"]: cnt[hm] += 1
            continue
        kind, d, L = c
        if kind == "screw":
            key = "M%d×%g" % (d, L); cnt[key] += 1
            ok = d == 3 and (L in set_len[3] or any(abs(L - x) < 1.6 for x in (6, 8, 10.5, 15)))      # потайной: полная длина = резьба + 1,5
            if not ok: not_set[key] += 1
        elif kind == "insert": cnt["вставка M%d" % d] += 1; (not_set.update(["вставка M%d" % d]) if d != 3 else None)
        elif kind == "nut": cnt["гайка M%d" % d] += 1; (not_set.update(["гайка M%d" % d]) if d != 3 else None)
    return dict(counts=dict(cnt), not_in_set=dict(not_set))
