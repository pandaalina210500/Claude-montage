import cv2,numpy as np,json,sys,subprocess,math
from PIL import features,Image,ImageDraw,ImageFont,ImageFilter
cv2.setNumThreads(1)
W,H,FPS,DUR=1080,1920,30,20.0
S={k:np.load(f'work/s{k}.npy',mmap_mode='r') for k in range(1,6)}
PH=np.float32(json.load(open('work/phone.json')));HF=np.float32(json.load(open('work/hero.json')))
F='fonts/package/'
SB=F+'700Bold/CormorantGaramond_700Bold.ttf';SBI=F+'700Bold_Italic/CormorantGaramond_700Bold_Italic.ttf';SM=F+'600SemiBold/CormorantGaramond_600SemiBold.ttf'
M6='fonts/MS600.ttf';M5='fonts/MS500.ttf'
CREAM=(250,243,230);GOLD='gold'
cl=lambda x,a=0.,b=1.:max(a,min(b,x))
def prog(t,a,b):return cl((t-a)/(b-a))
eo=lambda x:1-(1-x)**3
eo5=lambda x:1-(1-x)**5
eio=lambda x:x*x*x*(x*(6*x-15)+10)
def back(x,s=1.2):x-=1;return x*x*((s+1)*x+s)+1
# ---------- footage with optical-flow in-betweens
_fc={}
def grab(k,ts):
    x=cl(ts*24,0,len(S[k])-1.001);i=int(x);a=x-i;f0=S[k][i]
    if a<.04:return np.array(f0)
    f1=S[k][i+1]
    if a>.96:return np.array(f1)
    if (k,i) not in _fc:
        _fc.clear();g=lambda f:cv2.resize(cv2.cvtColor(np.array(f),cv2.COLOR_BGR2GRAY),(W//2,H//2),interpolation=cv2.INTER_AREA)
        d=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM);A,B=g(f0),g(f1)
        _fc[(k,i)]=[cv2.resize(d.calc(p,q,None),(W,H))*2 for p,q in((A,B),(B,A))]
    fw,bw=_fc[(k,i)];yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    r=lambda f,fl,s:cv2.remap(np.array(f),xx-fl[...,0]*s,yy-fl[...,1]*s,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(r(f0,fw,a),1-a,r(f1,bw,1-a),a,0)
def cam(f,z=1.,c=(540,960),to=None,inter=cv2.INTER_CUBIC):
    to=to or c
    if abs(z-1)<1e-4 and to==c:return f,np.float32([[1,0,0],[0,1,0]])
    M=np.float32([[z,0,to[0]-c[0]*z],[0,z,to[1]-c[1]*z]])
    M[0,2]=cl(M[0,2],W-W*z,0) if z>=1 else M[0,2];M[1,2]=cl(M[1,2],H-H*z,0) if z>=1 else M[1,2]
    return cv2.warpAffine(f,M,(W,H),flags=inter,borderMode=cv2.BORDER_REFLECT),M
def zblur(f,amt,c=(540,960),n=9):
    if amt<.004:return f
    s=cv2.resize(f,(W//2,H//2),interpolation=cv2.INTER_AREA);o=np.zeros(s.shape,np.float32);cx,cy=c[0]/2,c[1]/2
    for j in range(n):
        z=1+amt*j/(n-1);o+=cv2.warpAffine(s,np.float32([[z,0,cx-cx*z],[0,z,cy-cy*z]]),(W//2,H//2),borderMode=cv2.BORDER_REFLECT)
    return cv2.resize((o/n).astype(np.uint8),(W,H),interpolation=cv2.INTER_CUBIC)
def grade(f,warm=0.,sat=1.):
    x=f.astype(np.float32)/255
    l=(x@np.float32([.114,.587,.299]))[...,None]
    x=l+(x-l)*sat
    x=x+.10*(x*x*(3-2*x)-x)                           # soft contrast
    hi=np.clip((l-.45)/.55,0,1);lo=np.clip(1-l/.35,0,1)
    x+=hi*np.float32([-.022-warm,.002,.016+warm])+lo*np.float32([.006,-.002,.004])  # champagne lights
    b=cv2.GaussianBlur(cv2.resize(np.clip(x-.62,0,1),(270,480),interpolation=cv2.INTER_AREA),(0,0),9)
    x+=.30*cv2.resize(b,(W,H))                         # cinematic glow
    return x
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
VIG=(1-.30*np.clip((((xx-540)/760)**2+((yy-960)/1250)**2)-.35,0,1))[...,None]
SCR=(np.clip((yy-1010)/330,0,1)**1.3)[...,None]
# ---------- light: particles, bokeh, leak
rng=np.random.default_rng(21)
def sprite(r,soft):
    n=int(r*3)*2+1;y,x=np.mgrid[0:n,0:n]-n//2;d=np.hypot(x,y)
    return (np.exp(-(d/r)**2*2) if soft else np.clip((r-d)/2.5,0,1)*(.55+.45*(d/r)**3)).astype(np.float32)
PT=[dict(x=rng.uniform(0,W),y=rng.uniform(0,H),r=rng.choice([2.2,3,4,6]),v=rng.uniform(14,46),p=rng.uniform(0,6.3),w=rng.uniform(1.5,4)) for _ in range(90)]
BK=[dict(x=rng.uniform(0,W),y=rng.uniform(0,H),r=rng.uniform(22,62),v=rng.uniform(6,18),p=rng.uniform(0,6.3),w=rng.uniform(.5,1.2)) for _ in range(20)]
SP={r:sprite(r,True) for r in (2.2,3,4,6)};SB_=[sprite(b['r'],False) for b in BK]
GC=np.float32([.52,.78,1.0])
def add(x,s,cx,cy,a):
    n=s.shape[0];x0,y0=int(cx)-n//2,int(cy)-n//2;X0,Y0,X1,Y1=max(0,x0),max(0,y0),min(W,x0+n),min(H,y0+n)
    if X1>X0 and Y1>Y0:x[Y0:Y1,X0:X1]+=s[Y0-y0:Y1-y0,X0-x0:X1-x0,None]*GC*a
def particles(x,t,a,bk=0.):
    for p in PT:
        add(x,SP[p['r']],(p['x']+18*math.sin(t*.7+p['p']))%W,(p['y']-p['v']*t)%H,a*(.45+.55*math.sin(p['w']*t+p['p'])**2))
    if bk>0:
        for b,s in zip(BK,SB_):add(x,s,b['x']+12*math.sin(t*.4+b['p']),(b['y']-b['v']*t)%(H+120)-60,bk*(.5+.5*math.sin(b['w']*t+b['p'])))
def leak(x,p,a,left=True):
    cx=-200+1500*p if left else 1280-1500*p
    d=np.exp(-(((xx-cx-.25*(yy-960))/330)**2))*np.exp(-((yy-700)/1100)**2)
    x+=(d[...,None]*np.float32([.18,.52,1.0])+np.exp(-((xx-cx-520)/420)**2)[...,None]*np.float32([.32,.10,.20])*.5)*a
# ---------- typography
def goldgrad(w,h):
    y=np.linspace(0,1,h)[:,None]*.75+np.linspace(0,1,w)[None]*.25
    st=[(0,(255,240,205)),(.42,(236,205,148)),(.6,(206,166,104)),(1,(246,222,172))]
    return np.stack([np.interp(y,[s[0] for s in st],[s[1][c] for s in st]) for c in range(3)],-1)
class T:
    """one text element: rendered once, animated at draw time"""
    def __init__(s,txt,font,size,col,x,y,t0,t1=99,track=0,anchor='l',mode='up',dur=.42,glow=0,out=.25):
        f=ImageFont.truetype(font,size);pad=46
        ws=[f.getlength(c)+track for c in txt] if track else None
        w=int(sum(ws) if track else f.getbbox(txt)[2])+pad*2;asc,desc=f.getmetrics();h=asc+desc+pad*2
        m=Image.new('L',(w,h));d=ImageDraw.Draw(m)
        if track:
            cx=pad
            for c,cw in zip(txt,ws):d.text((cx,pad),c,255,font=f);cx+=cw
        else:d.text((pad,pad),txt,255,font=f,features=['lnum'] if features.check('raqm') and font==SBI and txt[0].isdigit() else None)
        A=np.array(m,np.float32)/255;C=goldgrad(w,h) if col=='gold' else np.ones((h,w,3))*col
        sh=np.array(m.filter(ImageFilter.GaussianBlur(14)),np.float32)/255
        s.c=(C[...,::-1]/255).astype(np.float32);s.a=A;s.sh=np.clip(sh*1.25,0,.8);s.gl=glow
        s.x=x-pad-(w-2*pad)*{'l':0,'c':.5,'r':1}[anchor];s.y=y-pad-asc;s.t0,s.t1,s.dur,s.mode,s.out=t0,t1,dur,mode,out;s.w,s.h=w,h
    def draw(s,x,t):
        if t<s.t0 or t>s.t1:return
        p=eo5(prog(t,s.t0,s.t0+s.dur));q=1-prog(t,s.t1-s.out,s.t1);op=cl(p*1.15)*q
        dy=(1-p)*54 if s.mode=='up' else 0;sc=1+(1-p)*(.35 if s.mode=='pop' else 0)
        a,c,sh=s.a,s.c,s.sh
        if s.mode=='wipe':
            r=np.clip((prog(t,s.t0,s.t0+s.dur)*1.25*s.w-np.arange(s.w))/(.22*s.w),0,1)[None].astype(np.float32);a=a*r;sh=sh*r;op=q
        X,Y=s.x,s.y+dy
        M=np.float32([[sc,0,(X-int(X))+s.w/2*(1-sc)+60],[0,sc,(Y-math.floor(Y))+s.h/2*(1-sc)+60]]);sz=(s.w+120,s.h+120)
        a=cv2.warpAffine(a,M,sz);sh=cv2.warpAffine(sh,M,sz);c=cv2.warpAffine(c,M,sz,borderMode=cv2.BORDER_REPLICATE)
        k=(1-p)*7
        if k>.6 and s.mode!='wipe':a=cv2.GaussianBlur(a,(1,0) if 0 else (0,0),sigmaX=.4,sigmaY=k)
        x0,y0=int(X)-60,math.floor(Y)-60;X0,Y0,X1,Y1=max(0,x0),max(0,y0),min(W,x0+sz[0]),min(H,y0+sz[1])
        if X1<=X0 or Y1<=Y0:return
        sl=np.s_[Y0-y0:Y1-y0,X0-x0:X1-x0];R=x[Y0:Y1,X0:X1]
        R*=1-(sh[sl]*op*.75)[...,None];al=(a[sl]*op)[...,None];R*=1-al;R+=c[sl]*al
        if s.gl:R+=cv2.GaussianBlur(a[sl],(0,0),16)[...,None]*GC*(s.gl*op)
def line(x,t,x0,x1,y,t0,t1,th=3,a=.95):
    p=eio(prog(t,t0,t0+.55));q=1-prog(t,t1-.25,t1)
    if p<=0 or q<=0:return
    e=int(x0+(x1-x0)*p);g=np.linspace(.75,1,max(1,e-x0))[None,:,None]
    x[y:y+th,x0:e]=x[y:y+th,x0:e]*(1-a*q)+g*np.float32([.58,.80,.93])*a*q
def heart_mask(sz):
    n=sz*4;t=np.linspace(0,2*np.pi,400);X=16*np.sin(t)**3;Y=13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t)
    P=[(n/2+a*n/38,n/2-(b+2)*n/38) for a,b in zip(X,Y)];im=Image.new('L',(n,n));ImageDraw.Draw(im).polygon(P,255);im=im.resize((sz,sz),Image.LANCZOS)
    m=np.array(im,np.float32)/255;er=cv2.erode(m,cv2.getStructuringElement(2,(7,7)));return m,er
HM,HE=heart_mask(96)
def heart(x,cx,cy,op,sc=1.):
    n=int(96*sc);m=cv2.resize(HM,(n,n));e=cv2.resize(HE,(n,n));y0,x0=int(cy-n/2),int(cx-n/2);R=x[y0:y0+n,x0:x0+n]
    m_=(m*op)[...,None];g=(goldgrad(n,n)[...,::-1]/255).astype(np.float32);R[:]=R*(1-m_)+(g*(1-e[...,None])+np.float32([.03,.02,.02])*e[...,None])*m_
# ---------- cards
def load(p):return cv2.imread(p)
M_='pf/ppt/ppt/media/'
IM={'snow':load('pf/kz03.jpg'),'tree':load(M_+'image1.jpg'),'coffee':load(M_+'image3.jpg'),'men':load(M_+'image25.jpg'),'love':load(M_+'image13.jpg'),'spark':load(M_+'image28.jpg'),'fur':load(M_+'image26.jpg')}
def crop(im,ar,cy=.5,cx=.5):
    h,w=im.shape[:2]
    if w/h>ar:nw=int(h*ar);x=int((w-nw)*cx);return im[:,x:x+nw]
    nh=int(w/ar);y=int((h-nh)*cy);return im[y:y+nh]
def finish(im,w,h,rad=26,b=7):
    k=2;im=cv2.resize(im,(w,h),interpolation=cv2.INTER_AREA if im.shape[1]>w else cv2.INTER_LANCZOS4)
    def rr(x0,y0,x1,y1,r):
        m=Image.new('L',(w*k,h*k));ImageDraw.Draw(m).rounded_rectangle((x0*k,y0*k,x1*k-1,y1*k-1),r*k,255);return np.array(m.resize((w,h),Image.LANCZOS),np.float32)/255
    o=rr(0,0,w,h,rad);i=rr(b,b,w-b,h-b,rad-b+2)[...,None];g=goldgrad(w,h)[...,::-1]
    return (im*i+g*(1-i)).astype(np.float32)/255,o
def quad_draw(x,im,al,q,op=1.,shadow=True,extra=None):
    h,w=im.shape[:2];Mx=cv2.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]),np.float32(q))
    q=np.float32(q);x0,y0=np.floor(q.min(0)).astype(int)-90;x1,y1=np.ceil(q.max(0)).astype(int)+110
    X0,Y0,X1,Y1=max(0,x0),max(0,y0),min(W,x1),min(H,y1)
    if X1<=X0 or Y1<=Y0:return
    T_=np.float32([[1,0,-X0],[0,1,-Y0],[0,0,1]])@Mx;sz=(int(X1-X0),int(Y1-Y0))
    sc=np.linalg.norm(q[1]-q[0])/w
    if sc<.6:
        f=max(.05,sc*1.15);im=cv2.resize(im,None,fx=f,fy=f,interpolation=cv2.INTER_AREA);al=cv2.resize(al,(im.shape[1],im.shape[0]),interpolation=cv2.INTER_AREA)
        T_=T_@np.float32([[w/im.shape[1],0,0],[0,h/im.shape[0],0],[0,0,1]])
    c=cv2.warpPerspective(im,T_,sz,flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE);a=cv2.warpPerspective(al,T_,sz)*op
    R=x[Y0:Y1,X0:X1]
    if shadow:
        s=cv2.GaussianBlur(cv2.warpAffine(a,np.float32([[1,0,0],[0,1,26]]),sz),(0,0),24);R*=1-(s*.62)[...,None]
    R*=1-a[...,None];R+=c*a[...,None]
def q3d(cx,cy,w,h,rz=0,ry=0,rx=0,z=0):
    f=1700;P=np.array([[-w/2,-h/2,0],[w/2,-h/2,0],[w/2,h/2,0],[-w/2,h/2,0]]);a,b,c=[math.radians(v) for v in (rx,ry,rz)]
    Rx=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]]);Ry=np.array([[math.cos(b),0,math.sin(b)],[0,1,0],[-math.sin(b),0,math.cos(b)]]);Rz=np.array([[math.cos(c),-math.sin(c),0],[math.sin(c),math.cos(c),0],[0,0,1]])
    P=P@(Rx@Ry@Rz).T;s=f/(f+P[:,2]+z);return np.float32(np.stack([540+(P[:,0]+cx-540)*s,700+(P[:,1]+cy-700)*s],1))
