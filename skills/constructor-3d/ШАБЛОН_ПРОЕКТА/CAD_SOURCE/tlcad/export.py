"""STEP / STL / 3MF (Bambu Studio compatible) export helpers."""
import io
import json
import math
import os
import re
import zipfile
from xml.sax.saxutils import escape

import cadquery as cq

from .util import Part, bbox

STL_TOL = 0.02
STL_ANG = 0.12


def _shape(w):
    if isinstance(w, cq.Workplane):
        vals = [v for v in w.vals() if isinstance(v, cq.Shape)]
        return vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    return w


def ensure(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def step(w, path):
    cq.exporters.export(_shape(w), ensure(path), exportType="STEP")


def stl(w, path):
    cq.exporters.export(_shape(w), ensure(path), exportType="STL", tolerance=STL_TOL, angularTolerance=STL_ANG)


def assembly_step(items, path, name="assembly"):
    """items: list of Placed. Writes a coloured assembly STEP."""
    asm = cq.Assembly(name=name)
    used = {}
    for i, it in enumerate(items):
        nm = it.name
        used[nm] = used.get(nm, 0) + 1
        if used[nm] > 1:
            nm = f"{nm}_{used[nm]}"
        s = _shape(it.placed_shape())
        asm.add(s, name=nm, color=cq.Color(*it.color, 1.0))
    asm.save(ensure(path), exportType="STEP")


# ---------------------------------------------------------------- 3MF
def _mesh(w, tol=0.03, ang=0.15):
    s = _shape(w)
    v, t = s.tessellate(tol, ang)
    return [(p.x, p.y, p.z) for p in v], t


def _hex(rgb):
    return "#%02X%02X%02X" % tuple(int(max(0, min(1, c)) * 255) for c in rgb)


FLAT = r"G:\AI_Soft\3D_printers\data\flat"       # the owner's real slicer profiles, read only
SKIP = {"type", "name", "inherits", "from", "instantiation", "setting_id", "version", "description", "compatible_printers", "compatible_printers_condition", "studio_hidden"}
PRINTERS = {
    "A2L": {"machine": "Studio Bambu A2L 0.4", "process": "Studio 0.16mm High Quality @BBL A2L", "PLA": "Studio Bambu PLA Basic @BBL A2L", "title": "Bambu A2L", "bed": (330.0, 320.0, 325.0)},
    "A1": {"machine": "Studio Bambu A1 0.4", "process": "Studio 0.16mm High Quality @BBL A1", "PLA": "Studio Bambu PLA Basic @BBL A1 - 2026", "PETG": "Studio PETG @BBL A1", "TPU": "Studio Generic TPU @BBL A1 - Копировать",
           "title": "Bambu A1", "bed": (256.0, 256.0, 256.0)},
    "A1M": {"machine": "Studio Bambu A1 mini 0.4", "process": "Studio 0.16mm High Quality @BBL A1M", "PLA": "Studio Bambu PLA Matte @BBL A1M - PLA Матовый", "PETG": "Studio PETG @BBL A1M",
            "title": "Bambu A1 mini", "bed": (180.0, 180.0, 180.0)},
}


def _flat(kind, name):
    return json.load(open(os.path.join(FLAT, f"{kind}__{name}.json"), encoding="utf8"))


def project_settings(colours, printer, materials, extra=None):
    """Complete project: printer, 0.16 mm process, a filament per slot from the owner's slicer profiles, no supports, 15 % infill."""
    pr = PRINTERS[printer]
    cfg = {}
    for kind, name in (("machine", pr["machine"]), ("process", pr["process"])):
        cfg.update({k: v for k, v in _flat(kind, name).items() if k not in SKIP})
    fils = [_flat("filament", pr[m]) for m in materials]
    n = len(fils)
    for k, v in fils[0].items():
        if k in SKIP:
            continue
        if k == "filament_id":
            cfg["filament_ids"] = [f.get(k, v) for f in fils]
        elif isinstance(v, list) and v:
            cfg[k] = [(f.get(k) or v)[0] for f in fils]
        else:
            cfg[k] = v
    cfg["printer_settings_id"] = pr["machine"]
    cfg["print_settings_id"] = pr["process"]
    cfg["filament_settings_id"] = [pr[m] for m in materials]
    cfg["filament_colour"] = list(colours)
    cfg["different_settings_to_system"] = [""] * (n + 2)
    cfg["enable_support"] = "0"
    cfg["sparse_infill_density"] = "15%"
    cfg["name"] = "project_settings"
    cfg["from"] = "project"
    cfg.update(extra or {})
    return cfg


CLEAR_RGB = {(0.8, 0.92, 1.0), (0.95, 0.15, 0.1)}     # CLEAR и RED_T из parts.py: прозрачные катушки
CLEAR_RE = re.compile(r"lens|фар|фонар|стекл|beacon|маяч|clear|glass|прозрач|transparent|translucent", re.I)


def write_3mf(objects, path, title="TechnoLab", colours=("#808080",), printer="A1", materials=("PLA",), extra=None):
    """Bambu Studio project: objects = [{name, bodies:[(label, workplane, rgb, slot)], offset:(x,y)}], every body = a part bound to a filament slot.
    The slicer applies the slots only to a file with its own Application mark and a complete project_settings.config."""
    res, build, settings, inst = [], [], [], []
    oid = 1
    for ob in objects:
        ids = []
        for (lab, w, rgb, ext) in ob["bodies"]:
            verts, tris = _mesh(w)
            if not tris:
                continue
            vs = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in verts)
            ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
            res.append(f'<object id="{oid}" type="model"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
            ids.append((oid, lab, ext))
            oid += 1
        parent = oid
        oid += 1
        comps = "".join(f'<component objectid="{c}"/>' for c, _, _ in ids)
        res.append(f'<object id="{parent}" type="model"><components>{comps}</components></object>')
        ox, oy = ob.get("offset", (0.0, 0.0))
        build.append(f'<item objectid="{parent}" transform="1 0 0 0 1 0 0 0 1 {ox:.3f} {oy:.3f} 0" printable="1"/>')
        # 2026-11-09, Олег: прозрачные детали (фары, фонари, маячок) всегда 100 % заполнения, на уровне части
        clear_labs = {lab for lab, _, rgb, _ in ob["bodies"] if tuple(round(float(c), 2) for c in rgb) in CLEAR_RGB}
        clear = [bool(CLEAR_RE.search(lab) or CLEAR_RE.search(ob["name"]) or lab in clear_labs) for _, lab, _ in ids]
        dens = '<metadata key="sparse_infill_density" value="100%"/>'
        parts = "".join(f'<part id="{c}" subtype="normal_part"><metadata key="name" value="{escape(lab)}"/>'
                        '<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>'
                        f'<metadata key="extruder" value="{ext}"/>{dens if cl else ""}</part>' for (c, lab, ext), cl in zip(ids, clear))
        settings.append(f'<object id="{parent}"><metadata key="name" value="{escape(ob["name"])}"/><metadata key="extruder" value="{ids[0][2]}"/>'
                        f'{dens if clear and all(clear) else ""}{parts}</object>')
        inst.append(f'<model_instance><metadata key="object_id" value="{parent}"/><metadata key="instance_id" value="0"/></model_instance>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">'
             '<metadata name="Application">OrcaSlicer-2.4.2</metadata><metadata name="BambuStudio:3mfVersion">1</metadata>'
             f'<metadata name="Title">{escape(title)}</metadata><metadata name="Designer">TechnoLab / GEC Engineering</metadata>'
             f'<resources>{"".join(res)}</resources><build>{"".join(build)}</build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
          '<Default Extension="config" ContentType="text/xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    cfg = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>' + "".join(settings) +
           '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/><metadata key="locked" value="false"/>' + "".join(inst) + '</plate></config>')
    with zipfile.ZipFile(ensure(path), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", cfg)
        z.writestr("Metadata/project_settings.config", json.dumps(project_settings(list(colours), printer, list(materials), extra), ensure_ascii=False, indent=1))


def part_bodies(p: Part):
    """Print-oriented bodies of a part: [(label, shape, rgb, extruder)]."""
    if p.colors:
        return [(lab, s, rgb, slot) for lab, s, rgb, slot in p.print_colors()]
    return [("body", p.print_shape(), p.color, 1)]


def pack(parts_with_qty, bed=(175.0, 175.0), gap=4.0):
    """Very simple shelf packing. parts_with_qty: list of (Part, n). Returns list of plates,
    each a list of (Part, (x, y)) offsets for the bbox-centred print shape."""
    items = []
    for p, n in parts_with_qty:
        bb = bbox(p.print_shape())
        for k in range(n):
            items.append((p, bb.xlen, bb.ylen))
    items.sort(key=lambda t: -t[2])
    plates, cur, x, y, row_h = [], [], 0.0, 0.0, 0.0
    for p, w, h in items:
        if w > bed[0] or h > bed[1]:
            plates.append([(p, (bed[0] / 2, bed[1] / 2))])
            continue
        if x + w > bed[0]:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        if y + h > bed[1]:
            plates.append(cur)
            cur, x, y, row_h = [], 0.0, 0.0, 0.0
        cur.append((p, (x + w / 2, y + h / 2)))
        x += w + gap
        row_h = max(row_h, h)
    if cur:
        plates.append(cur)
    return plates
