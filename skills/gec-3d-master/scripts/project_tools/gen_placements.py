import json, os, numpy as np
T=lambda rel: np.array(json.load(open(os.environ['TEMP']+'/registration3.json'))[rel]["T"])
pl=json.load(open(os.environ['TEMP']+'/placements.json'))
pl=[p for p in pl if p["joint"]=="J6"]
def loc(rel,wvec):   # world direction -> part-local direction
    R=T(rel)[:3,:3]; return (R.T@np.array(wvec,float)).round(4).tolist()
def add(**k): pl.append(k)
# ---- J5: motor on J5_part, pulley 12T, belt 246 to wrist pulley (world +x)
P="FOREARM/J5_part.STL"; pn="J5_part"
add(id="J5_motor",model="motor_NEMA17_L40_17HS44-01",part=pn,pos=[104.5,42.9,59.3],z=[0,0,1],kind="motor",joint="J5")
add(id="J5_pulley12",model="pulley_HTD3M_12T_bore5_w10",part=pn,pos=[104.5,42.9,69.5],z=[0,0,1],kind="pulley",joint="J5")
add(id="J5_belt",model="belt_HTD3M-246-6_J5",part=pn,pos=[104.5,42.9,69.5+1+5.25-3],z=[0,0,1],x=loc(P,[1,0,0]),kind="belt",joint="J5")
# ---- J4: motor on Elbow_part, pulley 12T, belt 201 toward J4 axis (world +z)
P="ELBOW/Elbow_part.STL"; pn="Elbow_part"
add(id="J4_motor",model="motor_NEMA17_L40_17HS44-01",part=pn,pos=[28.5,21.0,84.3],z=[0,0,1],kind="motor",joint="J4")
add(id="J4_pulley12",model="pulley_HTD3M_12T_bore5_w10",part=pn,pos=[28.5,21.0,94.5+0.2],z=[0,0,1],kind="pulley",joint="J4")
add(id="J4_belt",model="belt_HTD3M-201-6_J4",part=pn,pos=[28.5,21.0,94.7+1+5.25-3],z=[0,0,1],x=loc(P,[0,0,1]),kind="belt",joint="J4")
# ---- J1: motor L60 on turret, pulley 15T, belt 396 toward J1 axis (world direction)
P="SHOULDER/J1_turret_rework_blocker.STL"; pn="J1_turret_rework_blocker"
add(id="J1_motor",model="motor_NEMA17_L60_42BYGH60-401S",part=pn,pos=[152.6,153.3,59.3],z=[0,0,1],kind="motor",joint="J1")
add(id="J1_pulley15",model="pulley_HTD3M_15T_bore5_w10",part=pn,pos=[152.6,153.3,69.5],z=[0,0,1],kind="pulley",joint="J1")
add(id="J1_belt",model="belt_HTD3M-396-6_J1",part=pn,pos=[152.6,153.3,69.5+1+5.25-3],z=[0,0,1],x=loc(P,[32.6,-103.3,0]),kind="belt",joint="J1")
json.dump(pl,open(os.environ['TEMP']+'/placements.json','w'),ensure_ascii=False,indent=1)
print(len(pl),"placements")

