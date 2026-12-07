# -*- coding: utf-8 -*-
"""
gec-assembly, часть 6: прочность и экономия пластика (инженерная оценка).
  MATERIALS                 - библиотека пластиков (жёсткость, прочность вдоль слоя и поперёк, плотность); назначается деталям
  assign(part, material, infill, loops, ...)  - материал/заполнение/периметры детали (хранится в custom-свойствах объекта)
  wrench_chain(rig, q, payload_kg)           - усилия и моменты в сочленениях манипулятора в позе q (вытянутая рука, груз)
  analyze_part(rig, part, q, payload_kg, ...) - воксельный расчёт детали: где напряжение, запас прочности, прогиб, масса
  optimize_part(...)        - подбор заполнения и числа периметров под нужный запас с минимумом пластика
  stress_object(result)     - копия детали с цветовой картой запаса прочности (красный - опасно, синий - можно облегчить)
  slice_grams(stl, infill, loops)  - настоящая нарезка в Bambu Studio (граммы, время) для сверки оценки
Расчёт идёт во внешнем Python (scipy) через fem_voxel.py; Blender готовит нагрузки по кинематике из asm_plus.Rig.
"""
import bpy, json, os, subprocess, tempfile, math
import numpy as np
from mathutils import Matrix, Vector
import asm, asm_plus as P

PY = "python"
FEM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fem_voxel.py")
NOZZLE = 0.4; LINE_W = 0.42
MASS_CALIB = 1.157      # расчётная масса -> масса по нарезке Bambu Studio: wrist, 20%/3 периметра, нарезка 57,74 г против расчёта 49,9 г (одна точка, уточнять `slice_grams` на других деталях)

# E, sigma_xy (прочность вдоль слоя), sigma_z (между слоями), rho - для ПЕЧАТНЫХ образцов (оценка по типовым данным; уточнять по тест-образцам)
MATERIALS = {
    "PLA":      dict(E=2600.0, nu=0.36, rho=1.24e-3, sigma_xy=45.0, sigma_z=25.0, note="жёсткий, хрупкий, ползёт при 50-60 C"),
    "PETG":     dict(E=1500.0, nu=0.38, rho=1.27e-3, sigma_xy=35.0, sigma_z=20.0, note="вязкий, стандарт для робота"),
    "ABS":      dict(E=1900.0, nu=0.37, rho=1.04e-3, sigma_xy=32.0, sigma_z=18.0, note="нужна закрытая камера"),
    "ASA":      dict(E=1900.0, nu=0.37, rho=1.07e-3, sigma_xy=34.0, sigma_z=19.0, note="как ABS, стойкий к УФ"),
    "PC":       dict(E=2100.0, nu=0.38, rho=1.20e-3, sigma_xy=50.0, sigma_z=30.0, note="прочный, высокая температура"),
    "PA-CF":    dict(E=5500.0, nu=0.35, rho=1.15e-3, sigma_xy=65.0, sigma_z=30.0, note="нейлон с углеволокном, жёсткий"),
    "PETG-CF":  dict(E=3500.0, nu=0.35, rho=1.30e-3, sigma_xy=45.0, sigma_z=20.0, note="PETG с углеволокном"),
    "TPU":      dict(E=60.0,   nu=0.45, rho=1.20e-3, sigma_xy=20.0, sigma_z=15.0, note="гибкий"),
}
PATTERNS = {"gyroid": 1.5, "grid": 1.4, "cubic": 1.45, "honeycomb": 1.35, "lines": 1.8, "triangles": 1.3}   # показатель f^n для жёсткости заполнения (оценка)

def add_material(name, **kw): MATERIALS[name] = dict(kw)

def assign(part, material="PETG", infill=0.2, loops=3, pattern="gyroid", layer=0.16, build_axis=2, top_bottom_layers=5):
    """Назначить детали материал, заполнение (0..1), число периметров, шаблон, ось печати (0/1/2 в осях звена)."""
    o = bpy.data.objects[part]
    o["asm_material"] = material; o["asm_infill"] = float(infill); o["asm_loops"] = int(loops); o["asm_pattern"] = pattern
    o["asm_layer"] = float(layer); o["asm_build_axis"] = int(build_axis); o["asm_tb_layers"] = int(top_bottom_layers)

