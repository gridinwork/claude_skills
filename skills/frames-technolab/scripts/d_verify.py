import warnings; warnings.filterwarnings("ignore")
import trimesh, numpy as np, os
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
from analyze import holes_at
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
O = os.path.join(root, "out5")
names = ["base_left", "base_right", "up_left", "up_center_up", "up_center_down", "up_right"]
M = {n: trimesh.load(os.path.join(O, n + ".stl")) for n in names}
print("== замкнутость, габариты")
for n, m in M.items(): print(f"  {n:15s} watertight={m.is_watertight} x[{m.bounds[0][0]:.2f},{m.bounds[1][0]:.2f}] y[{m.bounds[0][1]:.2f},{m.bounds[1][1]:.2f}] z[{m.bounds[0][2]:.2f},{m.bounds[1][2]:.2f}]")
def sec_poly(m, z):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: return Polygon()
    p2, T = sec.to_planar(); out = []
    for poly in p2.polygons_full:
        sh = lambda c: trimesh.transform_points(np.c_[np.array(c), np.zeros(len(c))], T)[:, :2]
        out.append(Polygon(sh(poly.exterior.coords), [sh(r.coords) for r in poly.interiors]).buffer(0))
    return unary_union(out)
tops = ["up_left", "up_center_up", "up_center_down", "up_right"]
print("== зазоры/наложения в стыках накладок (мм)")
pairs = [("up_left", "up_center_up"), ("up_center_up", "up_right"), ("up_left", "up_center_down"), ("up_center_down", "up_right")]
for z in (9.05, 9.8, 10.2, 10.6, 11.0, 11.45):
    S = {n: sec_poly(M[n], z) for n in tops}; out = []
    for a, b in pairs:
        i = S[a].intersection(S[b]).area
        out.append(f"{a[3:]}|{b[3:]}: " + (f"НАЛОЖЕНИЕ {i:.2f}" if i > 1e-6 else f"{S[a].distance(S[b]):.3f}"))
    print(f"  z={z}: " + " ; ".join(out))
print("== пересечения объёмов")
for a, b in [(x, y) for x in names for y in names if names.index(x) < names.index(y)]:
    ia, ib = M[a].bounds, M[b].bounds
    if (ia[1] < ib[0]).any() or (ib[1] < ia[0]).any(): continue
    try: v = M[a].intersection(M[b], engine="manifold").volume
    except Exception: v = float("nan")
    if not (abs(v) < 0.05): print(f"  {a} x {b}: {v:.3f} мм3")
print("  (остальные пары: 0)")
print("== канал под отверстиями накладок: материал основания внутри круга d3.19 по высоте")
tt = []
for n in tops: tt += [(n, float(x), float(y)) for x, y, c in holes_at(M[n], 10.0, 60) if 3.0 <= c <= 3.4]
zs = np.round(np.arange(0.1, 9.0, 0.1), 2)
S = {k: {z: sec_poly(M[k], z) for z in zs} for k in ("base_left", "base_right")}
bad = 0
for n, x, y in sorted(tt, key=lambda t: t[1]):
    k = "base_left" if x < -275 else "base_right"; ch = Point(x, y).buffer(1.6)
    w = max(((S[k][z].intersection(ch).area, z) for z in zs)); prof = []
    # тип канала: сквозной / глухой (ищем самую нижнюю высоту, где канал свободен непрерывно от верха)
    z_free = 9.0
    for z in zs[::-1]:
        if S[k][z].intersection(ch).area < 0.12: z_free = z
        else: break
    ok = w[0] < 0.12; kind = "сквозной" if ok else f"глухой до z={z_free:.1f}"
    print(f"  {n:15s} ({x:8.2f},{y:8.2f}) {kind}  (макс. перекрытие {w[0]:.2f} мм2 на z={w[1]})")
print("== нижняя полоса и пластины: ширина по y в сечении z=10.2")
for n, xs in (("up_left", (-450,)), ("up_center_down", (-275,)), ("up_right", (-100,)), ("up_center_up", (-275,))):
    s = sec_poly(M[n], 10.2).intersection(LineString([(xs[0], -310), (xs[0], -150)]))
    print(f"  {n:15s} x={xs[0]}: полосы {sorted((round(g.bounds[1],2), round(g.bounds[3],2)) for g in (s.geoms if hasattr(s,'geoms') else [s]))}")
