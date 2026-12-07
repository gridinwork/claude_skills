# blender -b PAROL6_assembly.blend --python hide_electronics.py : убирает блок электроники (корпус, крышка, крышка вентилятора) и их винты/вставки/гайки;
# вставки, отверстия и гнёзда крепления в основании (main_base_blocker) остаются.
import bpy, json
BASE = "G:/GEC/PAROL/3D"
RM = {"Electronics_case_v1_1", "lid_electronics", "fan_cover"}
S = {x["name"]: x for x in json.load(open(BASE + "/tools/screw_final.json", encoding="utf-8"))}
col = bpy.data.collections.get("Электроника (отложено)") or bpy.data.collections.new("Электроника (отложено)")
if col.name not in [c.name for c in bpy.context.scene.collection.children]: bpy.context.scene.collection.children.link(col)
n = 0
for o in list(bpy.data.objects):
    hit = o.name in RM or (o.parent is not None and o.parent.name in RM)
    if o.name.startswith("Болт_") and not hit:
        if any(t in o.name for t in RM): hit = True
        else:
            i = S.get(o.name)
            if i and any(sg[2] in RM for sg in (i.get("seg") or [])): hit = True
    if hit:
        o.hide_viewport = True; o.hide_render = True; o["отложено"] = 1; n += 1
        for c in o.users_collection: c.objects.unlink(o)
        col.objects.link(o)
col.hide_viewport = True; col.hide_render = True
print("HIDDEN", n)
bpy.ops.wm.save_as_mainfile(filepath=BASE + "/PAROL6_assembly.blend", compress=True)
print("SAVED")