def get_spec(part):
    o = bpy.data.objects[part]
    return dict(material=o.get("asm_material", "PETG"), infill=float(o.get("asm_infill", 0.2)), loops=int(o.get("asm_loops", 3)), pattern=o.get("asm_pattern", "gyroid"),
                layer=float(o.get("asm_layer", 0.16)), build_axis=int(o.get("asm_build_axis", 2)), tb=int(o.get("asm_tb_layers", 5)))


# ---------------------------------------------------------------- нагрузки от манипулятора
def _masses(rig, infill=0.2):
    m, per = P.link_masses(rig, infill=max(infill, 0.1)); return m, per

def wrench_chain(rig, q, payload_kg=0.0, infill=0.2):
    """
    Для каждого сочленения j=1..6: сила (Н) и момент (Н*мм) в мировых осях, которые передаются через сочленение от всего, что дальше него
    (звенья j..6, груз на конце) к предыдущему звену; момент относительно точки оси сочленения. Ось Z мира вверх, g=9.81.
    """
    masses, _ = _masses(rig, infill); M = rig.fk(q); g = 9.81; res = {}
    com = {k: (M[k] @ np.append(masses[k][1], 1.0))[:3] for k in range(1, 7)}
    ee = rig.ee(q)[:3, 3]
    for j in range(1, 7):
        p, a = rig.axis_world(j, q); F = np.zeros(3); Mo = np.zeros(3)
        for k in range(j, 7):
            m = masses[k][0] if k < 6 else masses[6][0] + masses[7][0]; f = np.array([0, 0, -m * g]); F += f; Mo += np.cross(com[k] - p, f)
        f = np.array([0, 0, -payload_kg * g]); F += f; Mo += np.cross(ee - p, f)
        res[j] = dict(F=F, M=Mo, p=p, axis=a)
    return res

def part_link(rig, part): return rig.objs[part]["link"]


# ---------------------------------------------------------------- расчёт детали
def _job_for(rig, part, q, payload_kg, pitch, spec, support_radius, load_radius, support_joint=None, load_joint=None):
    d = rig.objs[part]; k = d["link"]
    if k < 1: raise ValueError("деталь основания: нагрузка по цепочке не определена (задайте опоры и нагрузки вручную)")
    M = rig.fk(q); Minv = np.linalg.inv(M[k])                 # мир -> звено k (в позе q); сама деталь считается в осях звена (при нуле)
    # детали в осях звена k: v_link0 = rel @ v_local ; нагрузки переводим из мира в осях звена и далее в нулевую позу
    rel = d["rel"]; V = d["v"] @ rel[:3, :3].T + rel[:3, 3]; Rk = Minv[:3, :3]; tk = Minv[:3, 3]
    def w2l(p): return (Minv @ np.append(p, 1.0))[:3]
    def vec2l(v): return Rk @ v
    wc = wrench_chain(rig, q, payload_kg, spec["infill"])
    jp = support_joint or k; jd = load_joint or (k + 1)             # опора - проксимальное сочленение звена, нагрузка - дистальное
    jp_p = w2l(wc[jp]["p"]); jp_d = vec2l(wc[jp]["axis"]); loads = []; supports = [dict(axis=[jp_p.tolist(), jp_d.tolist(), support_radius])]
    if jd <= 6:
        w = wc[jd]; loads.append(dict(center=w2l(w["p"]).tolist(), axis=[w2l(w["p"]).tolist(), vec2l(w["axis"]).tolist(), load_radius], F=vec2l(w["F"]).tolist(), M=vec2l(w["M"]).tolist()))
    # вес прочих частей звена k (покупные детали) - точечными массами у их центров
    masses = []
    for n, o in rig.objs.items():
        if n == part or o["link"] != k or o["fast"]: continue
        _, per = _masses(rig, spec["infill"]); m = per.get(n, 0.0)
        if m <= 0: continue
        c = (o["rel"] @ np.append(o["v"].mean(0), 1.0))[:3]; masses.append(dict(pos=c.tolist(), mass=m, radius=10.0))
    g = vec2l(np.array([0.0, 0.0, -9.81]))
    mat = MATERIALS[spec["material"]]; n_st = PATTERNS.get(spec["pattern"], 1.5)
    job = dict(pitch=pitch, material=mat, infill=spec["infill"], loops=spec["loops"], line_width=LINE_W, top_bottom_mm=spec["tb"] * spec["layer"],
               n_stiff=n_st, build_axis=spec["build_axis"], loads=loads, supports=supports, gravity=g.tolist(), point_masses=masses)
    return job, V, np.array(d["f"])

