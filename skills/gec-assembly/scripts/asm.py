# -*- coding: utf-8 -*-
"""
Навык сборки для Blender (gec-assembly): сопряжения как в SolidWorks, фиксация/свобода осей,
перетаскивание за конечное звено (IK) с пределами, проверка и подсветка пересечений, запись анимации.

Использование (внутри Blender, в том числе --background):
    import sys; sys.path.insert(0, "G:/GEC/PAROL/3D/tools/assembly_skill"); import asm
Описание в SKILL.md рядом (gec-assembly).
"""
import bpy, math, json, itertools
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

CTRL = "УПРАВЛЕНИЕ_суставами"
JOINTS = ["J1", "J2", "J3", "J4", "J5", "J6"]          # оси манипулятора (J0 - рельс, отдельно)
LINK_ROOTS = ["J_L1", "J_L2", "J_L3", "J_L4", "J_L5", "J_L6"]
EE = "Концевой_узел_G"
HIDE_PREFIX = ("hole_", "URDF_", "Подпись", "Поле_", "Луч_", "Траектор", "Объект", "Место_", "Граница_", "Круг_", "Предел_",
               "Рабочее", "Рабочий", "Дуга_", "Размер_", "Контур", "Рамка", "Стол", "rail_", "Рельс_", "Кабель", "ee_Скоба")
FASTENER_PREFIX = ("Болт_", "Вставка_", "Гайка_", "screw_", "Шайба")


# ---------------------------------------------------------------- суставы и поза
def ctrl():
    return bpy.data.objects[CTRL]

def clear_anim():
    c = ctrl()
    if c.animation_data: c.animation_data.action = None

def limits():
    """Пределы сустава (градусы) из мягких границ свойств управляющего объекта."""
    c = ctrl(); out = {}
    for k in JOINTS:
        d = c.id_properties_ui(k).as_dict()
        out[k] = (d.get("soft_min", d.get("min", -360.0)), d.get("soft_max", d.get("max", 360.0)))
    return out

def get_pose():
    c = ctrl(); return {k: float(c[k]) for k in JOINTS}

def set_pose(q):
    c = ctrl()
    for k, v in q.items(): c[k] = float(v)
    c.update_tag()
    bpy.context.view_layer.update()

def wm(o):
    """мировая матрица объекта С УЧЁТОМ драйверов (вычисленная)"""
    return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

def ee_matrix():
    return wm(bpy.data.objects[EE])


# ---------------------------------------------------------------- IK (тянем за конечное звено)
def _rotvec(R):
    """вектор поворота (ось*угол) из матрицы 3x3 (numpy)"""
    c = (np.trace(R) - 1.0) / 2.0; c = max(-1.0, min(1.0, c)); ang = math.acos(c)
    if ang < 1e-9: return np.zeros(3)
    if abs(ang - math.pi) < 1e-5:
        w, v = np.linalg.eigh((R + R.T) / 2.0); ax = v[:, np.argmax(w)]; return ax * ang
    ax = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2.0 * math.sin(ang))
    return ax * ang

def _err(target, pos_only, w_rot):
    M = ee_matrix(); p = np.array(M.translation); T = np.array(target.translation)
    e = list(T - p)
    if not pos_only:
        R = np.array(M.to_3x3()); Rt = np.array(target.to_3x3()); e += list(w_rot * _rotvec(Rt @ R.T))
    return np.array(e)

def solve_ik(target, free=None, fixed=None, pos_only=False, w_rot=60.0, iters=120, tol=0.05, lam=8.0, q0=None):
    """
    Поворачивает свободные оси так, чтобы конечное звено пришло в target (Matrix мировой).
    free  - список осей, которые можно крутить (по умолчанию все); fixed - оси, которые заморожены на текущем значении.
    Пределы берутся из limits(). Возвращает (q, ошибка_мм, сошлось). Состояние сцены остаётся в найденной позе.
    """
    lim = limits(); q = dict(q0 or get_pose())
    free = [j for j in (free or JOINTS) if j not in (fixed or [])]
    set_pose(q); h = 0.4
    for it in range(iters):
        e = _err(target, pos_only, w_rot)
        if np.linalg.norm(e[:3]) < tol and (pos_only or np.linalg.norm(e[3:]) / w_rot < 1e-4): break
        J = np.zeros((len(e), len(free)))
        for i, j in enumerate(free):
            q2 = dict(q); q2[j] += h; set_pose(q2); J[:, i] = (_err(target, pos_only, w_rot) - e) / h
        set_pose(q)
        dq = np.linalg.solve(J.T @ J + lam * np.eye(len(free)), -J.T @ e)       # J = d(e)/dq, e = цель - положение: шаг Левенберга-Марквардта
        for i, j in enumerate(free):
            q[j] = min(lim[j][1], max(lim[j][0], q[j] + float(dq[i])))
        set_pose(q); lam = max(0.5, lam * 0.97)
    e = _err(target, pos_only, w_rot)
    return q, float(np.linalg.norm(e[:3])), bool(np.linalg.norm(e[:3]) < max(tol, 0.2))


