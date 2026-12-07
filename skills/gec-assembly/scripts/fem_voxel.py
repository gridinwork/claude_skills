# -*- coding: utf-8 -*-
"""
Воксельный расчёт прочности печатной детали с учётом стенок и заполнения (системный Python: numpy, scipy, trimesh).
Запуск:  python -X utf8 fem_voxel.py job.npz out.npz      (или import fem_voxel; fem_voxel.solve(job))
Единицы: мм, Н, МПа (Н/мм2), плотность г/мм3.

Модель. Деталь заполняется кубическими вокселями (восьмиузловые элементы). Для каждого вокселя считается доля, занятая
стенками (по расстоянию до поверхности и числу периметров * ширина линии) и верхними/нижними слоями; остальное - заполнение с долей infill.
Жёсткость вокселя: E * (s + (1 - s) * infill^n_stiff), s - доля стенок. Напряжение в материале считается по деформации:
sigma = D_solid * eps (стенки и перемычки заполнения деформируются вместе с вокселем). Критерий: von Mises против прочности вдоль слоя
и растяжение поперёк слоёв (адгезия слоёв) против прочности по Z. Это ИНЖЕНЕРНАЯ ОЦЕНКА (грубая сетка, гомогенизация), а не сертификация.
"""
import sys, time, json
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
import scipy.ndimage as ndi
import trimesh


def hex8_unit(nu):
    """Матрица жёсткости куба 1x1x1 при E=1 (интегрирование 2x2x2)."""
    D = (1.0 / ((1 + nu) * (1 - 2 * nu))) * np.array([
        [1 - nu, nu, nu, 0, 0, 0], [nu, 1 - nu, nu, 0, 0, 0], [nu, nu, 1 - nu, 0, 0, 0],
        [0, 0, 0, (1 - 2 * nu) / 2, 0, 0], [0, 0, 0, 0, (1 - 2 * nu) / 2, 0], [0, 0, 0, 0, 0, (1 - 2 * nu) / 2]])
    nodes = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], float)
    sgn = nodes * 2 - 1                                   # знаки в естественных координатах
    g = 1.0 / np.sqrt(3.0)
    Ke = np.zeros((24, 24))
    def Bmat(xi, eta, zeta):
        dN = np.zeros((3, 8))
        for a in range(8):
            sx, sy, sz = sgn[a]
            dN[0, a] = sx * (1 + sy * eta) * (1 + sz * zeta) / 8.0
            dN[1, a] = sy * (1 + sx * xi) * (1 + sz * zeta) / 8.0
            dN[2, a] = sz * (1 + sx * xi) * (1 + sy * eta) / 8.0
        dN = dN * 2.0                                      # d/dx = 2 d/dxi для куба со стороной 1
        B = np.zeros((6, 24))
        for a in range(8):
            c = 3 * a
            B[0, c] = dN[0, a]; B[1, c + 1] = dN[1, a]; B[2, c + 2] = dN[2, a]
            B[3, c] = dN[1, a]; B[3, c + 1] = dN[0, a]
            B[4, c + 1] = dN[2, a]; B[4, c + 2] = dN[1, a]
            B[5, c] = dN[2, a]; B[5, c + 2] = dN[0, a]
        return B
    for xi in (-g, g):
        for eta in (-g, g):
            for zeta in (-g, g):
                B = Bmat(xi, eta, zeta); Ke += B.T @ D @ B * (0.5 ** 3)
    return Ke, D, Bmat(0, 0, 0), nodes


