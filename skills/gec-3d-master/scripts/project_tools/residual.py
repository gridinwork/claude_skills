import os, json, pickle, numpy as np, trimesh, open3d as o3d
from scipy.spatial import cKDTree
ROOT="G:/GEC/PAROL/source/repo/STL"
zero=pickle.load(open(os.environ["TEMP"]+"/zero_parts.pkl","rb"))
reg=json.load(open(os.environ["TEMP"]+"/registration3.json"))
placed={k:v for k,v in reg.items() if v["frac"]>=0.5}
res={}
for ln,(v,f) in zero.items():
    m=trimesh.Trimesh(v,f,process=False)
    pts=m.sample(400000)
    mask=np.zeros(len(pts),bool)
    for rel,r in placed.items():
        if r["link"]!=ln: continue
        pm=trimesh.load(os.path.join(ROOT,rel),force="mesh"); T=np.array(r["T"])
        pm.apply_transform(T)
        # близость точек звена к поверхности детали
        samp=pm.sample(120000)
        tree=cKDTree(samp)
        d,_=tree.query(pts)
        mask|=(d<1.2)
    resid=pts[~mask]
    print(ln,"residual points",len(resid),"of",len(pts),flush=True)
    if len(resid)<500: res[ln]=[]; continue
    pcd=o3d.geometry.PointCloud(); pcd.points=o3d.utility.Vector3dVector(resid)
    lab=np.array(pcd.cluster_dbscan(eps=3.0,min_points=30))
    cl=[]
    for k in range(lab.max()+1):
        P=resid[lab==k]
        if len(P)<800: continue
        c=P.mean(0); u,s,vt=np.linalg.svd(P-c,full_matrices=False)
        ext=[(P-c)@vt[i] for i in range(3)]
        cl.append(dict(n=int(len(P)),center=c.round(1).tolist(),axes=vt.round(3).tolist(),size=[round(float(e.max()-e.min()),1) for e in ext]))
    cl.sort(key=lambda x:-x["n"])
    res[ln]=cl
    for c in cl[:14]: print("   n=%6d center=%s size=%s"%(c["n"],c["center"],c["size"]))
json.dump(res,open(os.environ["TEMP"]+"/residual_clusters.json","w"))
