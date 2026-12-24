"""3D sculptures for the ALINA AI LAB price catalogue. usage: art.py <object> <out.png> <px> <samples>"""
import bpy, bmesh, sys, math, numpy as np
from mathutils import Vector, Matrix
from skimage import measure
from scipy import ndimage, sparse
from scipy.sparse.linalg import spsolve
from PIL import Image, ImageDraw, ImageFont
import os
HERE=os.path.dirname(os.path.abspath(__file__))
FONT=os.environ.get("ART_FONT", HERE+"/glyph.ttf")
what,out,px,spp=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
pi=math.pi
def mat(name,col,rough,metal=1,trans=0,emit=0,ior=1.5,coat=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); I=b.inputs
    I['Base Color'].default_value=(*[col]*3,1) if not isinstance(col,tuple) else (*col,1)
    I['Roughness'].default_value=rough; I['Metallic'].default_value=metal
    I['Transmission Weight'].default_value=trans; I['IOR'].default_value=ior
    I['Coat Weight'].default_value=coat; I['Coat Roughness'].default_value=.02
    if emit: I['Emission Color'].default_value=(1,1,1,1); I['Emission Strength'].default_value=emit
    return m
CHROME=mat('chrome',.86,.045); SATIN=mat('satin',.62,.24); BLACK=mat('obsidian',.006,.06,0,coat=1,ior=1.7)
MATTE=mat('matte',.012,.38,.3); GLASS=mat('glass',.95,.0,0,trans=1,ior=1.46); SMOKE=mat('smoke',.16,.02,0,trans=1,ior=1.45)
DARK=mat('darkmetal',.09,.13)
def obj(verts,faces,m,name='o',smooth=True):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); me.materials.append(m)
    if smooth: me.shade_smooth()
    return o
def march(f,lo,hi,m,name='iso',it=22):
    n=np.array(f.shape); v,fa,_,_=measure.marching_cubes(f,0)
    v=lo+v/(n-1)*(np.array(hi)-lo)
    o=obj(v.tolist(),fa.tolist(),m,name)
    s=o.modifiers.new('s','SMOOTH'); s.factor=.5; s.iterations=it
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); o.data.shade_smooth()
    return o
def inflate(mask,width,depth,m,name='inf',power=.5,sig=.7,it=22):
    """balloon: solve Poisson on the silhouette, thickness = sqrt(u). mask rows go top->bottom."""
    H,W=mask.shape; idx=-np.ones(mask.shape,int); ys,xs=np.nonzero(mask); N=len(ys); idx[ys,xs]=np.arange(N)
    r=[np.arange(N)];c=[np.arange(N)];d=[np.full(N,4.)]
    for dy,dx in((0,1),(0,-1),(1,0),(-1,0)):
        j=idx[ys+dy,xs+dx]; k=j>=0; r.append(np.nonzero(k)[0]); c.append(j[k]); d.append(np.full(k.sum(),-1.))
    u=spsolve(sparse.csc_matrix((np.concatenate(d),(np.concatenate(r),np.concatenate(c)))),np.ones(N))
    U=np.zeros(mask.shape); U[ys,xs]=u/u.max()
    out_=ndimage.distance_transform_edt(~mask); U=U-out_*(.5/ W)      # negative outside for a clean edge
    U=ndimage.gaussian_filter(U,sig)
    sx=width/W; hz=H*sx/2; ny=120; Y=np.linspace(-1.12,1.12,ny)
    F=U.T[:,None,::-1]-(np.abs(Y)**(1/power))[None,:,None]
    return march(-F,np.array([-width/2,-depth*1.12,-hz]),[width/2,depth*1.12,hz],m,name,it)
def curve(pts,rad,m,cyc=False,name='c'):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; cu.bevel_depth=rad; cu.bevel_resolution=10; cu.use_fill_caps=True
    s=cu.splines.new('POLY'); s.points.add(len(pts)-1)
    for p,q in zip(s.points,pts): p.co=(*q,1)
    s.use_cyclic_u=cyc; s.use_smooth=True
    o=bpy.data.objects.new(name,cu); sc.collection.objects.link(o); cu.materials.append(m); return o
def lathe(prof,m,n=160,name='l',bev=.012):
    """profile [(r,z)] spun around Z"""
    v=[];f=[];k=len(prof)
    for i in range(n):
        a=2*pi*i/n
        for r,z in prof: v.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(n):
        for j in range(k-1): f.append((i*k+j,((i+1)%n)*k+j,((i+1)%n)*k+j+1,i*k+j+1))
    o=obj(v,f,m,name); b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=4; b.limit_method='ANGLE'; b.angle_limit=.5; b.harden_normals=False
    w=o.modifiers.new('w','WEIGHTED_NORMAL'); return o
def rbox(sx,sy,sz,r,m,name='b'):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.object; o.scale=(sx,sy,sz); bpy.ops.object.transform_apply(scale=True)
    b=o.modifiers.new('b','BEVEL'); b.width=r; b.segments=10; o.data.materials.append(m); o.data.shade_smooth(); o.modifiers.new('w','WEIGHTED_NORMAL'); return o