CW,CH=640,800
GAL=[('coffee',.35,.6,(-120,60),-9,(-1,.2)),('men',.4,.5,(125,-40),7,(1,-.1)),('love',.3,.5,(-95,-70),-5,(-.9,-.6)),('spark',.3,.5,(100,75),6,(1,.7)),('fur',.05,.5,(-55,20),-3,(-.4,1)),('tree',.05,.5,(0,0),0,(0,1.1))]
CARD=[finish(crop(IM[n],CW/CH,cy,cx),CW,CH) for n,cy,cx,*_ in GAL]
G0,GS=8.42,.40                                         # first card, spacing
bg_=cv2.GaussianBlur(cv2.resize(np.array(S[3][150]),(270,480)),(0,0),16);BG=cv2.resize(bg_,(W,H)).astype(np.float32)/255*.42
BG*=np.clip(1.25-np.hypot((xx-540)/900,(yy-680)/1150),.3,1)[...,None]
def gallery(t):
    x=BG.copy();x+=(np.exp(-(((xx-540)/520)**2+((yy-660)/560)**2))[...,None]*np.float32([.20,.08,.14]))*.8
    particles(x,t+3,.55,.10);z=1+.05*prog(t,G0,12)
    for i,(n,_,_,off,rz,d) in enumerate(GAL):
        a=G0+i*GS;p=prog(t,a,a+.52)
        if p<=0 or (i==5 and t>=T4):continue
        e=eo5(p);deep=min(5,max(0,(t-a)/GS));back_=min(1.,max(0.,deep-.6))
        cx=540+off[0]+d[0]*900*(1-e);cy=650+off[1]*.8+d[1]*1000*(1-e)-10*math.sin(t*1.1+i)
        s=z*(1.0-.05*back_)*(1.05 if i==5 else 1)
        q=q3d(cx,cy,CW*s,CH*s,rz*(1+1.6*(1-e)),(1-e)*46*(-d[0] or .3)+5*math.sin(t*.9+i),(1-e)*-22,z=40*back_)
        dim=1-.16*back_
        im,al=CARD[i];quad_draw(x,im*dim,al,q)
    return x
