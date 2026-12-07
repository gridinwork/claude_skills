import os, json, itertools, numpy as np, trimesh, open3d as o3d, sys
from hole_register import holes3d, ROTS, H, ROOT
def scene_for(rel):
    m=trimesh.load(f"{ROOT}/{rel}",force="mesh")
    sc=o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.t.geometry.TriangleMesh(o3d.core.Tensor(m.vertices.astype(np.float32)),o3d.core.Tensor(m.faces.astype(np.uint32))))
    return sc
def candidates(A,B):
    HA=holes3d(A); HB=holes3d(B); out={}
    for R in ROTS:
        for (pa,aa,da,_,_) in HA:
            for (pb,ab,db,_,_) in HB:
                if abs(abs(np.dot(R@aa,ab))-1)>1e-6 or abs(da-db)>1.4: continue
                t=pb-R@pa; m=0
                for (qa,qaa,qda,_,_) in HA:
                    q=R@qa+t
                    for (qb,qab,qdb,_,_) in HB:
                        if np.linalg.norm(q-qb)<0.7 and abs(abs(np.dot(R@qaa,qab))-1)<1e-6 and abs(qda-qdb)<1.6: m+=1;break
                key=(tuple(np.round(R.flatten()).astype(int)),tuple(np.round(t,1)))
                out[key]=(m,R.copy(),t.copy())
    return out
def solve(A,B,minm=4):
    c=candidates(A,B); 
    if not c: return None
    mx=max(v[0] for v in c.values())
    if mx<minm: return None
    top=[v for v in c.values() if v[0]>=mx]
    mA=trimesh.load(f"{ROOT}/{A}",force="mesh"); pts=mA.sample(6000)
    scB=scene_for(B); best=None
    for m,R,t in top:
        q=(pts@R.T+t).astype(np.float32)
        occ=scB.compute_occupancy(o3d.core.Tensor(q)).numpy().mean()
        if best is None or occ<best[0]: best=(float(occ),m,R,t)
    return best
if __name__=="__main__":
    cases={"FOREARM/J4_output_pulley.STL":"FOREARM/J5_part.STL","UPPER_ARM/38_pulley_J3.STL":"ELBOW/Elbow_part.STL","SHOULDER/J1_rotation_shaft.STL":"SHOULDER/J1_backplate.STL",
           "BASE/main_base_blocker.STL":"BASE/Electronics_case_v1_1.STL","ELBOW/J4_bearing_backplate.STL":"FOREARM/J4_output_pulley.STL","SHOULDER/J1_backplate.STL":"SHOULDER/J1_rotation_shaft.STL"}
    out={}
    for A,B in cases.items():
        b=solve(A,B)
        if b is None: print(A,"none"); continue
        occ,m,R,t=b
        print("%-40s host=%-34s matches=%d collision=%.3f"%(A.split('/')[-1],B.split('/')[-1],m,occ),flush=True)
        out[A]=dict(matches=int(m),host=B,R=R.tolist(),t=t.tolist(),collision=occ)
    json.dump(out,open(os.environ['TEMP']+'/hole_reg3.json','w'))