def run_fem(job, V, F, timeout=1800):
    td = tempfile.mkdtemp(); fi = os.path.join(td, "in.npz"); fo = os.path.join(td, "out.npz")
    np.savez(fi, job=json.dumps(job), v=V, f=F)
    r = subprocess.run([PY, "-X", "utf8", FEM, fi, fo], capture_output=True, text=True, timeout=timeout)
    if not os.path.exists(fo): raise RuntimeError("расчёт не удался: " + (r.stdout + r.stderr)[-800:])
    z = np.load(fo, allow_pickle=True); return {k: z[k] for k in z.files}

def analyze_part(rig, part, q=None, payload_kg=0.5, pitch=2.5, support_radius=28.0, load_radius=28.0, spec=None, **kw):
    """Расчёт детали в позе q (по умолчанию вытянутая рука). Возвращает dict: min_sf, p5_sf, u_max, mass_g, hotspots и поля для карты."""
    q = q or {k: 0.0 for k in asm.JOINTS}; spec = spec or get_spec(part)
    job, V, F = _job_for(rig, part, q, payload_kg, pitch, spec, support_radius, load_radius, **kw)
    r = run_fem(job, V, F); sf = r["sf"]; ec = r["ec"]
    order = np.argsort(sf)[:max(10, len(sf) // 200)]
    res = dict(part=part, spec=spec, pitch=pitch, min_sf=float(sf.min()), p1_sf=float(np.percentile(sf, 1)), p5_sf=float(np.percentile(sf, 5)), median_sf=float(np.median(sf)),
               u_max=float(r["u_max"]), mass_g=float(r["mass_g"]), mass_g_cal=float(r["mass_g"]) * MASS_CALIB, solid_mass_g=float(r["solid_mass_g"]), residual=float(r["residual"]), seconds=float(r["seconds"]),
               hotspots=[(ec[i].round(1).tolist(), round(float(sf[i]), 2)) for i in order[:5]], vol_ratio=float(r["vol_voxel"] / max(r["vol_mesh"], 1e-9)),
               react=r["react"].round(2).tolist(), n_support=int(r["n_support"]), raw=r, job=job, V=V)
    d0 = rig.objs[part]; res["V_raw_mesh"] = d0["v"] @ d0["rel"][:3, :3].T + d0["rel"][:3, 3]   # вершины в осях звена (как в расчёте)
    # доля объёма с большим запасом - кандидат на облегчение
    res["frac_over5"] = float((sf > 5.0).mean()); res["frac_under15"] = float((sf < 1.5).mean())
    return res

def optimize_part(rig, part, q=None, payload_kg=0.5, target_sf=2.0, infills=(0.10, 0.15, 0.20, 0.30, 0.45, 0.60), loops_list=(2, 3, 4, 6), pitch=3.0, **kw):
    """Перебор заполнения и периметров: минимальная масса при запасе по p1 (1% наиболее нагруженных вокселей) >= target_sf. Возвращает таблицу и выбор."""
    base = get_spec(part); table = []
    for lp in loops_list:
        for inf in infills:
            sp = dict(base, infill=inf, loops=lp)
            r = analyze_part(rig, part, q, payload_kg, pitch=pitch, spec=sp, **kw)
            table.append(dict(loops=lp, infill=inf, mass_g=round(r["mass_g"], 1), p1_sf=round(r["p1_sf"], 2), min_sf=round(r["min_sf"], 2), u_max=round(r["u_max"], 2)))
    ok = [t for t in table if t["p1_sf"] >= target_sf]
    best = min(ok, key=lambda t: t["mass_g"]) if ok else None
    return dict(part=part, target_sf=target_sf, table=table, best=best, solid_g=None)

def stress_object(res, name=None, lo=1.0, hi=4.0):
    """Копия детали с цветовой картой запаса прочности (красный - опасно, жёлтый ~ 1.7, зелёный ~ 2.5, синий - можно облегчить). Включить цвет вершин: Viewport Shading -> Color -> Attribute/Vertex."""
    part = res["part"]; o = bpy.data.objects[part]; nm = name or part + "_прочность"
    old = bpy.data.objects.get(nm)
    if old: bpy.data.objects.remove(old)
    c = bpy.data.objects.new(nm, o.data.copy()); bpy.context.scene.collection.objects.link(c); c.matrix_world = asm.wm(o)
    color_by_sf(c, res["V_raw_mesh"], res["raw"], lo, hi)
    return c

def color_by_sf(obj, VL, raw, lo=1.0, hi=4.0):
    """Раскрасить вершины obj (VL - их координаты в осях расчёта) по запасу прочности ближайшего вокселя (только numpy)."""
    ei, ej, ek, origin, pitch, sf = raw["ei"], raw["ej"], raw["ek"], raw["origin"], float(raw["pitch"]), raw["sf"]
    shape = (ei.max() + 1, ej.max() + 1, ek.max() + 1); grid = np.full(shape, np.nan); grid[ei, ej, ek] = sf
    idx = np.rint((np.asarray(VL) - origin) / pitch).astype(int)
    idx = np.clip(idx, 0, np.array(shape) - 1); val = grid[idx[:, 0], idx[:, 1], idx[:, 2]]
    bad = np.where(np.isnan(val))[0]
    for r in (1, 2, 3):                                           # у поверхности воксель мог не попасть: ищем соседей
        if not len(bad): break
        for b in bad:
            i0 = idx[b]; blk = grid[max(i0[0]-r,0):i0[0]+r+1, max(i0[1]-r,0):i0[1]+r+1, max(i0[2]-r,0):i0[2]+r+1]
            if np.isfinite(blk).any(): val[b] = np.nanmin(blk)
        bad = np.where(np.isnan(val))[0]
    val[np.isnan(val)] = hi
    t = np.clip((np.log(np.maximum(val, 1e-3)) - math.log(lo)) / (math.log(hi) - math.log(lo)), 0.0, 1.0)
    me = obj.data
    attr = me.color_attributes.get("SF") or me.color_attributes.new("SF", 'FLOAT_COLOR', 'POINT')
    for i, x in enumerate(t):
        if x < 0.33: c = (1.0, x / 0.33, 0.0)
        elif x < 0.66: c = (1.0 - (x - 0.33) / 0.33, 1.0, 0.0)
        else: c = (0.0, 1.0 - (x - 0.66) / 0.34, (x - 0.66) / 0.34)
        attr.data[i].color = (*c, 1.0)
    me.color_attributes.active_color = attr
    return t


# ---------------------------------------------------------------- сверка с настоящей нарезкой
def slice_grams(stl_path, infill=0.2, loops=3, layer="0.16", workdir=None, slot=1):
    """Нарезка в Bambu Studio (A1, 0.4, PETG) через конвейер TEHNOLAB; запускается внешним Python (там есть trimesh). Возвращает граммы, часы, слои."""
    r = subprocess.run([PY, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "slicer_link.py"), stl_path, str(infill), str(loops)], capture_output=True, text=True, timeout=2400)
    import ast
    for line in reversed(r.stdout.strip().splitlines()):
        try: return ast.literal_eval(line)
        except Exception: continue
    raise RuntimeError("нарезка не удалась: " + (r.stdout + r.stderr)[-600:])