# phone screen content
PW,PHH=420,924
def scr(n,cy=.1,cx=.5):return cv2.resize(crop(IM[n],PW/PHH,cy,cx),(PW,PHH),interpolation=cv2.INTER_AREA)
SCRS=[scr('tree'),scr('fur',cx=.45),scr('coffee',cx=.62),scr('men',cx=.45),scr('spark',cx=.45)]
_m=Image.new('L',(PW*2,PHH*2));ImageDraw.Draw(_m).rounded_rectangle((4,4,PW*2-5,PHH*2-5),104,255);PM=np.array(_m.resize((PW,PHH),Image.LANCZOS),np.float32)/255
def phone_screen(t):
    s=[12.95,13.65,14.35,15.05];k=sum(eio(prog(t,a,a+.34)) for a in s);i=int(min(k,len(SCRS)-1));fr=k-i
    c=SCRS[i].copy()
    if fr>0 and i+1<len(SCRS):
        o=int(fr*PW)
        if o:c=np.hstack([SCRS[i][:,o:],SCRS[i+1][:,:o]])
    c=c.astype(np.float32)/255
    cv2.rectangle(c,(150,30),(270,58),(.02,.02,.02),-1,cv2.LINE_AA);cv2.circle(c,(150,44),14,(.02,.02,.02),-1,cv2.LINE_AA);cv2.circle(c,(270,44),14,(.02,.02,.02),-1,cv2.LINE_AA)
    return c
