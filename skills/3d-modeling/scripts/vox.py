import numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
PITCH=0.4
def voxelize(mesh, pitch=PITCH, pad=3.0):
    lo=mesh.bounds[0]-pad; hi=mesh.bounds[1]+pad
    n=np.ceil((hi-lo)/pitch).astype(int)
    xs=lo[0]+(np.arange(n[0])+0.5)*pitch; ys=lo[1]+(np.arange(n[1])+0.5)*pitch
    # tiny irrational jitter so rays do not hit shared triangle edges exactly
    X,Y=np.meshgrid(xs+1.234e-5,ys+2.718e-5,indexing='ij')
    O=np.column_stack([X.ravel(),Y.ravel(),np.full(X.size,lo[2]-1.0)]); D=np.tile([0,0,1.0],(len(O),1))
    ri=RayMeshIntersector(mesh)
    V=np.zeros(n,bool)
    CH=60000
    for s in range(0,len(O),CH):
        o=O[s:s+CH]; d=D[s:s+CH]
        loc,idx,_=ri.intersects_location(o,d,multiple_hits=True)
        if len(loc)==0: continue
        z=loc[:,2]; order=np.lexsort((z,idx)); idx=idx[order]; z=z[order]
        # parity pairs per ray
        starts=np.r_[0,np.flatnonzero(np.diff(idx))+1]
        for a,b in zip(starts,np.r_[starts[1:],len(idx)]):
            zz=z[a:b]
            if len(zz)%2: zz=zz[:-1]
            r=s+idx[a]; ix,iy=divmod(r,n[1])
            for k in range(0,len(zz),2):
                z0=int(np.ceil((zz[k]-lo[2])/pitch-0.5)); z1=int(np.floor((zz[k+1]-lo[2])/pitch-0.5))
                if z1>=z0: V[ix,iy,max(z0,0):z1+1]=True
    return V,lo
if __name__=='__main__':
    import time;t=time.time()
    m=trimesh.load('work/merged_raw.stl')
    V,lo=voxelize(m)
    print(V.shape,V.sum()*PITCH**3/1000,'cm3 (mesh',m.volume/1000,')',time.time()-t)
    np.savez_compressed('work/vox.npz',V=V,lo=lo)
