import bpy, json
dg = bpy.context.evaluated_depsgraph_get()
out = []
for o in bpy.data.objects:
    hm = str(o.get("hardware_model", ""))
    if o.type == "MESH" and (hm.startswith(("belt_", "bearing_ball", "pulley_")) or "pulley" in o.name.lower()):
        M = o.evaluated_get(dg).matrix_world
        out.append(dict(name=o.name, hm=hm, parent=o.parent.name if o.parent else None, loc=[round(v, 1) for v in M.translation]))
json.dump(out, open("G:/GEC/PAROL/3D/tools/belts_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", len(out))
