import bpy, sys, math, random, os
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
FPS=24; N=360
# ---------- helpers
def ss(a,b,t):
    x=min(1,max(0,(t-a)/(b-a))); return x*x*(3-2*x)
def lerp(a,b,w): return a+(b-a)*w
def spline(keys,t):
    T=[k[0] for k in keys]; P=[np.array(k[1:],float) for k in keys]
    if t<=T[0]: return P[0]
    if t>=T[-1]: return P[-1]
    i=max(j for j in range(len(T)) if T[j]<=t)
    def m(j):
        if j==0 or j==len(T)-1: return P[j]*0
        a=(P[j]-P[j-1])/(T[j]-T[j-1]); b=(P[j+1]-P[j])/(T[j+1]-T[j])
        # monotone-limited tangent: no overshoot around holds
        out=np.where(a*b<=0,0,2*a*b/np.where(a+b==0,1,a+b)); return out
    h=T[i+1]-T[i]; s=(t-T[i])/h
    return ((2*s**3-3*s**2+1)*P[i]+(s**3-2*s**2+s)*h*m(i)+(-2*s**3+3*s**2)*P[i+1]+(s**3-s**2)*h*m(i+1))
LAND=(0,114.9,1.305)
PATH=[(0,0,0,19.5),(1.2,0,0,19.5),(1.5,0,.12,19.43),(2,0,.9,18.4),(3,0,6,14),(4,0,15.5,8.8),(5,.3,28,4),(6,.6,41,1.95),
 (7,-1.5,53,1.75),(8,1.5,65.5,1.7),(9,-1.5,78,1.7),(10,1.1,90.5,1.75),(11,.1,102.5,1.7),(11.8,0,110.2,1.55),(12.4,0,113.7,1.62),(12.9,*LAND),(15,*LAND)]
P=lambda t: spline(PATH,t)
V=lambda t: (P(t+.04)-P(t-.04))/.08
# ---------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection
def mat(name,col,emit=0,rough=.7,metal=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree.nodes; n.clear(); L=m.node_tree.links
    o=n.new('ShaderNodeOutputMaterial')
    b=n.new('ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=emit
    # cheap haze: camera rays fade to deep green with distance
    lp=n.new('ShaderNodeLightPath'); mr=n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=5; mr.inputs['From Max'].default_value=150; mr.inputs['To Max'].default_value=.8
    mu=n.new('ShaderNodeMath'); mu.operation='MULTIPLY'
    e=n.new('ShaderNodeEmission'); e.inputs[0].default_value=(.02,.045,.042,1); mx=n.new('ShaderNodeMixShader')
    L.new(lp.outputs['Ray Length'],mr.inputs['Value']); L.new(mr.outputs['Result'],mu.inputs[0]); L.new(lp.outputs['Is Camera Ray'],mu.inputs[1])
    L.new(mu.outputs[0],mx.inputs[0]); L.new(b.outputs[0],mx.inputs[1]); L.new(e.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],o.inputs[0])
    m['p']=1; return m
def em(m,v): m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=v
G=mat('grey',(.32,.34,.34)); D=mat('dark',(.10,.12,.12)); FL=mat('floor',(.13,.15,.15),rough=.45)
GL=mat('glow',(.95,.93,.82),1.0); GM=mat('mint',(.16,.69,.54),.8); TG=mat('tglow',(.95,.93,.82),1.6); LIME=mat('lime',(.48,.75,.07),7)
BK=mat('back',(.17,.20,.24)); BE=mat('belly',(.72,.70,.64)); YE=mat('yellow',(.8,.5,.04)); EYE=mat('eye',(.75,.72,.68),rough=.02,metal=1); PAP=mat('paper',(.85,.85,.82),.15)
def mesh(name,verts,faces,mats,fm=None):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces)
    for m in mats: me.materials.append(m)
    if fm:
        for p,i in zip(me.polygons,fm): p.material_index=i
    me.update(); return me
