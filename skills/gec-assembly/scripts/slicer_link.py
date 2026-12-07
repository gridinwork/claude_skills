# -*- coding: utf-8 -*-
"""Связь с настроенной нарезкой Bambu Studio (A1, сопло 0,4, PETG) через конвейер TEHNOLAB: граммы и время для детали при заданных заполнении и периметрах.
Без Blender (нужны trimesh и конвейер G:/TEHNOLAB). Пример: python -X utf8 slicer_link.py деталь.stl 0.2 3"""
import os, sys, tempfile, pathlib

def slice_grams(stl_path, infill=0.2, loops=3, layer="0.16", workdir=None, slot=1):
    import trimesh
    sys.path.insert(0, "G:/TEHNOLAB/02_Agent/PrintOnline"); sys.path.insert(0, "G:/TEHNOLAB/01_Site/FrameBuilder")
    import make_3mf, po_slice
    work = workdir or tempfile.mkdtemp(); os.makedirs(work, exist_ok=True)
    m = trimesh.load(stl_path, force="mesh"); m.apply_translation([0, 0, -m.bounds[0, 2]])
    proj = os.path.join(work, "job.3mf")
    make_3mf.write_3mf(proj, [{"name": "Деталь", "tris": m.triangles, "slot": slot}], [{"slot": slot, "hex": "#FFFFFF"}], title="gec-strength",
                       settings={"sparse_infill_density": "%d%%" % round(infill * 100), "wall_loops": str(loops), "layer_height": layer, "enable_support": "0"})
    out = os.path.join(work, "out"); os.makedirs(out, exist_ok=True)
    po_slice.studio_run([po_slice.studio_exe(), "--slice", "0", "--outputdir", out, proj], 1800)
    g = os.path.join(out, "plate_1.gcode")
    if not os.path.exists(g): raise RuntimeError("нарезка не удалась (нет plate_1.gcode)")
    st = po_slice._parse_gcode_header(pathlib.Path(g)); return dict(grams=float(st["grams_petg"]), hours=float(st["hours"]), layers=int(st["layers"]))

if __name__ == "__main__":
    a = sys.argv[1:]; print(slice_grams(a[0], float(a[1]) if len(a) > 1 else 0.2, int(a[2]) if len(a) > 2 else 3))
