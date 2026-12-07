import warnings; warnings.filterwarnings("ignore")
import trimesh, numpy as np, os
from shapely.geometry import Polygon, Point
from shapely import affinity
from analyze import d
W5 = os.path.join(d, "..", "work5"); os.makedirs(W5, exist_ok=True)
L = trimesh.load(os.path.join(d, "left.stl"))
sec = L.section(plane_origin=[0, 0, 1.0], plane_normal=[0, 0, 1]); p2, T = sec.to_planar(); ref = None
for poly in p2.polygons_full:
    for r in poly.interiors:
        pts = trimesh.transform_points(np.c_[np.array(r.coords), np.zeros(len(r.coords))], T)[:, :2]; P = Polygon(pts)
        if P.contains(Point(-372.09, -185.0)): ref = P
print("эталон", np.round(ref.bounds, 2).tolist(), "S", round(ref.area, 2))
for name, dx in (("L1", 11.0), ("L2", 22.0)):
    Q = affinity.translate(ref, dx, 0)
    m = trimesh.creation.extrude_polygon(Q, height=2.8); m.apply_translation([0, 0, -0.5]); trimesh.repair.fix_normals(m)
    m.export(os.path.join(W5, "slot_%s.stl" % name)); print(name, "цель", np.round(Q.bounds, 2).tolist())