# ---------------------------------------------------------------- пересечения и подсветка
def _visible_meshes():
    r = []
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name.startswith(HIDE_PREFIX): continue
        if o.hide_viewport or o.hide_render or not o.visible_get(): continue
        r.append(o)
    return r

def link_index(o):
    """Номер звена (0 = основание/рельс, 1..6 = J_L1..J_L6) по цепочке родителей."""
    p = o
    while p is not None:
        if p.name in LINK_ROOTS: return LINK_ROOTS.index(p.name) + 1
        p = p.parent
    return 0

def _is_fast(o): return o.name.startswith(FASTENER_PREFIX)

class Collider:
    """
    Находит пересечения между деталями РАЗНЫХ звеньев (внутри одного звена детали едут вместе).
    Конструктивные контакты (посадки, болты в отверстиях) запоминаются в базовой позе и не считаются ошибкой:
    ошибка - это новая пара или заметный рост пересечения относительно базовой позы.
    """
    def __init__(self, base_pose=None, rel=1.6, absn=100, include_fasteners=False):
        self.objs = [o for o in _visible_meshes() if include_fasteners or not _is_fast(o)]
        self.link = {o.name: link_index(o) for o in self.objs}
        self.local = {}
        for o in self.objs:
            me = o.data; me.calc_loop_triangles()
            self.local[o.name] = (np.array([tuple(v.co) for v in me.vertices], float).reshape(-1, 3),
                                  [tuple(t.vertices) for t in me.loop_triangles])
        self.rel, self.absn = rel, absn
        keep = get_pose()
        set_pose(base_pose or {k: 0.0 for k in JOINTS})
        self.base = self._raw()
        set_pose(keep)

    def _world(self, o):
        M = np.array(wm(o)); v, f = self.local[o.name]
        return v @ M[:3, :3].T + M[:3, 3], f

    def _raw(self):
        cache, bb = {}, {}
        for o in self.objs:
            v, f = self._world(o); cache[o.name] = (v, f); bb[o.name] = (v.min(0), v.max(0))
        trees = {}
        def T(n):
            if n not in trees: v, f = cache[n]; trees[n] = BVHTree.FromPolygons(v.tolist(), f)
            return trees[n]
        res = {}
        for a, b in itertools.combinations(self.objs, 2):
            if self.link[a.name] == self.link[b.name]: continue
            A, B = bb[a.name], bb[b.name]
            if (A[1] < B[0] - 0.01).any() or (B[1] < A[0] - 0.01).any(): continue
            n = len(T(a.name).overlap(T(b.name)))
            if n: res[(a.name, b.name)] = n
        return res

    def check(self):
        """Список (деталь_A, деталь_B, число_пересекающихся_треугольников) - только то, чего не было в базовой позе."""
        cur = self._raw(); bad = []
        for k, n in cur.items():
            b0 = self.base.get(k, 0)
            if n > b0 * self.rel + self.absn: bad.append((k[0], k[1], n))
        return sorted(bad, key=lambda x: -x[2])

_saved_colors = {}
RED = (1.0, 0.05, 0.05, 1.0)

def highlight(pairs):
    """Красит пересекающиеся детали красным (object.color: виден в Workbench/Solid с цветом 'Object'). Прежний цвет запоминается."""
    names = {n for p in pairs for n in p[:2]}
    for n in names:
        o = bpy.data.objects[n]
        if n not in _saved_colors: _saved_colors[n] = tuple(o.color)
        o.color = RED
    return names