def s4time(t):return .10+(t-T4)*.88
def lerpq(a,i):
    x=cl(i,0,len(a)-1.001);k=int(x);return a[k]*(1-(x-k))+a[k+1]*(x-k)
# ---------- shots. cut points:
T2,T3,T4,T5=2.20,6.90,11.95,15.92
def shot1(t):
    ts=.02+t*.82;f,M=cam(grab(1,ts),1+.03*t,(540,560));x=grade(f)
    p=prog(t,.22,.80)
    if p<1:                                            # hero work -> lands in the floating frame
        q1=cv2.transform(lerpq(HF,ts*24)[None],M)[0];s=1920/1350;q0=np.float32([[0,0],[1080*s,0],[1080*s,1920],[0,1920]])-np.float32([18,0])
        z=1+.05*eo(prog(t,0,.3));q0=(q0-[540,700])*z+[540,700];e=eio(p);e=e if p>0 else 0
        im=grade_small(IM['snow']);k=.6*math.sin(math.pi*e)
        # interpolate in scale-space so the pull-back feels like a camera move
        w0,w1=1536*z,np.linalg.norm(q1[1]-q1[0]);w=math.exp(math.log(w0)*(1-e)+math.log(w1)*e);u=(w0-w)/(w0-w1);q=q0*(1-u)+q1*u
        op=1-prog(p,.93,1);quad_draw(x,im,np.ones(im.shape[:2],np.float32),q,op,shadow=u>.3)
    particles(x,t,.5*prog(t,.5,1.1),.05*prog(t,.6,1.2));return x
