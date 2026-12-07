# Clean-up in straightened space: close holes in panel, uniform membrane, smooth edges/channel by median along the length
import numpy as np, trimesh, time
from scipy import ndimage as ndi
from skimage import measure
import unbend as UB
P=0.4
d=np.load('work/straight.npz'); F=d['F']; U=d['U'];S=d['S'];Vv=d['Vv']
B=F>.5
nu,ns,nv=B.shape
def ix(u): return int(np.argmin(abs(U-u)))
def isx(s): return int(np.argmin(abs(S-s)))
T_M=1.2          # membrane thickness (mm) = what the good neighbouring cells have
S_B=290.0        # lattice is open (through) before this s, closed (blind cells) after it
S_CLEAN=(135.0,545.0)
# ---------- 1. regular rims / channel: median along the length (binary median == mean>0.5)
Bf=B.astype(np.float32)
Bm_long=ndi.uniform_filter1d(Bf,int(round(40/P)),axis=1,mode='nearest')>0.5     # straight part: 40 mm window
Bm_short=ndi.uniform_filter1d(Bf,int(round(14/P)),axis=1,mode='nearest')>0.5    # flared far end: short window
k_sw=isx(462.0)
Bm=Bm_long.copy(); Bm[:,k_sw:]=Bm_short[:,k_sw:]
zone=np.zeros(nu,bool)
zone[:ix(-47)]=True; zone[ix(38):]=True; zone[ix(-24):ix(15)]=True       # outer flanges + channel
zone[:ix(-51.2)]=False                                                    # keep the real clip tabs sticking out of the left rim untouched
sm=np.zeros(ns,bool); sm[isx(S_CLEAN[0]):isx(S_CLEAN[1])]=True
Z=zone[:,None,None]&sm[None,:,None]
B2=np.where(Z,Bm,B)
# ---------- 2. lattice panels, closed part: fill holes, one smooth top face, membrane of thickness T_M
bands=np.zeros(nu,bool); bands[ix(-48):ix(-18)]=True; bands[ix(12):ix(43)]=True
T=B2.sum(2)*P
top_idx=nv-1-np.argmax(B2[:,:,::-1],axis=2); has=B2.any(2)
top=np.where(has,Vv[0]+top_idx*P,0.0)
sblind=np.zeros(ns,bool); sblind[isx(S_B):isx(603.0)]=True
region=bands[:,None]&sblind[None,:]
import lattice_fit as LF
tmpl=LF.template(B,U,S,Vv)
Hid,zone=LF.ideal_holes(None,None,U,S,tmpl)        # ideal open lattice (holes) + the columns it governs
sall=np.zeros(ns,bool); sall[isx(86.0):isx(603.0)]=True
bands_n=np.zeros(nu,bool); bands_n[ix(-48):ix(-22)]=True; bands_n[ix(13):ix(43)]=True
lo_s=(S<300.0)
region_all=((bands_n[:,None]&lo_s[None,:])|(bands[:,None]&~lo_s[None,:]))&sall[None,:]                                   # columns we rebuild
valid=region_all&(T>0.8)&has
num=ndi.gaussian_filter(np.where(valid,top,0.0),7.5); den=ndi.gaussian_filter(valid.astype(float),7.5)
hs=np.where(den>1e-3,num/np.maximum(den,1e-3),np.nan)
# fill nan by nearest
if np.isnan(hs).any():
    idx=ndi.distance_transform_edt(np.isnan(hs),return_distances=False,return_indices=True); hs=hs[tuple(idx)]
vgrid=Vv[None,None,:]
mem=(vgrid<=hs[:,:,None]+0.2)&(vgrid>=hs[:,:,None]-T_M)
# which columns to give a membrane: all columns of the region that are inside the (hole-filled, notch-closed) outline
M=(T>0.2)
Mf=ndi.binary_fill_holes(M)
Mf=ndi.binary_closing(Mf,structure=ndi.generate_binary_structure(2,1),iterations=8)  # ~3mm notches
cols=region&Mf
keep=np.where(region_all[:,:,None], B2&(vgrid<=hs[:,:,None]+0.2), B2)    # shave bumps above the top face
B3=keep|(cols[:,:,None]&mem)
TB=3.4   # bar thickness of the lattice (matches the healthy bars)
bar=(vgrid<=hs[:,:,None]+0.2)&(vgrid>=hs[:,:,None]-TB)
bars_cols=zone&~Hid
B3=B3|(bars_cols[:,:,None]&bar)           # every lattice bar closed and continuous
B3=B3&~Hid[:,:,None]                      # ideal diamond holes are clean through-holes
print('bar columns added',int((bars_cols&~M).sum()*P*P),'mm2')
print('hole columns filled:',int((cols&~M).sum()*P*P),'mm2')
# ---------- 3. small-scale denoise of the whole thing and export surface
G=ndi.gaussian_filter(B3.astype(np.float32),0.9)
lab,n=ndi.label(G>0.5); sizes=ndi.sum(np.ones_like(lab),lab,range(1,n+1)); big=1+np.argmax(sizes)
G=np.where(lab==big,G,0)
verts,faces,_,_=measure.marching_cubes(G,0.5,spacing=(P,P,P))
verts=verts+np.array([U[0],S[0],Vv[0]])
x,y,z=UB.to_xyz(verts[:,0],verts[:,1],verts[:,2])
M3=trimesh.Trimesh(np.column_stack([x,y,z]),faces,process=True)
print('raw mesh',len(M3.faces),M3.is_watertight,round(M3.volume/1000,1),'cm3')
M3.export('work/clean_raw.stl')
np.savez_compressed('work/straight_clean.npz',B=B3,U=U,S=S,Vv=Vv)
