# v3 export: cleaned mesh -> smoothing -> decimation -> bed orientation (Kobra 2 Max) for slicer + Tinkercad variants
import trimesh, numpy as np, fast_simplification, pymeshfix, os
from trimesh.smoothing import filter_taubin
from scipy.spatial import cKDTree
raw=trimesh.load('work/clean_raw.stl'); 
if raw.volume<0: raw.invert()
filter_taubin(raw,lamb=0.5,nu=-0.53,iterations=12)
orig=trimesh.load('work/merged_raw.stl')
def decimate(m,n):
    v,f=fast_simplification.simplify(m.vertices.astype(np.float32),m.faces.astype(np.int32),target_count=n,agg=5)
    d=trimesh.Trimesh(v,f,process=True); fx=pymeshfix.MeshFix(d.vertices.copy(),d.faces.copy()); fx.repair(remove_smallest_components=True)
    return trimesh.Trimesh(fx.points,fx.faces,process=True)
def place(m):
    m=m.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(46),[0,0,1],m.centroid))
    lo,hi=m.bounds; m.apply_translation([210-(lo[0]+hi[0])/2,210-(lo[1]+hi[1])/2,-lo[2]]); return m
t=cKDTree(orig.sample(400000))
for name,n in (('slicer_full',300000),('tinkercad_lite',150000)):
    d=decimate(raw,n); dev,_=t.query(d.sample(100000))
    p=place(d); fn=f'out/grille_7M3853683_v3_{name}.stl'; p.export(fn)
    print(name,'faces',len(p.faces),'MB',round(os.path.getsize(fn)/1e6,1),'watertight',p.is_watertight,'vol cm3',round(p.volume/1000,1),
          'bbox',p.bounds[0].round(1).tolist(),p.bounds[1].round(1).tolist(),'dev from scan mm p50/p95/p99',np.percentile(dev,[50,95,99]).round(2).tolist())