def grade_small(im):return np.clip(im.astype(np.float32)/255*np.float32([.98,1,1.01]),0,1)
def shot2(t):
    a,b,c=(2.05,1.25),(4.35,3.12),(7.1,6.85)           # speed ramp: hologram lights up on "фото"
    u=t;v1=(b[1]-a[1])/(b[0]-a[0]);v2=(c[1]-b[1])/(c[0]-b[0]);k=eio(prog(u,4.0,4.7))
    ts=(a[1]+v1*(u-a[0]))*(1-k)+(b[1]+v2*(u-b[0]))*k
    z=1.02+.05*prog(t,2.05,6.6);f,_=cam(grab(2,ts),z,(560,420));x=grade(f)
    particles(x,t+9,.35*prog(t,4.2,5));return x
def shot3(t):
    ts=5.0+(t-6.75)*1.12;e=prog(t,8.0,8.62)**2.4
    f=grab(3,ts);z=1.15+.03*prog(t,6.75,8.1);c=(560,1130);z2=z*(1+2.1*e)
    f,_=cam(f,z2,(c[0]+60*(1-e),1000),to=(540,820+0*e))
    x=grade(zblur(f,.22*e,(540,820)),-.004,.97);return x
def shot4(t):
    ts=s4time(t);z=1.03+.13*eio(prog(t,T4,15.9));f,M=cam(grab(4,ts),z,(470,520));x=grade(f,-.004,.97)
    q=lerpq(PH,ts*24);c=q.mean(0);q=(q-c)*[1.0,1.0]+c;q1=cv2.transform(np.float32(q)[None],M)[0]
    c=phone_screen(t);g=phone_glare(t);c=c*.97+g;quad_draw(x,c,PM,q1,1,shadow=False)
    p=prog(t,T4,T4+.50)
    if p<1:                                            # last gallery card flies into the phone (match cut)
        e=eio(p);z=1.05*(1+.05);q0=q3d(540,650,CW*z,CH*z,0,5*math.sin(t*.9+5));u=e;q=q0*(1-u)+q1*u
        ar=(CW/CH)*(1-u)+(PW/PHH)*u;im=crop(IM['tree'],ar,.05*(1-u)+.1*u);h=900;im,al=finish(im,int(h*ar),h,int(26+30*u),max(1,int(8*(1-u))+1))
        quad_draw(x,im,al,q,1-prog(p,.9,1),shadow=u<.9)
    particles(x,t+5,.28);return x
