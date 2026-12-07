# blender -b PAROL6_assembly.blend --python add_tensioners.py -- [apply] [D=16]
# Ставит натяжители ремня J5 в сборку (после gen_tensioner.py): заменяет меш J5_part (отверстия под вставки),
# добавляет вставки, ролики Ø D на 2 подшипниках 623, проставки и винты M3x12 (круглая головка). Проверяет столкновения.
import bpy, json, math, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
APPLY = "apply" in sys.argv
D = 14
for a in sys.argv:
    if a.startswith("D="): D = int(a[2:])
BASE = "G:/GEC/PAROL/3D"
P = json.load(open(BASE + "/CAD/tensioner_params.json", encoding="utf-8"))
PT, PB, SP, RL = P["plate_top"], P["plate_bot"], P["spacer_h"], P["roller_len"]
J5 = bpy.data.objects["J5_part"]
STL_P = BASE + "/CAD/STL/printed_parts/04_Предплечье_J4(красный)"
STL_H = BASE + "/CAD/STL/hardware"

def import_mesh(path, name):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before][0]
    me = new.data; me.name = name
    bpy.data.objects.remove(new, do_unlink=True)
    return me

def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m

def make(name, mesh, loc, props, color, coll):
    o = bpy.data.objects.new(name, mesh)
    coll.objects.link(o)
    o.parent = J5
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = loc
    o.color = color
    for k, v in props.items(): o[k] = v
    return o

def build(diam, collection_name="Натяжители J5"):
    coll = bpy.data.collections.get(collection_name) or bpy.data.collections.new(collection_name)
    if coll.name not in [c.name for c in bpy.context.scene.collection.children]:
        bpy.context.scene.collection.children.link(coll)
    for o in list(coll.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = []
    for k, v in P["rollers"].items():
        x, y = v["center"]
        tag = "верх" if k == "upper" else "низ"
        mi = import_mesh(f"{STL_H}/insert_M3_brass_3p6x4.stl", f"insert.{k}")
        objs.append(make(f"Вставка_M3_натяжитель_{tag}", mi, (x, y, PT), dict(hardware_model="insert_M3_brass_3p6x4"), (0.85, 0.65, 0.2, 1), coll))
        ms = import_mesh(f"{STL_P}/J5_tensioner/J5_tensioner_spacer_0p6.stl", f"spacer.{k}")
        objs.append(make(f"Проставка_натяжитель_{tag}", ms, (x, y, PT), dict(model_file="J5_tensioner_spacer_0p6.stl", printed=1), (0.95, 0.5, 0.1, 1), coll))
        for i in range(2):
            mb = import_mesh(f"{STL_H}/bearing_ball_693_3x8x4.stl", f"b693.{k}.{i}")
            objs.append(make(f"Подшипник_693_натяжитель_{tag}_{i+1}", mb, (x, y, PT + SP + i * 4.0), dict(hardware_model="bearing_ball_693_3x8x4"), (0.7, 0.72, 0.78, 1), coll))
        mr = import_mesh(f"{STL_P}/J5_tensioner/J5_tensioner_roller_D{diam}.stl", f"roller.{k}")
        objs.append(make(f"Ролик_натяжитель_{tag}", mr, (x, y, PT + SP), dict(model_file=f"J5_tensioner_roller_D{diam}.stl", printed=1), (0.95, 0.5, 0.1, 1), coll))
        mc = import_mesh(f"{STL_H}/screw_M3x12_round.stl", f"screw.{k}")
        objs.append(make(f"Болт_M3x12_круглая_натяжитель_{tag}", mc, (x, y, PT + SP + 8.0 + 2.0), dict(hardware_model="screw_M3x12_round"), (0.8, 0.8, 0.82, 1), coll))
    return objs

def collisions(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    def bvh_of(o):
        oe = o.evaluated_get(dg); me = oe.to_mesh(); M = oe.matrix_world
        v = [M @ x.co for x in me.vertices]
        me.calc_loop_triangles()
        t = [tuple(l.vertices) for l in me.loop_triangles]
        oe.to_mesh_clear()
        return BVHTree.FromPolygons(v, t)
    mine = {o.name for o in objs}
    rollers = [o for o in objs if o.name.startswith("Ролик")]
    res = {}
    blockers = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_viewport and o.name not in mine
                and not o.name.startswith(("hole_", "Болт", "screw_", "Метка", "Поле_", "Луч", "Подпись")) and not o.name.endswith("_plug")
                and (o.get("source_file") or o.get("hardware_model") or o.get("model_file"))]
    for r in rollers:
        br = bvh_of(r)
        hit = {}
        for b in blockers:
            n = len(br.overlap(bvh_of(b)))
            if n: hit[b.name] = n
        res[r.name] = hit
    return res

# 1) заменить меш J5_part на версию с отверстиями под вставки
if APPLY:
    me = import_mesh(STL_P + "/J5_part.STL", "J5_part.tens")
    mats = [s.material for s in J5.material_slots]
    J5.data = me
    for m in mats:
        if m: me.materials.append(m)
    BELT = bpy.data.objects["J5_belt"]
    mb2 = import_mesh(STL_H + "/belt_HTD3M-246-6_J5_tensioned.stl", "J5_belt.tens")
    bm = [s.material for s in BELT.material_slots]
    BELT.data = mb2
    for m in bm:
        if m: mb2.materials.append(m)
    LID = bpy.data.objects["J5_belt_lid"]
    ml = import_mesh(STL_P + "/J5_belt_lid.STL", "J5_belt_lid.tens")
    lm = [s.material for s in LID.material_slots]
    LID.data = ml
    for m in lm:
        if m: ml.materials.append(m)
objs = build(D)
res = collisions(objs)
print("COLLISIONS D=%d" % D, json.dumps(res, ensure_ascii=False))
if APPLY:
    bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
    print("SAVED")