def group(objs,loc=(0,0,0),rot=(0,0,0),s=1):
    e=bpy.data.objects.new('g',None); sc.collection.objects.link(e)
    for o in objs:
        if o.parent is None: o.parent=e
    e.location=loc; e.rotation_euler=[math.radians(a) for a in rot]; e.scale=(s,)*3; return e

def heart(m=BLACK,w=3.2,d=.72):
    n=230; x,y=np.meshgrid(np.linspace(-1.32,1.32,n),np.linspace(1.45,-1.2,n))
    return inflate((x*x+y*y-1)**3-x*x*y**3<0,w,d,m,'heart',sig=2.2,it=90)
def ring(R,r,m,tilt=(0,0,0),n=240):
    M=Matrix.Rotation(math.radians(tilt[2]),3,'Z')@Matrix.Rotation(math.radians(tilt[1]),3,'Y')@Matrix.Rotation(math.radians(tilt[0]),3,'X')
    return curve([M@Vector((R*math.cos(2*pi*i/n),R*math.sin(2*pi*i/n),0)) for i in range(n)],r,m,True,'ring')
def glyph(ch='Ә',m=CHROME,w=2.9,d=.42,font=None):
    f=ImageFont.truetype(font or FONT,300); im=Image.new('L',(420,420)); ImageDraw.Draw(im).text((210,210),ch,font=f,fill=255,anchor='mm')
    a=np.array(im)>127; ys,xs=np.nonzero(a); a=np.pad(a[ys.min():ys.max()+1,xs.min():xs.max()+1],8)
    return inflate(a,w,d,m,'glyph')
