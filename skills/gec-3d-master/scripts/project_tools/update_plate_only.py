import bpy
P = "G:/GEC/PAROL/3D/CAD/STL/printed_parts/10_Концевой_узел_(новый)/"
key = "ee_base_plate_servo_camera_mount"
for o in [x for x in bpy.data.objects if x.type == "MESH" and str(x.get("model_file", "")).replace(".stl", "") == key]:
    before = set(bpy.data.objects.keys()); bpy.ops.wm.stl_import(filepath=P + key + ".stl")
    t = [x for x in bpy.data.objects if x.name not in before][0]; me = t.data; me.name = "ME_" + key + "_v3"
    for m in o.data.materials: me.materials.append(m)
    o.data = me; bpy.data.objects.remove(t, do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True); print("PLATE_OK")
