# Ремонт «битой» сетки (сотни оболочек, дыры): тело строится заново по занятости (open3d) + marching cubes.
# python repair_mesh_occupancy.py вход.stl выход.stl [шаг_мм=0.2] [граней=400000]
# Оставляет самое большое тело. Мелкие отверстия и карманы после ремонта сверить разрезами с оригиналом.
import sys,time,numpy as np,trimesh,open3d as o3d,pymeshlab
from scipy import ndimage
from skimage import measure
inp,out=sys.argv[1],sys.argv[2]
h=float(sys.argv[3]) if len(sys.argv)>3 else 0.2
faces=int(sys.argv[4]) if len(sys.argv)>4 else 400000
om=trimesh.load(inp); v=np.asarray(om.vertices,np.float32); f=np.asarray(om.faces,np.uint32)
sc=o3d.t.geometry.RaycastingScene(); sc.add_triangles(o3d.core.Tensor(v),o3d.core.Tensor(f))
lo=v.min(0)-3*h+0.0137; hi=v.max(0)+3*h
ax=[np.arange(lo[i],hi[i]+h,h,dtype=np.float32) for i in range(3)]
X,Y=np.meshgrid(ax[0],ax[1],indexing='ij'); t=time.time()
occ=np.zeros((len(ax[0]),len(ax[1]),len(ax[2])),bool)
for k,z in enumerate(ax[2]):
    P=np.stack([X,Y,np.full_like(X,z)],-1)
    occ[:,:,k]=sc.compute_occupancy(o3d.core.Tensor(P),nsamples=15).numpy()>0.5
print('occ',occ.shape,round(time.time()-t),flush=True)
# разлёты чётности вдали от поверхности убираем: связные области, разделённые реальной поверхностью, решаются большинством голосов
near=np.zeros(occ.shape,bool)
for k,z in enumerate(ax[2]):
    P=np.stack([X,Y,np.full_like(X,z)],-1)
    near[:,:,k]=sc.compute_distance(o3d.core.Tensor(P)).numpy()<0.87*h
lab,n=ndimage.label(~near); tot=np.bincount(lab.ravel(),minlength=n+1).astype(float); ins=np.bincount(lab.ravel(),weights=occ.ravel(),minlength=n+1)
frac=ins/np.maximum(tot,1)
big=np.argsort(tot[1:])[::-1][:8]+1; print('regions',n,[(int(tot[i]),round(float(frac[i]),4)) for i in big])
free=~near; dec=(frac>0.5)[lab]; print('flipped voxels',int((dec[free]!=occ[free]).sum())); occ=np.where(free,dec,occ); del lab,dec,near,free
cl=ndimage.binary_closing(occ,ndimage.generate_binary_structure(3,1))|occ
added=cl&~occ; print('closed voxels',added.sum()); occ=cl
lab,n=ndimage.label(occ); sz=np.bincount(lab.ravel()); sz[0]=0; print('solid parts',n,np.sort(sz)[::-1][:5]); occ=lab==sz.argmax(); del lab
band=ndimage.binary_dilation(occ)&~ndimage.binary_erosion(occ)
sdf=np.where(occ,np.float32(-h),np.float32(h))
idx=np.argwhere(band&~added); P=np.stack([ax[i][idx[:,i]] for i in range(3)],1)
dist=np.empty(len(P),np.float32)
for s in range(0,len(P),2_000_000):
    dist[s:s+2_000_000]=sc.compute_distance(o3d.core.Tensor(P[s:s+2_000_000])).numpy()
dist=np.clip(dist,1e-3,h)
t_=tuple(idx.T); sdf[t_]=np.where(occ[t_],-dist,dist)
print('sdf band',len(P),flush=True)
mv,mf,_,_=measure.marching_cubes(sdf,0.0,spacing=(h,h,h)); mv=mv+np.array([a[0] for a in ax])
r0=trimesh.Trimesh(mv,mf); print('mc',len(mf),r0.is_watertight,len(r0.split(only_watertight=False)),flush=True)
ms=pymeshlab.MeshSet(); ms.add_mesh(pymeshlab.Mesh(mv.astype(float),mf.astype(np.int32)))
ms.meshing_decimation_quadric_edge_collapse(targetfacenum=faces,preservenormal=True,preservetopology=True,qualitythr=0.4,planarquadric=True)
m=ms.current_mesh(); r=trimesh.Trimesh(m.vertex_matrix(),m.face_matrix())
parts=sorted(r.split(only_watertight=False),key=lambda p:-len(p.faces)); print('parts',[(len(p.faces),p.is_watertight,round(p.volume,2)) for p in parts[:8]])
r=parts[0]
if r.volume<0: r.invert()
print('rep',len(r.faces),r.is_watertight,len(r.split(only_watertight=False)),round(r.volume),np.round(r.bounds,2).tolist())
r.export(out)
