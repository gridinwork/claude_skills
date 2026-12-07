import sys; sys.path.insert(0,"G:/GEC/PAROL/3D/tools/assembly_skill")
import asm,bpy,math,time
from mathutils import Matrix, Vector
# --- сопряжения на двух брусках
bpy.ops.wm.read_factory_settings(use_empty=True)
def box(name,sz,loc):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.active_object; o.name=name; o.scale=sz; bpy.ops.object.transform_apply(scale=True); return o
A=box("A",(40,40,10),(0,0,0)); B=box("B",(20,20,20),(37,11,63))
B.rotation_euler=(0.3,0.2,0.5); bpy.context.view_layer.update()
# 1) B стоит на A с зазором 0.5, грань B(-z) смотрит на грань A(+z)
mates=[dict(type="plane_distance",value=0.5,a=dict(obj="A",p=(0,0,5),n=(0,0,1)),b=dict(obj="B",p=(0,0,-10),n=(0,0,-1)))]
r=asm.solve_mates("B",mates); print("MATE1 dof_left",r["dof_left"],"residual %.5f"%r["residual"],"failed",len(r["failed"]),"B z-min gap", round(B.matrix_world.translation.z-10-5,3))
# 2) + параллельно: ещё и выровнять боковую грань B(+x) с A(+x) по параллельности
mates.append(dict(type="parallel",a=dict(obj="A",p=(20,0,0),n=(1,0,0)),b=dict(obj="B",p=(10,0,0),n=(1,0,0))))
r=asm.solve_mates("B",mates); print("MATE2 dof_left",r["dof_left"],"residual %.5f"%r["residual"],"failed",len(r["failed"]))
# 3) + расстояние боковых граней 3 мм -> фиксирует x; 4) соосное отверстие (ось z) -> всё
mates.append(dict(type="plane_distance",value=3.0,a=dict(obj="A",p=(20,0,0),n=(1,0,0)),b=dict(obj="B",p=(10,0,0),n=(-1,0,0))))
r=asm.solve_mates("B",mates); print("MATE3 dof_left",r["dof_left"],"residual %.5f"%r["residual"],"failed",len(r["failed"]))
mates.append(dict(type="plane_coincident",a=dict(obj="A",p=(0,20,0),n=(0,1,0)),b=dict(obj="B",p=(0,10,0),n=(0,-1,0))))
r=asm.solve_mates("B",mates); print("MATE4 dof_left",r["dof_left"],"residual %.5f"%r["residual"],"failed",len(r["failed"]))
# противоречие
bad=mates+[dict(type="plane_distance",value=9.0,a=dict(obj="A",p=(0,0,5),n=(0,0,1)),b=dict(obj="B",p=(0,0,-10),n=(0,0,-1)))]
r=asm.solve_mates("B",bad,apply=False); print("CONFLICT residual %.3f failed %d"%(r["residual"],len(r["failed"])))