def phone_glare(t):
    X=np.linspace(0,1,PW)[None]+np.linspace(0,.45,PHH)[:,None];return (.10*np.exp(-((X-((t*.35)%2.2-.3))/.12)**2))[...,None].astype(np.float32)
def shot5(t):
    ts=.05+(t-15.7)*.92;z=1.10-.07*eo(prog(t,15.75,18.2));f,_=cam(grab(5,ts),z,(540,1000));x=grade(f,0,1.02)
    x*=1.04;particles(x,t+2,.6,.06*prog(t,16,17));return x
def under(f,t,k):
    return f
# ---------- text timeline (synced to word timestamps of the voice)
O1,O2,O3,O4,O5,O6=.12,.15,.65,2.25,2.72,2.87
TX=[]
def tt(*a,**k):TX.append(T(*a,**k))
tt('AI арқылы',SB,118,CREAM,540,1100,-.12,2.32,anchor='c',dur=.3,out=.2)
tt('табыс',SBI,262,GOLD,540,1296,.70+O1-.12,2.32,anchor='c',mode='pop',dur=.34,glow=.30,out=.2)
tt('тапқың келе ме?',SB,112,CREAM,540,1416,1.0+O1-.1,2.32,anchor='c',dur=.34,out=.2)
def step(n,l1,l2,g,t0,t1,x2=250):
    tt(n,SBI,300,GOLD,78,1420,t0,t1,mode='pop',dur=.45,glow=.22)
    tt(l1,SB,112,GOLD if g==1 else CREAM,x2,1310,t0+.18,t1,dur=.45)
    tt(l2,SB,112,GOLD if g==2 else CREAM,x2,1416,t0+.32,t1,dur=.45)
step('1.','Бір қызметті','таңда',1,2.55,6.95)
import PIL
f36=ImageFont.truetype(M6,38);cx=84
for w,ts in (('Фотосессия',4.224),('•',4.60),('Видео',4.688),('•',5.30),('Дизайн',5.40)):
    tt(w,M6,38,GOLD if w=='•' else CREAM,cx,1524,ts+O2-.08,6.95,dur=.34);cx+=f36.getlength(w+' ')+8
