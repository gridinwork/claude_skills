import os, sys, json, time, glob, pickle
import numpy as np, trimesh, open3d as o3d
from scipy.spatial import cKDTree
ROOT="G:/GEC/PAROL/source/repo/STL"
zero=pickle.load(open(os.environ["TEMP"]+"/zero_parts.pkl","rb"))
VOX=1.8
def expected(rel):
    n=rel.split("/")[-1]; top=rel.split("/")[0]
    if top=="BASE": return ["base_link"]
    if top=="ELBOW": return ["L3","L2","L4"]
    if top in ("ESTOP","UTILITY"): return None
    if top=="GRIPPER_ATTACHMENTS": return ["L6"]
    if top=="WRIST": return ["L5","L6"]
    if top=="FOREARM": return ["L5","L4"] if "J5_pulley" in n else ["L4","L3","L5"]
    if top=="SHOULDER":
        if n.startswith("J1_rotation_shaft") or n.startswith("J2_stopper"): return ["L1","L2"]
        if n.startswith("J1_wires") or n.startswith("J1_backplate") or n.startswith("J1_belt"): return ["base_link","L1"]
        return ["L1","L2"]
    if top=="UPPER_ARM": return ["L2","L3"]
    return None
def prep(points,vox):
    p=o3d.geometry.PointCloud(); p.points=o3d.utility.Vector3dVector(points); p=p.voxel_down_sample(vox)
    p.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=vox*2.5,max_nn=30))
    f=o3d.pipelines.registration.compute_fpfh_feature(p,o3d.geometry.KDTreeSearchParamHybrid(radius=vox*7,max_nn=120))
    return p,f
links={}
for ln,(v,f) in zero.items():
    m=trimesh.Trimesh(v,f,process=False)
    links[ln]=(prep(m.sample(150000),VOX),cKDTree(m.sample(300000)))
out_path=os.environ["TEMP"]+"/registration3.json"
res=json.load(open(out_path)) if os.path.exists(out_path) else {}
files=sorted(glob.glob(ROOT+"/**/*.[sS][tT][lL]",recursive=True))
files=[f for f in files if "SMALL_PRINT_BED" not in f and "Horizontal" not in f]
for f in files:
    rel=os.path.relpath(f,ROOT).replace("\\","/")
    if rel in res: continue
    cands=expected(rel)
    if not cands: continue
    m=trimesh.load(f,force="mesh")
    if m.extents.max()<20: continue
    pts=m.sample(30000); src,sf=prep(pts,VOX)
    best=None; t0=time.time()
    for ln in cands:
        (tg,tf),tree=links[ln]
        for it in range(2):
            r=o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
                src,tg,sf,tf,True,VOX*1.5,o3d.pipelines.registration.TransformationEstimationPointToPoint(False),3,
                [o3d.pipelines.registration.CorrespondenceCheckerBasedOnEdgeLength(0.9),
                 o3d.pipelines.registration.CorrespondenceCheckerBasedOnDistance(VOX*1.5)],
                o3d.pipelines.registration.RANSACConvergenceCriteria(1000000,0.999))
            ic=o3d.pipelines.registration.registration_icp(src,tg,1.0,r.transformation,o3d.pipelines.registration.TransformationEstimationPointToPlane())
            T=ic.transformation
            q=(T[:3,:3]@pts[::5].T).T+T[:3,3]
            d,_=tree.query(q); frac=float(np.mean(d<0.8))
            if best is None or frac>best[0]: best=(frac,float(np.median(d)),ln,T)
    frac,med,ln,T=best
    res[rel]=dict(link=ln,frac=frac,median=med,T=T.tolist(),pass3=True)
    print("%-52s link=%-9s frac=%.2f med=%.2f %.0fs"%(rel,ln,frac,med,time.time()-t0),flush=True)
    json.dump(res,open(out_path,"w"))
print("FINISHED",flush=True)
