import sys; sys.path.insert(0,"G:/GEC/PAROL/3D/tools/assembly_skill")
import asm,bpy
from mathutils import Vector
asm.clear_anim(); asm.set_pose({k:0 for k in asm.JOINTS}); T0=asm.ee_matrix()
T1=T0.copy(); T1.translation+=Vector((-60,120,-80)); T2=T0.copy(); T2.translation+=Vector((-20,-100,40))
rep=asm.bake_motion([T1,T2,dict(J1=0,J2=0,J3=0,J4=0,J5=0,J6=0)],steps_per_seg=12,pos_only=True)
sc=bpy.context.scene; print("BAKE frames",sc.frame_start,sc.frame_end,"collisions",len(rep["collisions"]))
c=asm.ctrl(); 
for f in (1,13,25,37,49):
    sc.frame_set(f); print("  f",f,{k:round(c[k],1) for k in asm.JOINTS},"EE",[round(x) for x in asm.ee_matrix().translation])