step('2.','Портфолио','жаса',1,7.12,11.98,x2=276)
tt('Жұмысыңды көрсет.',M6,36,CREAM,84,1522,8.75,11.98,mode='wipe',dur=.5)
tt('Сенім қалыптастыр.',M6,36,GOLD,84+ImageFont.truetype(M6,36).getlength('Жұмысыңды көрсет. '),1522,9.55,11.98,mode='wipe',dur=.5)
step('3.','Клиентке','ұсын',1,12.42,15.98,x2=280)
tt('Қызметіңді таныстыр.',M6,34,CREAM,84,1522,13.45,15.98,mode='wipe',dur=.5)
tt('Тапсырыс қабылда.',M6,34,GOLD,84+ImageFont.truetype(M6,34).getlength('Қызметіңді таныстыр. '),1522,14.2,15.98,mode='wipe',dur=.5)
LG='ALINA AI LAB';fl=ImageFont.truetype(SM,98);trk=9;lw=sum(fl.getlength(c)+trk for c in LG);lx=540-(lw+112)/2;cx=lx
for i,c in enumerate(LG):
    if c!=' ':tt(c,SM,98,CREAM if not 6<=i<=7 else GOLD,cx,390,16.22+i*.045,mode='up',dur=.5,glow=.14)
    cx+=fl.getlength(c)+trk
HX=cx+62
tt('Келесі видеода',SB,92,CREAM,540,1180,13.40+O5+.02,anchor='c',dur=.42)
tt('шығынды есептейміз.',SBI,92,GOLD,540,1282,14.36+O5-.1,anchor='c',dur=.42,glow=.15)
tt('@kenesbaialina_2121',M6,38,CREAM,540,1512,18.95,anchor='c',dur=.4)
PB=T('Жазылып қой!',M6,50,(28,20,16),540,1396,15.84+O6-.12,anchor='c',mode='none',dur=.3);PB.sh*=0
def button(x,t):
    t0=15.84+O6-.12;p=prog(t,t0,t0+.42)
    if p<=0:return
    s=max(.05,back(p,1.6))*(1+.022*math.sin(max(0,t-t0-.4)*7)*(t>t0+.4));w,h=int(500*s),int(112*s)
    if w<20 or h<20:return
    m=Image.new('L',(w*2,h*2));ImageDraw.Draw(m).rounded_rectangle((0,0,w*2-1,h*2-1),h,255);m=np.array(m.resize((w,h),Image.LANCZOS),np.float32)/255
    g=(goldgrad(w,h)[...,::-1]/255).astype(np.float32);sh=(t-t0)*900-200;g+=(.30*np.exp(-(((np.arange(w)-sh)/42)**2)))[None,:,None]
    x0,y0=540-w//2,1378-h//2;pad=60;R=x[y0-pad:y0+h+pad,x0-pad:x0+w+pad];mm=np.pad(m,pad);R+=cv2.GaussianBlur(mm,(0,0),22)[...,None]*GC*.22*cl(p*2)
    R=x[y0:y0+h,x0:x0+w];a=(m*cl(p*2))[...,None];R*=1-a;R+=g*a
