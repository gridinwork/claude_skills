"""Шаг B: проверка накладок и зазорные призмы для центральных пластин (профиль стыка копируется с накладок, зазор G)."""
import warnings; warnings.filterwarnings("ignore")
import trimesh, numpy as np, os, json
from shapely.geometry import Polygon, box, LineString
from shapely.ops import unary_union
from analyze import holes_at
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W5 = os.path.join(root, "work5"); G, Z0, T = 0.20, 9.0, 2.5
UL = trimesh.load(os.path.join(W5, "left_up_mod.stl")); UR = trimesh.load(os.path.join(W5, "right_up_mod.stl"))
def sec_poly(m, z):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); p2, Tm = sec.to_planar(); out = []
    for poly in p2.polygons_full:
        sh = lambda c: trimesh.transform_points(np.c_[np.array(c), np.zeros(len(c))], Tm)[:, :2]
        out.append(Polygon(sh(poly.exterior.coords), [sh(r.coords) for r in poly.interiors]).buffer(0))
    return unary_union(out)
for n, m in (("left_up", UL), ("right_up", UR)):
    print(n, "watertight", m.is_watertight, "bbox", np.round(m.bounds, 2).tolist())
    P = sec_poly(m, 9.8)
    hs = sorted((round(float(a), 2), round(float(b), 2), round(float(c), 2)) for a, b, c in holes_at(m, 9.4, 60) if c < 6)
    print("  отверстия z=9.4:", hs)
    # ширина нижней полосы
    for x in ((-450.0, -400.0) if n == "left_up" else (-130.0, -80.0)):
        s = P.intersection(LineString([(x, -310), (x, -150)]))
        print("  x=%.0f полосы по y:" % x, sorted((round(g.bounds[1], 2), round(g.bounds[3], 2)) for g in (s.geoms if hasattr(s, "geoms") else [s])))
def xz(m, y):
    sec = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
    return unary_union([Polygon([(p[0], p[2]) for p in loop]).buffer(0) for loop in sec.discrete])
def prism(poly, y0, y1):
    best = max(poly.geoms, key=lambda g: g.area) if hasattr(poly, "geoms") else poly
    m = trimesh.creation.extrude_polygon(best, height=y1 - y0)
    m.apply_transform(np.array([[1, 0, 0, 0], [0, 0, 1, y0], [0, 1, 0, 0], [0, 0, 0, 1]], float)); trimesh.repair.fix_normals(m); return m
info = {}
for name, probe, y0, y1 in (("up", -171.0, -173.0, -162.0), ("down", -285.0, -296.0, -274.0)):
    sl, sr = xz(UL, probe), xz(UR, probe)
    gap = box(-420, Z0, -120, Z0 + T).difference(sl.buffer(G, join_style=2)).difference(sr.buffer(G, join_style=2))
    gap = max(gap.geoms, key=lambda g: g.area) if hasattr(gap, "geoms") else gap
    A = prism(gap, y0, y1); A.export(os.path.join(W5, "gap_" + name + ".stl"))
    c = np.array(gap.exterior.coords)
    info[name] = dict(x=[round(gap.bounds[0], 3), round(gap.bounds[2], 3)], y=[y0, y1], watertight=bool(A.is_watertight), volume=round(float(A.volume), 1))
    print("пластина", name, json.dumps(info[name]), "вершины торцов:", np.round(c[c[:, 0] < gap.bounds[0] + 3], 3).tolist())
json.dump(info, open(os.path.join(W5, "gap_info.json"), "w"))