def obj(me,loc=(0,0,0),name=None):
    o=bpy.data.objects.new(name or me.name,me); o.location=loc; C.objects.link(o); return o
CF=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def boxes(name,L,mats):
    v=[];f=[];fm=[]
    for cx,cy,cz,sx,sy,sz,mi in L:
        b=len(v); v+=[(cx+a*sx/2,cy+c*sy/2,cz+d*sz/2) for d in(-1,1) for a,c in((-1,-1),(1,-1),(1,1),(-1,1))]
        f+=[tuple(b+i for i in q) for q in CF]; fm+=[mi]*6
    return mesh(name,v,f,mats,fm)
random.seed(4)
MS=[G,D,GL,GM]
def stand(k):
    h=[3.2,3.8,2.8,3.4,4.2][k]; g=3 if k==3 else 2
    L=[(0,0,.05,5.6,6.4,.1,1),(2.7,0,h/2,.15,6.4,h,0),(.6,3.1,h/2,4.2,.15,h,0),(-1.6,-1.2+k*.4,.55,.7,2.2,1.1,0),(-1.6,-1.2+k*.4,1.12,.74,2.24,.05,g),
       (2.6,0,h*.6,.08,4.6,h*.4,g),(.6,3.0,h*.6,2.8,.08,h*.35,g)]
    if k in(0,2,4): L+=[(-2.6,-3,h/2,.15,.15,h,0),(-2.6,3,h/2,.15,.15,h,0),(0,-3.1,h,5.6,.25,.35,0),(-2.7,0,h,.25,6.4,.35,0),(0,-3.1,h+.2,5.6,.12,.06,g),(-2.7,0,h+.2,.12,6.4,.06,g)]
    else: L+=[(.4,.4,.13,3,3,.06,g),(1,1,1,.8,.8,2,0)]
    return boxes(f'st{k}',L,MS)
ST=[stand(k) for k in range(5)]
for i in range(5):
    for s in(-1,1):
        for j in range(-5,21):
            o=obj(ST[random.randrange(5)],(s*(6.7+i*9),j*8,0)); 
            if s<0: o.rotation_euler.z=math.pi
hall=[(0,60,-.05,110,260,.1,0),(-55,60,11,.3,260,24,1),(55,60,11,.3,260,24,1),(0,189,11,110,.3,24,1),(0,-69,11,110,.3,24,1),(0,60,23.5,110,260,.2,1)]
obj(boxes('hall',hall,[FL,D]))
tr=[]
for y in range(-60,190,10):
    tr+=[(0,y,19.2,110,.12,.12,0),(0,y,21.4,110,.16,.16,0)]
    for x in range(-52,53,4): tr+=[(x,y,20.3,.07,.07,2.2,0)]
for x in(-36,-18,18,36): tr+=[(x,60,21.4,.16,260,.16,0)]
obj(boxes('truss',tr,[G]))
kiosk=[(1.75,53),(-1.75,65.5),(1.75,78),(-1.8,90.5)]
obj(boxes('kiosk',[b for x,y in kiosk for b in((x,y,1.3,1.1,1.1,2.6,0),(x,y,2.64,1.14,1.14,.06,1),(x,y-.57,1.5,.7,.03,1.4,1))],[G,GL]))
# target stand: counter at landing point, wall behind, canopy
ty=LAND[1]
obj(boxes('target',[(0,ty+1.4,.05,5.4,6,.1,1),(0,ty+4.2,2,5.4,.15,4,0),(0,ty,.53,2.2,.6,1.06,0),(0,ty,1.07,2.3,.7,.05,0),(-2.6,ty-1.4,2,.15,.15,4,0),(2.6,ty-1.4,2,.15,.15,4,0),
 (0,ty-1.4,4,5.4,.25,.4,0),(-2.6,ty+1.4,4,.25,5.8,.4,0),(2.6,ty+1.4,4,.25,5.8,.4,0),(0,ty-1.55,4,5,.06,.22,2),(0,ty+4.1,2.2,4,.06,1.8,2),(0,ty-.32,.95,2.1,.03,.08,2)],[G,D,TG]))