def voxelize(V, F, pitch):
    """Заполнение по центрам вокселей: чётность пересечений луча с поверхностью, голосование по трём осям."""
    V = np.asarray(V, float); F = np.asarray(F, int)
    m = trimesh.Trimesh(V, F, process=False)
    ext = m.bounds[1] - m.bounds[0]; n = np.maximum(np.ceil(ext / pitch - 1e-6).astype(int), 1)
    lo = m.bounds[0] - (n * pitch - ext) / 2.0; origin = lo + pitch * 0.5                    # сетка по центру детали; центр вокселя (0,0,0)
    votes = np.zeros(tuple(n), np.int8)
    for ax in range(3):
        oth = [a for a in range(3) if a != ax]
        gi, gj = np.meshgrid(np.arange(n[oth[0]]), np.arange(n[oth[1]]), indexing="ij")
        o = np.zeros((gi.size, 3)); o[:, oth[0]] = origin[oth[0]] + gi.ravel() * pitch + 1e-4 * (ax + 1); o[:, oth[1]] = origin[oth[1]] + gj.ravel() * pitch + 2e-4 * (ax + 1)
        o[:, ax] = lo[ax] - 1.0; d = np.zeros((gi.size, 3)); d[:, ax] = 1.0
        loc, ir, _ = m.ray.intersects_location(o, d, multiple_hits=True)
        cross = {}
        for p, r in zip(loc[:, ax], ir): cross.setdefault(int(r), []).append(float(p))
        cen = origin[ax] + np.arange(n[ax]) * pitch
        part = np.zeros((gi.size, n[ax]), bool)
        for r, zs in cross.items():
            zs = np.sort(zs)
            c = (cen[None, :] > zs[:, None]).sum(0)                # сколько пересечений ниже центра
            part[r] = (c % 2) == 1
        arr = part.reshape(n[oth[0]], n[oth[1]], n[ax])             # индексы (oth0, oth1, ax)
        votes += np.moveaxis(arr, 2, ax).astype(np.int8) if ax == 2 else np.transpose(arr, np.argsort(oth + [ax])).astype(np.int8)
    return votes >= 2, origin, m


def classify(mat, pitch, walls_mm, tb_mm, build_axis):
    """Доля стенок s в каждом вокселе (0..1)."""
    pad = np.pad(mat, 1)
    d = ndi.distance_transform_edt(pad)[1:-1, 1:-1, 1:-1] * pitch - pitch / 2.0         # расстояние до поверхности от центра вокселя
    d = np.maximum(d, 0.0)
    s_wall = np.clip((walls_mm - d) / pitch + 0.5, 0.0, 1.0)
    # верх/низ вдоль оси печати
    ax = int(build_axis)
    cs = np.cumsum(mat, axis=ax); cs_rev = np.flip(np.cumsum(np.flip(mat, ax), axis=ax), ax)
    # расстояние вдоль оси до ближайшего "пустого" воксела по линии: считаем через EDT в одном измерении
    dist1 = np.zeros(mat.shape)
    mv = np.moveaxis(mat, ax, 0)
    out = np.zeros(mv.shape)
    for idx in np.ndindex(mv.shape[1], mv.shape[2]):
        col = mv[:, idx[0], idx[1]]
        if not col.any(): continue
        run = 0; c = np.zeros(len(col))
        for i in range(len(col)):                          # расстояние от низа участка
            run = run + 1 if col[i] else 0; c[i] = run
        run = 0; c2 = np.zeros(len(col))
        for i in range(len(col) - 1, -1, -1):
            run = run + 1 if col[i] else 0; c2[i] = run
        out[:, idx[0], idx[1]] = np.minimum(c, c2)
    dist1 = np.moveaxis(out, 0, ax) * pitch - pitch / 2.0
    s_tb = np.clip((tb_mm - np.maximum(dist1, 0.0)) / pitch + 0.5, 0.0, 1.0)
    s = np.maximum(s_wall, s_tb) * mat
    return s


