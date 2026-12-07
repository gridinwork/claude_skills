import bpy, json
dg = bpy.context.evaluated_depsgraph_get()
def info(n):
    o = bpy.data.objects[n]; oe = o.evaluated_get(dg); M = oe.matrix_world
    bb = [M @ __import__("mathutils").Vector(v) for v in o.bound_box]
    return o, M, bb
out = {}
J5, MJ5, bbJ5 = info("J5_part")
inv = MJ5.inverted()
out["J5_part"] = dict(source=str(J5.get("source_file")), world=[list(r) for r in MJ5])
for n in ("J5_belt_lid","J5_motor", "J5_pulley12", "J5_belt", "HTD3_48_J5_pulley", "J5_motor_plug", "J5_bearing", "J5_cover"):
    if n in bpy.data.objects:
        o, M, bb = info(n)
        ml = inv @ M
        lbb = [inv @ v for v in bb]
        out[n] = dict(local_matrix=[list(r) for r in ml], hm=str(o.get("hardware_model", "")), source=str(o.get("source_file", "")),
                      lmin=[min(v[i] for v in lbb) for i in range(3)], lmax=[max(v[i] for v in lbb) for i in range(3)])
# все объекты, у которых родитель J5_part или рядом
near = []
for o in bpy.data.objects:
    if o.type == "MESH" and o.parent and o.parent.name == "J5_part":
        near.append(dict(name=o.name, hm=str(o.get("hardware_model", "")), src=str(o.get("source_file", ""))))
out["children"] = near
json.dump(out, open("G:/GEC/PAROL/3D/tools/j5_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
