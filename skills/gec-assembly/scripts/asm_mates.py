# -*- coding: utf-8 -*-
"""
gec-assembly, часть 3: сопряжения по признакам детали.
  cylinders(obj)         - оси отверстий и валов из сетки (окружность + высота, отверстие/вал, радиус)
  find_fits(A, B)        - подбор пар отверстие-вал по радиусам и посадке профиля допусков (болт-вставка, вал-подшипник)
  mate_concentric(...)   - готовое сопряжение соосности + совмещение торцов/глубина вставки
  mate_stack(...)        - сопряжение "деталь на плоскости" с зазором по посадке профиля
  save_mates/load_mates, copy_mates, status(), dof()
  explode/implode        - взрыв-схема и сборка обратно
"""
import bpy, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import asm, asm_plus as P
from asm import wm, solve_mates, _residuals, _pose_matrix

# ------------------------------------------------------------------ цилиндры
def cylinders(obj, min_r=0.6, max_r=80.0, fit_tol=0.05, min_height=0.8):
    """
    Круглые отверстия и валы детали. Возвращает список dict в МИРОВЫХ осях:
    {obj, kind('hole'|'shaft'), r, p (точка на оси, в середине), n (направление), z0, z1 (концы по оси, мм), coverage (градусы дуги)}.
    Метод: боковые грани, перпендикулярные локальной оси X/Y/Z, группируются по связности, по ним подгоняется окружность.
    Оси, не совпадающие с локальными осями объекта, не ищутся (для наклонных отверстий нужен повёрнутый объект).
    """
    o = obj if not isinstance(obj, str) else bpy.data.objects[obj]
    me = o.data; me.calc_loop_triangles()
    V = np.array([tuple(v.co) for v in me.vertices], float).reshape(-1, 3); F = np.array([tuple(t.vertices) for t in me.loop_triangles])
    Pt = V[F]; n = np.cross(Pt[:, 1] - Pt[:, 0], Pt[:, 2] - Pt[:, 0]); A = np.linalg.norm(n, axis=1); n = n / (A[:, None] + 1e-12)
    M = np.array(wm(o)); out = []; bvh = None
    for ai in range(3):
        d = np.eye(3)[ai]; oth = [i for i in range(3) if i != ai]
        idx = np.where(abs(n[:, ai]) < 0.12)[0]
        if len(idx) < 8: continue
        # связные компоненты по общим вершинам
        parent = {}
        def find(x):
            while parent.setdefault(x, x) != x: parent[x] = parent[parent[x]]; x = parent[x]
            return x
        for t in idx:
            a, b, c = F[t]; ra, rb, rc = find(int(a)), find(int(b)), find(int(c)); parent[rb] = ra; parent[find(rc)] = ra
        comps = {}
        for t in idx: comps.setdefault(find(int(F[t][0])), []).append(t)
        for tris in comps.values():
            if len(tris) < 8: continue
            vi = np.unique(F[tris].ravel()); X = V[vi][:, oth]
            Am = np.c_[2 * X, np.ones(len(X))]; bv = (X ** 2).sum(1)
            try: sol, *_ = np.linalg.lstsq(Am, bv, rcond=None)
            except Exception: continue
            c0 = sol[:2]; r2 = sol[2] + (c0 ** 2).sum()
            if r2 <= 0: continue
            r = math.sqrt(r2)
            if not (min_r <= r <= max_r): continue
            dist = np.linalg.norm(X - c0, axis=1)
            if np.abs(dist - r).mean() > fit_tol * max(r, 2.0): continue
            ang = np.sort(np.arctan2(X[:, 1] - c0[1], X[:, 0] - c0[0])); gaps = np.diff(np.r_[ang, ang[0] + 2 * math.pi])
            cov = 360.0 - math.degrees(gaps.max())
            if cov < 120.0: continue
            zs = V[vi][:, ai]; z0, z1 = float(zs.min()), float(zs.max())
            if z1 - z0 < min_height: continue
            cen3 = np.zeros(3); cen3[oth] = c0; cen3[ai] = (z0 + z1) / 2.0
            tc = Pt[tris].mean(1); radial = tc - cen3; radial[:, ai] = 0
            rl = np.linalg.norm(radial, axis=1) + 1e-12; rh = radial / rl[:, None]
            if np.median(rl) < 0.96 * r: continue                          # центры граней должны лежать на окружности (у квадрата они ближе к центру)
            align = np.abs(np.einsum("ij,ij->i", n[tris], rh))
            if np.average(align, weights=A[tris]) < 0.93 or (align > 0.9).mean() < 0.8: continue      # нормали граней должны смотреть вдоль радиуса (иначе это прямоугольник, а не цилиндр)
            # отверстие или вал: точка чуть снаружи цилиндрической поверхности лежит в материале (отверстие) или нет (вал)
            probe = tc[int(np.argmax(A[tris]))].copy(); rr = probe - cen3; rr[ai] = 0; rr = rr / (np.linalg.norm(rr) + 1e-12)
            probe = cen3 + rr * (r + 0.25); probe[ai] = (z0 + z1) / 2.0
            if bvh is None: bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
            votes = 0
            for dd in ((1, 0.0013, 0.0007), (0.0009, 1, 0.0011), (0.0005, 0.0012, 1)):
                oo = Vector(probe); dv = Vector(dd).normalized(); cnt = 0
                for _ in range(48):
                    h = bvh.ray_cast(oo, dv)
                    if h[0] is None: break
                    cnt += 1; oo = h[0] + dv * 1e-4
                votes += cnt % 2
            s = -1.0 if votes >= 2 else 1.0
            pw = (M @ np.append(cen3, 1.0))[:3]; dw = M[:3, :3] @ d; dw = dw / np.linalg.norm(dw)
            out.append(dict(obj=o.name, kind="shaft" if s > 0 else "hole", r=round(r, 3), p=pw.tolist(), n=dw.tolist(), z0=z0, z1=z1, length=round(z1 - z0, 2), coverage=round(cov), axis_local=ai))
    return sorted(out, key=lambda c: (-c["r"]))

