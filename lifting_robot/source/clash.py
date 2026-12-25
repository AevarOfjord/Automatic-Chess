"""Collision sweep of the built meshes. usage: clash.py built.json (all joints exported at 0)"""
import json,sys,base64,random,time
import numpy as np, trimesh, fcl
from math import *
d=json.load(open(sys.argv[1])); L,YB=195,225; T0=time.time()
def arr(s,t): return np.frombuffer(base64.b64decode(s),t)
geo={}; box={}
for k,s in d['shapes'].items():
    v=arr(s['positions'],'<f4').reshape(-1,3).astype(float); f=arr(s['indices'],'<i4').reshape(-1,3)
    m=fcl.BVHModel(); m.beginModel(len(v),len(f)); m.addSubModel(v,f); m.endModel(); geo[k]=m; lo,hi=v.min(0),v.max(0); box[k]=((lo+hi)/2,(hi-lo)/2)
B={b['id'].split('#')[-1].replace('/','.'):b for b in d['bodies']}
def M(b):
    m=np.array(b['matrix'],float).reshape(4,4); return m if abs(m[3,:3]).sum()==0 else m.T
names=list(B); 
if '-v' in sys.argv: print(names[:3],[n for n in names if 'arm' in n][:40]); print([ (j['name'],j['axis'],j['value']) for j in d['joints']])
def rot(ax,ang):
    o,u=np.array(ax[0],float),np.array(ax[1],float); return trimesh.transformations.rotation_matrix(radians(ang),u,o)
J={j['name']:j['axis'] for j in d['joints']}
UP=['upper','inlay','hose_shoulder_top','hub','elbow_cap','well_cap','servo_elbow','bearings_elbow','spacer_elbow','hub_bolts','cap_screws','line_big_2','line_small_2']
FO=['forearm','horn_lift','plug','servo_plate','gear_cover','hose_elbow','rail_screws','rail','servo_lift','pinion','joint_cover','lead_grip_1','line_small_3']
HE=['head','gripper_cover','rack_guard','horn_grip','face_plate','carriage','servo_grip','axle','finger_a','finger_b','lead_grip_3','carriage_screws']
HID=('bearing','spacer','hub_bolts','.bolts','servo_shoulder','prop','line_big','line_small_1','line_small_2','plugs','splices','lead_lift','lead_grip_2','horn_screws','horn_shoulder','horn_elbow','middle_','arm_screws','servo_screws','small_screws')   # inside other parts
def grp(n,a):
    s=n.split(a+'.')[-1].split('[')[0]
    if s=='flat_screws': return 'HHHHFFFFHHF'[int(n.split('[')[1][:-1])]
    return 'P' if s=='lead_loop' else 'U' if s in UP else 'F' if s in FO else 'H' if s in HE else 'C'
arms={a:[(n,grp(n,a)) for n in names if a+'.' in n] for a in ('ivory_arm','red_arm')}
arms={a:[x for x in l if not any(k in x[0] for k in HID)] for a,l in arms.items()}
def pose(a,sh,el,li,gr):
    S=rot(J[a+'.shoulder'],sh); E=S@rot(J[a+'.elbow'],el); Z=E@trimesh.transformations.translation_matrix([0,0,li]); Hf=E@trimesh.transformations.translation_matrix([0,0,li/2]); out={}
    for n,g in arms[a]:
        X={'C':np.eye(4),'U':S,'F':E,'H':Z,'P':Hf}[g]
        if n.endswith('finger_a'): X=X@rot(J[a+'.grip'],gr)
        if n.endswith('finger_b'): X=X@rot(J[a+'.grip_b'],gr)
        out[n]=(X@M(B[n]),B[n]['shape'],g)
    return out
def ob(X,sh): return fcl.CollisionObject(geo[sh],fcl.Transform(X[:3,:3],X[:3,3]))
def hit(o,p,need=1.0):
    r=fcl.DistanceResult(); return fcl.distance(o,p,fcl.DistanceRequest(),r)
def bb(X,sh): pass
def ab(X,s):
    c_,h=box[s]; m=X[:3,:3]@c_+X[:3,3]; r=np.abs(X[:3,:3])@h; return m-r,m+r
def dist(A,Bs,lim):
    """pairs nearer than lim"""
    res=[]; BB=[(m,Y,t,*ab(Y,t)) for m,(Y,t,*_) in Bs.items()]
    lo=np.array([q[3] for q in BB])-lim; hi=np.array([q[4] for q in BB])+lim
    for n,(X,s,*_) in A.items():
        l,h=ab(X,s); near=np.where(((l<=hi)&(h>=lo)).all(1))[0]
        if not len(near): continue
        o=ob(X,s)
        for i in near:
            m,Y,t=BB[i][:3]; v=hit(o,ob(Y,t))
            if v<lim: res.append((round(max(v,0),2),n,m))
    return res
def ik(x,y):
    a=degrees(acos(hypot(x,y)/(2*L))); return degrees(atan2(y,x))-a,2*a
c=[-122.5+35*i for i in range(8)]
sq=[(x,y) for x in c for y in c]; tr=[(s*x,y) for s in(-1,1) for x in (171.5,206.5) for y in c[:4]]
def tgt(a,p):  # target in world -> arm frame -> joints
    x,y=p; 
    return ik(y+YB,-x) if False else ik(x,y+YB)
