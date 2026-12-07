# Build a clean hole template from the healthy cells of the scan and lay out the ideal diamond lattice (straight space).
import numpy as np
from scipy import ndimage as ndi
P=0.4
PITCH_S=26.70
LATT={ 'L':dict(cols=[-41.3+7.6*k for k in range(-1,4)], a_even=102.6, a_odd=116.0, clip=lambda s:(-49.0+0.0093*(s-116.0), -21.0)),
       'R':dict(cols=[15.65+7.5*k for k in range(0,4)],  a_even=104.3, a_odd=117.9, clip=lambda s:(12.4, 39.6)) }
S_FIRST,S_LAST=100.0,282.0     # hole centres kept in this s range (open lattice)
def template(B,U,S,Vv):
    T=B.sum(2)*P; H=~(T>0.2)
    shapes=[]
    for (u0,u1) in ((-45,-22),(14,36)):
        iu=(U>u0)&(U<u1); sub=H[iu][:,(S>96)&(S<285)]; Us=U[iu]; Ss=S[(S>96)&(S<285)]
        lab,n=ndi.label(sub)
        for i in range(1,n+1):
            w=np.argwhere(lab==i); a=len(w)*P*P
            if 92<a<112:
                cu,cs=w[:,0].mean(),w[:,1].mean()
                m=np.zeros((41,81),np.float32)
                for x,y in w:
                    xi=int(round(x-cu+20)); yi=int(round(y-cs+40))
                    if 0<=xi<41 and 0<=yi<81: m[xi,yi]=1
                shapes.append(m)
    t=np.mean(shapes,0); t=(t+t[::-1]+t[:,::-1]+t[::-1,::-1])/4      # 4-fold symmetric
    print('template from',len(shapes),'cells; area mm2',round((t>.5).sum()*P*P,1))
    return t>0.5
def ideal_holes(shape_u,shape_s,U,S,template_mask):
    """returns (mask Hideal over (u,s), mask of columns that belong to the open lattice zone)"""
    nu,ns=len(U),len(S); H=np.zeros((nu,ns),bool); zone=np.zeros((nu,ns),bool)
    tu,ts=template_mask.shape; ou,os_=tu//2,ts//2
    for name,cfg in LATT.items():
        for k,uc in enumerate(cfg['cols']):
            a=cfg['a_even'] if (k%2==0) else cfg['a_odd']
            if name=='L' and True: a=cfg['a_even'] if ((k-1)%2==0) else cfg['a_odd']   # k index starts at -1 for left
            j=0
            while True:
                sc=a+PITCH_S*(j-1)
                j+=1
                if sc>S_LAST+0.1: break
                if sc<S_FIRST-0.1: continue
                iu=int(round((uc-U[0])/P)); isn=int(round((sc-S[0])/P))
                u0,s0=iu-ou,isn-os_
                H[u0:u0+tu,s0:s0+ts]|=template_mask
    # open-lattice zone columns and rim clip
    for name,cfg in LATT.items():
        for isn,s in enumerate(S):
            if 86.0<=s<=292.0:
                lo,hi=cfg['clip'](s); zone[(U>=lo)&(U<=hi)&((U<-18)==(name=='L')),isn]=True
    return H&zone,zone
