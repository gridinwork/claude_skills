# Straighten ("unbend") the scan volume along its spine so the part becomes an almost constant-section extrusion.
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
P=0.4
d=np.load('work/vox.npz'); V=d['V']; lo=d['lo']
sp=np.load('work/spine_raw.npz'); ys,zmin,xc=sp['ys'],sp['zmin'],sp['xc']
okz=(ys>-225)&(ys<250)&np.isfinite(zmin); okx=(ys>-225)&(ys<205)&np.isfinite(xc)
cz=np.polyfit(ys[okz],zmin[okz],7); cx=np.polyfit(ys[okx],xc[okx],4)
def _ext(coef,yv,y0,y1):
    yv=np.asarray(yv,float); out=np.polyval(coef,np.clip(yv,y0,y1))
    for edge,m in ((y0,yv<y0),(y1,yv>y1)):
        out=np.where(m,np.polyval(coef,edge)+np.polyval(np.polyder(coef),edge)*(yv-edge),out)
    return out
def spine_y(yv):
    return _ext(cx,yv,-225.,205.),_ext(cz,yv,-225.,250.)
# arc-length parametrisation along a fine y grid
yy=np.linspace(-300,420,72001); xs,zs=spine_y(yy)
ds=np.hypot(np.diff(yy),np.diff(zs)); sarr=np.r_[0,np.cumsum(ds)]; s_of=lambda sv: np.interp(sv,sarr,yy)
theta=np.arctan2(np.gradient(zs,yy),1.0)
# straight-space grid
U=np.arange(-62,62,P); Vv=np.arange(-8,50,P)
smin,smax=sarr[np.searchsorted(yy,-262)],sarr[np.searchsorted(yy,285)]
S=np.arange(smin,smax,P)
def to_xyz(u,s,v):
    y_s=s_of(s); xs_,zs_=spine_y(y_s); th=np.interp(y_s,yy,theta)
    return xs_+u, y_s - v*np.sin(th), zs_ + v*np.cos(th)
if __name__=='__main__':
    F=gaussian_filter(V.astype(np.float32),0.6)
    out=np.zeros((len(U),len(S),len(Vv)),np.float32)
    uu,vv=np.meshgrid(U,Vv,indexing='ij')
    for k in range(0,len(S),50):
        sc=S[k:k+50]
        X=np.empty((len(U),len(sc),len(Vv)),np.float32);Y=X.copy();Z=X.copy()
        for i,s in enumerate(sc):
            x_,y_,z_=to_xyz(uu,s,vv); X[:,i]=x_;Y[:,i]=y_;Z[:,i]=z_
        coords=np.stack([(X-lo[0])/P-.5,(Y-lo[1])/P-.5,(Z-lo[2])/P-.5])
        out[:,k:k+50]=map_coordinates(F,coords,order=1,mode='constant',cval=0)
    print(out.shape,(out>.5).sum()*P**3/1000,'cm3 in straight space')
    np.savez_compressed('work/straight.npz',F=out,U=U,S=S,Vv=Vv)
