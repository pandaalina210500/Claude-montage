"""Photo-gala film compositor (16:9, 30 fps, S=1 FHD / S=2 4K). Shots, crops and texts live in plan.py."""
import cv2,math,os,json,functools,numpy as np
from PIL import Image,ImageDraw,ImageFont
from plan import *
cv2.setNumThreads(1)
S_=float(os.environ.get('S','1')); W,H=int(1920*S_),int(1080*S_); FPS=30; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD=np.array([214,170,92],np.float32)
def cl(x,a=0.,b=1.): return min(max(x,a),b)
def eo(t): t=cl(t);return 1-(1-t)**3.2
def ei(t): t=cl(t);return t**2.6
def eio(t): t=cl(t);return t*t*(3-2*t)
def back(t): t=cl(t);c=1.15;return 1+(c+1)*(t-1)**3+c*(t-1)**2
# ---------------------------------------------------------------- photos
def enhance(im,k):
    """natural clean-up only: levels, white balance, mild local contrast, chroma/luma denoise, sharpening"""
    f=cv2.fastNlMeansDenoisingColored(im,None,2.2,5,5,13) if im.shape[1]>400 else im
    lab=cv2.cvtColor(f,cv2.COLOR_RGB2LAB).astype(np.float32);L=lab[...,0]
    lo,hi=np.percentile(L,[.7,99.3]); lo=min(lo,70)*.8; hi=max(hi,205); hi=hi+(255-hi)*.35
    L=np.clip((L-lo)/(hi-lo),0,1); med=float(np.median(L)); g=np.clip(math.log(.52)/math.log(max(min(med,.95),.05)),.72,1.22); L=L**(1+(g-1)*.7)
    L8=(L*255).astype(np.uint8); c=cv2.createCLAHE(1.6,(6,6)).apply(L8); L=cv2.addWeighted(L8,.68,c,.32,0).astype(np.float32)
    for ch,t in((1,129.),(2,133.)):
        m=float(np.median(lab[...,ch])); lab[...,ch]+=np.clip(t-m,-9,9)*.55; lab[...,ch]=128+(lab[...,ch]-128)*1.05
    lab[...,0]=L; o=cv2.cvtColor(np.clip(lab,0,255).astype(np.uint8),cv2.COLOR_LAB2RGB)
    return o
@functools.lru_cache(None)
def photo(k):
    p=f'{ROOT}/enh/{k}.png'
    if os.path.exists(p): return cv2.cvtColor(cv2.imread(p),cv2.COLOR_BGR2RGB)
    im=cv2.cvtColor(cv2.imread(f'{ROOT}/src/{k}.jpg'),cv2.COLOR_BGR2RGB); return enhance(im,k)
def box(k,asp=.75):
    im=photo(k);h,w=im.shape[:2];cx,y0,hh=CROP[k]; ph=hh*h;pw=ph*.75
    if pw>w: pw=w;ph=w/.75
    cy=y0*h+ph/2; x=cx*w
    if asp<.75: # taller panel: extend vertically, then trim width
        nh=pw/asp; 
        if nh>h: nh=h
        pw=nh*asp;ph=nh
    elif asp>.75: ph=pw/asp
    x=cl(x,pw/2,w-pw/2);cy=cl(cy,ph/2,h-ph/2)
    return x-pw/2,cy-ph/2,pw,ph
@functools.lru_cache(30)
def scaled(k,cw,asp):
    """photo pre-scaled so that crop width == cw*1.0 px"""
    x,y,w,h=box(k,asp);im=photo(k);s=cw/w
    X0,Y0=max(0,int(x-w*.08)),max(0,int(y-h*.08));X1,Y1=min(im.shape[1],int(x+w*1.08)+1),min(im.shape[0],int(y+h*1.08)+1)
    q=im[Y0:Y1,X0:X1];tw,th=max(2,round(q.shape[1]*s)),max(2,round(q.shape[0]*s))
    q=cv2.resize(q,(tw,th),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LANCZOS4)
    sg=max(.8,1.0*s if s>1 else .8);b=cv2.GaussianBlur(q,(0,0),sg);q=cv2.addWeighted(q,1.45 if s>1 else 1.28,b,-.45 if s>1 else -.28,0)
    return q,((x-X0)*s,(y-Y0)*s,w*s,h*s)
