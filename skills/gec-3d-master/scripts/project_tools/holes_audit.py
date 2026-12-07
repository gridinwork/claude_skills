import sys, os, glob, math, json, warnings, time
warnings.filterwarnings("ignore")
import numpy as np, trimesh
from shapely.geometry import Polygon

ROOT = "G:/GEC/PAROL/source/repo/STL"
STEP = 1.0
DMIN, DMAX = 1.5, 5.6

def audit(path):
    m = trimesh.load(path, force="mesh")
    b = m.bounds
    recs = []  # (axis, c1, c2, d, h)
    for ai, ax in enumerate("xyz"):
        normal = np.zeros(3); normal[ai] = 1
        lo, hi = b[0][ai] + 0.3, b[1][ai] - 0.3
        hs = np.arange(lo, hi, STEP)
        if len(hs) == 0:
            continue
        o = np.zeros(3)
        try:
            secs = m.section_multiplane(plane_origin=o, plane_normal=normal, heights=hs - 0.0)
        except Exception:
            continue
        idx = [i for i in range(3) if i != ai]
        INV = np.linalg.inv(trimesh.geometry.plane_transform(o, normal))
        for h, sec in zip(hs, secs):
            if sec is None:
                continue
            try:
                polys = sec.polygons_full
            except Exception:
                continue
            for poly in polys:
                for ring in poly.interiors:
                    P = Polygon(ring)
                    A = P.area; per = ring.length
                    if A <= 0:
                        continue
                    d = 2 * math.sqrt(A / math.pi)
                    if not (DMIN <= d <= DMAX):
                        continue
                    if 4 * math.pi * A / per ** 2 < 0.92:
                        continue
                    c = P.centroid.coords[0]
                    p3 = INV @ np.array([c[0], c[1], float(h), 1.0])
                    recs.append((ax, float(p3[idx[0]]), float(p3[idx[1]]), d, float(h)))
    # cluster slices into holes
    holes = []
    recs.sort(key=lambda r: (r[0], round(r[1] / 0.6), round(r[2] / 0.6), r[4]))
    used = [False] * len(recs)
    for i, r in enumerate(recs):
        if used[i]:
            continue
        grp = [r]; used[i] = True
        for j in range(i + 1, len(recs)):
            s = recs[j]
            if used[j] or s[0] != r[0]:
                continue
            if abs(s[1] - r[1]) < 0.7 and abs(s[2] - r[2]) < 0.7 and abs(s[3] - r[3]) < 0.35:
                grp.append(s); used[j] = True
        hs_ = [g[4] for g in grp]
        holes.append(dict(axis=r[0], c1=round(float(np.mean([g[1] for g in grp])), 1), c2=round(float(np.mean([g[2] for g in grp])), 1),
                          d=round(float(np.mean([g[3] for g in grp])), 2), h0=round(min(hs_), 1), h1=round(max(hs_), 1),
                          n=len(grp)))
    return m, holes

if __name__ == "__main__":
    files = sorted(glob.glob(ROOT + "/**/*.[sS][tT][lL]", recursive=True))
    files = [f for f in files if "SMALL_PRINT_BED" not in f and "Horizontal" not in f]
    out = {}
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for f in files:
        rel = os.path.relpath(f, ROOT).replace("\\", "/")
        if only and only not in rel:
            continue
        t = time.time()
        try:
            m, holes = audit(f)
        except Exception as e:
            print("ERR", rel, e); continue
        out[rel] = dict(extent=[round(float(x), 1) for x in m.extents], bounds=[[round(float(x), 1) for x in r] for r in m.bounds], holes=holes)
        print("%-55s holes=%3d  %.1fs" % (rel, len(holes), time.time() - t), flush=True)
    json.dump(out, open(os.environ["TEMP"] + "/holes_audit.json", "w"), ensure_ascii=False)
