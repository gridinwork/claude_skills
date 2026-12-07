# python holder_cut.py in.npz out.npz : держатель редуктора - старые 4 отверстия (35 мм, крест) заполнить, сделать новые 4 на квадрате 20 мм по диагонали
# v,f в локальных координатах детали (тонкая ось Y: 0..20, задняя грань y=0). job: cx0,cz0 (приблизительный центр втулки), sq (сторона квадрата, 20)
import sys, json, numpy as np, trimesh
from shapely.geometry import Polygon
d = np.load(sys.argv[1]); job = json.loads(str(d["job"])); V, F = d["v"], d["f"]
m = trimesh.Trimesh(V, F, process=True)
out = dict(ok=0)
def cyl_y(x, z, r, y0, y1):
    c = trimesh.creation.cylinder(radius=r, height=y1 - y0, sections=48)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))  # ось z -> -y
    c.apply_translation((x, (y0 + y1) / 2, z)); return c
def holes_at(y):
    s = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0]); p2, T = s.to_2D(); res = []
    for p in p2.polygons_full:
        for r in p.interiors:
            P = Polygon(r); c = P.centroid; pt = np.array([c.x, c.y, 0.0, 1.0]); w = T @ pt  # to_2D возвращает to_3D
            res.append((float(w[0]), float(w[2]), float(np.sqrt(P.area / np.pi))))
    return res
try:
    cx0, cz0, sq = job["cx0"], job["cz0"], job["sq"]
    hs = holes_at(8.0)
    bore = min(hs, key=lambda h: (h[0] - cx0) ** 2 + (h[1] - cz0) ** 2); cx, cz = bore[0], bore[1]
    print("BORE", [round(v, 2) for v in bore])
    old = []
    for h in hs:
        if abs(np.hypot(h[0] - cx, h[1] - cz) - 17.6) < 1.2 and h[2] < 3: old.append(h)
    print("OLD", [(round(h[0], 2), round(h[1], 2), round(h[2], 2)) for h in old])
    res = m
    hh0 = sq / 2.0
    pads = [cyl_y(cx + sx * hh0, cz + sz * hh0, 4.6, 10.0, job["y_floor"]) for sx in (-1, 1) for sz in (-1, 1)]
    fills = [cyl_y(h[0], h[1], 3.7, -0.01, 20.01) for h in old]
    res = trimesh.boolean.union([res] + fills + pads, engine="manifold")
    hh = sq / 2.0; cuts = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = cx + sx * hh, cz + sz * hh
            cuts.append(cyl_y(x, z, 1.75, -1.0, job["y_floor"] + 0.2))
            cuts.append(cyl_y(x, z, 3.3, job["y_floor"], 21.0))
    res = trimesh.boolean.difference([res] + cuts, engine="manifold")
    print("FACES", len(m.faces), "->", len(res.faces), "wt", res.is_watertight, "vol", round(m.volume), "->", round(res.volume))
    out = dict(ok=1 if res.is_watertight else 0, v=np.array(res.vertices), f=np.array(res.faces), cx=cx, cz=cz)
except Exception as e:
    print("FAIL", e); out = dict(ok=0)
for k in ("v", "f"): out.setdefault(k, V if k == "v" else F)
np.savez(sys.argv[2], **out)
