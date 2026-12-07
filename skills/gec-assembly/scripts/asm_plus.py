# -*- coding: utf-8 -*-
"""
gec-assembly, часть 2: быстрое ядро и инженерные проверки.
  Rig            - быстрая кинематика (numpy, без пересчёта сцены), IK, пределы
  Collider2      - пересечения по ГЛУБИНЕ проникновения + минимальные зазоры + запас на допуски печати, с кэшем пар
  PROFILES       - уровни допусков 3D-печати (точный/обычный/грубый), подставляются в сопряжения и проверки
  sweep_axis     - свободный ход каждой оси до касания
  reach_cloud    - область достижимости (облако точек)
  loads          - моменты на осях от масс (с полезной нагрузкой)
  tolerance_mc   - Монте-Карло: разброс положения конца при допусках
  insertion_path - свободный путь вставки детали/узла (порядок сборки)
  export_urdf    - URDF (оси, пределы, массы), для MuJoCo/ROS
"""
import bpy, math, json, itertools, os, struct, random
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import asm
from asm import wm, set_pose, clear_anim, ctrl, JOINTS, LINK_ROOTS, EE, limits, link_index, _visible_meshes, _is_fast, RED

# ------------------------------------------------------------------ допуски печати
PROFILES = {
    # поля: xy_tol - разброс размера печати (+-), min_gap - минимальный зазор подвижных деталей, fits - зазоры посадок (мм на сторону)
    "точный":  dict(xy_tol=0.10, min_gap=0.30, interf_ok=0.05, fits=dict(press=0.0, slide=0.10, standard=0.20, loose=0.35, motor=0.40, insert_hole_d=3.50), min_wall=1.2),
    "обычный": dict(xy_tol=0.20, min_gap=0.50, interf_ok=0.10, fits=dict(press=0.05, slide=0.15, standard=0.30, loose=0.50, motor=0.50, insert_hole_d=3.60), min_wall=1.2),
    "грубый":  dict(xy_tol=0.30, min_gap=0.80, interf_ok=0.15, fits=dict(press=0.10, slide=0.25, standard=0.45, loose=0.70, motor=0.60, insert_hole_d=3.70), min_wall=1.6),
}
_profile = ["точный"]   # по умолчанию ВСЕГДА точный (решение владельца 03.12.2026)
def set_profile(name):
    assert name in PROFILES, "профили: %s" % list(PROFILES); _profile[0] = name
def profile(): return PROFILES[_profile[0]]
def fit(name):
    """зазор посадки по текущему профилю: fit('motor'), fit('slide'), ..."""
    return profile()["fits"][name]


# ------------------------------------------------------------------ быстрая кинематика
def _rz(a):
    c, s = math.cos(a), math.sin(a); M = np.eye(4); M[0, 0], M[0, 1], M[1, 0], M[1, 1] = c, -s, s, c; return M

