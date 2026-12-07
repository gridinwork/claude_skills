import bpy
sc=bpy.context.scene; sc.frame_set(1)
for n in ("Концевой_узел_G","TCP_захвата","Pneumatic_gripper_holder","Wrist"):
    o=bpy.data.objects.get(n)
    if o:
        bb=[o.matrix_world@__import__('mathutils').Vector(v) for v in o.bound_box]
        print(n,[round(v) for v in o.matrix_world.translation],[round(min(b[i] for b in bb)) for i in range(3)],[round(max(b[i] for b in bb)) for i in range(3)], o.parent.name if o.parent else None)
print([ (o.name) for o in bpy.data.objects if o.parent and o.parent.name=="Концевой_узел_G"][:60])