def compose(t):
    # base picture + transitions
    if t<T2-.15:x=shot1(t)
    elif t<T2+.15:                                      # whip pan
        p=prog(t,T2-.15,T2+.15);e=eio(p);A,B=shot1(t),shot2(t);s=int(e*W);x=np.empty_like(A)
        x[:,:W-s]=A[:,s:];
        if s:x[:,W-s:]=B[:,:s]
        v=int(W*1.9*math.sin(math.pi*p)/4.5)+1
        if v>3:x=cv2.blur(cv2.copyMakeBorder(x,0,0,v,v,cv2.BORDER_REFLECT),(v,1))[:,v:-v]
    elif t<T3-.17:x=shot2(t)
    elif t<T3+.17:                                      # seamless zoom-through + light leak
        p=prog(t,T3-.17,T3+.17)
        if p<.5:
            e=(p*2)**2;f=shot2(t);u=np.uint8(np.clip(f,0,1)*255);u,_=cam(u,1+.9*e,(420,1010));x=zblur(u,.30*e,(420,1010)).astype(np.float32)/255
        else:
            e=(1-(p-.5)*2)**2;u=np.uint8(np.clip(shot3(t),0,1)*255);u,_=cam(u,1+.55*e,(540,900));x=zblur(u,.26*e,(540,900)).astype(np.float32)/255
        leak(x,p,.75*math.sin(math.pi*p))
    elif t<8.44:x=shot3(t)
    elif t<8.62:
        p=prog(t,8.44,8.62);x=shot3(t)*(1-p)+gallery(t)*p;x+=.22*math.sin(math.pi*p)*np.float32([.7,.88,1])
    elif t<T4:x=gallery(t)
    elif t<T4+.32:
        p=eio(prog(t,T4,T4+.32));A=gallery(t);
        # keep the flying card on top of the crossfade
        full=shot4(t);x=A*(1-p)+full*p
        q=prog(t,T4,T4+.50);e=eio(q);z=1.05*1.05;ts=s4time(t);zz=1.03+.13*eio(prog(t,T4,15.9));_,M=cam(np.zeros((H,W,3),np.uint8),zz,(470,520))
        q1=cv2.transform(np.float32(lerpq(PH,ts*24))[None],M)[0];q0=q3d(540,650,CW*z,CH*z,0,5*math.sin(t*.9+5));Q=q0*(1-e)+q1*e
        ar=(CW/CH)*(1-e)+(PW/PHH)*e;im=crop(IM['tree'],ar,.05*(1-e)+.1*e);im,al=finish(im,int(900*ar),900,int(26+30*e),max(1,int(8*(1-e))+1));quad_draw(x,im,al,Q,1,shadow=e<.9)
    elif t<T5-.17:x=shot4(t)
    elif t<T5+.17:                                      # light-leak zoom
        p=prog(t,T5-.17,T5+.17);A=shot4(t) if p<.6 else None;B=shot5(t) if p>.4 else None
        e=math.sin(math.pi*p);k=eio(cl((p-.4)/.2));x=(A*(1-k) if A is not None else 0)+(B*k if B is not None else 0)
        u=np.uint8(np.clip(x,0,1)*255);x=zblur(u,.20*e,(540,800)).astype(np.float32)/255;leak(x,p,.45*e,False)
    else:x=shot5(t)
    x*=VIG
    dk=.70 if t<T5 else .66
    x*=1-SCR*dk*(prog(t,.45,.9) if t<1 else 1) if t>.0 else 1
    if t<.9:x*=1-(.50*(1-prog(t,.4,.8))*np.clip((yy-880)/160,0,1))[...,None]
    if T5-.1<t:x*=1-(.35*prog(t,T5,T5+.4)*np.exp(-((yy-350)/210)**2))[...,None]
    if t>T5-.1:x*=1-(.62*prog(t,T5,T5+.5)*np.clip((yy-1000)/130,0,1)*np.clip((1640-yy)/200,0,1))[...,None]
    # text
    for a,b in((2.9,6.95),(7.45,11.98),(12.75,15.98)):line(x,t,84,884,1462,a,b)
    for o in TX:o.draw(x,t)
    if t>16.7:heart(x,HX,360,eo(prog(t,16.75,17.1)),max(.3,back(prog(t,16.75,17.15),2)))
    line(x,t,int(540-240),int(540+240),438,16.75,99,2)
    if t>16.9:                                           # light sweep across the logo
        sx=-200+1500*prog(t,17.0,18.0);R=x[270:430];lum=R.mean(-1,keepdims=True);R+=np.clip(lum-.55,0,1)*1.3*np.exp(-(((xx[270:430]-sx)/80)**2))[...,None]
    button(x,t);PB.draw(x,t)
    g=np.random.default_rng(int(t*30)).normal(0,.0075,(H//2,W//2)).astype(np.float32);x+=cv2.resize(g,(W,H))[...,None]
    x*=1-eio(prog(t,19.5,19.97))
    return (np.clip(x,0,1)*255+.5).astype(np.uint8)
if __name__=='__main__':
    if sys.argv[1]=='still':
        for a in sys.argv[2:]:cv2.imwrite(f'work/st_{float(a):05.2f}.jpg',compose(float(a)))
    else:
        a,b=int(sys.argv[1]),int(sys.argv[2])
        p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-threads','1','-preset','ultrafast','-qp','6','-pix_fmt','yuv420p',f'work/ch_{a:04d}.mp4'],stdin=subprocess.PIPE)
        for i in range(a,b):p.stdin.write(compose(i/30).tobytes())
        p.stdin.close();sys.exit(p.wait())