class Rig:
    """
    Строит цепочку из драйверов сцены один раз; дальше позы считаются в numpy (мс вместо секунд).
    world(o, q) = M_звена(q) @ Rel_o, где Rel_o - положение детали в осях её звена при нулевой позе.
    """
    def __init__(self):
        clear_anim(); set_pose({k: 0.0 for k in JOINTS})
        self.W0 = [np.array(wm(bpy.data.objects["base_link"]))] + [np.array(wm(bpy.data.objects[n])) for n in LINK_ROOTS]
        self.P = [None] + [np.linalg.inv(self.W0[k - 1]) @ self.W0[k] for k in range(1, 7)]
        self.sign = []
        for n in LINK_ROOTS:
            ex = bpy.data.objects[n].animation_data.drivers[0].driver.expression.replace(" ", "")
            self.sign.append(-1.0 if ex.startswith("-") else 1.0)
        self.WEE = np.array(wm(bpy.data.objects[EE])); self.EEREL = np.linalg.inv(self.W0[6]) @ self.WEE
        self.lim = limits(); self.objs = {}
        for o in _visible_meshes():
            k = link_index(o); W = np.array(wm(o)); me = o.data; me.calc_loop_triangles()
            v = np.array([tuple(x.co) for x in me.vertices], float).reshape(-1, 3)
            f = [tuple(t.vertices) for t in me.loop_triangles]
            rel = (np.linalg.inv(self.W0[k]) @ W) if k > 0 else W
            self.objs[o.name] = dict(link=k, v=v, f=f, rel=rel, fast=_is_fast(o), hw=str(o.get("hardware_model", "") or ""))
    def fk(self, q):
        M = [self.W0[0]]
        for k in range(1, 7):
            M.append(M[k - 1] @ self.P[k] @ _rz(self.sign[k - 1] * math.radians(q.get(JOINTS[k - 1], 0.0))))
        return M
    def ee(self, q): return self.fk(q)[6] @ self.EEREL
    def obj_matrix(self, name, M): d = self.objs[name]; return (M[d["link"]] @ d["rel"]) if d["link"] > 0 else d["rel"]
    def obj_world(self, name, M):
        d = self.objs[name]; T = self.obj_matrix(name, M); return d["v"] @ T[:3, :3].T + T[:3, 3]
    def axis_world(self, k, q):
        """ось сустава k (1..6): (точка, направление) в мировых осях"""
        M = self.fk(q); T = M[k - 1] @ self.P[k]
        return T[:3, 3], T[:3, :3] @ np.array([0, 0, self.sign[k - 1]])
    # ---- IK
    def ik(self, target, q0=None, free=None, fixed=None, pos_only=False, w_rot=60.0, iters=200, tol=0.01, lam=4.0):
        """target - 4x4 numpy или Matrix. Возвращает (q, ошибка_мм, ошибка_угла_град, сошлось)."""
        T = np.array(target); q = dict(q0 or {k: 0.0 for k in JOINTS})
        free = [j for j in (free or JOINTS) if j not in (fixed or [])]
        def err(qq):
            E = self.ee(qq); e = list(T[:3, 3] - E[:3, 3])
            if not pos_only: e += list(w_rot * asm._rotvec(T[:3, :3] @ E[:3, :3].T))
            return np.array(e)
        h = 0.2
        for it in range(iters):
            e = err(q)
            if np.linalg.norm(e[:3]) < tol and (pos_only or np.linalg.norm(e[3:]) / w_rot < 1e-4): break
            J = np.zeros((len(e), len(free)))
            for i, j in enumerate(free):
                q2 = dict(q); q2[j] += h; J[:, i] = (err(q2) - e) / h
            dq = np.linalg.solve(J.T @ J + lam * np.eye(len(free)), -J.T @ e)
            for i, j in enumerate(free): q[j] = min(self.lim[j][1], max(self.lim[j][0], q[j] + float(dq[i])))
            lam = max(0.2, lam * 0.97)
        e = err(q); pe = float(np.linalg.norm(e[:3])); ae = 0.0 if pos_only else float(np.degrees(np.linalg.norm(e[3:]) / w_rot))
        return q, pe, ae, pe < 0.05 and ae < 0.05
    def apply(self, q): set_pose(q)


# ------------------------------------------------------------------ глубина проникновения и зазоры
_DIRS = [Vector((1, 0.0013, 0.0007)).normalized(), Vector((0.0009, 1, 0.0011)).normalized(), Vector((0.0005, 0.0012, 1)).normalized()]
def _inside(tree, p):
    votes = 0
    for d in _DIRS:
        o = Vector(p); n = 0
        for _ in range(64):
            h = tree.ray_cast(o, d)
            if h[0] is None: break
            n += 1; o = h[0] + d * 1e-4
        votes += n % 2
    return votes >= 2

