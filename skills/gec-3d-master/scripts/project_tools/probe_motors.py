import bpy, json, math
from mathutils import Vector
dg = bpy.context.evaluated_depsgraph_get()
out = []
for o in bpy.data.objects:
    hm = o.get("hardware_model", "") or ""
    if o.type == "MESH" and str(hm).startswith("motor_NEMA17"):
        oe = o.evaluated_get(dg)
        M = oe.matrix_world
        out.append(dict(name=o.name, hm=str(hm), parent=o.parent.name if o.parent else None,
                        loc=[round(v, 2) for v in M.translation],
                        zaxis=[round(v, 3) for v in (M.to_3x3() @ Vector((0, 0, 1)))],
                        xaxis=[round(v, 3) for v in (M.to_3x3() @ Vector((1, 0, 0)))],
                        yaxis=[round(v, 3) for v in (M.to_3x3() @ Vector((0, 1, 0)))],
                        verts=len(o.data.vertices), data=o.data.name))
json.dump(out, open("G:/GEC/PAROL/3D/tools/motors_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", len(out))
