# Step 1: take main components, drop specks, repair holes, ICP scan2 -> scan1
import trimesh, numpy as np, pymeshfix
def main_part(m, min_faces=2000):
    parts=[p for p in m.split(only_watertight=False) if len(p.faces)>=min_faces]
    print(' kept',[len(p.faces) for p in parts]); return trimesh.util.concatenate(parts)
def fix(m):
    f=pymeshfix.MeshFix(m.vertices.copy(), m.faces.copy()); f.repair(remove_smallest_components=True)
    return trimesh.Trimesh(f.points, f.faces, process=True)
out={}
for k,fn in (('A','scans/scan1_full_noisy.stl'),('B','scans/scan2_end_clean.stl')):
    m=trimesh.load(fn,force='mesh'); m.merge_vertices(); m=main_part(m); r=fix(m)
    print(k,'faces',len(r.faces),'watertight',r.is_watertight,'volume cm3',round(r.volume/1000,2),'extents',r.extents.round(1))
    out[k]=r
A,B=out['A'],out['B']
# ICP B -> A, only using B points that lie in the shared region
M,_,cost=trimesh.registration.icp(B.sample(40000), A, max_iterations=60, scale=False, reflection=False)
print('ICP cost',cost); print(M.round(4))
B.apply_transform(M)
A.export('work/A_fixed.stl'); B.export('work/B_aligned.stl')