def clear_highlight():
    for n, c in list(_saved_colors.items()):
        o = bpy.data.objects.get(n)
        if o: o.color = c
    _saved_colors.clear()

def check_and_highlight(col):
    clear_highlight(); bad = col.check(); highlight(bad); return bad


# ---------------------------------------------------------------- движение и запись анимации
def bake_motion(waypoints, steps_per_seg=24, start_frame=1, free=None, fixed=None, pos_only=False, collider=None, mark_collisions=True):
    """
    waypoints - список целевых матриц конечного звена (Matrix) или поз (dict J1..J6).
    Для матриц решается IK, затем ключи ставятся на управляющий объект (суставы едут по своим осям).
    Если передан collider, кадры с пересечениями подсвечиваются красным (ключи object.color) и попадают в отчёт.
    Возвращает отчёт: список кадров с пересечениями и ошибки IK.
    """
    c = ctrl(); clear_anim(); lim = limits()
    poses = []
    q = get_pose(); start_pose = dict(q)
    for w in waypoints:
        if isinstance(w, dict): q = dict(q); q.update(w)
        else: q, err, ok = solve_ik(w, free=free, fixed=fixed, pos_only=pos_only, q0=q)
        poses.append(dict(q))
    report = dict(collisions=[], ik_fail=[])
    frame = start_frame
    seq = [start_pose] + poses
    for a, b in zip(seq[:-1], seq[1:]):
        for s in range(1, steps_per_seg + 1):
            t = s / steps_per_seg; t = t * t * (3 - 2 * t)
            q = {k: a[k] + (b[k] - a[k]) * t for k in JOINTS}
            set_pose(q)
            for k in JOINTS: c[k] = q[k]; c.keyframe_insert('["%s"]' % k, frame=frame)
            if collider is not None:
                bad = collider.check()
                if bad:
                    report["collisions"].append(dict(frame=frame, pairs=[(x[0], x[1], x[2]) for x in bad[:6]]))
                    if mark_collisions:
                        for n in {n for p in bad for n in p[:2]}:
                            o = bpy.data.objects[n]; o.color = RED; o.keyframe_insert("color", frame=frame)
            frame += 1
    bpy.context.scene.frame_start = start_frame; bpy.context.scene.frame_end = frame
    return report

def live_ik(*a, **k):
    """УБРАНО: обработчик depsgraph_update ронял Blender. Тянуть мышью - панель «Сборка», удерживать Q (asm_ui / asm_drag)."""
    raise RuntimeError("live_ik убран (ронял Blender). Используйте панель «Сборка»: удерживайте Q в 3D-виде.")

def live_ik_off():
    for h in list(bpy.app.handlers.depsgraph_update_post):
        if getattr(h, "__name__", "") == "asm_live_ik": bpy.app.handlers.depsgraph_update_post.remove(h)


# ---------------------------------------------------------------- сопряжения (как в SolidWorks)
"""
Сопряжение задаётся словарём:
  type: "plane_coincident" | "plane_distance" | "parallel" | "axis_concentric" | "point_coincident" | "angle"
  a, b: {"obj": имя или None (мир), "p": [x,y,z] точка в осях объекта, "n": [x,y,z] нормаль плоскости или направление оси}
  value: расстояние в мм (для plane_distance; зазор) или угол в градусах (angle)
Двигается объект moving; остальные (по a/b) считаются закреплёнными. Решение: Гаусс-Ньютон по 6 степеням свободы.
Возвращает положение и число оставшихся степеней свободы (по рангу якобиана), список невыполненных сопряжений.
"""
def _feat(spec, mov_name, M_mov):
    """мировые точка и направление признака; если признак на двигаемом объекте - берём M_mov"""
    p = Vector(spec["p"]); n = Vector(spec.get("n", (0, 0, 1))).normalized()
    name = spec.get("obj")
    if name is None: return p, n
    M = M_mov if name == mov_name else wm(bpy.data.objects[name])
    return M @ p, (M.to_3x3() @ n).normalized()

