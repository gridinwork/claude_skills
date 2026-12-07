import bpy
from mathutils import Vector
sc = bpy.context.scene; sc.frame_set(1)
dx = bpy.data.objects["Рельс_каретка_J0"].matrix_world.translation.x; print("car x", dx)
lo, hi = Vector((-272 + dx, -78, -14)), Vector((-168 + dx, 78, 190))
for o in bpy.data.objects:
    if o.type != "MESH" or o.name.startswith("tc_") or o.hide_viewport: continue
    bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))); mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    if all(mn[i] < hi[i] and mx[i] > lo[i] for i in range(3)) and mx.x - mn.x < 600: print("NEAR", o.name, [round(v-dx*(i==0)) for i, v in enumerate(mn)], [round(v-dx*(i==0)) for i, v in enumerate(mx)])