# ---------- lights
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.10,.19,.18,1); w.node_tree.nodes['Background'].inputs[1].default_value=.25
def light(typ,loc,e,col,**k):
    l=bpy.data.lights.new(typ,typ); l.energy=e; l.color=col
    for a,b in k.items(): setattr(l,a,b)
    o=bpy.data.objects.new(typ,l); o.location=loc; C.objects.link(o); return o
key=light('SPOT',(-1.4,ty-1.6,5.2),0,(.48,.80,.10),spot_size=math.radians(34),spot_blend=.35,shadow_soft_size=.08)
key.rotation_euler=(Vector(LAND)-key.location).to_track_quat('-Z','Y').to_euler()
rim=light('AREA',(0,0,0),12,(.75,1,.93),size=1.5)   # travels with the falcon so it always reads
amb=light('SUN',(0,0,30),.25,(.6,.9,.85),angle=1.5); amb.visible_glossy=False
# ---------- falcon (metres, true scale: ~.46 long, ~1.05 span). local +Y fwd, +Z up
def lathe(name,prof,mats,seg=20,sx=1,sz=1):
    v=[];f=[];fm=[]
    for y,r,dz in prof: v+=[(r*sx*math.cos(a),y,r*sz*math.sin(a)+dz) for a in(2*math.pi*i/seg for i in range(seg))]
    for k in range(len(prof)-1):
        for i in range(seg):
            f.append((k*seg+i,k*seg+(i+1)%seg,(k+1)*seg+(i+1)%seg,(k+1)*seg+i)); fm.append(0 if math.sin(2*math.pi*(i+.5)/seg)>-.15 else 1)
    me=mesh(name,v,f,mats,fm)
    for p in me.polygons: p.use_smooth=True
    return me
body=obj(lathe('body',[(-.17,.012,.0),(-.13,.036,0),(-.06,.062,0),(.02,.073,0),(.08,.066,0),(.12,.046,.006),(.15,.030,.012),(.165,.004,.014)],[BK,BE])); body.rotation_mode='QUATERNION'
head=obj(lathe('head',[(-.040,.018,-.006),(-.026,.030,-.002),(-.008,.0345,0),(.012,.031,0),(.026,.022,-.002),(.034,.012,-.004),(.036,.003,-.004)],[BK,BE],28)); head.rotation_mode='QUATERNION'
beak=obj(lathe('beak',[(.028,.0125,-.004),(.038,.010,-.004),(.046,.006,-.008),(.051,.0025,-.014),(.052,.0005,-.018)],[D,YE])); beak.parent=head
def uv(name,r,m,loc,par):
    v=[];f=[];a=48;b=24
    v=[(r*math.sin(math.pi*j/b)*math.cos(2*math.pi*i/a),r*math.sin(math.pi*j/b)*math.sin(2*math.pi*i/a),r*math.cos(math.pi*j/b)) for j in range(b+1) for i in range(a)]
    f=[(j*a+i,(j+1)*a+i,(j+1)*a+(i+1)%a,j*a+(i+1)%a) for j in range(b) for i in range(a)]
    me=mesh(name,v,f,[m]); 
    for p in me.polygons:p.use_smooth=True
    o=obj(me,loc); o.parent=par; return o
EN=Vector((.80,.58,.12)).normalized()   # eye outward axis (right eye)
EC=Vector((.0245,.0145,.006))
for s in(1,-1):
    n=Vector((EN.x*s,EN.y,EN.z)); c=Vector((EC.x*s,EC.y,EC.z)); uv('eye',.0105,EYE,c,head)
    vs=[];fs=[];q=n.to_track_quat('Z','Y'); a=40;b=10
    for i in range(a):
        for j in range(b):
            u=2*math.pi*i/a;w2=2*math.pi*j/b; R=.0106+.0014*math.cos(w2); vs.append(q@Vector((R*math.cos(u),R*math.sin(u),.0016*math.sin(w2)+.0030))+c)
            fs.append((i*b+j,((i+1)%a)*b+j,((i+1)%a)*b+(j+1)%b,i*b+(j+1)%b))
    r=obj(mesh('ring',vs,fs,[YE])); r.parent=head
    for p in r.data.polygons:p.use_smooth=True
