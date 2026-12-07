import bpy, bmesh, json, math, os, sys
import xml.etree.ElementTree as ET
from mathutils import Matrix, Vector, Euler

TEMP = os.environ["TEMP"]
URDF = "G:/GEC/PAROL/source/repo/PAROL6_URDF/PAROL6/urdf/PAROL6.urdf"
MESH = "G:/GEC/PAROL/source/repo/PAROL6_URDF/PAROL6/meshes"
STL = "G:/GEC/PAROL/source/repo/STL"
OUT = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
reg = json.load(open(TEMP + "/registration3.json", encoding="utf-8"))
holes = json.load(open(TEMP + "/holes_audit.json", encoding="utf-8"))

STRUCT = {
 "FOREARM/J4_output_pulley.STL", "FOREARM/HTD3_48_J5_pulley.STL", "UPPER_ARM/38_pulley_J3.STL", "UPPER_ARM/42_pulley.STL",
 "SHOULDER/J1_rotation_shaft.STL", "SHOULDER/J1_turret_motor_holder.STL", "UPPER_ARM/J2_shaft.STL", "UPPER_ARM/Upper_arm.STL",
 "ELBOW/Elbow_part.STL", "FOREARM/J5_part.STL", "WRIST/wrist.STL", "SHOULDER/J1_turret_rework_blocker.STL", "BASE/main_base_blocker.STL",
 "GRIPPER_ATTACHMENTS/Pneumatic_gripper_holder.STL",
}
THR_FRAC, THR_EXT = 0.55, 20.0
def expected_links(rel):
    n = rel.split("/")[-1]
    top = rel.split("/")[0]
    if top == "BASE": return {"base_link"}
    if top == "ELBOW": return {"L3"}
    if top in ("ESTOP", "UTILITY"): return set()
    if top == "GRIPPER_ATTACHMENTS": return {"L6"}
    if top == "WRIST": return {"L5"}
    if top == "FOREARM":
        return {"L5"} if "J5_pulley" in n else {"L4"}
    if top == "SHOULDER":
        if n.startswith("J1_rotation_shaft") or n.startswith("J2_stopper"): return {"L1", "L2"}
        if n.startswith("J1_wires") or n.startswith("J1_backplate") or n.startswith("J1_belt"): return {"base_link", "L1"}
        return {"L1"}
    if top == "UPPER_ARM":
        if "pulley" in n: return {"L2", "L3"}
        return {"L2"}
    return None


# ---------- scene setup ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 0.001
sc.unit_settings.length_unit = "MILLIMETERS"
sc.frame_start, sc.frame_end = 1, 360

def rpy_to_M(r, p, y):
    return (Euler((r, p, y), "XYZ")).to_matrix().to_4x4()
# URDF: R = Rz(y) Ry(p) Rx(r) == Euler XYZ extrinsic == Blender Euler('XYZ')

root = ET.parse(URDF).getroot()
joints = []
for j in root.findall("joint"):
    o = j.find("origin")
    xyz = [float(v) for v in o.get("xyz").split()]
    rpy = [float(v) for v in o.get("rpy").split()]
    ax = j.find("axis"); lim = j.find("limit")
    joints.append(dict(name=j.get("name"), type=j.get("type"), parent=j.find("parent").get("link"), child=j.find("child").get("link"),
                       xyz=xyz, rpy=rpy, axis=[float(v) for v in ax.get("xyz").split()] if ax is not None else None,
                       lo=float(lim.get("lower")) if (lim is not None and lim.get("lower")) else -math.pi, hi=float(lim.get("upper")) if (lim is not None and lim.get("upper")) else math.pi))
W = {"world": Matrix.Identity(4)}
for j in joints:
    M = W[j["parent"]] @ (Matrix.Translation(Vector(j["xyz"])) @ rpy_to_M(*j["rpy"]))
    W[j["child"]] = M
# to mm
Wmm = {}
for k, M in W.items():
    Mm = M.copy(); Mm.translation = M.translation * 1000.0
    Wmm[k] = Mm

col_ref = bpy.data.collections.new("Каркас_URDF (упрощённые звенья)"); sc.collection.children.link(col_ref)
col_parts = bpy.data.collections.new("Детали_STL (размещены приблизительно)"); sc.collection.children.link(col_parts)
col_free = bpy.data.collections.new("Детали_STL (не размещены)"); sc.collection.children.link(col_free)
col_holes = bpy.data.collections.new("Метки_отверстий (красные M3, оранжевые M4)"); sc.collection.children.link(col_holes)
col_rig = bpy.data.collections.new("Суставы"); sc.collection.children.link(col_rig)

def mat(name, rgba, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Alpha"].default_value = alpha
    if alpha < 1.0:
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    m.diffuse_color = rgba
    return m

LC = {"base_link": (0.7, 0.7, 0.7, 1), "L1": (0.35, 0.55, 0.86, 1), "L2": (0.9, 0.59, 0.24, 1), "L3": (0.43, 0.75, 0.43, 1),
      "L4": (0.78, 0.35, 0.35, 1), "L5": (0.67, 0.47, 0.78, 1), "L6": (0.94, 0.86, 0.31, 1)}

def import_stl(path):
    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=path)
    new = [o for o in bpy.data.objects if o.name not in before]
    return new[0]

