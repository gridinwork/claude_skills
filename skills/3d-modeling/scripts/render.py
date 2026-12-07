import trimesh,numpy as np,sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
def render(meshes,views,out,maxf=40000):
    fig=plt.figure(figsize=(7*len(views),7))
    for i,(el,az) in enumerate(views):
        ax=fig.add_subplot(1,len(views),i+1,projection='3d')
        for m,col in meshes:
            f=m.faces if len(m.faces)<=maxf else m.faces[np.random.RandomState(0).choice(len(m.faces),maxf,replace=False)]
            tri=m.vertices[f]; n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); n/=np.linalg.norm(n,axis=1)[:,None]+1e-9
            el_r,az_r=np.radians(el),np.radians(az)
            L=np.array([np.cos(el_r)*np.cos(az_r),np.cos(el_r)*np.sin(az_r),np.sin(el_r)])
            sh=np.abs(n@L)*0.8+0.2
            c=np.outer(sh,col)
            ax.add_collection3d(Poly3DCollection(tri,facecolors=c,edgecolors='none'))
        allv=np.vstack([m.vertices for m,_ in meshes]); lo,hi=allv.min(0),allv.max(0); mid=(lo+hi)/2; r=(hi-lo).max()/2
        ax.set_xlim(mid[0]-r,mid[0]+r);ax.set_ylim(mid[1]-r,mid[1]+r);ax.set_zlim(mid[2]-r,mid[2]+r)
        ax.view_init(el,az); ax.set_axis_off()
    plt.tight_layout(); plt.savefig(out,dpi=70); plt.close()
