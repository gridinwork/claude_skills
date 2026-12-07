import bpy
from mathutils import Matrix
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"
objs = list(bpy.data.objects)
def mf(o): return str(o.get("model_file", "")).replace(".stl", "")
car = [o for o in objs if mf(o) == "ee_jaw_A_carrier"][0]
before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=P + "ee_jaw_A.stl")
t = [x for x in bpy.data.objects if x.name not in before][0]; me = t.data; me.name = "ME_ee_jaw_A"
for m in car.data.materials: me.materials.append(m)
car.data = me; bpy.data.objects.remove(t, do_unlink=True)
car["model_file"] = "ee_jaw_A.stl"; car.name = "ee_Губка_А_с_пальцем"
dead = set(("ee_finger_A_floating", "ee_spring_A", "ee_spring_seat", "ee_grub_M3x8"))
kill = [o for o in objs if mf(o) in dead]
def kids(o):
    for c in o.children:
        yield c
        yield from kids(c)
allk = set(kill)
for o in kill:
    for c in list(o.children):
        if c in allk or str(c.get("model_file", "")).replace(".stl", "") in dead: continue
        mw = c.matrix_world.copy(); c.parent = car; c.matrix_parent_inverse = car.matrix_world.inverted(); c.matrix_world = mw   # накладка и её винты переходят на новую губку А
# крепёж, привязанный к удалённым деталям по имени (Болт_.. с свойством «деталь»)
names = set(o.name for o in kill)
for o in objs:
    if str(o.get("деталь", "")) in names: allk.add(o)
print("REMOVE", [o.name for o in allk])
for o in allk: bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("JAWA_OK")
