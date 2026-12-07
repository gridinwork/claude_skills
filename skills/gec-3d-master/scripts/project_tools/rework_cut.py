# python rework_cut.py in.npz out.npz : pocket (вычитание бокса) / split3 (деление защиты ремня на 3 части)
import sys, json, numpy as np, trimesh
d = np.load(sys.argv[1]); job = json.loads(str(d["job"])); V, F = d["v"], d["f"]
m = trimesh.Trimesh(V, F, process=True)
out = dict(ok=0)
def box(lo, hi):
    lo = np.array(lo); hi = np.array(hi); b = trimesh.creation.box(extents=hi - lo); b.apply_translation((lo + hi) / 2); return b
try:
    if job["op"] == "pocket":
        lo = np.array(job["lo"]); hi = np.array(job["hi"])
        res = trimesh.boolean.difference([m, box(lo, hi)], engine="manifold")
        out = dict(ok=1 if len(res.faces) else 0, v=np.array(res.vertices), f=np.array(res.faces)); print("POCKET", len(m.faces), "->", len(res.faces))
    elif job["op"] == "split3":
        xc, yc = job["x_cut"], job["y_cut"]; B = 1000.0
        regs = {"a": box([-B, -B, -B], [xc, yc, B]), "b": box([xc, -B, -B], [B, yc, B]), "c": box([-B, yc, -B], [B, B, B])}
        ok = 1; out = {}
        for k, bx in regs.items():
            r = trimesh.boolean.intersection([m, bx], engine="manifold")
            print("PART", k, len(r.faces), "bodies", len(r.split(only_watertight=False)))
            out["v" + k] = np.array(r.vertices); out["f" + k] = np.array(r.faces)
            if len(r.faces) == 0: ok = 0
        out["ok"] = ok
except Exception as e:
    print("FAIL", e); out = dict(ok=0)
for k in ("v", "f"):
    out.setdefault(k, V if k == "v" else F)
np.savez(sys.argv[2], **out)