def find_fits(A, B, clearance=None, kinds=(("hole", "shaft"), ("shaft", "hole")), top=12):
    """
    Подобрать пары (отверстие в одной детали, вал/болт в другой), у которых радиусы подходят под посадку:
    r_отверстия - r_вала = зазор (по умолчанию стандартный зазор профиля допусков +- 40%). Возвращает кандидатов по близости к зазору.
    """
    cl = clearance if clearance is not None else P.fit("standard"); lo, hi = cl - 0.45, cl + 0.9
    ca, cb = cylinders(A), cylinders(B); res = []
    for ka, kb in kinds:
        for x in [c for c in ca if c["kind"] == ka]:
            for y in [c for c in cb if c["kind"] == kb]:
                hole, shaft = (x, y) if ka == "hole" else (y, x)
                c = hole["r"] - shaft["r"]
                if lo <= c <= hi: res.append(dict(hole=hole, shaft=shaft, clearance=round(c, 3), score=abs(c - cl)))
    return sorted(res, key=lambda f: f["score"])[:top]

def mate_concentric(fitc, flush=None):
    """
    Из кандидата find_fits сопряжение(я): соосность оси вала и отверстия.
    flush: None - только соосность (остаётся скольжение и вращение), 'start' - торцы вала и отверстия на одном уровне,
    число - вал выступает за торец отверстия на столько мм (минус - утоплен).
    """
    h, s = fitc["hole"], fitc["shaft"]
    # точки признаков берём в МИРОВЫХ осях (obj=None), чтобы не зависеть от локальных осей
    mates = [dict(type="axis_concentric", a=dict(obj=None, p=h["p"], n=h["n"]), b=dict(obj=s["obj"], p=_to_local(s["obj"], s["p"]), n=_dir_local(s["obj"], s["n"])), name="соосность %s - %s" % (h["obj"], s["obj"]))]
    if flush is not None:
        nh = np.array(h["n"]); half_h = (h["z1"] - h["z0"]) / 2.0; half_s = (s["z1"] - s["z0"]) / 2.0
        p_h = np.array(h["p"]) + nh * half_h; p_s = np.array(s["p"]) + np.array(s["n"]) * half_s
        mates.append(dict(type="plane_distance", value=0.0 if flush == "start" else float(flush), a=dict(obj=None, p=p_h.tolist(), n=nh.tolist()),
                          b=dict(obj=s["obj"], p=_to_local(s["obj"], p_s), n=_dir_local(s["obj"], nh * 1.0)), opposed=False, name="торец вала у торца отверстия"))
    return mates