wingme=[]
for s in(1,-1):
    nseg=12
    f=[(i,i+1,nseg+2+i,nseg+1+i) if s<0 else (i,nseg+1+i,nseg+2+i,i+1) for i in range(nseg)]
    me=mesh('wing',[(0,0,0)]*(2*nseg+2),f,[BK]); o=obj(me); o.parent=body; o.location=(s*.045,.085,.03)
    so=o.modifiers.new('s','SOLIDIFY'); so.thickness=.007; so.offset=0; wingme.append((s,me))
def wing(s,me,fold,flap,flap2):
    n=12; L1=.17; L2=.31; p=Vector((0,0,0)); le=[];te=[]
    a1=lerp(18,-38,fold); a2=lerp(-16,-86,fold)          # sweep deg (+ fwd)
    e1=flap; e2=flap2
    for i in range(n+1):
        u=i/n; inner=u<=.36
        if i>0:
            k=ss(.28,.48,(i-.5)/n); a=math.radians(lerp(a1,a2,k)); e=math.radians(lerp(e1,e2,k)); d=(L1*lerp(1,.4,fold)/.36 if inner else L2*lerp(1,.92,fold)/.64)/n
            p=p+Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e)))*d
        ch=.165*(1-.10*u) if u<.4 else .158*max(.03,(1-((u-.4)/.6)**1.9))
        ch*=lerp(1,.6,fold)
        k=ss(.28,.48,u); back=math.radians(lerp(0,lerp(-6,-4,fold),k))
        le.append((s*p.x,p.y,p.z)); cd=Vector((.4*math.sin(back)*(1-fold),-math.cos(back),-.07)).lerp(Vector((.10,-.30,-.95)),fold**2).normalized(); te.append((s*(p.x+ch*cd.x),p.y+ch*cd.y,p.z+ch*cd.z))
    me.vertices.foreach_set('co',np.array(le+te,float).ravel()); me.update()
tail=mesh('tail',[(0,0,0)]*7,[(0,1,2),(0,2,3),(0,3,4),(0,4,5),(0,5,6)],[BK]); to=obj(tail,(0,-.13,.0)); to.parent=body; m_=to.modifiers.new('s','SOLIDIFY'); m_.thickness=.006
legs=[]
for s in(1,-1):
    l=boxes('leg',[(0,0,-.055,.017,.017,.11,0),(0,.022,-.108,.011,.055,.012,0),(.017,.018,-.108,.010,.045,.012,0),(-.017,.018,-.108,.010,.045,.012,0),(0,-.018,-.108,.010,.03,.012,0),(0,0,-.015,.036,.036,.06,1)],[YE,BE])
    o=obj(l); o.rotation_mode='QUATERNION'; legs.append((s,o))
# ---------- particles + paper
pt=uv('pt',1,LIME,(0,-500,0),None).data
import colorsys
rng=np.random.default_rng(7); PARTS=[]
for t0 in np.arange(5.6,12.5,1/30):
    for s in(1,-1):
        PARTS.append([t0+rng.uniform(0,.03),s,rng.normal(0,.035,3),rng.normal(0,.10,3),rng.uniform(.55,1.3),rng.uniform(.0035,.0085),obj(pt)])
