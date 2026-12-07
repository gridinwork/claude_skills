# python j6_cut.py in.npz out.npz : wrist - заделать 4 старых отверстия (цилиндры по толщине пластины x0..x1), вырезать 4 новых: проходное Ø3,4 + потай 90 градусов под головку Ø6,2 заподлицо с x1
import sys, json, numpy as np, trimesh
d = np.load(sys.argv[1]); job = json.loads(str(d["job"])); V, F = d["v"], d["f"]
m = trimesh.Trimesh(V, F, process=True)
ps = m.split(only_watertight=False); main = max(ps, key=lambda p: len(p.faces))   # мусорные нулевые осколки отбрасываем
print("main", len(main.faces), "wt", main.is_watertight, "bodies", len(ps))
def cyl_x(y, z, r, xa, xb):
    c = trimesh.creation.cylinder(radius=r, height=xb - xa, sections=48)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))   # ось z -> x
    c.apply_translation(((xa + xb) / 2, y, z)); return c
def cone_x(y, z, r_top, r_bot, xa, xb):   # усечённый конус, большой диаметр у xb
    prof = np.array([[0, xa], [r_bot, xa], [r_top, xb], [0, xb]], float)
    c = trimesh.creation.revolve(prof, sections=48)   # ось вращения Z: (r, z)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])); c.apply_translation((0, y, z)); return c
try:
    x0, x1 = job["x0"], job["x1"]
    fills = [cyl_x(y, z, 4.0, x0, x1) for y, z in job["old"]]
    res = trimesh.boolean.union([main] + fills, engine="manifold")
    cuts = []
    for y, z in job["new"]:
        cuts.append(cyl_x(y, z, 1.7, x0 - 3.0, x1 + 1.0))
        cuts.append(cone_x(y, z, 3.1, 1.7, x1 - 1.4, x1))     # 90 градусов: r от 1,7 до 3,1 на глубине 1,4
        cuts.append(cyl_x(y, z, 3.1, x1, x1 + 1.0))
    res = trimesh.boolean.difference([res] + cuts, engine="manifold")
    print("FACES", len(main.faces), "->", len(res.faces), "wt", res.is_watertight, "vol", round(main.volume), "->", round(res.volume))
    out = dict(ok=1 if res.is_watertight else 0, v=np.array(res.vertices), f=np.array(res.faces))
except Exception as e:
    print("FAIL", e); out = dict(ok=0)
for k in ("v", "f"): out.setdefault(k, V if k == "v" else F)
np.savez(sys.argv[2], **out)