def crop_frame(k,cw,ch,zoom=1.,fx=.5,fy=.42):
    q,(x,y,w,h)=scaled(k,cw,round(cw/ch,4));z=1/zoom
    vw,vh=w*z,h*z;vx=x+(w-vw)*fx;vy=y+(h-vh)*fy
    M=np.array([[zoom,0,-vx*zoom],[0,zoom,-vy*zoom]],np.float64)
    return cv2.warpAffine(q,M,(cw,ch),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
# ---------------------------------------------------------------- type
F=lambda n,s:ImageFont.truetype(f'{ROOT}/fonts/Cormorant-{n}.ttf',max(4,round(s*S_)))
I=lambda n,s:ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{n}.otf',max(4,round(s*S_)))
def grad(h,w):
    y=np.linspace(0,1,h)[:,None,None]; a=np.array([255,240,200.]);b=np.array([233,192,112.]);c=np.array([196,146,66.])
    g=np.where(y<.5,a+(b-a)*y*2,b+(c-b)*(y-.5)*2);return np.broadcast_to(g,(h,w,3))
@functools.lru_cache(400)
def word(txt,font,size,gold,track=0):
    f=(I if font.startswith('i:') else F)(font.replace('i:',''),size);asc,desc=f.getmetrics();pad=int(18*S_)
    if track:
        ws=[f.getlength(c)+track*S_ for c in txt];w=int(sum(ws)-track*S_)
    else: w=int(f.getlength(txt))
    m=Image.new('L',(w+2*pad,asc+desc+2*pad),0);d=ImageDraw.Draw(m)
    if track:
        x=pad
        for c,cw in zip(txt,ws): d.text((x,pad),c,font=f,fill=255);x+=cw
    else: d.text((pad,pad),txt,font=f,fill=255)
    a=np.asarray(m).astype(np.float32)/255;h_,w_=a.shape
    col=np.zeros((h_,w_,3),np.float32)
    if gold: 
        g=grad(asc,w_);col[pad:pad+asc]=g;col[pad+asc:]=g[-1]
    else: col[:]=(250,246,236)
    sh=cv2.GaussianBlur(a,(0,0),7*S_)*.62; oa=a+sh*(1-a); rgb=col*a[...,None]  # premultiplied, black shadow
    return np.dstack([rgb,oa*255]).astype(np.uint8),w,pad,asc,desc
def over(dst,spr,x,y,al=1.):
    """composite premultiplied RGBA sprite at subpixel position"""
    if al<=.003:return
    h,w=spr.shape[:2];ix,iy=math.floor(x),math.floor(y);fx,fy=x-ix,y-iy
    if fx>.02 or fy>.02:
        spr=cv2.warpAffine(spr,np.float64([[1,0,fx],[0,1,fy]]),(w+1,h+1),flags=cv2.INTER_LINEAR);h+=1;w+=1
    a0,b0=max(0,ix),max(0,iy);a1,b1=min(W,ix+w),min(H,iy+h)
    if a1<=a0 or b1<=b0:return
    s=spr[b0-iy:b1-iy,a0-ix:a1-ix];blend(dst[b0:b1,a0:a1],s,al)
def blend(d,s,al):
    a=s[...,3:].astype(np.float32)*(al/255);d[:]=np.clip(d*(1-a)+s[...,:3]*np.float32(al)+.5,0,255).astype(np.uint8)
STY={'quote':('700',88,0,1.12),'quoteL':('700',118,0,1.08),'title':('700',118,1,1.02),'cap':('700',78,0,1.1),'capL':('700',98,1,1.1),'fin':('700',108,1,1.16)}
def text(dst,txt,style,x,yc,t,tout,align='l',maxw=None,rate=.10):
    font,size,gold,lh=STY[style];lines=[l.split(' ') for l in txt.split('|')]
    if maxw:
        while max(sum(F(font,size).getlength(w) for w in l)+F(font,size).getlength(' ')*(len(l)-1) for l in lines)>maxw*S_: size-=2
    sp=F(font,size).getlength(' ');n=0;y=yc*S_-len(lines)*size*lh*S_/2
    fade=1-ei(tout) if tout>0 else 1
    for l in lines:
        ws=[word(w,font,size,gold) for w in l];tot=sum(q[1] for q in ws)+sp*(len(l)-1)
        xx=x*S_ if align=='l' else x*S_-tot/2
        for q in ws:
            a=eo((t-n*rate)/.75)
            over(dst,q[0],xx-q[2],y-q[2]+(1-a)*26*S_-(1-fade)*14*S_,a*fade);xx+=q[1]+sp;n+=1
        y+=size*lh*S_
def rule(dst,x,y,w,t,al=1.,vert=False,c=(226,182,100)):
    w=w*eo(t)*S_
    if w<2 or al<=0:return
    n=int(w);th=max(1,round(2.2*S_));g=np.sin(np.linspace(0,math.pi,n))**.6 
    s=np.zeros((th,n,4),np.float32);s[...,:3]=np.array(c)*g[None,:,None];s[...,3]=255*g
    if vert:s=s.transpose(1,0,2)
    over(dst,s.astype(np.uint8),x*S_-(0 if vert else n/2),y*S_-(n/2 if vert else 0),al)
# ---------------------------------------------------------------- cards
@functools.lru_cache(40)
def shell(cw,ch,label):
    """frame sprite (shadow+ivory mat+gold hairline+name plate) and photo rect"""
    b=round(9*S_);pad=round(60*S_);lh=round(64*S_) if label else 0;r=round(10*S_)
    fw,fh=cw+2*b,ch+2*b+lh;w,h=fw+2*pad,fh+2*pad
    m=Image.new('L',(w,h),0);ImageDraw.Draw(m).rounded_rectangle((pad,pad,pad+fw-1,pad+fh-1),r,fill=255);a=np.asarray(m).astype(np.float32)/255
    sh=cv2.GaussianBlur(np.roll(a,round(16*S_),0),(0,0),20*S_)*.62
    rgb=Image.new('RGB',(w,h),(249,245,236));d=ImageDraw.Draw(rgb)
    d.rounded_rectangle((pad,pad,pad+fw-1,pad+fh-1),r,outline=(208,164,86),width=max(1,round(2.4*S_)))
    if label:
        yy=pad+2*b+ch-round(2*S_);
        sz=42;f=F('700',sz)
        while f.getlength(label)>cw-10*S_: sz-=1;f=F('700',sz)
        d.text((w/2,yy+(lh-0*S_)/2-3*S_),label,font=f,fill=(16,42,104),anchor='mm')
    rgb=np.asarray(rgb).astype(np.float32);oa=a+sh*(1-a)
    return np.dstack([rgb*a[...,None],oa*255]).astype(np.uint8),(pad+b,pad+b)
def card(dst,k,cx,cy,cw,al=1.,sc=1.,rot=0.,yaw=0.,kb=1.,fy=.42,fx=.5,label=True,asp=.75,dim=0.,ref=None):
    """cx,cy centre in 1080p units; cw = photo width in 1080p units"""
    if al<=.004:return
    lab=NAME.get(k) if label else None
    pw=round(cw*S_);ph=round(cw/asp*S_);sp,(ox,oy)=shell(pw,ph,lab);sp=sp.copy()
    sp[oy:oy+ph,ox:ox+pw,:3]=crop_frame(k,pw,ph,kb,fx,fy)
    if dim: sp[...,:3]=(sp[...,:3]*(1-dim)).astype(np.uint8)
    h,w=sp.shape[:2];X,Y=cx*S_,cy*S_
    if abs(sc-1)<.0008 and abs(rot)<.02 and abs(yaw)<.002: over(dst,sp,X-w/2,Y-h/2,al);return
    th=math.radians(rot);c,s=math.cos(th)*sc,math.sin(th)*sc
    P=np.float32([[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]]);D=1900*S_;Q=[]
    for x,y in P:
        z=x*math.sin(yaw);x2=x*math.cos(yaw);f=D/(D+z);x2*=f;y2=y*f;Q.append((c*x2-s*y2+X,s*x2+c*y2+Y))
    Q=np.float32(Q);x0,y0=np.maximum(np.floor(Q.min(0)),0).astype(int);x1,y1=np.minimum(np.ceil(Q.max(0)),(W,H)).astype(int)
    if x1<=x0 or y1<=y0:return
    M=cv2.getPerspectiveTransform(P+np.float32([w/2,h/2]),Q-np.float32([x0,y0]))
    src=sp
    if sc<.6: pass
    o=cv2.warpPerspective(src,M,(int(x1-x0),int(y1-y0)),flags=cv2.INTER_LINEAR);blend(dst[y0:y1,x0:x1],o,al)
# ---------------------------------------------------------------- background
BW,BH=480,270;yy,xx=np.mgrid[0:BH,0:BW].astype(np.float32);U=xx/BW;V=yy/BH
rad=np.sqrt(((U-.5)*1.25)**2+(V-.47)**2)
BASE=np.array([5,9,24],np.float32)+np.exp(-(rad/.52)**2)[...,None]*np.array([13,27,68],np.float32)
VIG=np.clip(1.12-(rad/.74)**2*.62,.3,1)[...,None]
@functools.lru_cache(40)
def bgphoto(k):
    x,y,w,h=box(k);im=photo(k);q=im[int(y+h*.1):int(y+h*.75),int(x):int(x+w)]
    q=cv2.resize(q,(60,34),interpolation=3).astype(np.float32);q=cv2.GaussianBlur(q,(0,0),3.2);q=cv2.resize(q,(BW+60,BH+34),interpolation=2)
    g=q.mean(2,keepdims=True);return np.clip((g+(q-g)*.8)*np.array([.20,.21,.27],np.float32),0,255)
rng=np.random.default_rng(11)
NP=130;P0=rng.random((NP,2));PV=np.stack([rng.normal(0,.006,NP),-rng.uniform(.006,.026,NP)],1);PS=rng.choice([1.2,1.7,2.4,3.4,9,15],NP,p=[.34,.27,.17,.1,.08,.04]);PF=rng.random((NP,2))
@functools.lru_cache(None)
def dot(r):
    R=max(1.,r*S_);n=int(R*3)+2
    if r<6:
        y,x=np.mgrid[-n:n+1,-n:n+1];a=np.exp(-(x*x+y*y)/(R*R*.9));a=a+.25*np.exp(-(x*x+y*y)/(R*R*5))
    else:
        n=int(R*1.5)+2;y,x=np.mgrid[-n:n+1,-n:n+1];d=np.sqrt(x*x+y*y);a=np.clip((R-d)/(R*.35)+.5,0,1)*(.45+.55*(d/R).clip(0,1)**2)
    return (a[...,None]*np.array([255,206,128])/255).astype(np.float32)
def particles(dst,t,g=1.):
    for i in range(NP):
        x=(P0[i,0]+PV[i,0]*t+.012*math.sin(t*.5+PF[i,0]*6))%1.06-.03;y=(P0[i,1]+PV[i,1]*t)%1.06-.03
        r=float(PS[i]);b=(.5+.5*math.sin(t*(.8+PF[i,1]*1.6)+PF[i,0]*6.28))**1.5
        b=b*(.95 if r<6 else .13)*g
        if b>.02: add(dst,dot(r),x*W,y*H,b*255)
def add(dst,s,x,y,k):
    n=s.shape[0]//2;x,y=int(x),int(y);a0,b0=max(0,x-n),max(0,y-n);a1,b1=min(W,x+n+1),min(H,y+n+1)
    if a1<=a0 or b1<=b0:return
    q=dst[b0:b1,a0:a1];q[:]=np.minimum(q+s[b0-y+n:b1-y+n,a0-x+n:a1-x+n]*k,255).astype(np.uint8)
LEAK=[(12,.8),(30,.85),(59,.7),(64,1.15),(69,1.0),(73,1.05),(20,.35),(38,.35),(46,.45),(66.5,.7)]
def light(t):
    L=np.zeros((BH,BW,3),np.float32)
    L+=(np.exp(-(((U-.18-.05*math.sin(t*.13))/.5)**2+((V+.08)/.42)**2))*20)[...,None]*np.array([1,.74,.42],np.float32)
    for b,a in LEAK:
        d=t-b*BAR
        if -1.0<d<2.2:
            e=eio((d+1)/1.0) if d<0 else (1-eio(d/2.2));c=-.25+1.5*((d+1)/3.2)
            g=np.exp(-(((U+(V-.5)*.35-c)/.26)**2));L+=(g*e*a*72)[...,None]*np.array([1,.72,.36],np.float32)
    return L
_n=np.random.default_rng(5).normal(0,1.0,(H//2+64,W//2+64)).astype(np.float32)
_n=cv2.resize(_n,(W+128,H+128),interpolation=cv2.INTER_LINEAR) if S_>1 else np.random.default_rng(5).normal(0,.8,(H+128,W+128)).astype(np.float32)
NOISE=np.clip(np.round(_n*1.5),-6,6).astype(np.int16)
# ---------------------------------------------------------------- logo
@functools.lru_cache(4)
def logo(hh):
    im=Image.open(f'{ROOT}/src/logo.png').convert('RGBA');a=np.asarray(im).astype(np.float32);al=a[...,3:]/255
    ys,xs=np.where(al[...,0]>.1);p=a[ys.min():ys.max()+1,xs.min():xs.max()+1].copy();pa=p[...,3:]/255;p=np.dstack([p[...,:3]*pa,p[...,3]])
    s=hh*S_/p.shape[0];p=cv2.resize(p,None,fx=s,fy=s,interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_CUBIC);return np.clip(p,0,255).astype(np.uint8)
@functools.lru_cache(4)
def plate(hh):
    """ivory plaque that carries the untouched original logo"""
    l=logo(hh*.70);w,h=round(max(l.shape[1]/S_*1.0+hh*.34,hh*.98)*S_),round(hh*S_);pad=round(110*S_);r=round(26*S_);T=(w+2*pad,h+2*pad)
    m=Image.new('L',T,0);ImageDraw.Draw(m).rounded_rectangle((pad,pad,pad+w,pad+h),r,fill=255);a=np.asarray(m).astype(np.float32)/255
    y,x=np.mgrid[0:T[1],0:T[0]].astype(np.float32);d=np.sqrt(((x-T[0]/2)/w)**2+((y-T[1]*.42)/h)**2)
    c=np.array([255,254,250],np.float32)-(d.clip(0,1)[...,None])*np.array([14,22,44],np.float32)
    im=Image.fromarray(c.clip(0,255).astype(np.uint8));dr=ImageDraw.Draw(im)
    dr.rounded_rectangle((pad,pad,pad+w,pad+h),r,outline=(214,170,92),width=max(2,round(4*S_)));q=round(13*S_)
    dr.rounded_rectangle((pad+q,pad+q,pad+w-q,pad+h-q),r-q//2,outline=(226,196,140),width=max(1,round(1.5*S_)))
    c=np.asarray(im).astype(np.float32);sh=cv2.GaussianBlur(np.roll(a,round(18*S_),0),(0,0),30*S_)*.6
    gl=cv2.GaussianBlur(a,(0,0),36*S_)*.55*(1-a);oa=a+sh*(1-a)
    rgb=c*a[...,None]+gl[...,None]*np.array([190,140,66],np.float32);o=np.dstack([rgb,oa*255]).clip(0,255)
    L=l.astype(np.float32);y0,x0=(T[1]-L.shape[0])//2,(T[0]-L.shape[1])//2;q=o[y0:y0+L.shape[0],x0:x0+L.shape[1]]
    q[...,:3]=q[...,:3]*(1-L[...,3:]/255)+L[...,:3];return o.astype(np.uint8),a
def draw_logo(dst,cx,cy,hh,t,al=1.,sc=1.,sweep=None):
    sp,a=plate(hh);sp=sp.copy();h,w=sp.shape[:2]
    if sweep is not None and 0<sweep<1:
        x=np.arange(w,dtype=np.float32)[None,:]+np.arange(h,dtype=np.float32)[:,None]*.45;c=(-.2+1.7*sweep)*w
        g=np.exp(-((x-c)/(60*S_))**2)*a;sp[...,:3]=np.clip(sp[...,:3]+g[...,None]*np.array([70,58,34]),0,255).astype(np.uint8)
    if abs(sc-1)>.0005:
        nw,nh=w*sc,h*sc;M=np.float64([[sc,0,0],[0,sc,0]]);sp=cv2.warpAffine(sp,M,(math.ceil(nw),math.ceil(nh)),flags=cv2.INTER_LINEAR);w,h=nw,nh
    over(dst,sp,cx*S_-w/2,cy*S_-h/2,al)
def burst(dst,t,dur=2.4,n=110,seed=1,cx=.5,cy=.48,amp=1.):
    if not 0<t<dur:return
    r=np.random.default_rng(seed)
    for i in range(n):
        an=r.uniform(0,6.283);sp=r.uniform(.15,.75);z=r.choice([1.2,1.7,2.4,3.4]);ph=r.random();d=.05+sp*eo(t/dur)
        x=cx+math.cos(an)*d*.75;y=cy+math.sin(an)*d*.8+.05*t*t*.3;b=(1-t/dur)**1.3*(.55+.45*math.sin(t*9+ph*6))*amp*eio(t/.35)
        if b>.02: add(dst,dot(float(z)),x*W,y*H,b*255)
# ---------------------------------------------------------------- shots
BT=BAR/4
def io(t,D,i,step=BT/2,din=.75,dout=.42):
    """entry 0..1 and exit 0..1 progress for element i"""
    return (t-i*step)/din,(t-(D-dout)-i*.03)/dout
def cards(dst,ks,pos,cw,t,D,step,style,rots=None,last=False,label=True,asp=.75):
    n=len(ks)
    for i,k in enumerate(ks):
        a,b=io(t,D,i,step); 
        if a<=0:continue
        x,y=pos[i];r=(rots[i] if rots else 0);dr=t-i*step;kb=1.02+.055*cl(dr/D)
        if style=='rise': y+=(1-eo(a))*150;sc=.94+.06*eo(a);yaw=0;al=eio(a*1.7)
        elif style=='turn': x+=(1-eo(a))*170;sc=1;yaw=(1-eo(a))*.85;al=eio(a*1.6)
        elif style=='turnl': x-=(1-eo(a))*170;sc=1;yaw=-(1-eo(a))*.85;al=eio(a*1.6)
        elif style=='drop': sc=1.42-.42*eo(a*1.15);yaw=0;al=eio(a*2);r+=(1-eo(a))*(9 if i%2 else -9)
        elif style=='depth': sc=.55+.45*back(a*.95);yaw=0;al=eio(a*1.8)
        if b>0: e=ei(b);y-=e*46;sc*=1-.05*e;al*=1-eio(b)
        drift=(t/D-.5);card(dst,k,x+drift*(-10 if style!='turnl' else 10),y,cw,al,sc*(1+.012*t/D),r,yaw,kb,label=label,asp=asp)
OV=.32
def shot(dst,sh,T):
    kind,b0,b1,ks,tx,o=sh;t=T-b0*BAR;D=(b1-b0)*BAR+(OV if kind!='outro' else 0);tout=(t-(D-.42))/.42;idx=S.index(sh)
    if kind=='intro':
        mv=eio((t-2*BAR+.35)/1.1);a=eio((t-.7)/1.1)
        x=960+(560-960)*mv;ex=ei(tout)
        burst(dst,t-.9,2.8,120,3,.5,.47,.8)
        draw_logo(dst,x,540-ex*30,640,t,a*(1-eio(tout)),(.86+.14*eo((t-.7)/1.6))*(1-.10*mv)*(1+.006*t),(t-1.9)/1.3)
        q=t-2*BAR-.25
        if q>0:
            fd=1-eio(tout);rule(dst,935,540,560,q/.9,fd,True)
            for tt,st,yy,dl in((BRAND[0],'n1',340,.15),(BRAND[1],'n2',428,.3),(YEAR,'yr',556,.5),(TAGLINE,'sl',778,.95)):
                if st=='sl': text(dst,tt,'quote',1000,yy,q-dl,tout,rate=.14)
                else:
                    f,sz,tr={'n1':('700',96,5),'n2':('i:Medium',37,17.5),'yr':('700',168,8)}[st];w=word(tt,f,sz,1,tr);e=eo((q-dl)/.8)
                    over(dst,w[0],1000*S_-w[2]+(1-e)*30*S_,yy*S_-w[0].shape[0]/2-ex*14*S_,e*fd)
    elif kind=='hero':
        s=o['side'];cards(dst,ks,[(960+s*430,528)],650,t,D,0,'turn' if s>0 else 'turnl')
        x=130 if s>0 else 1010;text(dst,*tx[0],x,540,t-.3,tout,maxw=800 if s>0 else 800)
    elif kind=='duo':
        cards(dst,ks,[(960-352,530),(960+352,530)],640,t,D,BT,'depth' if idx%2 else 'rise')
    elif kind=='trio':
        w=530;cards(dst,ks,[(960+(i-1)*600,532) for i in range(3)],w,t,D,BT,['rise','turn','depth'][idx%3])
    elif kind=='quad':
        cards(dst,ks,[(960+(i-1.5)*462,534+(18 if i%2 else -18)) for i in range(4)],418,t,D,BT/2,['depth','rise','turn'][idx%3])
    elif kind=='fan':
        cards(dst,ks,[(1130,560),(1390,520),(1650,560)],430,t,D,BT,'drop',[-5,0,5])
        text(dst,*tx[0],120,530,t-.1,tout,maxw=740);rule(dst,300,748,360,(t-.8)/.9,1-eio(tout))
    elif kind=='stack':
        cards(dst,ks,[(420,520),(790,570),(1150,515),(1510,560)],500,t,D,BT,'drop',[-5,3,-3,5])
    elif kind=='textduo':
        s=o['side'];ps=[(960+s*140,560),(960+s*660,520)] if s>0 else [(960+s*660,520),(960+s*140,560)]
        cards(dst,ks,ps,482,t,D,BT,'turn' if s>0 else 'turnl')
        text(dst,*tx[0],90 if s>0 else 1240,540,t-.35,tout,maxw=700 if s>0 else 610)
    elif kind=='strip':
        n=len(ks);d=o['dir'];gap=600;span=(n-1)*gap;pr=t/D;q=cl((t-.9)/(D-2.4));p=.35*eio(q)+.65*q  # dwell on the first and last photo
        ox=(eo(cl(t/.9))-1)*-700;al=eio(t/.6)*(1-eio(tout))
        c=-(span/2-560)+(span-1120)*p if d>0 else (span/2-560)-(span-1120)*p
        for i in sorted(range(n),key=lambda i:-abs((i-(n-1)/2)*gap-c)):
            x=(i-(n-1)/2)*gap-c+ox*d;u=cl(x/960,-1.4,1.4)
            if abs(x)>1400:continue
            card(dst,ks[i],960+x*(1-.045*abs(u)),540,548,al,1.04-.10*abs(u),0,u*.30,1.03+.05*pr,dim=.16*abs(u))
    elif kind=='split':
        w=round(640*S_)
        for i,k in enumerate(ks):
            a=eo((t-i*BT)/.8);g=eio(tout)
            if a<=0 or g>=.985:continue
            im=crop_frame(k,w,H,1.02+.06*t/D);off=(1-a)*(H if i%2 else -H)+(g*H*(-1 if i%2 else 1) if tout>0 else 0);off=int(round(off));x=i*w
            y0,y1=max(0,off),min(H,H+off)
            if y1>y0:
                dst[y0:y1,x:x+w]=im[y0-off:y1-off]
                l=round(3*S_)
                if i<2: dst[y0:y1,x+w-l:x+w+l]=(222,178,98)
    elif kind=='letter':
        k=ks[0];z0=o['zoom'];q=eio((t-2.9)/1.9);cw=650
        x=1390+(960-1390)*q;e,b=io(t,D,0)
        lx,ly,lw=z0  # letter centre in photo and relative width
        al=eio(e*1.6)*(1-eio(b));
        if q<=0: card(dst,k,x+(1-eo(e))*170,528,cw,al,1,0,(1-eo(e))*.85,1.0,label=True)
        else:
            sp=letterzoom(k,q,lx,ly,lw);xx=x*S_-sp.shape[1]/2;over(dst,sp,xx,528*S_-sp.shape[0]/2+10*0,al)
        text(dst,*tx[0],110,520,t-.25,(t-2.8)/.5,maxw=860);rule(dst,320,738,400,(t-.9)/.9,1-eio((t-2.8)/.5))
    elif kind=='capt':
        n=len(ks);w=430 if n==4 else 486;g=462 if n==4 else 560
        if o.get('burst'):burst(dst,t,2.6,170,int(b0*10))
        cards(dst,ks,[(960+(i-(n-1)/2)*g,404+(10 if i%2 else -10)*(n==4)) for i in range(n)],w,t,D,BT/2 if n==4 else BT,'depth' if n==4 else 'turn',[-1.6,1.2,-1.2,1.6] if n==4 else None,label=False)
        text(dst,*tx[0],960,888,t-.45,tout,'c',maxw=1720);rule(dst,960,976,520,(t-1)/1,1-eio(tout))
    elif kind in('final1','final2'):
        text(dst,*tx[0],960,520,t-.15,tout,'c',maxw=1640,rate=.13);rule(dst,960,520+(228 if kind=='final1' else 165),620,(t-1)/1,1-eio(tout));rule(dst,960,520-(212 if kind=='final1' else 160),620,(t-.3)/1,1-eio(tout))
    elif kind=='outro':
        burst(dst,t-.15,3.6,240,9,.5,.36,1.);a=eio((t-.1)/.8);sc=1.18-.18*eo((t-.1)/1.3)
        draw_logo(dst,960,390,560,t,a,sc*(1+.0035*t),(t-1.3)/1.4)
        q=t-1.0;w=word(' '.join(BRAND),'700',76,1,6);e=eo(q/.9);over(dst,w[0],W/2-w[0].shape[1]/2,762*S_-w[0].shape[0]/2+(1-e)*24*S_,e)
        rule(dst,960,826,700,(q-.3)/1.1);text(dst,CLOSING,'quote',960,892,q-.7,0,'c',rate=.16)
def letterzoom(k,q,lx,ly,lw):
    """push from portrait card to the letter itself; the shell keeps constant margins"""
    cw,ch=650,650/.75;asp0=cw/ch;im=photo(k);h,w=im.shape[:2];x,y,bw,bh=box(k)
    tw=(lw*w);Tw,Th=tw,tw/.74;tx,ty=lx*w-Tw/2,ly*h-Th/2
    vx=x+(max(0,tx)-x)*q;vy=y+(ty-y)*q;vw=bw+(Tw-bw)*q;vh=bh+(Th-bh)*q
    ow=cw+(690-cw)*q;oh=ow*vh/vw;pw,ph=round(ow*S_),round(oh*S_)
    sp,(ox,oy)=shell(pw,ph,NAME[k]);sp=sp.copy();s=pw/vw
    M=np.float64([[s,0,-vx*s],[0,s,-vy*s]]);sp[oy:oy+ph,ox:ox+pw,:3]=cv2.warpAffine(im,M,(pw,ph),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE);return sp
def bgkey(sh): return sh[3][0] if sh[3] else None
def frame(n):
    T=n/FPS;i=next((j for j,s in enumerate(S) if s[1]*BAR<=T<s[2]*BAR),len(S)-1);sh=S[i];t=T-sh[1]*BAR
    b=BASE.copy()
    def bp(k): 
        if k is None:return 0
        ox=30+26*math.sin(T*.21);oy=17+14*math.cos(T*.17);q=bgphoto(k);return cv2.warpAffine(q,np.float64([[1,0,-ox],[0,1,-oy]]),(BW,BH),flags=cv2.INTER_LINEAR)
    m=eio(t/.9);cur=bp(bgkey(sh));prv=bp(bgkey(S[i-1])) if i and m<1 else 0
    b=b+(cur*m+prv*(1-m) if m<1 else cur);b=b*VIG+light(T)
    d=np.clip(cv2.resize(b,(W,H),interpolation=cv2.INTER_CUBIC),0,255).astype(np.uint8)
    k=2*(n*7919%31);r=2*(n*104729%31)
    d=np.clip(d.astype(np.int16)+NOISE[k:k+H,r:r+W,None],0,255).astype(np.uint8)
    particles(d,T,1. if sh[0] in('intro','final1','final2','outro') else .75)
    if i and t<OV+.05: shot(d,S[i-1],T)   # outgoing shot overlaps the incoming one
    shot(d,sh,T)
    # warm light wash over everything at chapter changes
    for bb,a in LEAK:
        q=T-bb*BAR
        if -.35<q<.9 and a>.6:
            e=(eio((q+.35)/.35) if q<0 else 1-eio(q/.9))*a*.24;L=light(T)*e
            d=np.clip(d+cv2.resize(L,(W,H),interpolation=cv2.INTER_LINEAR),0,255).astype(np.uint8)
    f=min(eio(T/1.0),1-eio((T-(END-1.5))/1.45))
    if f<1:d=(d*f).astype(np.uint8)
    return d
