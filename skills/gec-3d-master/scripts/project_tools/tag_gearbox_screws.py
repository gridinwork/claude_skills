# blender -b PAROL6_assembly.blend --python tag_gearbox_screws.py : метка o["fastens"]="Jx_gearbox" на винтах, которыми редуктор крепится к держателю (они ставятся после установки узла)
import bpy
n = 0
for o in bpy.data.objects:
    nm = o.name
    t = None
    if nm.startswith("Болт_M3x20_J1_turret_motor_holder"): t = "J2_gearbox"
    elif nm.startswith("Болт_M3x8_J3_gearbox"): t = "J3_gearbox"
    elif nm.startswith("Болт_M3x10_wrist_gb"): t = "J6_gearbox"
    if t: o["fastens"] = t; n += 1
print("TAGGED", n)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
