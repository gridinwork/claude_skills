import bpy
from mathutils import Matrix
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"; H = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
names = {"ee_base_plate_servo_camera_mount": P, "ee_jaw_A_carrier": P, "ee_finger_A_floating": P, "ee_jaw_B": P, "ee_pinion_m1_z12": P, "ee_servo_MG90_feedback": H}
n = 0
for o in list(bpy.data.objects):
    mf = str(o.get("model_file", "")).replace(".stl", "")
    if o.type == "MESH" and mf in names:
        before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=names[mf] + mf + ".stl")
        t = [x for x in bpy.data.objects if x.name not in before][0]
        me = t.data; me.name = "ME_" + mf + "_dz"
        for m in o.data.materials: me.materials.append(m)
        o.data = me; bpy.data.objects.remove(t, do_unlink=True); n += 1
        print("MESH", o.name)
        if mf == "ee_servo_MG90_feedback":
            for m in o.data.materials:
                m.diffuse_color = (0.05, 0.05, 0.06, 1)
                if m.use_nodes and "Principled BSDF" in m.node_tree.nodes: m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1)
            o.color = (0.05, 0.05, 0.06, 1)
for o in bpy.data.objects:
    if o.type == "MESH" and ("шестерн" in o.name.lower()) and str(o.get("model_file", "")).startswith(("ee_screw", "ee_washer")):
        o.matrix_basis = Matrix.Translation((0, 0, 3.0)) @ o.matrix_basis; print("SHIFT", o.name)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("DZ_OK", n)
