import bpy
from mathutils import Matrix, Vector
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"; H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
def mf(o): return str(o.get("model_file", "")).replace(".stl", "")
for key, path in (("ee_base_plate_servo_camera_mount", P), ("ee_servo_MG90_feedback", H)):
    for o in [x for x in bpy.data.objects if x.type == "MESH" and mf(x) == key]:
        before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=path + key + ".stl")
        t = [x for x in bpy.data.objects if x.name not in before][0]; me = t.data; me.name = "ME_" + key + "_flip"
        for m in o.data.materials: me.materials.append(m)
        o.data = me; bpy.data.objects.remove(t, do_unlink=True)
for o in bpy.data.objects:
    if o.type == "MESH" and "_серво_" in o.name and mf(o).startswith("screw"):
        loc = o.matrix_basis.translation.copy(); loc.x = -loc.x
        m = o.matrix_basis.copy(); m.translation = loc; o.matrix_basis = m; print("MIRROR", o.name.encode("ascii", "replace").decode(), tuple(round(v, 1) for v in loc))
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("FLIP_OK")