def link_to(col, obj):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)

# ---------- joint empties ----------
J = {}  # link -> empty (joint frame)
base = bpy.data.objects.new("base_link", None); col_rig.objects.link(base); base.empty_display_type = "ARROWS"; base.empty_display_size = 40
J["base_link"] = base
for j in joints:
    if j["type"] not in ("revolute", "continuous"):
        continue
    e = bpy.data.objects.new("J_" + j["child"], None)
    e.empty_display_type = "ARROWS"; e.empty_display_size = 40
    col_rig.objects.link(e)
    bpy.context.view_layer.update()
    par = J[j["parent"]]
    e.parent = par
    e.matrix_parent_inverse = par.matrix_world.inverted() @ Wmm[j["child"]]
    e.rotation_mode = "XYZ"
    e["axis_sign"] = 1.0 if j["axis"][2] >= 0 else -1.0
    e["lo"], e["hi"] = j["lo"], j["hi"]
    J[j["child"]] = e
    bpy.context.view_layer.update()
bpy.context.view_layer.update()

# ---------- URDF link meshes (reference) ----------
for ln, e in J.items():
    mf = ln + ".STL"
    o = import_stl(os.path.join(MESH, mf))
    o.name = "URDF_" + ln
    o.scale = (1000.0, 1000.0, 1000.0)
    o.matrix_world = Wmm[ln] @ Matrix.Diagonal((1000.0, 1000.0, 1000.0, 1.0))
    link_to(col_ref, o)
    o.parent = e
    o.matrix_parent_inverse = e.matrix_world.inverted()
    o.data.materials.append(mat("M_" + ln, LC[ln], 0.35))
    o.show_transparent = True
    o.display_type = "WIRE"
    o.color = (*LC[ln][:3], 1.0)
    o.hide_render = True


import numpy as _np
RES = {}
for _rel, _r in reg.items():
    if _r["frac"] >= (THR_FRAC if _rel in STRUCT else 0.75) and max(holes.get(_rel, {"extent": [0]})["extent"]) >= THR_EXT:
        RES[_rel] = (_np.array(_r["T"]), _r["link"], "registration")
_hr_path = TEMP + "/hole_reg3.json"
if os.path.exists(_hr_path):
    _hr = json.load(open(_hr_path, encoding="utf-8"))
    for _pass in range(4):
        for _rel, _h in _hr.items():
            if _rel in RES or _h["matches"] < 4 or _h["host"] not in RES:
                continue
            _Th, _lk, _ = RES[_h["host"]]
            _M = _np.eye(4); _M[:3, :3] = _np.array(_h["R"]); _M[:3, 3] = _np.array(_h["t"])
            RES[_rel] = (_Th @ _M, _lk, "holes->" + _h["host"])

_ov_path = TEMP + "/overrides.json"
if os.path.exists(_ov_path):
    for _rel, _o in json.load(open(_ov_path, encoding="utf-8")).items():
        RES[_rel] = (_np.array(_o["T"]), _o["link"], "axis rule")

# ---------- parts ----------
placed, unplaced = [], []
for rel in sorted(holes.keys()):
    path = os.path.join(STL, rel)
    r = reg.get(rel)
    ext = max(holes[rel]["extent"])
    o = import_stl(path)
    o.name = rel.split("/")[-1].replace(".STL", "")
    ok = rel in RES
    o["registration_fraction"] = r["frac"] if r else 0.0
    o["registration_link"] = r["link"] if r else ""
    o["struct"] = rel in STRUCT
    o["source_file"] = rel
    if ok:
        T = Matrix(RES[rel][0].tolist())
        o.matrix_world = T
        o["placement"] = RES[rel][2]
        link_to(col_parts, o)
        _lk = RES[rel][1]
        o.parent = J[_lk]
        o.matrix_parent_inverse = J[_lk].matrix_world.inverted()
        bpy.context.view_layer.update()
        placed.append(o)
    else:
        link_to(col_free, o)
        unplaced.append(o)
    lk = RES[rel][1] if rel in RES else (r["link"] if r else (sorted(expected_links(rel) or {"base_link"})[0]))
    col = LC.get(lk, (0.8, 0.8, 0.8, 1))
    o.data.materials.append(mat("P_" + o.name, col))
    o.color = col

