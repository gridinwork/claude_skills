import sys,time; sys.path.insert(0,"G:/GEC/PAROL/3D/tools/assembly_skill")
import importlib, asm; importlib.reload(asm)
import bpy, numpy as np
from mathutils import Matrix, Vector
asm.clear_anim(); asm.set_pose({k:0 for k in asm.JOINTS})
print("LIMITS",{k:tuple(round(x) for x in v) for k,v in asm.limits().items()})
# 1) IK: цель = положение конца в известной позе J=(20,15,-20,30,40,25)
q_true=dict(J1=20,J2=15,J3=-20,J4=30,J5=40,J6=25); asm.set_pose(q_true); T=asm.ee_matrix().copy()
asm.set_pose({k:0 for k in asm.JOINTS}); t0=time.time()
q,err,ok=asm.solve_ik(T); print("IK full6 err %.3f mm ok=%s time %.1fs"%(err,ok,time.time()-t0),{k:round(v,1) for k,v in q.items()})
# 2) IK с зафиксированной осью J1 и только позиция
asm.set_pose({k:0 for k in asm.JOINTS}); Tt=asm.ee_matrix().copy(); Tt.translation+=Vector((0,40,30))
q,err,ok=asm.solve_ik(Tt,fixed=["J1"],pos_only=True); print("IK J1 fixed pos-only err %.3f ok=%s"%(err,ok),{k:round(v,1) for k,v in q.items()})
# 3) недостижимая цель: должны упереться в пределы
asm.set_pose({k:0 for k in asm.JOINTS}); Tf=asm.ee_matrix().copy(); Tf.translation+=Vector((900,0,0))
q,err,ok=asm.solve_ik(Tf,pos_only=True); print("IK unreachable err %.1f ok=%s"%(err,ok),{k:round(v,1) for k,v in q.items()})
# 4) пересечения
t0=time.time(); col=asm.Collider(); print("Collider objs",len(col.objs),"base pairs",len(col.base),"build %.1fs"%(time.time()-t0))
for pose in (dict(J1=0),dict(J2=50,J3=-100),dict(J5=90),dict(J5=-90,J4=120)):
    asm.set_pose({**{k:0 for k in asm.JOINTS},**pose}); t0=time.time(); bad=asm.check_and_highlight(col)
    print("POSE",pose,"new collisions",len(bad),"%.1fs"%(time.time()-t0),bad[:3])
asm.clear_highlight()