if __name__=="__main__":
    pick=lambda P,g:{n:v for n,v in P.items() if v[2] in g}
    what=sys.argv[2]
    if what=='self':
        worst={}
        for el in range(0,153,4):
            for li in (0,28,55):
                for gr in (0,24):
                    P=pose('ivory_arm',0,el,li,gr)
                    for r in dist(pick(P,'FHP'),pick(P,'UC'),3): 
                        k=r[1:]; 
                        if k not in worst or r[0]<worst[k][0]: worst[k]=(r[0],el,li,gr)
        for k,v in worst.items(): print(v,k)
    red=pose('red_arm',-50,100,55,0)
    if what=='tip':
        for gr in (0,12,24):
            P=pose('ivory_arm',*ik(0,250),0,gr)
            from_=lambda n:[v for k,v in P.items() if k.endswith(n)][0]
            for z in ('knob',):
                a,b=from_('finger_a'),from_('finger_b'); print(gr,'gap between fingers',round(hit(ob(a[0],a[1]),ob(b[0],b[1])),2))
    if what=='pick':
        q=[n for n in names if 'ivory_queen' in n][0]; k=[n for n in names if 'ivory_knight' in n][0]; sh=B[q]['shape']; ks=B[k]['shape']; w={}
        for p in (sq+tr)[int(sys.argv[3])::4]:
            nb={}
            for dx in (-35,0,35):
                for dy in (-35,0,35):
                    Y=np.eye(4); Y[:3,3]=[p[0]+dx,p[1]+dy,0]; nb[f'{"target" if dx==dy==0 else "neighbour"}']=0; nb[f'{"target" if dx==dy==0 else "neighbour"} {dx} {dy}']=(Y,sh)
            nb={a:b for a,b in nb.items() if b}
            nb.update({n:(M(B[n]),B[n]['shape']) for n in names if 'board' in n or 'tray' in n or 'table' in n or 'console' in n or 'stop' in n})
            nb.update(red)
            for gr in (0,24):
                P=pose('ivory_arm',*tgt(0,p),0,gr)
                for r in dist(pick(P,'UFHP'),nb,3):
                    kk=(r[1].split('.')[-1],r[2].split(' ')[0] if 'neigh' in r[2] or 'targ' in r[2] else r[2],gr)
                    if kk not in w or r[0]<w[kk][0]: w[kk]=(r[0],p)
        for kk,v in sorted(w.items(),key=lambda t:t[1][0]): print(v,kk)
    if what=='move':
        random.seed(int(sys.argv[3])); w={}; n=0
        std={n_:(M(B[n_]),B[n_]['shape']) for n_ in names if any(s in n_ for s in ('console','switch','button_'))}; std.update(red)
        q=B[[n for n in names if 'ivory_queen' in n][0]]['shape']
        while time.time()-T0<45:
            a,b=random.sample(sq+tr,2); A,Bb=np.array(tgt(0,a)),np.array(tgt(0,b)); n+=1
            for f in np.linspace(0,1,9):
                s,e=A+(Bb-A)*f; P=pose('ivory_arm',s,e,55,0)
                tip=[195*cos(radians(s))+195*cos(radians(s+e)),-YB+195*sin(radians(s))+195*sin(radians(s+e))]
                Y=np.eye(4); Y[:3,3]=[*tip,55]; pc={'held piece':(Y,q)}
                X=pick(P,'UFHP'); 
                for r in dist(X,std,6)+dist(pc,{**pick(P,'CUF'),**red},6):
                    kk=(r[1],r[2]); 
                    if kk not in w or r[0]<w[kk][0]: w[kk]=(r[0],a,b,round(f,2),round(s),round(e))
        print(n,'moves'); [print(v,k) for k,v in sorted(w.items(),key=lambda t:t[1][0])]
    if what=='own':   # the whole arm against its own column and its cable arch, over the shoulder's travel
        w={}
        for sh in range(-52,116,7):
            for el in range(0,153,8):
                for li in (0,55):
                    P=pose('ivory_arm',sh,el,li,24)
                    for r in dist(pick(P,'UFHP'),pick(P,'C'),4):
                        if r[1:] not in w or r[0]<w[r[1:]][0]: w[r[1:]]=(r[0],sh,el,li)
        for k,v in sorted(w.items(),key=lambda t:t[1][0]): print(v,k)
    if what=='hood':  # fingers against the parts around them, over their swing
        for gr in (0,6,12,18,24):
            P=pose('ivory_arm',0,0,0,gr); f={k:v for k,v in P.items() if 'finger_' in k or k.endswith('axle') or k.endswith('horn_grip')}
            print(gr,sorted(dist(f,{k:v for k,v in P.items() if k.endswith(('gripper_cover','face_plate','head','screws[4]','screws[5]'))},2)))
    if what=='loop':  # the lift's cable loop against the forearm and head, over the lift's travel
        for li in range(0,56,5):
            P=pose('ivory_arm',0,60,li,0); a={k:v for k,v in P.items() if k.endswith(('lead_loop','lead_grip_3'))}; h={k:v for k,v in P.items() if k.endswith('lead_grip_1')}
            print(li,sorted(dist(a,{k:v for k,v in P.items() if k not in a and v[2] in 'UFH'},1.5))[:6],sorted(dist({k:v for k,v in a.items() if 'loop' in k},{k:v for k,v in a.items() if 'loop' not in k},1.5)))
    if what=='lift':  # everything that rides up and down against everything that doesn't
        w={}
        for li in range(0,56,2):
            P=pose('ivory_arm',0,60,li,0)
            for r in dist(pick(P,'H'),pick(P,'UF'),1):
                if r[1:] not in w or r[0]<w[r[1:]][0]: w[r[1:]]=(r[0],li)
        for k,v in sorted(w.items(),key=lambda t:t[1][0]): print(v,k)