# unplaced: grid to the side
x0, y0 = 450.0, -400.0
for i, o in enumerate(unplaced):
    o.matrix_world = Matrix.Translation((x0 + (i % 6) * 180.0, y0 + (i // 6) * 200.0, 0))


# ---------- hardware (motors, gearboxes, couplers, screws ...) ----------
HW_DIR = "G:/GEC/PAROL/3D/CAD/STL/hardware"
HWC = {"motor": (0.10, 0.10, 0.12, 1), "gearbox": (0.72, 0.76, 0.85, 1), "coupler": (0.85, 0.65, 0.25, 1), "screw": (0.30, 0.30, 0.35, 1),
       "bearing": (0.62, 0.62, 0.70, 1), "pulley": (0.80, 0.80, 0.83, 1), "belt": (0.08, 0.08, 0.08, 1), "other": (0.5, 0.5, 0.5, 1)}
hw_cols = {}
hw_mats = {k: mat("HW_" + k, v) for k, v in HWC.items()}
bpy.context.view_layer.update()
pl_path = TEMP + "/placements.json"
if os.path.exists(pl_path):
    for pl in json.load(open(pl_path, encoding="utf-8")):
        part = bpy.data.objects.get(pl["part"])
        if part is None:
            print("NO PART", pl["part"]); continue
        o = import_stl(os.path.join(HW_DIR, pl["model"] + ".stl"))
        o.name = pl["id"]
        j = pl.get("joint", "HW")
        if j not in hw_cols:
            hw_cols[j] = bpy.data.collections.new("Оборудование и крепёж " + j); sc.collection.children.link(hw_cols[j])
        link_to(hw_cols[j], o)
        z = Vector(pl["z"]).normalized()
        hint = Vector(pl["x"]) if "x" in pl else (Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0)))
        x = (hint - hint.dot(z) * z).normalized(); y = z.cross(x)
        R = Matrix(((x.x, y.x, z.x, 0), (x.y, y.y, z.y, 0), (x.z, y.z, z.z, 0), (0, 0, 0, 1)))
        if "x" in pl:
            pass
        o.matrix_world = part.matrix_world @ (Matrix.Translation(Vector(pl["pos"])) @ R)
        o.parent = part; o.matrix_parent_inverse = part.matrix_world.inverted()
        k = pl.get("kind", "other")
        o.data.materials.append(hw_mats.get(k, hw_mats["other"])); o.color = HWC.get(k, HWC["other"])
        o["hardware_model"] = pl["model"]

bpy.context.view_layer.update()
# ---------- hole markers on structural placed parts ----------
mat_m3 = mat("Hole_M3", (1, 0.1, 0.1, 1)); mat_m4 = mat("Hole_M4", (1, 0.55, 0, 1))
n_markers = 0
for o in placed:
    rel = o["source_file"]
    if rel not in STRUCT:
        continue
    for h in holes[rel]["holes"]:
        d = h["d"]
        if 2.5 <= d < 3.15: m = mat_m3
        elif 3.5 <= d < 4.0: m = mat_m4
        else: continue
        L = max(h["h1"] - h["h0"], 1.0)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=d / 2, radius2=d / 2, depth=L)
        me = bpy.data.meshes.new("hole"); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("hole_%s_%.1f" % (o.name, d), me)
        ob.data.materials.append(m)
        col_holes.objects.link(ob)
        ax = h["axis"]; mid = (h["h0"] + h["h1"]) / 2
        # cylinder axis is local Z; rotate to hole axis, place at part-local coords
        if ax == "z":
            loc = Vector((h["c1"], h["c2"], mid)); rot = Matrix.Identity(4)
        elif ax == "x":
            loc = Vector((mid, h["c1"], h["c2"])); rot = Matrix.Rotation(math.pi / 2, 4, "Y")
        else:
            loc = Vector((h["c1"], mid, h["c2"])); rot = Matrix.Rotation(math.pi / 2, 4, "X")
        local = Matrix.Translation(loc) @ rot
        ob.matrix_world = o.matrix_world @ local
        ob.parent = o; ob.matrix_parent_inverse = o.matrix_world.inverted()
        n_markers += 1

# ---------- limits and animation ----------
import itertools
names = ["L1", "L2", "L3", "L4", "L5", "L6"]
for k, ln in enumerate(names):
    e = J.get(ln)
    if e is None:
        continue
    c = e.constraints.new("LIMIT_ROTATION")
    c.use_limit_z = True
    lo, hi = e["lo"], e["hi"]
    if e["axis_sign"] < 0:
        lo, hi = -hi, -lo
    c.min_z, c.max_z = lo, hi
    c.owner_space = "LOCAL"
    # демонстрационная анимация: по очереди
    f0 = 1 + k * 50
    for f, frac in [(f0, 0.0), (f0 + 25, 0.6), (f0 + 50, 0.0)]:
        e.rotation_euler = (0, 0, e["axis_sign"] * frac * (e["hi"] if frac > 0 else 0))
        e.keyframe_insert("rotation_euler", frame=f)
    e.rotation_euler = (0, 0, 0)
    e.keyframe_insert("rotation_euler", frame=1)

# camera / light
cam = bpy.data.cameras.new("Cam"); co = bpy.data.objects.new("Camera", cam); sc.collection.objects.link(co)
co.location = (700, -900, 600); co.rotation_euler = (math.radians(65), 0, math.radians(38)); sc.camera = co
ld = bpy.data.lights.new("Sun", "SUN"); lo_ = bpy.data.objects.new("Sun", ld); sc.collection.objects.link(lo_); lo_.rotation_euler = (math.radians(50), 0, math.radians(30))

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT, "placed", len(placed), "unplaced", len(unplaced), "markers", n_markers)
