"""Two-colour (multi-part) 3MF for Bambu Studio: the plate (frame) and the text, each part bound to an AMS slot (= filament / extruder number).

    write_3mf("order.3mf", [{"name": "Рамка", "tris": plate_tris, "slot": 2}, {"name": "Текст", "tris": text_tris, "slot": 1}], ams=[{"slot":1,"hex":"#FFFFFF"}, ...])

Why a 3MF and not several STLs: Bambu Studio keeps the colour of every part and the profile in the project, so the file opens already painted, with
printer A1 0.4, process «0.16mm High Quality @BBL A1», 60 % infill and the four AMS filaments (filament number = AMS slot number after «Sync info»).
Layout of the file (the same as Bambu Studio writes): 3D/3dmodel.model (one assembly object made of one mesh object per part), Metadata/model_settings.config
(name, extruder of every part), Metadata/project_settings.config (the profile).  The model is put in the middle of the A1 bed (256 x 256 mm), bottom on z = 0."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

BED_MM = (256.0, 256.0)                                           # Bambu Lab A1
PRINTER = "Bambu Lab A1 0.4 nozzle"
PROCESS = "0.16mm High Quality @BBL A1"
FILAMENT = "Generic PETG @BBL A1"
LAYER_HEIGHT = "0.16"
INFILL = "60%"


def _mesh_xml(tris: np.ndarray) -> str:
    t = np.asarray(tris, dtype="float64").reshape(-1, 3)
    key = np.round(t, 5)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3)
    v = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in uniq)
    f = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in inv if a != b and b != c and a != c)
    return f"<mesh><vertices>{v}</vertices><triangles>{f}</triangles></mesh>"


HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "bambu" / "A1_project_settings.template.json"      # a real project of the owner (Bambu Studio 02.08.02.61): printer A1 0.4, PETG, 5 filament entries
SKIP = {"type", "name", "inherits", "from", "instantiation", "setting_id", "description", "compatible_printers", "compatible_printers_condition"}


def _studio_profiles_dir() -> Path | None:
    roots = [Path("C:/Program Files/Bambu Studio"), Path("C:/Program Files (x86)/Bambu Studio")]
    try:                                                                   # the Studio path from config/machine.json (found by the TEHNOLAB_ROOT.txt marker)
        r = Path(__file__).resolve()
        while not (r / "TEHNOLAB_ROOT.txt").is_file() and r.parent != r:
            r = r.parent
        mj = json.loads((r / "config" / "machine.json").read_text(encoding="utf-8"))
        exe = mj.get("bambu_studio") or (mj.get("paths") or {}).get("bambu_studio")
        if exe:
            roots.insert(0, Path(exe).parent)
    except Exception:
        pass
    for root in roots:
        d = root / "resources" / "profiles" / "BBL" / "process"
        if d.is_dir():
            return d
    return None


def flatten_process(name: str = PROCESS) -> dict:
    """The system process profile with its `inherits` chain resolved (child values win); {} when Bambu Studio's profiles are not found."""
    d = _studio_profiles_dir()
    if not d:
        return {}
    chain = []
    cur = name
    while cur and (d / f"{cur}.json").is_file() and len(chain) < 8:
        j = json.loads((d / f"{cur}.json").read_text(encoding="utf-8"))
        chain.append(j)
        cur = j.get("inherits")
    out: dict = {}
    for j in reversed(chain):
        out.update({k: v for k, v in j.items() if k not in SKIP})
    return out


def project_settings(ams: list[dict], extra: dict | None = None) -> dict:
    """Project profile written into the 3MF: the owner's real A1 project as the base, the process «0.16mm High Quality @BBL A1» (flattened) on top,
    60 % infill, no supports, and the colours of the AMS slots as filament colours 1-4 (entry 5 = the unused slot, ignored by the shop)."""
    cfg = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    cfg.update(flatten_process())
    n = len(cfg.get("filament_colour", [])) or 5
    slots = {int(s["slot"]): str(s["hex"]).upper() for s in ams}
    cfg["filament_colour"] = [slots.get(i + 1, "#000000") for i in range(n)]
    cfg["print_settings_id"] = PROCESS
    cfg["layer_height"] = LAYER_HEIGHT
    cfg["sparse_infill_density"] = INFILL
    cfg["enable_support"] = "0"
    cfg["different_settings_to_system"] = ["sparse_infill_density;enable_support", "", "", "", "", "", ""]
    cfg.update(extra or {})
    return cfg


def write_3mf(path, parts: list[dict], ams: list[dict], title: str = "TehnoLab order", settings: dict | None = None) -> dict:
    """parts: [{name, tris (n,3,3) mm, slot 1..4}] -> path. Returns {slot_of_part: ..., bbox: [...]}"""
    all_t = np.concatenate([np.asarray(p["tris"], dtype="float64").reshape(-1, 3) for p in parts])
    lo, hi = all_t.min(0), all_t.max(0)
    shift = np.array([BED_MM[0] / 2 - (lo[0] + hi[0]) / 2, BED_MM[1] / 2 - (lo[1] + hi[1]) / 2, -lo[2]])
    ids = {}
    objs = []
    n = 1
    asm_id = n
    for i, p in enumerate(parts):
        n += 1
        ids[i] = n
        objs.append(f'<object id="{n}" type="model">{_mesh_xml(np.asarray(p["tris"], dtype="float64"))}</object>')
    comps = "".join(f'<component objectid="{ids[i]}"/>' for i in range(len(parts)))
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
             'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">\n'
             ' <metadata name="Application">BambuStudio-02.08.02.61</metadata>\n'
             ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
             f' <metadata name="Title">{escape(title)}</metadata>\n'
             ' <resources>\n  ' + "\n  ".join(objs) +
             f'\n  <object id="{asm_id}" type="model"><components>{comps}</components></object>\n </resources>\n'
             f' <build>\n  <item objectid="{asm_id}" transform="1 0 0 0 1 0 0 0 1 {shift[0]:.5f} {shift[1]:.5f} {shift[2]:.5f}" printable="1"/>\n </build>\n</model>\n')
    main_slot = int(parts[0]["slot"])
    cfg = ['<?xml version="1.0" encoding="UTF-8"?>', "<config>", f'  <object id="{asm_id}">',
           f'    <metadata key="name" value="{escape(title)}"/>', f'    <metadata key="extruder" value="{main_slot}"/>']
    for i, p in enumerate(parts):
        cfg += [f'    <part id="{ids[i]}" subtype="normal_part">', f'      <metadata key="name" value="{escape(str(p["name"]))}"/>',
                '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>', f'      <metadata key="extruder" value="{int(p["slot"])}"/>', "    </part>"]
    cfg += ["  </object>", "  <plate>", '    <metadata key="plater_id" value="1"/>', '    <metadata key="plater_name" value=""/>', '    <metadata key="locked" value="false"/>',
            "    <model_instance>", f'      <metadata key="object_id" value="{asm_id}"/>', '      <metadata key="instance_id" value="0"/>', "    </model_instance>", "  </plate>", "</config>"]
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
              ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
              ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
              ' <Default Extension="config" ContentType="text/xml"/>\n</Types>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", "\n".join(cfg) + "\n")
        z.writestr("Metadata/project_settings.config", json.dumps(project_settings(ams, settings), ensure_ascii=False, indent=2))
    return {"parts": [{"name": p["name"], "slot": int(p["slot"])} for p in parts], "bbox_mm": [round(float(x), 2) for x in (*(lo + shift), *(hi + shift))]}