pm=[boxes('paper',[(0,0,0,.21,.297,.002,0)],[PAP]),boxes('lany',[(-.012,0,0,.008,.42,.002,0),(.012,0,0,.008,.42,.002,0),(0,-.25,0,.09,.12,.003,1)],[GM,PAP])]
PAPERS=[]
for i in range(150):
    y=rng.uniform(38,113); x=rng.uniform(-3.1,3.1); 
    if any(abs(x-a)<.8 and abs(y-b)<.8 for a,b in kiosk): continue
    o=obj(pm[i%3==0]); ts=np.linspace(5,12.9,400); tp=ts[np.argmin([abs(P(t)[1]-y) for t in ts])]
    PAPERS.append((o,x,y,tp,rng.uniform(0,6.28),rng.uniform(.5,1.5),rng.uniform(.4,1.5),rng.uniform(-6,6,3),abs(x-P(tp)[0])))
# ---------- pose
def basis(fwd,up):
    f=Vector(fwd).normalized(); r=f.cross(Vector(up)).normalized(); u=r.cross(f); return Matrix((r,f,u)).transposed().to_quaternion()
def dirpitch(p,yaw=0):
    p=math.radians(p); y=math.radians(yaw); return (math.sin(y)*math.cos(p),math.cos(y)*math.cos(p),math.sin(p))
def bodyq(t):
    v=V(t); a=(V(t+.12)-V(t-.12))/.24
    sp=np.linalg.norm(v); vd=v/sp if sp>.3 else np.array((0,1,0.))
    wt=ss(1.75,2.2,t)*(1-ss(11.5,12.1,t))
    pit=spline([(0,48),(1.1,48),(1.6,-30),(2.1,-60),(11.5,2),(12.05,48),(12.5,58),(13.0,44),(15,44)],t)[0]
    d=np.array(dirpitch(pit))*(1-wt)+vd*wt
    bank=np.clip(a[0]/9.8,-1.6,1.6)*ss(5,6,t)*(1-ss(11,11.6,t))
    return basis(d,(math.sin(math.atan(bank)),0,math.cos(math.atan(bank))) )
CAM_END=np.array((1.75,ty+.35,1.60))
def headdir(t):
    if t<1.2: d=np.array(dirpitch(-14+1.5*math.sin(t*2.2)))
    else: d=np.array(dirpitch(-14))
    v=V(t); sp=np.linalg.norm(v); vd=v/sp if sp>.3 else d
    w=ss(1.2,1.9,t)*(1-ss(12.2,12.7,t)); d=np.array(dirpitch(-8 if t>5 else -14))*(1-w)+vd*w
    hp=P(t)+np.array((0,.10,.15)); c=CAM_END-hp; c/=np.linalg.norm(c)
    k=ss(13.15,13.75,t); yaw=k*math.degrees(math.atan2(c[0],c[1])); pt_=lerp(-8,math.degrees(math.asin(c[2])),k)
    return dirpitch(pt_,yaw) if t>12.75 else tuple(d)
def falcon(t):
    p=Vector(P(t)); q=bodyq(t); hd=headdir(t)
    up=(0,0,1) if abs(hd[2])<.95 else (0,1,0.2); hq=basis(hd,up)
    perch=(1-ss(1.2,1.7,t))+ss(12.5,13.0,t)
    neck=p+q@Vector((0,.150,.018)); hp=neck+hq@Vector((0,.012,.012)); return p,q,hq,hp
