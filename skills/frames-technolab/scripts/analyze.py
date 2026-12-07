import trimesh, numpy as np, os
from shapely.geometry import Polygon
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")

def holes_at(m, z, maxarea=400):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None:
        return []
    p2, T = sec.to_planar()
    out = []
    for poly in p2.polygons_full:
        for r in poly.interiors:
            h = Polygon(r)
            if h.area < maxarea:
                c = h.centroid
                w = trimesh.transform_points([[c.x, c.y, 0]], T)[0]
                out.append((round(w[0], 2), round(w[1], 2), round(2*np.sqrt(h.area/np.pi), 2)))
    return out

if __name__ == "__main__":
    for n in ["left", "right", "up_left", "up_center_up", "up_center_down", "up_right"]:
        m = trimesh.load(os.path.join(d, n + ".stl"))
        b = m.bounds
        print(f"{n:15s} min={np.round(b[0],2)} max={np.round(b[1],2)} size={np.round(b[1]-b[0],2)} watertight={m.is_watertight}")
        zs = np.linspace(b[0][2], b[1][2], 7)[1:-1]
        for z in zs:
            hs = holes_at(m, z)
            print(f"   z={z:6.2f} small holes: {len(hs)}", hs[:12])
