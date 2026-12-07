import trimesh, numpy as np, fast_simplification, pymeshfix, sys
m=trimesh.load('work/clean_raw.stl'); m.invert() if m.volume<0 else None
print('raw faces',len(m.faces),'wt',m.is_watertight,'vol',round(m.volume/1000,1))
# light volume-preserving smoothing then decimate
from trimesh.smoothing import filter_taubin
filter_taubin(m,lamb=0.5,nu=-0.53,iterations=12)
keep=float(sys.argv[1]) if len(sys.argv)>1 else 160000
v,f=fast_simplification.simplify(m.vertices.astype(np.float32),m.faces.astype(np.int32),target_count=int(keep),agg=5)
d=trimesh.Trimesh(v,f,process=True)
fx=pymeshfix.MeshFix(d.vertices.copy(),d.faces.copy()); fx.repair(remove_smallest_components=True)
d=trimesh.Trimesh(fx.points,fx.faces,process=True)
print('final',len(d.faces),'wt',d.is_watertight,'vol',round(d.volume/1000,1),'ext',d.extents.round(1))
d.export('work/clean_dec.stl')