def flapphase(t): return 2*math.pi*3.6*t
def pose(t):
    p,q,hq,hp=falcon(t); body.location=p; body.rotation_quaternion=q; head.location=hp; head.rotation_quaternion=hq
    fold=spline([(0,1),(1.35,1),(1.75,.72),(2.3,.86),(4.6,.9),(5.3,.25),(5.8,.05),(11.4,.05),(11.9,0),(12.65,0),(13.15,1),(15,1)],t)[0]
    A=spline([(0,0),(5.2,0),(6,30),(11.2,30),(11.8,40),(12.6,34),(13,0),(15,0)],t)[0]
    if 8.35<t<8.75: A*=.35
    ph=flapphase(t); f1=A*math.sin(ph)+lerp(6,4,fold); f2=A*1.15*math.sin(ph-.9)+lerp(2,-3,fold)
    for s,me in wingme: wing(s,me,fold,f1,f2)
    fan=spline([(0,6),(5,5),(6,12),(11.4,14),(12,38),(12.6,40),(13.2,7),(15,7)],t)[0]
    vs=[(0,0,0)]+[(.17*math.sin(math.radians(fan*(k-2.5)/2.5))+.012*(k-2.5)*1.0,-.17*math.cos(math.radians(fan*(k-2.5)/2.5)),0) for k in range(6)]
    tail.vertices.foreach_set('co',np.array(vs,float).ravel()); tail.update()
    perch=(1-ss(1.25,1.6,t))+ss(12.55,12.9,t); reach=ss(11.7,12.4,t)
    for s,o in legs:
        o.location=p+q@Vector((s*.032,-.035,-.045))
        flight=basis(tuple(q@Vector((0,0,-1))),tuple(q@Vector((0,1,0))))   # tucked back along belly
        fwd=basis((0,.75,.65),(0,-.6,.75)); up=Quaternion((1,0,0,0))
        f=flight.slerp(fwd,reach); o.rotation_quaternion=f.slerp(up,min(1,perch))
        tuck=lerp(.35,1,max(perch,reach)); o.scale=(tuck,tuck,tuck)
        if perch>.99:   # feet planted exactly on the surface
            base=1.095 if t>6 else 19.26; o.scale=(1,1,(o.location.z-base)/.114)
    rim.location=p+Vector((-.9,-.6,1.5)); rim.rotation_euler=(p-rim.location).to_track_quat('-Z','Y').to_euler(); rim.data.energy=lerp(12,5,ss(12.6,13.4,t)) if t>2 else lerp(2,12,ss(1.2,2,t))
    for t0,s,off,vel,life,r,o in PARTS:
        a=t-t0
        if a<0 or a>life: o.hide_render=True; continue
        o.hide_render=False; b=P(t0); qb=bodyq(t0); tip=Vector(b)+qb@Vector((s*.47,.06,.03+.15*math.sin(flapphase(t0)-.9)))
        k=(1-math.exp(-2*a))/2; o.location=tip+Vector(off)+Vector(vel)*k*2+Vector((0,V(t0)[1]*.05*k,-.12*a*a)); o.scale=[r*(1-a/life)**.6]*3
    for o,x,y,tp,ph0,sp_,h,w3,dx in PAPERS:
        a=max(0,t-tp-.02); g=math.exp(-dx/1.6)
        z=.012+h*g*2.2*(1-math.exp(-3.2*a))*math.exp(-.35*a)*(1 if a else 0)
        k=(1-math.exp(-1.6*a)); o.location=(x+math.copysign(.5*k*g,x-P(tp)[0])+.12*g*math.sin(3*a+ph0)*k,y+1.3*k*g*sp_,z); o.rotation_euler=(w3[0]*k*g,w3[1]*k*g,ph0+w3[2]*k*g)
    # target stand failing
    fl=1.0
    if t>9.6:
        i=int(t*12); rr=random.Random(i*7+1).random(); d=1-ss(10.6,12.7,t); fl=1.0*d*(1 if rr>lerp(.15,.6,ss(9.6,12.3,t)) else .08)
        if t>12.75: fl=0
    em(TG,fl); key.data.energy=420*ss(12.95,13.6,t)
# ---------- camera
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); C.objects.link(cam); S.camera=cam; cam.rotation_mode='QUATERNION'; cam.data.clip_start=.004; cam.data.clip_end=400
def eye(t):
    p,q,hq,hp=falcon(t); return np.array(hp+hq@EC),np.array(hq@EN)
