# python holes_cut2.py in.npz out.npz : вычитает набор примитивов (цилиндры, фаски потайной головки, шестигранные карманы) из сетки (мировые координаты)
import sys, json, numpy as np, trimesh
d = np.load(sys.argv[1]); V, F = d["v"], d["f"]; J = json.loads(str(d["jobs"]))
m = trimesh.Trimesh(V, F, process=True)
def place(g, p, u):
    T = trimesh.geometry.align_vectors([0, 0, 1], u); T[:3, 3] = p; g.apply_transform(T); return g
cs = []
for j in J:
    p = np.array(j["p"]); u = np.array(j["u"]); u = u / np.linalg.norm(u)
    if j["t"] == "cyl":     # от p+u*a до p+u*b
        h = j["b"] - j["a"]; g = trimesh.creation.cylinder(radius=j["r"], height=h, sections=32); g.apply_translation([0, 0, h / 2]); cs.append(place(g, p + u * j["a"], u))
    elif j["t"] == "csk":   # потайная фаска: радиус 3.15 на поверхности, 90°
        g = trimesh.creation.revolve(np.array([(0, -0.6), (3.75, -0.6), (1.7, 1.45), (0, 1.45)]), sections=40); cs.append(place(g, p, u))
    elif j["t"] == "hex":   # карман под гайку M3: 5.6 под ключ, глубина h
        g = trimesh.creation.cylinder(radius=5.7 / np.sqrt(3), height=j["h"], sections=6); g.apply_translation([0, 0, j["h"] / 2]); cs.append(place(g, p + u * j.get("a", 0), u))
ok = 0; out = (V, F)
try:
    cut = trimesh.boolean.union(cs, engine="manifold") if len(cs) > 1 else cs[0]
    res = trimesh.boolean.difference([m, cut], engine="manifold")
    if len(res.faces) > 0: out = (np.array(res.vertices), np.array(res.faces)); ok = 1
    print("CUT", len(J), "faces", len(m.faces), "->", len(res.faces))
except Exception as e: print("CUT_FAIL", e)
np.savez(sys.argv[2], v=out[0], f=out[1], ok=ok)