def solve(job):
    t0 = time.time()
    V, F = job["v"], job["f"]; pitch = float(job["pitch"]); mat_p = job["material"]
    E = float(mat_p["E"]); nu = float(mat_p.get("nu", 0.35)); rho = float(mat_p["rho"])        # МПа, -, г/мм3
    sxy = float(mat_p["sigma_xy"]); sz = float(mat_p["sigma_z"])
    infill = float(job["infill"]); loops = int(job["loops"]); line_w = float(job.get("line_width", 0.42)); tb = float(job.get("top_bottom_mm", 0.8))
    n_st = float(job.get("n_stiff", 1.5)); build_axis = int(job.get("build_axis", 2))
    mat, origin, mesh = voxelize(V, F, pitch)
    nx, ny, nz = mat.shape
    s = classify(mat, pitch, loops * line_w, tb, build_axis)
    fac = s + (1.0 - s) * infill ** n_st                      # множитель жёсткости
    fac = np.where(mat, np.maximum(fac, 1e-3), 0.0)
    phi = np.where(mat, s + (1.0 - s) * infill, 0.0)          # доля материала в вокселе
    mass_g = float(phi.sum() * pitch ** 3 * rho)
    solid_mass_g = float(mat.sum() * pitch ** 3 * rho)
    # элементы и узлы
    ei, ej, ek = np.nonzero(mat); ne = len(ei)
    nxn, nyn = nx + 1, ny + 1
    def nid(i, j, k): return i + nxn * (j + nyn * k)
    corner = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    enodes = np.stack([nid(ei + a, ej + b, ek + c) for a, b, c in corner], axis=1)       # ne x 8
    uniq, inv = np.unique(enodes.ravel(), return_inverse=True); nn = len(uniq); conn = inv.reshape(ne, 8)
    dofs = (conn[:, :, None] * 3 + np.arange(3)[None, None, :]).reshape(ne, 24)
    Ke, D, B0, _ = hex8_unit(nu)
    Ee = E * fac[ei, ej, ek]
    vals = (Ee[:, None, None] * pitch) * Ke[None, :, :]
    rows = np.repeat(dofs[:, :, None], 24, axis=2).ravel(); cols = np.repeat(dofs[:, None, :], 24, axis=1).ravel()
    K = sp.coo_matrix((vals.ravel(), (rows, cols)), shape=(3 * nn, 3 * nn)).tocsr()
    # координаты узлов и центров элементов в мм (система детали)
    def node_xyz(u):
        k = u // (nxn * nyn); r = u % (nxn * nyn); j = r // nxn; i = r % nxn
        return origin + (np.stack([i, j, k], 1) - 0.5) * pitch
    X = node_xyz(uniq); ec = origin + np.stack([ei, ej, ek], 1) * pitch
    f = np.zeros(3 * nn)
    # нагрузки: силы и моменты, распределённые по вокселям в шаре
    def region(center, radius=None, box=None, axis=None):
        if axis is not None:                                  # цилиндр вокруг прямой: (точка, направление, радиус)
            p0 = np.asarray(axis[0], float); dd = np.asarray(axis[1], float); dd = dd / np.linalg.norm(dd)
            rr = ec - p0; dist = np.linalg.norm(rr - np.outer(rr @ dd, dd), axis=1)
            return np.where(dist <= axis[2])[0]
        if box is not None:
            lo, hi = np.asarray(box[0], float), np.asarray(box[1], float)
            return np.where(((ec >= lo - pitch * 0.51) & (ec <= hi + pitch * 0.51)).all(1))[0]
        return np.where(np.linalg.norm(ec - np.asarray(center), axis=1) <= radius)[0]
    applied = np.zeros(3)
    for L in job.get("loads", []):
        idx = region(L.get("center"), L.get("radius"), L.get("box"), L.get("axis"))
        if len(idx) == 0:
            idx = np.array([int(np.argmin(np.linalg.norm(ec - np.asarray(L.get("center", ec[0])), axis=1)))])
        pts = ec[idx]; cen = pts.mean(0); r = pts - cen; Fv = np.asarray(L.get("F", (0, 0, 0)), float); Mv = np.asarray(L.get("M", (0, 0, 0)), float)
        fe = np.tile(Fv / len(idx), (len(idx), 1))
        mn = np.linalg.norm(Mv)
        if mn > 1e-9:
            mh = Mv / mn; den = float(((r ** 2).sum(1) - (r @ mh) ** 2).sum())
            if den > 1e-9: fe += np.cross(Mv, r) / den
        for a in range(8):                                  # силу вокселя раздаём на его 8 узлов
            for c in range(3): np.add.at(f, conn[idx, a] * 3 + c, fe[:, c] / 8.0)
        applied += Fv
    g = np.asarray(job.get("gravity", (0, 0, 0)), float)      # м/с2 в осях детали
    if np.linalg.norm(g) > 0:
        wv = phi[ei, ej, ek] * pitch ** 3 * rho * 1e-3        # кг
        fb = wv[:, None] * g[None, :]
        for a in range(8):
            for c in range(3): np.add.at(f, conn[:, a] * 3 + c, fb[:, c] / 8.0)
    for pm in job.get("point_masses", []):                      # покупные детали: масса в точке, раздаём по вокселям вокруг
        idx = region(pm["pos"], pm.get("radius", 8.0))
        if len(idx) == 0: idx = np.array([int(np.argmin(np.linalg.norm(ec - np.asarray(pm["pos"]), axis=1)))])
        fv = pm["mass"] * g / len(idx)
        for a in range(8):
            for c in range(3): np.add.at(f, conn[idx, a] * 3 + c, fv[c] / 8.0)
    # опоры
    fixed = np.zeros(nn, bool); n_sup = 0
    for S in job.get("supports", []):
        idx = region(S.get("center"), S.get("radius"), S.get("box"), S.get("axis"))
        if len(idx) == 0: idx = np.array([int(np.argmin(np.linalg.norm(ec - np.asarray(S.get("center", ec[0])), axis=1)))])
        fixed[np.unique(conn[idx].ravel())] = True; n_sup += len(idx)
    fd = np.where(np.repeat(fixed, 3))[0]; free = np.setdiff1d(np.arange(3 * nn), fd)
    Kff = K[free][:, free].tocsc(); ff = f[free]
    ndof = len(free)
    if ndof <= 90000:
        try: uf = spl.spsolve(Kff, ff); how = "прямой"
        except Exception: uf = None
    else: uf = None
    if uf is None or not np.all(np.isfinite(uf)):
        dinv = 1.0 / Kff.diagonal(); M = spl.LinearOperator(Kff.shape, matvec=lambda x: dinv * x)
        uf, info = spl.cg(Kff, ff, M=M, rtol=1e-7, maxiter=8000); how = "CG info=%s" % info
    u = np.zeros(3 * nn); u[free] = uf
    res = float(np.linalg.norm(Kff @ uf - ff) / (np.linalg.norm(ff) + 1e-12))
    # напряжения по центрам
    ue = u[dofs]; eps = ue @ B0.T / pitch                       # (ne,6) деформации в центре
    sig = eps @ D.T * E                                          # напряжение в материале (МПа) при полной модели твёрдого тела
    vm = np.sqrt(0.5 * ((sig[:, 0] - sig[:, 1]) ** 2 + (sig[:, 1] - sig[:, 2]) ** 2 + (sig[:, 2] - sig[:, 0]) ** 2) + 3 * (sig[:, 3] ** 2 + sig[:, 4] ** 2 + sig[:, 5] ** 2))
    szz = sig[:, build_axis]
    sf_vm = sxy / np.maximum(vm, 1e-9); sf_z = sz / np.maximum(szz, 1e-9)                # растяжение поперёк слоёв
    sf = np.minimum(sf_vm, np.where(szz > 0, sf_z, 1e9))
    # опорные реакции (проверка баланса)
    react = (K @ u - f)[np.repeat(fixed, 3)].reshape(-1, 3).sum(0) if fixed.any() else np.zeros(3)
    umag = np.linalg.norm(u.reshape(-1, 3), axis=1)
    return dict(ei=ei, ej=ej, ek=ek, origin=origin, pitch=pitch, sf=sf, vm=vm, szz=szz, s=s[ei, ej, ek], phi=phi[ei, ej, ek], ec=ec,
                mass_g=mass_g, solid_mass_g=solid_mass_g, u_max=float(umag.max()), residual=res, how=how, ndof=ndof, ne=ne,
                react=react, applied=applied, n_support=n_sup, seconds=time.time() - t0, vol_voxel=float(mat.sum() * pitch ** 3), vol_mesh=float(abs(mesh.volume)))


if __name__ == "__main__":
    z = np.load(sys.argv[1], allow_pickle=True); job = json.loads(str(z["job"])); job["v"] = z["v"]; job["f"] = z["f"]
    r = solve(job); np.savez(sys.argv[2], **{k: v for k, v in r.items()})
    print("FEM", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if np.isscalar(v) or isinstance(v, str)})