E0,N0=eye(0)
def campos(t):
    start=E0+N0*(lerp(.078,.066,ss(0,1.2,t)))+np.array((.55,.10,.10))*ss(1.15,1.9,t)
    lag=spline([(0,.12),(2,.12),(3.2,.10),(4.4,.115),(5,.14),(6,.185),(11,.17),(15,.17)],t)[0]
    ch=P(t-lag)+np.array((0,-.25,lerp(.42,.32,ss(4,6,t))))
    c=start*(1-ss(1.7,2.5,t))+ch*ss(1.7,2.5,t)
    w=ss(11.8,13.7,t); end=CAM_END+np.array((-.16,-.02,-.02))*ss(13.4,15.4,t)
    return c*(1-w)+end*w+np.array((.55,0,.06))*math.sin(math.pi*w)
def camtgt(t):
    e,_=eye(min(t,1.2)); p=P(t); v=V(t); sp=np.linalg.norm(v); ahead=p+(v/sp if sp>.2 else 0)*min(sp*.12,1.6)*(1-ss(11.0,11.9,t))+np.array((0,0,.05))
    x=e*(1-ss(1.15,1.6,t))+ahead*ss(1.15,1.6,t); w=ss(12.2,13.2,t); return x*(1-w)+(np.array(LAND)+np.array((-.0,.09,.045)))*w
Q=[]
for f in range(-12,N+12):
    t=max(0,f/FPS); d=camtgt(t)-campos(t); d/=np.linalg.norm(d); up=np.array((0,0,1.)); 
    if abs(d[2])>.8: up=up*(1-(abs(d[2])-.8)/.2)+np.array((0,1,0))*((abs(d[2])-.8)/.2)
    b=bodyq(t); roll=(b@Vector((0,0,1))).x*.35*ss(5.5,6.5,t)*(1-ss(10.8,11.6,t))
    q=np.array(Matrix((Vector(np.cross(d,up)).normalized(),Vector(np.cross(d,up)).normalized().cross(Vector(d)),-Vector(d))).transposed().to_quaternion()@Quaternion((0,0,1),-roll))
    if Q and np.dot(q,Q[-1])<0:q=-q
    Q.append(q)
Q=np.array(Q); K=np.exp(-.5*(np.arange(-9,10)/2.4)**2);K/=K.sum(); QS=np.stack([np.convolve(np.pad(Q[:,i],9,'edge'),K,'valid') for i in range(4)],1)
def setcam(f):
    t=f/FPS; cam.location=campos(t); q=QS[f+12]*ss(.8,1.6,t)+Q[f+12]*(1-ss(.8,1.6,t)); q/=np.linalg.norm(q); cam.rotation_quaternion=q
    cam.data.lens=spline([(0,74),(1.1,78),(2.1,20),(3.2,25),(6,23),(11.3,24),(13.6,46),(15,48)],t)[0]
# ---------- render
S.render.engine='CYCLES'; c=S.cycles; c.samples=int(os.environ.get('SPP',20)); c.use_denoising=not os.environ.get('ND'); c.use_adaptive_sampling=False; c.use_light_tree=not os.environ.get('NLT'); c.denoiser='OPENIMAGEDENOISE'; c.max_bounces=2; c.diffuse_bounces=1; c.glossy_bounces=2; c.caustics_reflective=False; c.sample_clamp_indirect=2
S.render.use_persistent_data=True; S.render.resolution_x=int(os.environ.get('W',1280)); S.render.resolution_y=S.render.resolution_x*9//16; S.render.resolution_percentage=100
S.view_settings.view_transform='AgX'; S.view_settings.exposure=1.0; S.render.image_settings.file_format='PNG'
out=sys.argv[1]; fr=eval(sys.argv[2])
import time
if os.environ.get('TH'): S.render.threads_mode='FIXED'; S.render.threads=int(os.environ['TH'])
for f in fr:
    fn=f'{out}/{f:04d}.png'
    if os.path.exists(fn): continue
    t0=time.time(); pose(f/FPS); setcam(f); S.render.filepath=fn; bpy.ops.render.render(write_still=True); print('F',f,round(time.time()-t0,1),flush=True)
