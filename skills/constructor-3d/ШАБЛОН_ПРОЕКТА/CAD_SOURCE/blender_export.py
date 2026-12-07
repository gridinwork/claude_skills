"""Exports every placed part for Blender: BLENDER/meshes/*.stl + manifest.json.  Disassembly order comes from tlcad/project.py.
Then:  blender -b -P blender_scene.py [-- render]   builds BLENDER/<SLUG>.blend with the explode animation and a video."""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build as B
from tlcad import parts as X, project as CFG
from tlcad.util import bbox

OUT = os.path.join(ROOT, "BLENDER")
MESH = os.path.join(OUT, "meshes")


def main():
    B.init()
    if os.path.isdir(MESH):
        shutil.rmtree(MESH)
    os.makedirs(MESH)
    stage_of = {g: i for i, (_, gs, _) in enumerate(CFG.STAGES) for g in gs}
    entries = []
    lo, hi = [1e9] * 3, [-1e9] * 3

    def add(item, key):
        nonlocal lo, hi
        shape = item.placed_shape()
        m = B.to_mesh(shape)
        fn = f"{len(entries):03d}_{item.name}.stl"
        m.export(os.path.join(MESH, fn))
        bb = bbox(shape)
        lo = [min(lo[0], bb.xmin), min(lo[1], bb.ymin), min(lo[2], bb.zmin)]
        hi = [max(hi[0], bb.xmax), max(hi[1], bb.ymax), max(hi[2], bb.zmax)]
        cy = (bb.ymin + bb.ymax) / 2
        if key == CFG.FIXED_GROUP:
            stage, flight = -1, [0, 0, 0]
        else:
            stage = stage_of[key]
            flight = [(1 if cy >= 0 else -1) * float(v[1:]) if isinstance(v, str) else float(v) for v in CFG.STAGES[stage][2]]
        entries.append({"file": fn, "name": item.name, "group": key, "color": list(item.color), "stage": stage, "flight": flight, "glass": item.name.endswith("_lens")})

    for g in X.GROUPS:
        for it in X.group(g):
            add(it, g)
    for r in X.refs():
        add(r, "_".join(r.name.split("_")[:2]))
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf8") as f:
        json.dump({"slug": CFG.SLUG, "stages": [s[0] for s in CFG.STAGES], "items": entries, "center": [(a + b) / 2 for a, b in zip(lo, hi)], "size": max(b - a for a, b in zip(lo, hi))}, f, ensure_ascii=False, indent=0)
    print("exported", len(entries))


if __name__ == "__main__":
    main()