def _to_local(name, pw): return (wm(bpy.data.objects[name]).inverted() @ Vector(pw))[:]
def _dir_local(name, dw): return (wm(bpy.data.objects[name]).inverted().to_3x3() @ Vector(dw)).normalized()[:]

def mate_stack(moving, support, face_m, face_s, fit_name="standard", extra=0.0):
    """
    Деталь на плоскости: плоские грани face_m (на moving) и face_s (на support), задаются как (центр_в_мире, нормаль_в_мире),
    например из asm.planar_faces(). Зазор берётся из профиля допусков (fit_name) + extra.
    """
    gap = P.fit(fit_name) + extra
    return [dict(type="plane_distance", value=gap, a=dict(obj=None, p=list(face_s[0]), n=list(face_s[1])),
                 b=dict(obj=moving, p=_to_local(moving, face_m[0]), n=_dir_local(moving, face_m[1])), name="%s на %s, зазор %.2f" % (moving, support, gap))]

# ------------------------------------------------------------------ состояние, DOF, файлы
def dof(moving, mates):
    r = solve_mates(moving, mates, apply=False); return r["dof_left"]

def status(moving, mates):
    """Таблица состояния сопряжений: у каждого невязка и метка ok/не выполнено; общее число оставшихся степеней свободы и конфликты."""
    r = solve_mates(moving, mates, apply=False); M = r["matrix"]; rows = []
    for m in mates:
        res = float(np.linalg.norm(_residuals([m], moving, M))); rows.append(dict(name=m.get("name", m["type"]), type=m["type"], residual=round(res, 4), ok=res < 1e-2))
    # диагностика конфликта: какое сопряжение дольше всех мешает
    bad = [x for x in rows if not x["ok"]]
    return dict(dof_left=r["dof_left"], residual=round(r["residual"], 5), rows=rows, conflict=bool(bad), conflicting=[b["name"] for b in bad])

def save_mates(path, moving, mates):
    json.dump(dict(moving=moving, mates=mates, profile=P._profile[0]), open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def load_mates(path):
    d = json.load(open(path, encoding="utf-8")); P.set_profile(d.get("profile", "точный")); return d["moving"], d["mates"]

def copy_mates(mates, mapping):
    """Перенос сопряжений на повторяющиеся детали: mapping = {'Болт_1': 'Болт_2', ...} - заменяет имена объектов в a/b."""
    out = json.loads(json.dumps(mates))
    for m in out:
        for k in ("a", "b"):
            if m[k].get("obj") in mapping: m[k]["obj"] = mapping[m[k]["obj"]]
    return out

# ------------------------------------------------------------------ взрыв-схема
def explode(rig, factor=1.0, names=None, q=None):
    """
    Раздвинуть детали от центра сборки: смещение = (центр_детали - центр_сборки), нормированное, * factor * (расстояние до центра * 0.6 + 20) мм.
    Исходные матрицы запоминаются в custom-свойстве и возвращаются implode(). Крепёж двигается вместе с деталью-хозяином (по имени).
    """
    M = rig.fk(q or {k: 0.0 for k in asm.JOINTS}); cen = {}
    for n in (names or [n for n, d in rig.objs.items()]): cen[n] = rig.obj_world(n, M).mean(0)
    allc = np.array(list(cen.values())); c0 = allc.mean(0)
    def depth(o):
        d = 0
        while o.parent is not None: o = o.parent; d += 1
        return d
    for n, c in sorted(cen.items(), key=lambda kv: depth(bpy.data.objects[kv[0]]) if kv[0] in bpy.data.objects else 0):
        o = bpy.data.objects.get(n)
        if o is None: continue
        if "asm_orig" not in o: o["asm_orig"] = [list(r) for r in o.matrix_world]
        d = c - c0; L = np.linalg.norm(d)
        if L < 1e-6: continue
        shift = d / L * factor * (L * 0.6 + 20.0)
        W = np.array(o["asm_orig"]); W[:3, 3] += shift; o.matrix_world = Matrix(W.tolist())
    return len(cen)

def implode(names=None):
    def depth(o):
        d = 0
        while o.parent is not None: o = o.parent; d += 1
        return d
    for o in sorted([o for o in bpy.data.objects if "asm_orig" in o], key=depth):
        o.matrix_world = Matrix([list(r) for r in o["asm_orig"]]); del o["asm_orig"]
    bpy.context.view_layer.update()