def pair_depth(vA, fA, tA, vB, fB, tB, max_samples=250):
    """Глубина проникновения (мм) и число пересекающихся пар треугольников: насколько вершины одной детали заходят внутрь другой."""
    ov = tA.overlap(tB)
    if not ov: return 0, 0.0
    ia = sorted(set(a for a, _ in ov)); ib = sorted(set(b for _, b in ov))
    def deep(vP, fP, ids, treeQ):
        vi = sorted({i for t in ids for i in fP[t]})
        if len(vi) > max_samples: vi = vi[:: len(vi) // max_samples + 1]
        # точки вдоль рёбер пересекающихся треугольников: тонкая деталь (провод) может пройти сквозь стенку без единой вершины внутри
        te = ids[:: len(ids) // 60 + 1]; edge = []
        for t in te:
            i0, i1, i2 = fP[t]
            for x, y in ((i0, i1), (i1, i2), (i2, i0)):
                for k in (0.2, 0.35, 0.5, 0.65, 0.8): edge.append(vP[x] * (1 - k) + vP[y] * k)
        if len(edge) > 400: edge = edge[:: len(edge) // 400 + 1]
        d = 0.0
        for p in [vP[i].tolist() for i in vi] + [e.tolist() for e in edge]:
            if _inside(treeQ, p):
                h = treeQ.find_nearest(p)
                if h[0] is not None: d = max(d, h[3])
        return d
    return len(ov), max(deep(vA, fA, ia, tB), deep(vB, fB, ib, tA))

def min_gap_between(vA, tA, vB, tB, stride_pts=900):
    """Минимальное расстояние между поверхностями (оценка по вершинам в обе стороны)."""
    best = 1e9
    for vP, tQ in ((vA, tB), (vB, tA)):
        st = max(1, len(vP) // stride_pts)
        for i in range(0, len(vP), st):
            h = tQ.find_nearest(vP[i].tolist())
            if h[0] is not None and h[3] < best: best = h[3]
    return best

class Collider2:
    """
    Проверка: пересечения по глубине (не по числу треугольников), зазоры меньше min_gap профиля, риск по допускам.
    Конструктивные контакты запоминаются в базовой позе (глубина/зазор), ошибка - ухудшение относительно неё.
    Результат check(q): dict(collisions=[(a,b,depth)], tight=[(a,b,gap)], risk=[(a,b,gap)]).
    """
    def __init__(self, rig, base_q=None, include_fasteners=False, gap_probe=None):
        self.rig = rig; self.names = [n for n, d in rig.objs.items() if include_fasteners or not d["fast"]]
        self.gap_probe = gap_probe if gap_probe is not None else 4.0     # дальше этого зазор не считаем
        self._cache = {}; self.base = {}
        self.base = self._raw(base_q or {k: 0.0 for k in JOINTS}, record_all=True)
    def _raw(self, q, record_all=False):
        rig = self.rig; M = rig.fk(q); W = {}; bb = {}
        for n in self.names:
            v = rig.obj_world(n, M); W[n] = v; bb[n] = (v.min(0), v.max(0))
        trees = {}
        def T(n):
            if n not in trees: trees[n] = BVHTree.FromPolygons(W[n].tolist(), rig.objs[n]["f"])
            return trees[n]
        pr = self.gap_probe; res = {}
        for a, b in itertools.combinations(self.names, 2):
            ka, kb = rig.objs[a]["link"], rig.objs[b]["link"]
            if ka == kb: continue
            A, B = bb[a], bb[b]
            if (A[1] < B[0] - pr).any() or (B[1] < A[0] - pr).any(): continue
            ta, tb = rig.obj_matrix(a, M), rig.obj_matrix(b, M)
            key = (a, b, tuple(np.round(np.linalg.inv(M[ka]) @ M[kb], 3).ravel())) if ka > 0 and kb > 0 else (a, b, tuple(np.round(M[max(ka, kb)], 3).ravel()))
            if key in self._cache: res[(a, b)] = self._cache[key]; continue
            ncount, depth = pair_depth(W[a], rig.objs[a]["f"], T(a), W[b], rig.objs[b]["f"], T(b))
            gap = 0.0 if ncount else min_gap_between(W[a], T(a), W[b], T(b))
            self._cache[key] = (depth, gap, ncount); res[(a, b)] = (depth, gap, ncount)
        return res
    def check(self, q):
        prof = profile(); cur = self._raw(q); col, tight, risk = [], [], []
        for (a, b), (depth, gap, n) in cur.items():
            bd, bg, bn = self.base.get((a, b), (0.0, 1e9, 0))
            if n and depth > max(bd + prof["interf_ok"], prof["interf_ok"]): col.append((a, b, round(depth, 3)))
            elif not n or depth <= prof["interf_ok"]:
                g = gap if not n else 0.0
                if g < prof["min_gap"] and g < bg - 0.1 and gap < 1e8: tight.append((a, b, round(g, 3)))
                elif g < prof["min_gap"] + 2 * prof["xy_tol"] and g < bg - 0.1 and gap < 1e8: risk.append((a, b, round(g, 3)))
        return dict(collisions=sorted(col, key=lambda x: -x[2]), tight=sorted(tight, key=lambda x: x[2]), risk=sorted(risk, key=lambda x: x[2]))

ORANGE = (1.0, 0.55, 0.0, 1.0); YELLOW = (1.0, 0.9, 0.1, 1.0)
_saved = {}
def clear_highlight():
    for n, c in list(_saved.items()):
        o = bpy.data.objects.get(n)
        if o: o.color = c
    _saved.clear()
def highlight(result):
    """красный - пересечение, оранжевый - зазор меньше допустимого, жёлтый - риск по допускам печати"""
    clear_highlight()
    for key, col in (("risk", YELLOW), ("tight", ORANGE), ("collisions", RED)):
        for a, b, _ in result[key]:
            for n in (a, b):
                o = bpy.data.objects.get(n)
                if o is None: continue
                _saved.setdefault(n, tuple(o.color)); o.color = col

def static_scan(rig, q=None, only=None, min_depth=0.3, progress=None):
    """ВСЕ пересечения в позе q, включая постоянные (внутри одного звена и те, что Collider2 считает конструктивными).
    only - имена: проверять только пары с этими деталями. Крепёж не входит. Возвращает [(a, b, глубина_мм, пар_граней)]."""
    q = q or {k: 0.0 for k in JOINTS}; M = rig.fk(q); names = [n for n, d in rig.objs.items() if not d["fast"]]
    W = {n: rig.obj_world(n, M) for n in names}; bb = {n: (v.min(0), v.max(0)) for n, v in W.items() if len(v)}; trees = {}
    def T(n):
        if n not in trees: trees[n] = BVHTree.FromPolygons(W[n].tolist(), rig.objs[n]["f"])
        return trees[n]
    pairs = [(a, b) for a, b in itertools.combinations(list(bb), 2)
             if (not only or a in only or b in only) and not ((bb[a][1] < bb[b][0]).any() or (bb[b][1] < bb[a][0]).any())]
    out = []
    for i, (a, b) in enumerate(pairs):
        if progress and i % 20 == 0: progress(i, len(pairs))
        n, d = pair_depth(W[a], rig.objs[a]["f"], T(a), W[b], rig.objs[b]["f"], T(b))
        if n and d >= min_depth: out.append((a, b, round(float(d), 2), n))
    return sorted(out, key=lambda x: -x[2])

def sweep_axis(rig, col, joint, q0=None, step=2.0, limit=None):
    """Свободный ход оси от q0 в обе стороны до первой проблемы. Возвращает {'plus': (угол, причина), 'minus': (...)} - где ось упирается."""
    q0 = dict(q0 or {k: 0.0 for k in JOINTS}); lo, hi = rig.lim[joint]; out = {}
    for name, sgn, bound in (("plus", 1, hi), ("minus", -1, lo)):
        ang = q0[joint]; why = None
        while True:
            nxt = ang + sgn * step
            if (sgn > 0 and nxt > bound) or (sgn < 0 and nxt < bound): ang = bound; why = "предел оси"; break
            q = dict(q0); q[joint] = nxt; r = col.check(q)
            if r["collisions"]: why = "пересечение %s и %s (%.2f мм)" % r["collisions"][0]; break
            if r["tight"]: why = "зазор %.2f мм: %s и %s" % (r["tight"][0][2], r["tight"][0][0], r["tight"][0][1]); break
            ang = nxt
        out[name] = (round(ang, 1), why)
    return out


# ------------------------------------------------------------------ достижимость
def reach_cloud(rig, n=4000, seed=1, make_object=True, name="Достижимость", size=2.0, fixed=None):
    """Случайные позы в пределах осей -> положения конца. Создаёт объект-облако. Возвращает границы и число точек."""
    rnd = random.Random(seed); pts = []
    for _ in range(n):
        q = {j: (0.0 if fixed and j in fixed else rnd.uniform(*rig.lim[j])) for j in JOINTS}
        pts.append(rig.ee(q)[:3, 3])
    P = np.array(pts)
    if make_object:
        s = size; base = np.array([(s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0), (0, 0, s), (0, 0, -s)], float)
        faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
        V = []; F = []
        for i, p in enumerate(P[:: max(1, len(P) // 4000)]):
            b = len(V); V += [tuple(p + v) for v in base]; F += [tuple(b + x for x in f) for f in faces]
        me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
        old = bpy.data.objects.get(name)
        if old: bpy.data.objects.remove(old)
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.color = (0.1, 0.6, 1.0, 1.0)
    return dict(min=P.min(0).round(0).tolist(), max=P.max(0).round(0).tolist(), n=len(P), radius_max=float(np.linalg.norm(P - rig.W0[0][:3, 3], axis=1).max()))

def is_reachable(rig, point, tol=1.0):
    q, pe, ae, ok = rig.ik(np.block([[np.eye(3), np.array(point).reshape(3, 1)], [np.zeros((1, 3)), np.ones((1, 1))]]), pos_only=True)
    return pe < tol, q, pe


# ------------------------------------------------------------------ массы и моменты
HW_MASS = {"motor": 0.28, "gearbox": 0.25, "bearing": 0.02, "coupler": 0.03, "pulley": 0.02, "belt": 0.02, "sensor": 0.01, "plug": 0.01}
RHO_PRINT = 1.27e-3      # г/мм3 PETG
def _volume(v, f):
    P = v[np.array(f)]; return abs(float(np.einsum("ij,ij->i", P[:, 0], np.cross(P[:, 1], P[:, 2])).sum()) / 6.0)

def link_masses(rig, infill=0.4, payload_kg=0.0, payload_pos=None):
    """масса (кг) и центр масс (в осях звена при нуле) по звеньям; печатные детали - объём*плотность*заполнение, покупные - по таблице.
    Результат кэшируется в rig (расчёт объёмов сотен деталей дорогой; без кэша loads()/worst_loads() работали минутами)."""
    cache = rig.__dict__.setdefault("_mass_cache", {}); key = round(float(infill), 4)
    if key in cache: return cache[key]
    out = {k: [0.0, np.zeros(3)] for k in range(0, 8)}; per = {}
    for n, d in rig.objs.items():
        nm = n.lower()
        if d["fast"]: m = 0.0005
        elif d["hw"]:
            m = next((x for k, x in HW_MASS.items() if d["hw"].startswith(k + "_") or k in nm), None)
            m = m if m is not None else _volume(d["v"], d["f"]) * 7.85e-6 * 0.3
        elif "_motor_plug" in nm: m = 0.01
        elif nm.endswith("_motor"): m = 0.2 if "j6" in nm else 0.28
        elif "gearbox" in nm: m = 0.25
        else: m = _volume(d["v"], d["f"]) * RHO_PRINT * infill * 1e-3
        k = d["link"]; c = (d["rel"] @ np.append(d["v"].mean(0), 1.0))[:3]
        out[k][1] = (out[k][1] * out[k][0] + c * m) / max(out[k][0] + m, 1e-9); out[k][0] += m; per[n] = m
    cache[key] = (out, per)
    return out, per

def loads(rig, q, payload_kg=0.0, infill=0.4):
    """момент (Н*м) на каждой оси в позе q от силы тяжести масс звеньев ниже по цепочке и груза на конце; ось Z вверх"""
    masses, _ = link_masses(rig, infill); M = rig.fk(q); g = 9.81; res = {}
    com = {k: (M[k] @ np.append(masses[k][1], 1.0))[:3] / 1.0 if k > 0 else np.zeros(3) for k in range(1, 7)}
    ee = rig.ee(q)[:3, 3]
    for j in range(1, 7):
        p, a = rig.axis_world(j, q); tau = 0.0
        for k in range(j, 7):
            m = masses[k][0] if k < 6 else masses[6][0] + masses[7][0]
            tau += float(np.dot(np.cross((com[k] - p) / 1000.0, np.array([0, 0, -m * g])), a))
        tau += float(np.dot(np.cross((ee - p) / 1000.0, np.array([0, 0, -payload_kg * g])), a))
        res["J%d" % j] = tau
    return res

def worst_loads(rig, n=3000, payload_kg=0.0, seed=2, infill=0.4):
    rnd = random.Random(seed); worst = {"J%d" % j: (0.0, None) for j in range(1, 7)}
    for _ in range(n):
        q = {j: rnd.uniform(*rig.lim[j]) for j in JOINTS}; L = loads(rig, q, payload_kg, infill)
        for k, t in L.items():
            if abs(t) > abs(worst[k][0]): worst[k] = (t, {a: round(b) for a, b in q.items()})
    return worst


# ------------------------------------------------------------------ допуски
def tolerance_mc(rig, q, n=500, seed=3):
    """Монте-Карло: каждое звено получает случайное смещение (+-xy_tol, равномерно) и поворот (xy_tol/100 рад на 100 мм), результат - разброс положения конца."""
    prof = profile(); tol = prof["xy_tol"]; rnd = np.random.default_rng(seed); out = []
    M = rig.fk(q); base = (M[6] @ rig.EEREL)[:3, 3]
    for _ in range(n):
        Mp = [M[0]]
        for k in range(1, 7):
            dt = np.eye(4); dt[:3, 3] = rnd.uniform(-tol, tol, 3)
            ang = rnd.uniform(-tol / 100.0, tol / 100.0, 3)
            R = (Matrix.Rotation(ang[2], 3, 'Z') @ Matrix.Rotation(ang[1], 3, 'Y') @ Matrix.Rotation(ang[0], 3, 'X')); dt[:3, :3] = np.array(R)
            Mp.append(Mp[k - 1] @ rig.P[k] @ dt @ _rz(rig.sign[k - 1] * math.radians(q.get(JOINTS[k - 1], 0.0))))
        out.append((Mp[6] @ rig.EEREL)[:3, 3] - base)
    D = np.array(out); r = np.linalg.norm(D, axis=1)
    return dict(sigma_xyz=D.std(0).round(3).tolist(), max_mm=round(float(r.max()), 3), p95_mm=round(float(np.percentile(r, 95)), 3), profile=_profile[0])

def stackup(gaps, tol=None):
    """Цепочка зазоров: worst-case и RSS при допуске tol на каждом звене (по умолчанию xy_tol профиля)"""
    t = profile()["xy_tol"] if tol is None else tol; nom = sum(gaps); wc = len(gaps) * t; rss = t * math.sqrt(len(gaps))
    return dict(nominal=nom, worst_min=nom - wc, rss_min=nom - rss)


# ------------------------------------------------------------------ путь вставки и порядок сборки
def insertion_path(rig, moving, installed, q=None, length=70.0, samples=20, dirs=None, tol_depth=None):
    """
    Найти направление, по которому деталь/узел `moving` (список имён) можно вынуть (и значит вставить) из места без пересечений
    с уже установленными `installed`. Направления: оси мира и оси деталей. Допустимая глубина - interf_ok профиля.
    Возвращает (лучшее направление или None, таблица {направление: максимальная глубина}).
    """
    tol = profile()["interf_ok"] if tol_depth is None else tol_depth; q = q or {k: 0.0 for k in JOINTS}; M = rig.fk(q)
    Wm = {n: rig.obj_world(n, M) for n in moving}; Wi = {n: rig.obj_world(n, M) for n in installed}
    Ti = {n: BVHTree.FromPolygons(Wi[n].tolist(), rig.objs[n]["f"]) for n in installed}
    cands = {}
    for nm, d in (("+x", (1, 0, 0)), ("-x", (-1, 0, 0)), ("+y", (0, 1, 0)), ("-y", (0, -1, 0)), ("+z", (0, 0, 1)), ("-z", (0, 0, -1))): cands[nm] = np.array(d, float)
    for k, d in (dirs or {}).items(): cands[k] = np.array(d, float) / np.linalg.norm(d)
    table = {}
    for nm, d in cands.items():
        worst = 0.0
        for s in range(1, samples + 1):
            t = length * s / samples
            for a in moving:
                va = Wm[a] + d * t; ta = BVHTree.FromPolygons(va.tolist(), rig.objs[a]["f"])
                for b in installed:
                    A0, A1 = va.min(0), va.max(0); B0, B1 = Wi[b].min(0), Wi[b].max(0)
                    if (A1 < B0).any() or (B1 < A0).any(): continue
                    nn, dep = pair_depth(va, rig.objs[a]["f"], ta, Wi[b], rig.objs[b]["f"], Ti[b])
                    worst = max(worst, dep)
            if worst > tol: break
        table[nm] = round(worst, 3)
    ok = [k for k, v in table.items() if v <= tol]
    return (ok[0] if ok else None), table


# ------------------------------------------------------------------ экспорт URDF
def _stl(path, V, F):
    T = V[np.array(F)]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    with open(path, "wb") as f:
        f.write(b"gec-assembly".ljust(80, b" ")); f.write(struct.pack("<I", len(F)))
        for i in range(len(F)): f.write(struct.pack("<12fH", *n[i], *T[i].ravel(), 0))

def export_urdf(rig, path, meshes=False, infill=0.4):
    """URDF: звенья base..link6, оси из драйверов, пределы из свойств, массы и центры масс. meshes=True пишет STL звеньев (в осях звена, мм) рядом."""
    d = os.path.dirname(path); masses, _ = link_masses(rig, infill); names = ["base"] + ["link%d" % k for k in range(1, 7)] + ["tool"]
    X = ['<?xml version="1.0"?>', '<robot name="PAROL6">']
    for k in range(0, 8):
        m, c = masses[k]; X.append('  <link name="%s">' % names[k])
        X.append('    <inertial><origin xyz="%.5f %.5f %.5f"/><mass value="%.4f"/><inertia ixx="1e-4" iyy="1e-4" izz="1e-4" ixy="0" ixz="0" iyz="0"/></inertial>' % (*(c / 1000.0), max(m, 1e-4)))
        if meshes:
            vs, fs, off = [], [], 0
            for n, o in rig.objs.items():
                if o["link"] != k or o["fast"]: continue
                v = o["v"] @ o["rel"][:3, :3].T + o["rel"][:3, 3]
                vs.append(v); fs += [(a + off, b + off, cc + off) for a, b, cc in o["f"]]; off += len(v)
            if vs:
                fn = "%s.stl" % names[k]; _stl(os.path.join(d, fn), np.vstack(vs), fs)
                X.append('    <visual><geometry><mesh filename="%s" scale="0.001 0.001 0.001"/></geometry></visual>' % fn)
        X.append('  </link>')
    for k in range(1, 7):
        T = rig.P[k]; R = Matrix(T[:3, :3].tolist()).to_euler('XYZ'); lo, hi = rig.lim["J%d" % k]
        s = rig.sign[k - 1]
        X.append('  <joint name="J%d" type="revolute"><parent link="%s"/><child link="%s"/><origin xyz="%.5f %.5f %.5f" rpy="%.6f %.6f %.6f"/><axis xyz="0 0 %d"/><limit lower="%.5f" upper="%.5f" effort="10" velocity="3"/></joint>' %
                 (k, names[k - 1], names[k], *(T[:3, 3] / 1000.0), R.x, R.y, R.z, int(s), math.radians(lo), math.radians(hi)))
    E = rig.EEREL; Re = Matrix(E[:3, :3].tolist()).to_euler('XYZ')
    X.append('  <joint name="tool_fixed" type="fixed"><parent link="link6"/><child link="tool"/><origin xyz="%.5f %.5f %.5f" rpy="%.6f %.6f %.6f"/></joint>' % (*(E[:3, 3] / 1000.0), Re.x, Re.y, Re.z))
    X.append("</robot>")
    open(path, "w", encoding="utf-8").write("\n".join(X)); return path
