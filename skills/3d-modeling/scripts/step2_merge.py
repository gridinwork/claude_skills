# Step 2: merge A (whole, noisy) + B (end, clean) -> one solid, smooth, decimate
import trimesh, numpy as np, fast_simplification, pymeshfix
from trimesh.intersections import slice_mesh_plane
A=trimesh.load('work/A_fixed.stl'); B=trimesh.load('work/B_aligned.stl')
Y_SEAM=-115.0; OVER=8.0
# B region: y < seam+OVER ; A region: y > seam-OVER
Bc=slice_mesh_plane(B, plane_normal=[0,-1,0], plane_origin=[0,Y_SEAM+OVER,0], cap=True)
Ac=slice_mesh_plane(A, plane_normal=[0, 1,0], plane_origin=[0,Y_SEAM-OVER,0], cap=True)
print('B part',len(Bc.faces),Bc.is_watertight,' A part',len(Ac.faces),Ac.is_watertight)
U=trimesh.boolean.union([Ac,Bc],engine='manifold')
print('union',len(U.faces),U.is_watertight,round(U.volume/1000,2),'cm3',U.extents.round(1))
U.export('work/merged_raw.stl')