def lens():
    o=[]
    o.append(lathe([(0,-1.5),(1.0,-1.5),(1.0,-1.28),(1.14,-1.28),(1.14,-1.0),(1.2,-1.0)],SATIN))
    o.append(lathe([(1.0,-1.0),(1.3,-1.0),(1.3,-.55),(1.0,-.55)],MATTE))
    o.append(lathe([(1.0,-.55),(1.34,-.55),(1.34,-.43),(1.0,-.43)],CHROME))
    # knurled focus ring
    v=[];f=[];n=720
    for i in range(n):
        a=2*pi*i/n; r=1.37+(.045 if (i//5)%2 else 0)
        for rr,z in((1.1,-.43),(r-.03,-.43),(r,-.38),(r,.22),(r-.03,.27),(1.1,.27)): v.append((rr*math.cos(a),rr*math.sin(a),z))
    for i in range(n):
        for j in range(5): f.append((i*6+j,((i+1)%n)*6+j,((i+1)%n)*6+j+1,i*6+j+1))
    k=obj(v,f,MATTE,smooth=False); o.append(k)
    o.append(lathe([(1.0,.27),(1.36,.27),(1.36,.42),(1.0,.42)],CHROME))
    o.append(lathe([(1.0,.42),(1.42,.42),(1.5,.62),(1.5,1.0),(1.36,1.0),(1.3,.86),(1.18,.86),(1.18,.7),(1.02,.7),(1.02,.5),(.86,.5),(.86,.2),(.7,.2),(.7,-.3)],DARK))
    o.append(ring(1.43,.05,CHROME)); o[-1].location.z=1.0
    o.append(ring(1.17,.022,CHROME)); o[-1].location.z=.86
    o.append(ring(.86,.02,CHROME)); o[-1].location.z=.5
    for i in range(9):                                       # iris
        a=2*pi*i/9; R=.34; p=[]
        for t in np.linspace(0,1,14): p.append((R+ .55*t, -.02+.62*t*t))
        q=[(R+.75,-.35),(R-.02,-.26)]
        pts=p+q; c,s=math.cos(a),math.sin(a)
        b=obj([(x*c-y*s,x*s+y*c,-.02+.012*i) for x,y in pts],[tuple(range(len(pts)))],SATIN,smooth=False)
        so=b.modifiers.new('s','SOLIDIFY'); so.thickness=.012; o.append(b)
    o.append(lathe([(0,-.32),(.9,-.32)],BLACK))
    def dome(R,h,z,m):
        t=np.linspace(0,1,40); return lathe([(R*x,z+h*(1-x*x)) for x in t],m,bev=0)
    g=dome(1.16,.3,.76,COAT); o.append(g); return o
COAT=mat('coat',.9,.0,0,trans=1,ior=1.25)
def film(m=BLACK,edge=CHROME,turns=1):
    """ribbon with perforations along a looping path"""
    L=640; T=np.linspace(0,1,L); P=[];B=[]
    for t in T:
        a=-.5*pi+t*4*pi; x=-3.5+7.0*t+1.5*math.cos(a); y=1.0*math.sin(a); z=-.95+1.9*t+.12*math.sin(a)
        P.append(Vector((x,y,z)))
    acc=[0]
    for a,b in zip(P,P[1:]): acc.append(acc[-1]+(b-a).length)
    S_=np.linspace(0,acc[-1],760); P=[Vector([np.interp(s,acc,[p[k] for p in P]) for k in range(3)]) for s in S_]; n=len(P)
    prev=Vector((-.12,-.22,1)).normalized(); Bs=[]
    for i in range(n):
        tg=(P[min(i+1,n-1)]-P[max(i-1,0)]).normalized(); b=(prev-tg*prev.dot(tg)).normalized(); Bs.append(b)
    W=.74; vs=np.array([-1,-.93,-.80,-.70,.70,.80,.93,1])*W; k=len(vs)
    v=[p+b*w for p,b in zip(P,Bs) for w in vs]; fb=[];fw=[]
    for i in range(n-1):
        ph=i%10; frame=i%60
        for j in range(k-1):
            if j in(1,5) and 2<=ph<7: continue
            q=(i*k+j,(i+1)*k+j,(i+1)*k+j+1,i*k+j+1)
            (fw if j==3 and 3<=frame<57 else fb).append(q)
    o1=obj(v,fb,edge,'film'); s=o1.modifiers.new('s','SOLIDIFY'); s.thickness=.035; s.offset=0
    o2=obj(v,fw,m,'frames'); s=o2.modifiers.new('s','SOLIDIFY'); s.thickness=.022; s.offset=0
    return [o1,o2]
def bottle():
    o=[rbox(1.5,.72,1.9,.17,SMOKE)]
    core=rbox(1.26,.5,1.5,.1,GOLDLESS); core.location.z=-.08; o.append(core)
    pl=rbox(.78,.02,.5,.012,CHROME); pl.location=(0,-.375,-.08); o.append(pl)
    h=heart(BLACK,.3,.03); h.location=(0,-.395,-.08); o.append(h)
    o.append(lathe([(0,.93),(.3,.93),(.3,1.1),(0,1.1)],CHROME))
    o.append(lathe([(0,1.12),(.4,1.12),(.4,1.8),(0,1.8)],GOLD if what=='g_bottle' else CHROME,bev=.05)); return o
GOLDLESS=mat('liquid',.02,.05,0,coat=1)
def pedestal():
    a=lathe([(0,-1.3),(1.4,-1.3),(1.4,-.98),(0,-.98)],BLACK,bev=.05); b=lathe([(0,-1.62),(1.95,-1.62),(1.95,-1.3),(0,-1.3)],DARK,bev=.05)
    return [a,b]
def network():
    rng=np.array([(0,0,0,.62),(1.45,.2,.75,.36),(-1.35,-.3,.85,.42),(-1.5,.3,-.75,.3),(.35,-.2,1.6,.25),(1.25,-.4,-.95,.44),(-.25,.4,-1.6,.28),(2.3,.1,-.1,.2),(-2.35,0,.1,.2)])
    link=[(0,1),(0,2),(0,3),(0,4),(0,5),(0,6),(1,7),(5,7),(2,8),(3,8),(1,4)]
    lo=np.array([-2.8,-1.1,-2.1]);hi=np.array([2.8,1.1,2.1]); n=(230,92,174)
    G=np.stack(np.meshgrid(*[np.linspace(lo[i],hi[i],n[i]) for i in range(3)],indexing='ij'),-1); k=.17
    acc=np.zeros(n)
    for x,y,z,r in rng: acc+=np.exp(-(np.linalg.norm(G-[x,y,z],axis=-1)-r)/k*2)
    for a,b in link:
        p=rng[a,:3];q=rng[b,:3];d=q-p;t=np.clip(((G-p)@d)/(d@d),0,1); acc+=np.exp(-(np.linalg.norm(G-(p+t[...,None]*d),axis=-1)-.062)/k*2)
    o=[march(-np.log(acc+1e-30)*k/2,lo,hi,CHROME)]
    return o if what=='network_solo' else o+[ring(2.05,.016,DARK,(72,14,0))]
def bag(m=BLACK):
    n=240; im=Image.new('L',(n,n)); d=ImageDraw.Draw(im); d.polygon([(44,24),(196,24),(218,216),(22,216)],fill=255)
    a=ndimage.gaussian_filter(np.array(im)/255.,7)>.5
    b=inflate(a,2.7,.5,m,'bag',power=.36)
    pts=lambda y:[(.52*math.cos(t),y+ .0,1.0+ .95*math.sin(t)**.8 if 0<t<pi else 1.0) for t in np.linspace(0.0001,pi-.0001,80)]
    h1=curve([(p[0],-.26,p[2]-.12) for p in pts(0)],.055,CHROME); h2=curve([(p[0],.26,p[2]-.12) for p in pts(0)],.055,CHROME)
    h=heart(CHROME,.95,.16); h.location=(0,-.47,-.15)
    return [b,h1,h2,h]
# --- extra objects for the Instagram highlight covers
def soft_mask(draw,n=260,r=6):
    im=Image.new('L',(n,n)); draw(ImageDraw.Draw(im)); return ndimage.gaussian_filter(np.array(im)/255.,r)>.5
def tenge():
    def d(q):
        for box_ in((30,14,230,58),(30,86,230,130),(108,100,152,250)): q.rounded_rectangle(box_,14,fill=255)
    return inflate(soft_mask(d,r=3),3.1,.36,CHROME,'tenge',sig=1.2,it=30)
def facet(e): return mat('facet%s'%e,.8,.35,.6,emit=e)
def play():
    disc=inflate(soft_mask(lambda d:d.ellipse((14,14,246,246),fill=255),r=2),3.3,.42,BLACK,'disc',sig=2,it=60)
    t=inflate(soft_mask(lambda d:d.polygon([(62,30),(62,230),(236,130)],fill=255),r=9),2.35,.34,CHROME,'tri',sig=1.5,it=40); t.location=(-.02,-.40,0)
    return [disc,t,ring(1.62,.05,CHROME,(90,0,0))]
def bubble():
    b=inflate(soft_mask(lambda d:(d.rounded_rectangle((16,34,244,190),62,fill=255),d.polygon([(62,170),(122,186),(56,240)],fill=255)),r=5),3.4,.5,BLACK,'bubble',power=.42,sig=1.5,it=50)
    h=heart(CHROME,1.35,.24); h.location=(0,-.52,.22); return [b,h]
def plane():
    A,B,C,D,E=(1.75,0,1.05),(-1.75,-.62,.35),(-.55,-.05,-.22),(-.42,.42,-1.15),(.35,.95,-1.0)
    o=[]
    for t,m in(((A,B,C),facet(.28)),((A,C,D),facet(.0)),((A,D,E),facet(.08))):
        q=obj(list(t),[(0,1,2)],m,smooth=False); k=q.modifiers.new('s','SOLIDIFY'); k.thickness=.07; k.offset=0; b=q.modifiers.new('b','BEVEL'); b.width=.022; b.segments=4; o.append(q)
    return o
def gift():
    o=[rbox(2.2,2.2,1.5,.10,BLACK)]; lid=rbox(2.42,2.42,.46,.10,BLACK); lid.location.z=.86; o.append(lid)
    for sx,sy in((.42,2.26),(2.26,.42)): r=rbox(sx,sy,1.54,.03,CHROME); o.append(r)
    for sx,sy in((.42,2.48),(2.48,.42)): r=rbox(sx,sy,.50,.03,CHROME); r.location.z=.86; o.append(r)
    for sgn in(-1,1):
        w=[]; n=70
        for i in range(n):
            t=2*pi*i/n; w.append((sgn*(.62-.62*math.cos(t)),.62*math.sin(t)*(1-.25*math.cos(t))*.75+.34*(1-math.cos(t))/2))
        v=[(x,y,1.16+z) for x,z in w for y in(-.21,.21)]; f=[(2*i,2*((i+1)%n),2*((i+1)%n)+1,2*i+1) for i in range(n)]
        q=obj(v,f,CHROME); k=q.modifiers.new('s','SOLIDIFY'); k.thickness=.06; o.append(q)
    kn=rbox(.36,.5,.36,.13,CHROME); kn.location.z=1.22; o.append(kn); return o
# --- studio catalogue v2: cinema objects, champagne accents
GOLD=mat('champagne',(.88,.64,.37),.07); GOLDS=mat('champagne satin',(.78,.56,.32),.26)
def place(o,loc=(0,0,0),rot=(0,0,0)): o.location=loc; o.rotation_euler=[math.radians(q) for q in rot]; return o
def reel(R,m,hub):
    """film reel lying in the XZ plane"""
    o=[]; n=200; im=Image.new('L',(520,520),0); d=ImageDraw.Draw(im); d.ellipse((6,6,514,514),fill=255)
    for i in range(5):
        a=2*pi*i/5+.3; x,y=260+150*math.cos(a),260+150*math.sin(a); d.ellipse((x-62,y-62,x+62,y+62),fill=0)
    M=ndimage.gaussian_filter(np.array(im)/255.,2.5)-.5
    f=np.stack([np.minimum(M,.5)]*3,-1); z=np.full(M.shape+(9,),-.5); z[...,2:7]=M[...,None]
    for y in(-.2,.2):
        k=march(-np.transpose(z,(1,2,0))[:,:,::-1],np.array([-R,-.05,-R]),[R,.05,R],m,'flange',4); k.location.y=y; o.append(k)
    c=lathe([(0,-.2),(R*.86,-.2),(R*.86,.2),(0,.2)],MATTE); o.append(place(c,rot=(90,0,0)))
    h=lathe([(0,-.32),(R*.17,-.32),(R*.17,.32),(0,.32)],hub,bev=.03); o.append(place(h,rot=(90,0,0))); return o
def camera():
    o=[rbox(2.5,.95,1.35,.13,BLACK)]
    o.append(place(rbox(2.2,.06,1.05,.05,DARK),(0,-.48,0))); o.append(place(rbox(2.54,.99,.07,.02,GOLD),(0,0,.42)))
    h=heart(GOLD,.42,.07); o.append(place(h,(.72,-.53,-.12)))
    for x in(-.95,-.70,-.45): o.append(place(lathe([(0,0),(.075,0),(.075,.06),(0,.06)],CHROME),(x,-.5,-.3),(90,0,0)))
    e1=group(reel(.86,CHROME,GOLD),loc=(-.72,0,1.52)); e2=group(reel(.70,CHROME,GOLD),loc=(.80,0,1.37)); o+=[e1,e2]
    b=lathe([(0,0),(.40,0),(.40,.30),(.47,.30),(.47,.62),(.42,.62),(.42,.70),(.54,.70),(.54,1.0),(.44,1.0),(.38,.8),(0,.78)],DARK); o.append(place(b,(-1.22,0,-.05),(0,-90,0)))
    r=ring(.545,.035,GOLD); o.append(place(r,(-2.2,0,-.05),(0,90,0)))
    g=lathe([(.42*t,.86+.12*(1-t*t)) for t in np.linspace(0,1,30)],BLACK,bev=0); o.append(place(g,(-1.22,0,-.05),(0,-90,0)))
    o.append(place(rbox(.62,.4,.4,.07,DARK),(1.5,0,.25))); o.append(place(rbox(1.0,.8,.16,.05,GOLD),(0,0,-.74)))
    for i in range(3):
        t=2*pi*i/3+.5; o.append(curve([(0,0,-.8),(1.15*math.cos(t),.9*math.sin(t),-2.45)],.055,CHROME))
    return o
def blob(parts,lo,hi,m,k=.12,n=120):
    """smooth union of capsules (p,q,r)"""
    lo,hi=np.array(lo,float),np.array(hi,float); N=np.round((hi-lo)/max(hi-lo)*n).astype(int)
    G=np.stack(np.meshgrid(*[np.linspace(lo[i],hi[i],N[i]) for i in range(3)],indexing='ij'),-1); acc=np.zeros(N)
    for p,q,r in parts:
        p,q=np.array(p,float),np.array(q,float); d=q-p; t=np.clip(((G-p)@d)/max(d@d,1e-9),0,1); acc+=np.exp(-(np.linalg.norm(G-(p+t[...,None]*d),axis=-1)-r)/k*2)
    return march(-np.log(acc+1e-30)*k/2,lo,hi,m,'blob')
def bunny():
    """original cartoon bunny on a chrome cloud"""
    o=[ball(.98,BLACK,(0,0,.62),(1.12,.95,.92))]
    o.append(blob([((0,0,-.55),(0,0,-.75),.52),((-.42,-.05,-.4),(-.92,-.3,-.05),.15),((.42,-.05,-.4),(.86,-.35,-.72),.15),((-.27,-.2,-1.15),(-.30,-.42,-1.25),.22),((.27,-.2,-1.15),(.30,-.42,-1.25),.22)],(-1.3,-.9,-1.7),(1.3,.8,.2),BLACK))
    ear=[(-.42,1.30,-.62,2.35),(.42,1.30,1.02,2.12)]
    for x0,z0,x1,z1 in ear:
        o.append(blob([((x0,0,z0),(x1,0,z1),.25)],(min(x0,x1)-.5,-.5,z0-.5),(max(x0,x1)+.5,.5,z1+.5),BLACK,n=90))
        e=blob([((x0*1.05,0,z0+.22),(x1,0,z1),.135)],(min(x0,x1)-.4,-.4,z0-.3),(max(x0,x1)+.4,.4,z1+.4),GOLD,n=80); e.location.y=-.155; o.append(e)
    for x in(-.36,.36): o+=[ball(.17,CHROME,(x,-.86,.70),(.85,.42,1.2)),ball(.10,BLACK,(x*.97,-.945,.70),(.85,.3,1.2))]
    o.append(place(heart(GOLD,.24,.07),(0,-1.0,.40)))
    o.append(curve([(.20*math.cos(t),-.955,.26+.12*math.sin(t)) for t in np.linspace(pi*1.1,pi*1.9,30)],.018,GOLD))
    o.append(place(heart(GOLD,.40,.06),(0,-.56,-.60)))
    o.append(blob([((x,y,z),(x,y,z),r) for x,y,z,r in((-1.5,.1,-1.75,.42),(-.85,-.05,-1.62,.40),(0,-.1,-1.80,.55),(.85,0,-1.66,.45),(1.55,.1,-1.80,.38),(.4,.3,-1.7,.5),(-.5,.3,-1.7,.5))],(-2.2,-.9,-2.5),(2.2,1,-1.0),CHROME,k=.10,n=170))
    def star(R,loc,rot):
        im=soft_mask(lambda d:d.polygon([(130+(112 if i%2==0 else 58)*math.sin(pi*i/5),130-(112 if i%2==0 else 58)*math.cos(pi*i/5)) for i in range(10)],fill=255),r=5); return place(inflate(im,R,R*.16,GOLD,'star',sig=1.2,it=30),loc,rot)
    o+=[star(.95,(-1.75,-.1,1.25),(0,-14,10)),star(.52,(1.85,-.2,.55),(0,18,-6)),star(.36,(-1.55,-.3,-.05),(0,20,0))]
    return o
def series():
    o=[]
    for i in range(5):
        x=-1.75+.88*i; y=1.5-.78*i; last=i==4; m=GOLD if last else CHROME
        w,h=1.9,2.7
        im=soft_mask(lambda d:d.rounded_rectangle((20,20,240,240),26,fill=255),r=1)
        def bar(a,b,m=m,x=x,y=y): return curve([(p[0]+x,y,p[1]) for p in (a,b)],.04,m)
        rr=.2; pts=[]
        for cx,cz,a0 in((w/2-rr,h/2-rr,0),(-w/2+rr,h/2-rr,90),(-w/2+rr,-h/2+rr,180),(w/2-rr,-h/2+rr,270)):
            for t in np.linspace(a0,a0+90,14): pts.append((x+cx+rr*math.cos(math.radians(t)),y,cz+rr*math.sin(math.radians(t))))
        o.append(curve(pts,.045,m,True)); o.append(place(rbox(w-.05,.05,h-.05,.02,BLACK),(x,y+.02,0)))
        if last:
            t=inflate(soft_mask(lambda d:d.polygon([(62,30),(62,230),(236,130)],fill=255),r=9),1.15,.17,GOLD,'tri',sig=1.5,it=40); o.append(place(t,(x+.05,y-.12,0)))
    return o
def clapper():
    o=[rbox(3.2,.22,1.95,.07,BLACK)]; o[0].location.z=-.55
    for z in(-.25,-.72): o.append(place(rbox(2.86,.02,.022,.004,GOLD),(0,-.118,z)))
    for x in(-.5,.5): o.append(place(rbox(.022,.02,.62,.004,GOLD),(x,-.118,-1.05)))
    h=heart(GOLD,.62,.09); o.append(place(h,(0,-.14,.08)))
    def stick(ang,z):
        q=[rbox(3.2,.24,.42,.05,BLACK)]
        for i in range(5):
            x=-1.28+.64*i; v=[(x-.24,-.128,-.205),(x+.08,-.128,-.205),(x+.24,-.128,.205),(x-.08,-.128,.205)]
            k=obj(v,[(0,1,2,3)],GOLDS if i%2==0 else CHROME,smooth=False); s_=k.modifiers.new('s','SOLIDIFY'); s_.thickness=.016; s_.offset=0; q.append(k)
        for b in q: b.location.x+=1.6
        return group(q,loc=(-1.6,0,z),rot=(0,ang,0))
    o+=[stick(0,.66),stick(-21,1.12)]
    o.append(place(lathe([(0,-.16),(.17,-.16),(.17,.16),(0,.16)],GOLD,bev=.03),(-1.45,0,.9),(90,0,0))); return o
def film_heart():
    t=np.linspace(0,2*pi,4000,endpoint=False); x=16*np.sin(t)**3; z=13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t)
    Q=np.stack([x,z],-1)/16*1.95; acc=np.r_[0,np.cumsum(np.linalg.norm(np.roll(Q,-1,0)-Q,axis=1))]; n=900
    u_=np.linspace(0,acc[-1],n,endpoint=False); Q2=np.vstack([Q,Q[:1]]); G=np.stack([np.interp(u_,acc,Q2[:,k]) for k in(0,1)],-1)
    G=ndimage.gaussian_filter1d(G,7,axis=0,mode='wrap'); W=.62; vs=np.array([-1,-.93,-.80,-.70,.70,.80,.93,1])*W; k=8
    v=[(g[0],w,g[1]+.15) for g in G for w in vs]; fb=[];fw=[]
    for i in range(n):
        for j in range(7):
            if j in(1,5) and 2<=i%10<7: continue
            q=(i*k+j,((i+1)%n)*k+j,((i+1)%n)*k+j+1,i*k+j+1); (fw if j==3 and 3<=i%60<57 else fb).append(q)
    o1=obj(v,fb,GOLD,'film'); a=o1.modifiers.new('s','SOLIDIFY'); a.thickness=.04; a.offset=0
    o2=obj(v,fw,BLACK,'frames'); a=o2.modifiers.new('s','SOLIDIFY'); a.thickness=.024; a.offset=0
    return [o1,o2]
def ball(r,m,loc,scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128,ring_count=64,radius=r); b=bpy.context.object; b.data.shade_smooth(); b.data.materials.append(m); b.location=loc; b.scale=scale; return b
def figure():
    """original designer-toy astronaut, made for this catalogue"""
    o=[ball(1.0,CHROME,(0,0,1.05),(1.08,.98,.92)),ball(.86,BLACK,(0,-.24,1.03),(1.02,.93,.78))]
    M=[]; 
    for i in range(160): a=2*pi*i/160; M.append((.80*math.cos(a),-.72-.10*math.sin(a)**2+.17*math.cos(a)**2,1.03+.60*math.sin(a)))
    o.append(curve(M,.045,GOLD,True))
    for x in(-.27,.27): o.append(ball(.105,GOLD,(x,-1.03,1.05),(.85,.25,1.25)))
    for x in(-1,1): o.append(place(lathe([(0,0),(.27,0),(.27,.16),(0,.16)],GOLD,bev=.05),(1.0*x,0,1.05),(0,90*x,0)))
    o.append(curve([(0,0,1.9),(0,0,2.32)],.03,CHROME)); o.append(ball(.11,GOLD,(0,0,2.38)))
    lo=np.array([-1.5,-.8,-2.2]);hi=np.array([1.5,.8,.6]); n=(150,80,140)
    G=np.stack(np.meshgrid(*[np.linspace(lo[i],hi[i],n[i]) for i in range(3)],indexing='ij'),-1); acc=np.zeros(n); k=.09
    for p,q,r in(((0,0,0),(0,0,-.75),.50),((-.42,0,.0),(-1.0,-.12,-.62),.19),((.42,0,.0),(1.12,-.1,.32),.19),((-.27,0,-.95),(-.31,-.02,-1.65),.23),((.27,0,-.95),(.31,-.02,-1.65),.23)):
        p,q=np.array(p),np.array(q); d=q-p; t=np.clip(((G-p)@d)/(d@d),0,1); acc+=np.exp(-(np.linalg.norm(G-(p+t[...,None]*d),axis=-1)-r)/k*2)
    o.append(march(-np.log(acc+1e-30)*k/2,lo,hi,CHROME,'body'))
    for p in((-1.05,-.13,-.70),(1.18,-.1,.38)): o.append(ball(.225,BLACK,p))
    for x in(-.31,.31): o.append(ball(.30,BLACK,(x,-.12,-1.80),(1,1.35,.68)))
    h=heart(GOLD,.46,.07); o.append(place(h,(0,-.50,-.22))); return o
milk=False; dist=9; tgt=(0,0,0); lens_mm=70; cam=(0,-1,.12)
if what=='heart':
    group([heart()],rot=(6,0,-22),s=1.1); ring(2.05,.035,CHROME,(66,-24,0)); ring(2.2,.014,SATIN,(62,-30,0))
elif what=='lens': group(lens(),rot=(68,0,-34),s=1.15); milk=True
elif what=='film': group(film(),rot=(6,0,0),s=.9); dist=10
elif what=='glyph': group([glyph()],rot=(4,0,-26),s=1.08); milk=True
elif what=='bottle':
    b=group(bottle(),loc=(0,0,.0),rot=(0,0,-20)); p=pedestal(); tgt=(0,0,.15); cam=(0,-1,.2); dist=10.4
elif what=='network': group(network(),rot=(6,0,-16),s=.86); milk=True
elif what=='bag': group(bag(),rot=(5,0,-24),loc=(0,0,-.3),s=1.02)
elif what=='combo':
    group(film(),loc=(0,2.2,.3),rot=(4,0,0),s=1.0)
    group(lens(),loc=(-2.75,-.1,.1),rot=(66,0,-30),s=.80); group([heart()],loc=(-.85,-1.3,-.25),rot=(6,0,-18),s=.62)
    group(bag(),loc=(1.05,-.9,-.15),rot=(4,0,-20),s=.72); group([glyph()],loc=(3.0,-.2,.2),rot=(4,0,-24),s=.78)
    dist=11.5
elif what=='tenge': group([tenge()],rot=(4,0,-24),s=1.0)
elif what=='question': group([glyph('?',w=2.0,font=os.environ.get('ART_FONT_LATIN',HERE+'/glyph_latin.ttf'))],rot=(4,0,-24),s=1.05)
elif what=='play': group(play(),rot=(4,0,-14))
elif what=='bubble': group(bubble(),rot=(4,0,-20))
elif what=='plane': group(plane(),rot=(8,0,-6),s=1.05)
elif what=='gift': group(gift(),rot=(0,0,-32),loc=(0,0,-.35),s=.92); cam=(0,-1,.42)
elif what=='bottle_solo': group(bottle(),loc=(0,0,-.4),rot=(0,0,-20),s=1.25); cam=(0,-1,.2)
elif what=='heart_solo': group([heart()],rot=(6,0,-22),s=1.1)
elif what=='network_solo': group(network()[:1],rot=(6,0,-16),s=.86)
if what=='g_cover':
    group([heart()],rot=(6,0,-22),s=1.1); ring(2.05,.035,GOLD,(66,-24,0)); ring(2.2,.014,GOLDS,(62,-30,0))
elif what=='g_camera': group(camera(),rot=(0,0,30),loc=(.1,0,.1),s=.92); cam=(0,-1,.12); dist=10.5
elif what=='g_bunny': group(bunny(),rot=(0,0,-14),loc=(0,0,-.05),s=.88); cam=(0,-1,.08); dist=10.5
elif what=='g_series': group(series(),rot=(0,0,-10),loc=(-.35,0,0),s=.86); cam=(0,-1,.10); dist=11
elif what=='g_clapper': group(clapper(),rot=(4,0,-24),loc=(.05,0,-.35),s=.96); dist=10
elif what=='g_love': group(film_heart(),rot=(10,0,-30),s=1.0)
elif what=='g_figure': group(figure(),rot=(0,0,-20),loc=(0,0,-.12),s=.86); dist=9.5
elif what=='g_bottle': group(bottle(),rot=(0,0,-20)); pedestal(); r=ring(1.85,.045,GOLD,(90,0,0)); r.location=(0,.55,.45); tgt=(0,0,.15); cam=(0,-1,.2); dist=10.4
if os.environ.get('DARK'): milk=False
# studio: painted HDR environment, soft-edged boxes over a gradient sweep
W_,H_=1024,512
u,v_=np.meshgrid((np.arange(W_)+.5)/W_,(np.arange(H_)+.5)/H_); th=(u-.5)*2*pi; ph=(v_-.5)*pi
D=np.stack([-np.cos(th)*np.cos(ph),np.sin(th)*np.cos(ph),np.sin(ph)],-1)
def box(d,wx,wz,e,soft_=.10,ramp=0):
    d=np.array(d,float); d/=np.linalg.norm(d); up=np.array([0,0,1.]) if abs(d[2])<.95 else np.array([0,1.,0]); r_=np.cross(d,up); r_/=np.linalg.norm(r_); up=np.cross(r_,d)
    f=D@d; X=np.arctan2(D@r_,f); Z=np.arctan2(D@up,np.hypot(f,D@r_)); g=lambda q,w: 1/(1+np.exp((np.abs(q)-w)/(soft_*.25)))
    return e*g(X,wx)*g(Z,wz)*np.clip(1+ramp*X/wx,0,2)*(f>0)
z=D[...,2]
if milk:
    E=.20+1.15*np.clip(z,0,1)**.8+.45*np.exp(-((z+.25)/.13)**2)-.17*np.exp(-((z-.02)/.10)**2)
    E+=box((-1,-.75,.45),.30,.8,5,.25,.6)+box((1.2,-.5,.35),.16,.9,5,.2)+box((0,-.3,1),.9,.3,4,.3)+box((.25,-1,.55),.10,.35,3,.12)
    for d,wx in(((-.35,-1,.1),.16),((.75,-1,0),.18),((0,1,.1),.5)): E*=1-box(d,wx,1.2,.93,.25)
else:
    E=.012+.10*np.clip(z,0,1)**1.5+.16*np.exp(-((z+.42)/.10)**2)
    E+=box((-1,-.7,.35),.30,.75,7,.35,.8)+box((1.25,-.45,.3),.14,.9,8,.15)+box((0,-.25,1),.85,.22,6,.35)+box((.35,-1,.62),.05,.30,3,.1)+box((-.2,-1,-.75),.6,.07,1.6,.2)
    E+=box((-1,.8,.1),.10,1.0,9,.2)+box((1,1,.2),.12,1.0,9,.2)
E=np.clip(E,0,None)
im=bpy.data.images.new('env',W_,H_,float_buffer=True); im.colorspace_settings.name='Linear Rec.709'
im.pixels.foreach_set(np.dstack([E,E,E,np.ones_like(E)]).astype(np.float32).ravel()); im.update()
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree
bg=next(n for n in nt.nodes if n.type=='BACKGROUND'); te=nt.nodes.new('ShaderNodeTexEnvironment'); te.image=im; nt.links.new(te.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=1
c=bpy.data.cameras.new('c'); c.lens=lens_mm; co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co
co.location=Vector(tgt)+Vector(cam).normalized()*dist; co.rotation_euler=(Vector(tgt)-co.location).to_track_quat('-Z','Y').to_euler()
if what in('film','combo'): c.sensor_width=36; asp=(1.0,.5)
else: asp=(1,1)
if what=='film': c.lens=50
if what=='combo': c.lens=46
r=sc.render; r.engine='CYCLES'; r.resolution_x=int(px*asp[0]); r.resolution_y=int(px*asp[1]); r.film_transparent=True
r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGBA'; r.filepath=os.path.abspath(out)
sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.cycles.denoiser='OPENIMAGEDENOISE'; sc.cycles.max_bounces=10; sc.cycles.film_transparent_glass=False
r.threads_mode='FIXED'; r.threads=int(os.environ.get('T','1'))
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - High Contrast' if not milk else 'AgX - Medium High Contrast'
bpy.ops.render.render(write_still=True)