def _residuals(mates, mov_name, M):
    r = []
    for m in mates:
        pa, na = _feat(m["a"], mov_name, M); pb, nb = _feat(m["b"], mov_name, M); t = m["type"]; v = float(m.get("value", 0.0))
        if t in ("plane_coincident", "plane_distance"):
            d = v if t == "plane_distance" else 0.0
            r.append(na.dot(pb - pa) - d)                              # расстояние по нормали
            r += list(na.cross(nb) * 30.0 if nb.dot(na) >= 0 else (-na).cross(nb) * 30.0)   # плоскости параллельны (любая ориентация нормалей)
            if m.get("opposed", True) and nb.dot(na) > 0: r.append(30.0 * (nb.dot(na)))        # лицом друг к другу
        elif t == "parallel":
            r += list(na.cross(nb) * 30.0)
        elif t == "axis_concentric":
            r += list((pb - pa).cross(na) * 1.0)                       # точка b лежит на оси a
            r += list(na.cross(nb) * 30.0)                             # оси параллельны
        elif t == "point_coincident":
            r += list(pb - pa)
        elif t == "angle":
            r.append(30.0 * (math.degrees(math.acos(max(-1.0, min(1.0, na.dot(nb))))) - v) * math.pi / 180.0)
    return np.array(r, float)

def _pose_matrix(M0, x):
    """приращение в мировых осях: поворот вокруг начала ОБЪЕКТА (а не мира - иначе плохо обусловлено далеко от начала координат), затем сдвиг"""
    R = Matrix.Rotation(x[2], 4, 'Z') @ Matrix.Rotation(x[1], 4, 'Y') @ Matrix.Rotation(x[0], 4, 'X')
    c = M0.translation.copy()
    return Matrix.Translation(Vector(x[3:6]) + c) @ R @ Matrix.Translation(-c) @ M0

def solve_mates(moving, mates, max_iter=60, tol=1e-4, apply=True):
    mov = bpy.data.objects[moving]; M0 = wm(mov)
    x = np.zeros(6); lam = 1e-3
    def res(xx): return _residuals(mates, moving, _pose_matrix(M0, xx))
    r = res(x)
    for _ in range(max_iter):
        if np.linalg.norm(r) < tol: break
        J = np.zeros((len(r), 6)); h = 1e-3          # шаг не меньше 1e-3: матрицы Blender в float32, на координатах ~300 мм меньший шаг теряется
        for i in range(6):
            x2 = x.copy(); x2[i] += h; J[:, i] = (res(x2) - r) / h
        dx = np.linalg.solve(J.T @ J + lam * np.eye(6), -J.T @ r); x = x + dx; r = res(x)
    J = np.zeros((len(r), 6))
    for i in range(6):
        x2 = x.copy(); x2[i] += 1e-3; J[:, i] = (res(x2) - r) / 1e-3
    sv = np.linalg.svd(J, compute_uv=False); dof = int(6 - np.sum(sv > 1e-3 * max(1.0, sv.max())))
    M = _pose_matrix(M0, x)
    if apply: mov.matrix_world = M; bpy.context.view_layer.update()
    failed = []
    # какие сопряжения не выполнены
    for m in mates:
        if np.linalg.norm(_residuals([m], moving, M)) > 1e-2: failed.append(m)
    return dict(dof_left=dof, residual=float(np.linalg.norm(r)), failed=failed, matrix=M)

# ---------------------------------------------------------------- признаки из сетки
def planar_faces(obj, min_area=50.0, tol_deg=2.0, tol_off=0.05):
    """Плоские грани сетки: список (центр, нормаль, площадь) в МИРОВЫХ осях, по убыванию площади."""
    me = obj.data; me.calc_loop_triangles(); M = obj.matrix_world
    V = np.array([tuple(M @ v.co) for v in me.vertices]); F = np.array([tuple(t.vertices) for t in me.loop_triangles])
    P = V[F]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(n, axis=1) / 2; n = n / (2 * A[:, None] + 1e-12)
    cen = P.mean(1); off = (n * cen).sum(1); used = np.zeros(len(F), bool); out = []
    for i in np.argsort(-A):
        if used[i] or A[i] < 1e-3: continue
        m = (~used) & ((n @ n[i]) > math.cos(math.radians(tol_deg))) & (abs(off - off[i]) < tol_off)
        used |= m; area = A[m].sum()
        if area >= min_area: out.append((tuple((cen[m] * A[m][:, None]).sum(0) / area), tuple(n[i]), float(area)))
    return sorted(out, key=lambda x: -x[2])