# ---- bearings and J2/J3 baseline stacks
pl=json.load(open(os.environ['TEMP']+'/placements.json'))
def add(**k): pl.append(k)
B7="bearing_NSK_HR32907J_35x55x14"; B6="bearing_NSK_HR32906J_30x47x12"
add(id="J1_bearingA",model=B7,part="main_base_blocker",pos=[59,50,31.3],z=[0,0,1],kind="bearing",joint="J1")
add(id="J1_bearingB",model=B7,part="main_base_blocker",pos=[59,50,57.3],z=[0,0,1],kind="bearing",joint="J1")
add(id="J2_bearingA",model=B7,part="J1_turret_rework_blocker",pos=[96.6,118.8,36.0],z=[0,1,0],kind="bearing",joint="J2")
add(id="J2_bearingB",model=B7,part="J1_turret_rework_blocker",pos=[96.6,146.8,36.0],z=[0,1,0],kind="bearing",joint="J2")
add(id="J3_bearingA",model=B6,part="Upper_arm",pos=[51.9,200.7,0.3],z=[0,0,1],kind="bearing",joint="J3")
add(id="J3_bearingB",model=B6,part="Upper_arm",pos=[51.9,200.7,15.3],z=[0,0,1],kind="bearing",joint="J3")
add(id="J4_bearingA",model=B6,part="Elbow_part",pos=[28.5,73.5,48.3],z=[0,0,1],kind="bearing",joint="J4")
add(id="J4_bearingB",model=B6,part="Elbow_part",pos=[28.5,73.5,78.3],z=[0,0,1],kind="bearing",joint="J4")
add(id="J5_bearing",model=B6,part="J5_part",pos=[28.5,42.9,62.0],z=[0,0,1],kind="bearing",joint="J5")
add(id="J2_gearbox",model="gearbox_CM36_19-2_and_13-7",part="J1_turret_motor_holder",pos=[96.6,-32.5,29.0],z=[0,1,0],kind="gearbox",joint="J2")
add(id="J2_motor",model="motor_NEMA17_L60_42BYGH60-401S",part="J1_turret_motor_holder",pos=[96.6,-32.5,29.0],z=[0,1,0],kind="motor",joint="J2")
add(id="J3_gearbox",model="gearbox_CM36_19-2_and_13-7",part="Upper_arm",pos=[91.2,95.0,-32.5],z=[0,0,1],kind="gearbox",joint="J3")
add(id="J3_motor",model="motor_NEMA17_L40_17HS44-01",part="Upper_arm",pos=[91.2,95.0,-32.5],z=[0,0,1],kind="motor",joint="J3")
json.dump(pl,open(os.environ['TEMP']+'/placements.json','w'),ensure_ascii=False,indent=1)
print(len(pl),"placements total")

# ---- stage 5: couplers, J3 belt, J2 shaft screws
reg=json.load(open(os.environ['TEMP']+'/registration3.json')); ov=json.load(open(os.environ['TEMP']+'/overrides.json'))
Ta=np.array(reg["UPPER_ARM/Upper_arm.STL"]["T"]); Tai=np.linalg.inv(Ta)
pl=json.load(open(os.environ['TEMP']+'/placements.json'))
for p in pl:
    if p["id"] in ("J3_gearbox","J3_motor"): p["pos"]=[91.2,95.0,-20.5]
def add(**k): pl.append(k)
pl=[p for p in pl if not p["id"].startswith(("J2_coupler","J3_coupler","J2_scr","J3_scr","J3_belt"))]
# J2 coupler: hub end y=25 (local z=-12), flange against arm face z=0
add(id="J2_coupler",model="coupler_flange_D8",part="Upper_arm",pos=[89.3,24.6,-12.0],z=[0,0,1],kind="coupler",joint="J2")
for i,(x,y) in enumerate([(78.4,19.6),(84.3,35.5),(94.3,13.7),(100.2,29.6)]):
    add(id=f"J2_scr_c{i}",model="screw_M4x16",part="Upper_arm",pos=[x,y,-5.0],z=[0,0,-1],kind="screw",joint="J2")
# J3 coupler (hub end y=53 -> local z=16), screws into the 42T pulley
add(id="J3_coupler",model="coupler_flange_D8",part="Upper_arm",pos=[91.2,95.0,16.0],z=[0,0,1],kind="coupler",joint="J3")
Tp=np.array(ov["UPPER_ARM/42_pulley.STL"]["T"])
for i,(y,z) in enumerate([(8.5,20.5),(20.5,8.5),(20.5,32.5),(32.5,20.5)]):
    P=(Tp@np.array([24.6,y,z,1]))[:3]; Pl=(Tai@np.array([*P,1]))[:3]
    # head on the coupler side at world y=60 -> local z=23 ; keep xy
    add(id=f"J3_scr_c{i}",model="screw_M4x10",part="Upper_arm",pos=[round(Pl[0],2),round(Pl[1],2),23.0],z=[0,0,-1],kind="screw",joint="J3")
