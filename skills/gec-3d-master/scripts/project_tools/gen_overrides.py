import json, os, math, numpy as np, trimesh, pickle
from scipy.spatial import cKDTree
r=json.load(open(os.environ['TEMP']+'/registration3.json')); h=json.load(open(os.environ['TEMP']+'/holes_audit.json',encoding='utf-8'))
ROOT="G:/GEC/PAROL/source/repo/STL"
ov={}
def Rm(cols): return np.array(cols,float).T   # columns = images of local x,y,z
def T4(R,t): M=np.eye(4); M[:3,:3]=R; M[:3,3]=t; return M
def rot_about(axis,th):
    a=np.array(axis,float); a/=np.linalg.norm(a); K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+math.sin(th)*K+(1-math.cos(th))*K@K
# 38T pulley on J3 axis (23.4, y, 290.5): local z -> +y world, local center (20,20)
R=Rm([(1,0,0),(0,0,-1),(0,1,0)]); c=np.array([20,20,0.]); ov["UPPER_ARM/38_pulley_J3.STL"]=dict(T=T4(R,np.array([23.4,36.4,290.5])-R@c).tolist(),link="L3")
# 42T pulley on gearbox axis (7.0, y, 178.9): local x -> -y world, face x=24.6 at y=65
R=Rm([(0,-1,0),(1,0,0),(0,0,1)]); c=np.array([24.6,20.5,20.5]); ov["UPPER_ARM/42_pulley.STL"]=dict(T=T4(R,np.array([7.0,65.0,178.9])-R@c).tolist(),link="L2")
# J2 shaft: local y -> +y world from y=65, centre (17.5,17.5), rotate to match the arm taps
Ta=np.array(r["UPPER_ARM/Upper_arm.STL"]["T"])
taps=[(78.4,19.6),(84.3,35.5),(94.3,13.7),(100.2,29.6)]
w=[(Ta@np.array([x,y,14,1]))[:3] for x,y in taps]
ctr=np.mean(w,axis=0); ang=[math.atan2(p[2]-ctr[2],p[0]-ctr[0]) for p in w]
th0=ang[0]-math.pi  # local hole at 180deg (x -) maps to tap0
R0=np.eye(3); 
Rz=rot_about((0,1,0),-th0)  # rotation about world y (angle in x-z plane)
R=Rz@R0; cl=np.array([17.5,0,17.5])
J2c=np.array([ctr[0],65.0,ctr[2]])
ov["UPPER_ARM/J2_shaft.STL"]=dict(T=T4(R,J2c-R@cl).tolist(),link="L2")
print("J2 axis world",ctr.round(1))
# J2 bearing backplate at far end y=112.8
R=Rz; cl=np.array([23.5,0,23.5]); ov["UPPER_ARM/J2_bearing_backplate.STL"]=dict(T=T4(R,np.array([ctr[0],112.8,ctr[2]])-R@cl).tolist(),link="L2")
# J1 rotation shaft on the J1 axis, top at z=71, local y->+z, local z->-y_world
R=Rm([(1,0,0),(0,0,1),(0,-1,0)]); cl=np.array([17.5,0,17.5]); ov["SHOULDER/J1_rotation_shaft.STL"]=dict(T=T4(R,np.array([0,0,30.3])-R@cl).tolist(),link="L1")
# J1 backplate under the shaft: local y -> -z, local z -> +y_world
R=Rm([(1,0,0),(0,0,-1),(0,1,0)]); cl=np.array([23,0,23]); ov["SHOULDER/J1_backplate.STL"]=dict(T=T4(R,np.array([0,0,30.3])-R@cl).tolist(),link="L1")
# main base: axis z at (0,0), seat centre (59,50); scan theta against URDF base_link
zero=pickle.load(open(os.environ['TEMP']+'/zero_parts.pkl','rb'))
bm=trimesh.Trimesh(*zero["base_link"],process=False); tree=cKDTree(bm.sample(250000))
m=trimesh.load(f"{ROOT}/BASE/main_base_blocker.STL",force="mesh"); pts=m.sample(8000)
best=None
for flip in (0,1):
    for th in np.arange(0,2*math.pi,math.radians(2)):
        Rz=rot_about((0,0,1),th)
        Rf=np.diag([1,1,1.]) if flip==0 else rot_about((1,0,0),math.pi)
        R=Rz@Rf; c=np.array([59,50,0.]); t=np.array([0,0,0.])-R@c
        if flip==1: t[2]+=70.5
        q=pts@R.T+t; d,_=tree.query(q[::3]); fr=float(np.mean(d<0.8))
        if best is None or fr>best[0]: best=(fr,flip,th,R,t)
print("main_base frac %.2f flip %d th %.0f"%(best[0],best[1],math.degrees(best[2])))
ov["BASE/main_base_blocker.STL"]=dict(T=T4(best[3],best[4]).tolist(),link="base_link",frac=best[0])
json.dump(ov,open(os.environ['TEMP']+'/overrides.json','w'))
