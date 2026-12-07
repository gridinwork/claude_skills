"""Проверка отверстий основания: диаметр и сквозной канал на всех высотах + совпадение с отверстиями накладок."""
import warnings; warnings.filterwarnings("ignore")
import trimesh, numpy as np, os
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from analyze import holes_at
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
O = os.path.join(root, "out5")
M = {n: trimesh.load(os.path.join(O, n + ".stl")) for n in ("base_left", "base_right", "up_left", "up_right", "up_center_up", "up_center_down")}
def sec_poly(m, z):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: return Polygon()
    p2, T = sec.to_planar(); out = []
    for poly in p2.polygons_full:
        sh = lambda c: trimesh.transform_points(np.c_[np.array(c), np.zeros(len(c))], T)[:, :2]
        out.append(Polygon(sh(poly.exterior.coords), [sh(r.coords) for r in poly.interiors]).buffer(0))
    return unary_union(out)
# положения отверстий — из накладок и пластин (они не менялись)
pts = []
for n in ("up_left", "up_right", "up_center_up", "up_center_down"):
    pts += [(n, float(x), float(y)) for x, y, c in holes_at(M[n], 10.0, 60) if 3.0 <= c <= 3.4]
zs = np.round(np.arange(0.1, 9.0, 0.1), 2)
S = {k: {z: sec_poly(M[k], z) for z in zs} for k in ("base_left", "base_right")}
print("отверстия основания (диаметр по кольцу; «откр.» = канал выходит в полость/на край)")
allok = True
for n, x, y in sorted(pts, key=lambda t: t[1]):
    k = "base_left" if x < -275 else "base_right"; p = Point(x, y); ds = []; solid_z = []; opn = 0
    for z in zs:
        s = S[k][z]; gs = s.geoms if hasattr(s, "geoms") else [s]
        if any(g.contains(p) for g in gs): solid_z.append(z); continue
        d = None
        for g in gs:
            for r in g.interiors:
                pr = Polygon(r)
                if pr.contains(p) and pr.area < 300: d = 2 * np.sqrt(pr.area / np.pi)
        if d is None: opn += 1
        else: ds.append(d)
    ok = not solid_z; allok &= ok
    print(f"  {n:15s} ({x:8.2f},{y:8.2f}) основание: d от {min(ds) if ds else float('nan'):.2f} до {max(ds) if ds else float('nan'):.2f} мм, уровней в кольце {len(ds)}, открытых {opn}, материал в оси на z={solid_z[:4]} -> " + ("СКВОЗНОЕ" if ok else "ЗАКРЫТО"))
print("все сквозные:", allok)
