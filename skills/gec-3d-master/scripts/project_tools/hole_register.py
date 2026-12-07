import os, json, itertools, numpy as np, trimesh, open3d as o3d, sys
ROOT="G:/GEC/PAROL/source/repo/STL"
H=json.load(open(os.environ['TEMP']+'/holes_audit.json',encoding='utf-8'))
REG=json.load(open(os.environ['TEMP']+'/registration3.json'))
placed={k for k,v in REG.items() if v["frac"]>=0.5}
# 24 proper rotations of the cube
def cube_rots():
    out=[]
    for perm in itertools.permutations(range(3)):
        for sg in itertools.product([1,-1],repeat=3):
            M=np.zeros((3,3))
            for i,p in enumerate(perm): M[i,p]=sg[i]
            if np.linalg.det(M)>0: out.append(M)
    return out
ROTS=cube_rots()
def holes3d(rel):
    out=[]
    for h in H[rel]['holes']:
        if not (2.4<=h['d']<=4.6): continue
        ax="xyz".index(h['axis']); idx=[i for i in range(3) if i!=ax]
        p=np.zeros(3); p[idx[0]]=h['c1']; p[idx[1]]=h['c2']; p[ax]=(h['h0']+h['h1'])/2
        a=np.zeros(3); a[ax]=1
        out.append((p,a,h['d'],h['h0'],h['h1']))
    return out
def best_for(A,hosts):
    HA=holes3d(A); best=None
    for B in hosts:
        if B==A: continue
        HB=holes3d(B)
        if len(HB)<3: continue
        for R in ROTS:
            for (pa,aa,da,_,_) in HA:
                for (pb,ab,db,_,_) in HB:
                    if abs(abs(R@aa@ab)-1)>1e-6 if False else abs(abs(np.dot(R@aa,ab))-1)>1e-6: continue
                    if abs(da-db)>1.4: continue
                    t=pb-R@pa
                    m=0
                    for (qa,qaa,qda,_,_) in HA:
                        q=R@qa+t
                        for (qb,qab,qdb,_,_) in HB:
                            if np.linalg.norm(q-qb)<0.7 and abs(abs(np.dot(R@qaa,qab))-1)<1e-6 and abs(qda-qdb)<1.6:
                                m+=1;break
                    if best is None or m>best[0]: best=(m,B,R.copy(),t.copy())
    return best
if __name__=="__main__":
    A=sys.argv[1]; hosts=sys.argv[2:] if len(sys.argv)>2 else sorted(placed)
    b=best_for(A,hosts)
    print(A,"->",b[0],b[1]); print(np.round(b[2],0)); print(np.round(b[3],1))