# J3 belt 342 between 38T (23.4,290.5) and 42T (7.0,178.9), centre plane y=72
p38=np.array([23.4,69.0,290.5]); p42=np.array([7.0,69.0,178.9])
xb=(p42-p38); xb[1]=0; xb/=np.linalg.norm(xb); zb=np.array([0,1.0,0])
Pl=(Tai@np.array([*p38,1]))[:3]; Rl=Ta[:3,:3].T
add(id="J3_belt",model="belt_HTD3M-342-6_J3",part="Upper_arm",pos=[round(Pl[0],2),round(Pl[1],2),round(Pl[2],2)],z=(Rl@zb).round(4).tolist(),x=(Rl@xb).round(4).tolist(),kind="belt",joint="J3")
# J2 shaft screws M4x50, head underside at local y=41.3 pointing +y
for i,(x,z) in enumerate([(5.5,17.5),(17.5,5.5),(17.5,29.5),(29.5,17.5)]):
    add(id=f"J2_scr_s{i}",model="screw_M4x50",part="J2_shaft",pos=[x,41.3,z],z=[0,1,0],kind="screw",joint="J2")
json.dump(pl,open(os.environ['TEMP']+'/placements.json','w'),ensure_ascii=False,indent=1)
print(len(pl),"placements (stage 5)")

# ---- stage 6: limit switches (M2 pairs) and inductive sensors
import numpy as np, trimesh, open3d as o3d
ROOT="G:/GEC/PAROL/source/repo/STL"
def occ(rel,pts):
    m=trimesh.load(f"{ROOT}/{rel}",force="mesh")
    sc=o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.t.geometry.TriangleMesh(o3d.core.Tensor(m.vertices.astype(np.float32)),o3d.core.Tensor(m.faces.astype(np.uint32))))
    return sc.compute_occupancy(o3d.core.Tensor(np.array(pts,np.float32))).numpy()
pl=json.load(open(os.environ['TEMP']+'/placements.json'))
pl=[p for p in pl if not p["id"].startswith(("sw_","sens_"))]
def switch(idn,rel,pname,axis,h0,h1,p1,p2,joint):
    ai="xyz".index(axis); idx=[i for i in range(3) if i!=ai]
    def P(c,hh): v=np.zeros(3); v[idx[0]]=c[0]; v[idx[1]]=c[1]; v[ai]=hh; return v
    mid=(np.array(p1)+np.array(p2))/2
    # which end is open: point 2.5mm beyond the end must be empty
    e0=P(mid,h0-2.5); e1=P(mid,h1+2.5)
    o=occ(rel,[e0,e1])
    open_hi = (not o[1]) and (o[0]>0 or True)
    zdir=np.zeros(3); zdir[ai]=1 if open_hi else -1
    surf=P(mid,h1 if open_hi else h0)
    xdir=P(p2,0)-P(p1,0); xdir[ai]=0; xdir/=np.linalg.norm(xdir)
    add(id=idn,model="sensor_limit_switch_ZW12-3",part=pname,pos=surf.round(2).tolist(),z=zdir.tolist(),x=xdir.round(4).tolist(),kind="sensor",joint=joint)
    print(idn,"open end",'hi' if open_hi else 'lo',o)
    # two M2x10 screws
    for k,pp in enumerate((p1,p2)):
        sp=P(pp,h1 if open_hi else h0)+zdir*6.4
        add(id=idn+f"_scr{k}",model="screw_M2x10",part=pname,pos=sp.round(2).tolist(),z=zdir.tolist(),kind="screw",joint=joint)
switch("sw_J5","FOREARM/J5_part.STL","J5_part","z",18.3,23.3,(94.7,17.2),(97.4,8.3),"J5")
switch("sw_J2","SHOULDER/J1_turret_rework_blocker.STL","J1_turret_rework_blocker","y",93.3,102.3,(138.4,64.1),(147.7,64.1),"J2")
switch("sw_J3","UPPER_ARM/Upper_arm.STL","Upper_arm","z",0.3,9.3,(89.8,144.2),(90.7,153.4),"J3")
# inductive: M5 in base hole (41.0,18.8), z 53.3..66.3: sensing face up at z=66.3
add(id="sens_J1_M5",model="sensor_inductive_M5_NPN_NO",part="main_base_blocker",pos=[41.0,18.8,66.3],z=[0,0,1],kind="sensor",joint="J1")
# D4 sensor in J5_part x-hole (42.9,67.0) x 113.3..128.3 ; sensing face toward +x end 128.3 (to check)
add(id="sens_D4",model="sensor_inductive_D4x30_NPN_NO",part="J5_part",pos=[128.3,42.9,67.0],z=[1,0,0],kind="sensor",joint="J4")
json.dump(pl,open(os.environ['TEMP']+'/placements.json','w'),ensure_ascii=False,indent=1)
print(len(pl),"placements (stage 6)")
