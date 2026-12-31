"""Small montage engine: a Python EDL -> graded, stabilised, titled video.
Shot = dict(dur, layers=[layer], tr=('cut'|'xf'|'leak'|'whip'|'flash', sec), text=[...], fx=[...])
Layer = dict(src, t, k=[(time,cx,cy,vw)], rect, speed, fz, grade, stab, ...)
Everything on screen comes from real footage; only titles, grain, light and snow are drawn."""
import os, math, subprocess, hashlib, json, functools
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
cv2.setNumThreads(1)
S=os.environ.get('EDIT_WORK','.')
FPS=30
F={k:f'{S}/fonts/{v}.ttf' for k,v in dict(serif='cg',serifi='cgi',play='pf',hand='cav',script='bad',sans='mont',rub='rubik',cond='osw').items()}
EMO='/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
clamp=lambda x,a=0.,b=1.:max(a,min(b,x))
def ease(t,k='io'):
    t=clamp(t)
    if k=='io': return t*t*(3-2*t)
    if k=='out': return 1-(1-t)**3
    if k=='snap': return 1-(1-t)**5
    if k=='back': return 1+2.2*(t-1)**3+1.2*(t-1)**2
    return t
# ---------------------------------------------------------------- grade cubes
def grade(rgb,kind):
    x=np.clip(rgb,0,1)
    if kind=='night': x=x**0.72
    if kind=='raw': return x
    y=(x@np.array([.2126,.7152,.0722]))[...,None]
    s=x*x*(3-2*x); x=x*.72+s*.28                       # soft S-curve
    lo=(1-y)**2; hi=y**2
    x=x+lo*np.array([-.012,.010,.000])+hi*np.array([.030,.008,-.045])  # green shadows, gold lights
    y=(x@np.array([.2126,.7152,.0722]))[...,None]
    sat=.93 if kind!='night' else .98
    x=y+(x-y)*sat
    x=x*.965+np.array([.016,.014,.010])                # lifted cream blacks
    if kind=='bw':
        y=(x@np.array([.35,.55,.10]))[...,None]; y=np.clip((y-.5)*1.18+.5,0,1); x=y*np.array([1.02,.99,.93])
    return np.clip(x,0,1)
def cube(kind,n=33):
    p=f'{S}/w/g_{kind}.cube'
    if not os.path.exists(p):
        g=np.linspace(0,1,n); b,gg,r=np.meshgrid(g,g,g,indexing='ij')
        o=grade(np.stack([r,gg,b],-1).reshape(-1,3),kind)
        with open(p+f'.{os.getpid()}','w') as f:
            f.write(f'LUT_3D_SIZE {n}\n'); np.savetxt(f,o,'%.6f')
        os.replace(p+f'.{os.getpid()}',p)
    return p
def cube_np(img,kind):   # photos (uint8 rgb)
    return (grade(img.astype(np.float32)/255,kind)*255+.5).astype(np.uint8)
# ---------------------------------------------------------------- sources
def is_photo(s): return s.startswith('p')
def seg_file(L,dur):
    """60 fps SDR piece for slow motion; plain 30 fps clip otherwise."""
    if L.get('speed',1)<1:
        a=max(0,L['t']-.1); n=dur*L['speed']+.4
        return f"{S}/w/slo/{L['src']}_{a:.2f}_{n:.2f}.mp4",60,a,n
    return f"{S}/w/sdr/{L['src']}.mp4",30,0,None
def ensure_slo(L,dur):
    f,fps,a,n=seg_file(L,dur)
    if fps==30 or os.path.exists(f): return
    os.makedirs(os.path.dirname(f),exist_ok=True)
    vf=f"fps=60,zscale=min=bt2020nc:m=gbr:r=pc,format=gbrp10le,lut3d={S}/w/hlg.cube:interp=tetrahedral,zscale=m=bt709:r=tv,format=yuv420p"
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{a:.3f}','-i',f"{S}/src/IMG_{L['src']}.MOV",'-t',f'{n:.3f}','-map','0:v:0','-an','-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','12','-g','15','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',f+'.t.mp4'],check=True)
    os.replace(f+'.t.mp4',f)
def srct(L,t):
    """shot time -> source seconds (fz = freeze from this shot time on; rev = play backwards)"""
    if L.get('fz') is not None: t=min(t,L['fz'])
    return L['t']+t*L.get('speed',1)
class Reader:
    def __init__(s,L,dur):
        s.L=L; s.f,s.fps,s.a,_=seg_file(L,dur); s.p=None; s.i=None; s.fr=None
    def get(s,t):
        i=max(0,int(round((srct(s.L,t)-s.a)*s.fps)))
        if s.p is None:
            g=s.L.get('grade','day'); dn='hqdn3d=4:3:6:5' if g=='night' else 'hqdn3d=1.5:1.2:3:3'
            s.p=subprocess.Popen(['ffmpeg','-v','error','-threads','2','-ss',f'{max(0,i/s.fps-.004):.4f}','-i',s.f,'-vf',f"{dn},scale=in_color_matrix=bt709:out_color_matrix=bt709,format=rgb24,lut3d={cube(g)}",'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE,bufsize=1<<24)
            s.i=i-1
        while s.i<i:
            b=s.p.stdout.read(1080*1920*3)
            if len(b)<1080*1920*3: s.i=i; break
            s.fr=np.frombuffer(b,np.uint8).reshape(1920,1080,3); s.i+=1
        return s.fr
    def close(s):
        if s.p: s.p.kill(); s.p.wait(); s.p=None
@functools.lru_cache(8)
def photo(name,kind):
    im=np.array(Image.open(f'{S}/w/ph/{name}.png').convert('RGB')); m=max(im.shape[:2])
    if m>3000: im=cv2.resize(im,None,fx=3000/m,fy=3000/m,interpolation=cv2.INTER_AREA)
    im=cube_np(im,kind)
    if kind=='day': f=im.astype(np.float32)/255; f=np.power(f,.84)*np.array([1.035,.995,.90],np.float32); im=(np.clip(f,0,1)*255+.5).astype(np.uint8)   # phone photos are cooler than the clips
    return im
# ---------------------------------------------------------------- faces stay in frame
@functools.lru_cache(32)
def faces(src):
    f=f'{S}/w/face/{src}.npy'; return np.load(f) if os.path.exists(f) else np.zeros((0,6))
def track(L,dur,w,h,C):
    """smallest smooth shift (px) of the crop that keeps the people who are in it from being cut"""
    if is_photo(L['src']) or not L.get('auto',1): return None
    D=faces(L['src']); g=np.arange(0,dur+.17,1/6); sh=np.full((len(g),2),np.nan); k=L['k']; iw,ih=1080,1920
    for n,t in enumerate(g):
        if t<0: continue
        u=srct(L,max(0,t-L.get('at',0))); Q=D[(np.abs(D[:,0]-u)<.09)&(D[:,5]>.68)]
        if not len(Q): continue
        cx,cy,vw=keyf(k,t,L.get('ke','io')); W_=min(vw*iw,iw-88); H_=W_*h/w
        if H_>ih-88: H_=ih-88; W_=H_*w/h
        px=clamp(cx*iw,W_/2+44,iw-W_/2-44); py=clamp(cy*ih,H_/2+44,ih-H_/2-44)
        dx=dy=0
        if C is not None: j=int(clamp((u-L['t'])*(60 if L.get('speed',1)<1 else 30),0,len(C)-1)); dx,dy=C[j,:2]
        x=Q[:,1]*iw+dx; y=Q[:,2]*ih+dy; fw=Q[:,3]*iw; fh=Q[:,4]*ih; mx,my=x+fw/2,y+fh/2
        for m in(1.0,1.35,1.8):
            I=(np.abs(mx-px)<W_/2*m)&(np.abs(my-py)<H_/2*m)
            if I.any(): break
        else: continue
        I&=fh>=.5*fh[I].max(); o=np.argsort(-fh*I); box=None
        for q in o[:int(I.sum())]:
            b=np.array([x[q]-.25*fw[q],y[q]-.42*fh[q],x[q]+1.25*fw[q],y[q]+1.6*fh[q]])
            c=b if box is None else np.array([min(b[0],box[0]),min(b[1],box[1]),max(b[2],box[2]),max(b[3],box[3])])
            if box is None or (c[2]-c[0]<W_ and c[3]-c[1]<H_): box=c
        def need(a,b,p,s):
            if b-a>=s: return (a+b)/2-p
            return min(0,a-(p-s/2))+max(0,b-(p+s/2))
        sh[n]=[need(box[0],box[2],px,W_),need(box[1],box[3],py,H_)]
    ok=~np.isnan(sh[:,0])
    if not ok.any(): return None
    sh=np.stack([np.interp(g,g[ok],sh[ok,j]) for j in(0,1)],1)
    r=9; w_=np.exp(-.5*(np.arange(-r,r+1)/2.6)**2); w_/=w_.sum(); P=np.pad(sh,((r,r),(0,0)),'edge')
    return np.stack([np.convolve(P[:,j],w_,'valid') for j in(0,1)],1)
# ---------------------------------------------------------------- stabiliser
def stab_key(L,dur): return f"{S}/w/stab/{L['src']}_{L['t']:.2f}_{dur:.2f}_{L.get('speed',1)}.npy"
def ensure_stab(L,dur):
    if is_photo(L['src']) or not L.get('stab',1): return
    f=stab_key(L,dur)
    if os.path.exists(f): return
    os.makedirs(os.path.dirname(f),exist_ok=True)
    src,fps,a,_=seg_file(L,dur); n=int(dur*L.get('speed',1)*fps)+2
    p=subprocess.run(['ffmpeg','-v','error','-ss',f"{L['t']-a:.3f}",'-i',src,'-frames:v',str(n),'-vf','scale=270:480,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    fr=np.frombuffer(p,np.uint8).reshape(-1,480,270); T=[np.zeros(3)]
    for A,B in zip(fr,fr[1:]):
        q=cv2.goodFeaturesToTrack(A,160,.01,9); d=np.zeros(3)
        if q is not None:
            r,st,_=cv2.calcOpticalFlowPyrLK(A,B,q,None,winSize=(21,21)); k=st.ravel()==1
            if k.sum()>12:
                M,_=cv2.estimateAffinePartial2D(q[k],r[k],ransacReprojThreshold=2)
                if M is not None:
                    c=np.array([135,240]); m=M[:,:2]@c+M[:,2]-c
                    d=np.array([m[0]*4,m[1]*4,math.atan2(M[1,0],M[0,0])])
                    if abs(d[0])>90 or abs(d[1])>90: d=np.zeros(3)
        T.append(T[-1]+d)
    T=np.array(T); sg=.55*fps; r=int(3*sg); w=np.exp(-.5*(np.arange(-r,r+1)/sg)**2); w/=w.sum()
    P=np.pad(T,((r,r),(0,0)),'reflect',reflect_type='odd') if len(T)>r else np.pad(T,((r,r),(0,0)),'edge')
    sm=np.stack([np.convolve(P[:,j],w,'valid') for j in range(3)],1)
    C=sm-T; C[:,:2]=np.tanh(C[:,:2]/42)*42; C[:,2]=np.clip(C[:,2],-.03,.03)
    np.save(f+f'.{os.getpid()}.npy',C); os.replace(f+f'.{os.getpid()}.npy',f)
# ---------------------------------------------------------------- text
def _runs(s):
    out=[]; 
    for ch in s:
        if ch=='\ufe0f': continue
        e=ord(ch)>0x1F000 or ch in '❤✨⭐'
        if out and out[-1][0]==e and not e: out[-1][1]+=ch
        else: out.append([e,ch])
    return out
@functools.lru_cache(256)
def text_img(txt,font,size,color=(255,246,228),track=0,wght=None,stroke=0,scol=(0,0,0),shadow=.6,align='c',lead=1.12,pad=60):
    f=ImageFont.truetype(F[font],size)
    if wght:
        try: f.set_variation_by_axes([wght])
        except Exception: pass
    asc,desc=f.getmetrics(); lines=txt.split('\n'); rows=[]
    for ln in lines:
        items=[]; x=0
        for e,r in _runs(ln):
            if e:
                ef=ImageFont.truetype(EMO,109); im=Image.new('RGBA',(136,128),(0,0,0,0)); ImageDraw.Draw(im).text((0,0),r,font=ef,embedded_color=True)
                h=int(size*1.0); im=im.resize((int(136*h/128),h),Image.LANCZOS); items.append(('e',x,im)); x+=im.width+track
            elif track:
                for ch in r: items.append(('t',x,ch)); x+=f.getlength(ch)+track
            else: items.append(('t',x,r)); x+=f.getlength(r)
        rows.append((items,x-track if track else x))
    W=int(max(r[1] for r in rows))+2*pad; lh=int((asc+desc)*lead) if len(rows)>1 else asc+desc; H=lh*len(rows)+2*pad
    im=Image.new('RGBA',(W,H),color+(0,)); sh=Image.new('L',(W,H),0); d=ImageDraw.Draw(im); ds=ImageDraw.Draw(sh)
    em=[]
    for j,(items,w) in enumerate(rows):
        x0=pad+((W-2*pad-w)/2 if align=='c' else 0 if align=='l' else W-2*pad-w); y=pad+j*lh
        for k,x,v in items:
            if k=='t':
                d.text((x0+x,y),v,font=f,fill=color+(255,),stroke_width=stroke,stroke_fill=scol+(255,)); ds.text((x0+x,y),v,font=f,fill=255,stroke_width=stroke)
            else: em.append((int(x0+x),int(y+asc-size*.86),v))
    for x,y,v in em: im.alpha_composite(v,(x,y))
    a=np.array(im).astype(np.float32)/255
    if shadow:
        g=np.array(sh.filter(ImageFilter.GaussianBlur(size*.16+4))).astype(np.float32)/255
        g2=np.array(sh.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)/255
        g=np.clip(g*1.5+g2*.5,0,1)*shadow
        A=a[...,3:]; oa=A+g[...,None]*(1-A); rgb=a[...,:3]*A/np.maximum(oa,1e-4); a=np.concatenate([rgb,oa],-1)
    return a
def paste(fr,im,cx,cy,al=1.,sc=1.,rot=0.,blur=0.,wipe=None):
    if al<=.003: return
    h,w=im.shape[:2]; H,W=fr.shape[:2]
    if blur>.4: im=cv2.GaussianBlur(im*np.array([1,1,1,1],np.float32),(0,0),blur)
    if sc!=1 or rot or cx%1 or cy%1:
        M=cv2.getRotationMatrix2D((w/2,h/2),rot,sc); nw,nh=int(w*sc*(1+abs(rot)*.02))+4,int(h*sc*(1+abs(rot)*.03*w/max(h,1)*.5))+4
        ox,oy=math.floor(cx-nw/2),math.floor(cy-nh/2); M[0,2]+=cx-ox-w/2; M[1,2]+=cy-oy-h/2
        pm=im.copy(); pm[...,:3]*=pm[...,3:]; im=cv2.warpAffine(pm,M,(nw,nh),flags=cv2.INTER_LINEAR); pre=True
    else: ox,oy=int(cx-w/2),int(cy-h/2); pre=False
    h,w=im.shape[:2]; x0,y0,x1,y1=max(ox,0),max(oy,0),min(ox+w,W),min(oy+h,H)
    if x1<=x0 or y1<=y0: return
    s=im[y0-oy:y1-oy,x0-ox:x1-ox]; a=s[...,3:]*al
    if wipe is not None:
        X=(np.arange(x0,x1)-ox)/w; a=a*np.clip((wipe*1.25-X)/.25,0,1).astype(np.float32)[None,:,None]
    c=s[...,:3]*al if pre else s[...,:3]*a
    if pre and wipe is not None: c=c*np.clip((wipe*1.25-X)/.25,0,1).astype(np.float32)[None,:,None]
    fr[y0:y1,x0:x1]=fr[y0:y1,x0:x1]*(1-a)+c
def draw_text(fr,T,t):
    """T: dict(s,font,size,x,y,t0,t1,an,...)  an: film|pop|wipe|type|stamp"""
    t0=T.get('t0',0); t1=T.get('t1',99); 
    if t<t0 or t>t1: return
    kw={k:T[k] for k in('color','track','wght','stroke','scol','shadow','align','lead') if k in T}
    an=T.get('an','film'); u=t-t0; o=clamp((t1-t)/T.get('out',.5)) if t1<99 else 1; s=T.get('s','')
    if an=='type':
        n=int(u*T.get('cps',22))+1; s=s[:n]
        if not s.strip(): return
    im=T['im']() if 'im' in T else text_img(s,T['font'],T['size'],**kw); x,y=T['x'],T['y']; h,w=im.shape[:2]
    if T.get('align')=='l': x=x+w/2-60
    if an=='film': 
        e=ease(u/T.get('in_',.9),'out'); paste(fr,im,x,y,e*ease(o),1+.012*u if T.get('drift',1) else 1,0,(1-e)*7)
    elif an=='wipe':
        paste(fr,im,x,y,ease(o),1+.006*u,0,0,ease(u/T.get('in_',1.3)))
    elif an=='pop':
        e=ease(u/.22,'back'); paste(fr,im,x,y,clamp(u/.06)*o,.6+.4*e,T.get('rot',0))
    elif an=='stamp':
        e=ease(u/.16,'out'); paste(fr,im,x,y,clamp(u/.08)*o,2.0-1.0*e,T.get('rot',-4))
    elif an=='slide':
        e=ease(u/.38,'back'); paste(fr,im,x-(1-e)*900,y,clamp(u/.12)*o)
    elif an=='type': paste(fr,im,x,y,o)
    else: paste(fr,im,x,y,o)
@functools.lru_cache(64)
def badge(title,label,size=74,maxw=1500):
    """award-style lower third: deep green plate, gold line, cream capitals"""
    f=ImageFont.truetype(F['cond'],size); f.set_variation_by_axes([600]); g=ImageFont.truetype(F['sans'],int(size*.36)); g.set_variation_by_axes([700])
    ls=title.split('\n'); w=int(max(max(f.getlength(l) for l in ls),g.getlength(label)*1.25))+int(size*1.5); lh=int(size*1.16); h=int(size*.95)+lh*len(ls)+int(size*.35); m=40
    im=Image.new('RGBA',(w+2*m,h+2*m),(0,0,0,0)); sh=Image.new('RGBA',im.size,(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle((m,m+10,m+w,m+h+10),18,fill=(0,0,0,150)); im=sh.filter(ImageFilter.GaussianBlur(14)); d=ImageDraw.Draw(im)
    d.rounded_rectangle((m,m,m+w,m+h),18,fill=(14,52,39,245)); d.rounded_rectangle((m+7,m+7,m+w-7,m+h-7),13,outline=(214,170,92,255),width=3)
    x=m+size*.75; y=m+size*.30
    for ch in label: d.text((x,y),ch,font=g,fill=(232,190,110,255)); x+=g.getlength(ch)+size*.045
    for i,l in enumerate(ls): d.text((m+size*.75,m+size*.72+i*lh),l,font=f,fill=(255,246,228,255))
    return np.array(im).astype(np.float32)/255
def facezoom(src,t0,fz,hint,fill=.5,pos=(.6,.43),vw0=.92,aspect=16/9,pre=None,lo=.30,**k):
    """play until fz, freeze, then snap-zoom onto the face nearest to hint (normalised x,y)"""
    D=faces(src); Q=D[np.abs(D[:,0]-(t0+fz*k.get('speed',1)))<.17]; q=min(Q,key=lambda q:math.hypot(q[1]+q[3]/2-hint[0],(q[2]+q[4]/2-hint[1])*1.8)+.5*abs(q[0]-t0-fz)); fx,fy,fh=q[1]+q[3]/2,q[2]+q[4]/2,q[4]
    vw=clamp(fh*1920/fill*aspect/1080,lo,.92); vh=vw*1080/aspect/1920; cx,cy=fx-(pos[0]-.5)*vw,fy+(.5-pos[1])*vh
    x0,y0=pre or (cx,cy)
    if aspect<1: return dict(src=src,t=t0,fz=0.,stab=0,auto=0,k=[(0,cx,cy,vw)],**k)
    return dict(src=src,t=t0,fz=fz,tend=fz,k=[(0,x0,y0,vw0),(fz,x0,y0,vw0*.97),(fz+.17,cx,cy,vw,'snap'),(fz+4,cx,cy,vw*.93,'lin')],**k)
# ---------------------------------------------------------------- light
class Look:
    def __init__(s,W,H,seed=7):
        s.W,s.H=W,H; r=np.random.default_rng(seed); s.r=r
        yy,xx=np.mgrid[0:H,0:W].astype(np.float32); d=np.sqrt(((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)
        s.v=(1-.20*np.clip(d-.55,0,1)**1.6)[...,None].astype(np.float32)
        g=r.normal(0,1,(H+256,W+256)).astype(np.float32); g=cv2.GaussianBlur(g,(0,0),.75); s.g=g/g.std()
        n=int(110*(W*H)/(1920*1080)); s.sn=np.stack([r.random(n),r.random(n),r.random(n)**2.2,r.random(n)*6.28],1)
        s.b=np.stack([r.random(26),r.random(26),r.random(26),r.random(26)*6.28],1)
        s.xx,s.yy=xx[::8,::8]/W,yy[::8,::8]/H
    def bloom(s,f,k=.22):
        q=cv2.resize(f,None,fx=.125,fy=.125,interpolation=cv2.INTER_AREA); h=np.clip(q-.68,0,1)*2.2
        h=cv2.GaussianBlur(h,(0,0),9)+.6*cv2.GaussianBlur(h,(0,0),3); h=h*np.array([1.05,.92,.66],np.float32)
        h=cv2.resize(h,(s.W,s.H),interpolation=cv2.INTER_LINEAR)*k; return f+h*(1-np.clip(f,0,1))
    def leak(s,f,a,ph):
        if a<=.01: return f
        x,y=s.xx,s.yy; l=np.exp(-((x-(-.1+1.3*ph))**2/.05+(y-.25)**2/.5))+.7*np.exp(-((x-(1.1-.9*ph))**2/.03+(y-.8)**2/.3))
        l=l[...,None]*np.array([1.,.52,.16],np.float32)+(l**3)[...,None]*np.array([.2,.35,.3],np.float32)
        l=cv2.resize(l.astype(np.float32),(s.W,s.H))*a; return f+l*(1-np.clip(f,0,1)*.75)
    def snow(s,f,t,a):
        W,H=s.W//2,s.H//2; m=np.zeros((H,W),np.float32)
        for x,y,z,p in s.sn:
            r=.7+z*3.4; X=(x+.02*math.sin(t*.7+p)+.01*t*(z+.3))%1; Y=(y+t*(.035+.075*z))%1.06-.03
            cv2.circle(m,(int(X*W*16),int(Y*H*16)),int(r*16),float(.30+.5*(1-z)),-1,cv2.LINE_AA,4)
        m=cv2.GaussianBlur(m,(0,0),1.5); m=cv2.resize(m,(s.W,s.H))[...,None]*a; return f+(np.array([1,.98,.93],np.float32)-f)*np.clip(m,0,1)
    def bokeh(s,t,a=1.):
        """deep green festive background with slow warm bokeh (behind titles and photo cards)"""
        W,H=s.W//2,s.H//2; x=np.linspace(0,1,W,dtype=np.float32)[None]; y=np.linspace(0,1,H,dtype=np.float32)[:,None]
        g=np.exp(-((x-.5)**2/.32+(y-.45)**2/.4)); m=np.array([.020,.052,.038],np.float32)+g[...,None]*np.array([.030,.082,.058],np.float32)
        L=np.zeros((H,W,3),np.float32); R=min(W,H)
        for i,(bx,by,z,p) in enumerate(s.b):
            X=(bx+.012*math.sin(t*.25+p))*W; Y=(by+.02*math.sin(t*.2+p*2))*H; al=(.05+.13*(.5+.5*math.sin(t*.8+p*3)))*a
            c=(np.array([1.,.72,.34]) if i%4 else np.array([.85,.22,.14]))*al; lay=np.zeros_like(L); cv2.circle(lay,(int(X),int(Y)),int(R*(.03+.075*z)),tuple(map(float,c)),-1,cv2.LINE_AA); L+=lay
        L=cv2.GaussianBlur(L,(0,0),R*.008); return cv2.resize(m+L,(s.W,s.H))
    def finish(s,f,n,grain=.017,vig=True):
        if vig: f=f*s.v
        r=np.random.default_rng(n); a,b=r.integers(0,256,2); g=s.g[a:a+s.H,b:b+s.W]
        y=f[...,1]; f=f+(g*grain*(1.15-.7*np.clip(y,0,1)))[...,None]
        return (np.clip(f,0,1)*255+.5).astype(np.uint8)
# ---------------------------------------------------------------- shots
def keyf(k,t,mode='io'):
    if len(k)==1 or t<=k[0][0]: return k[0][1:]
    for a,b in zip(k,k[1:]):
        if t<=b[0]:
            e=ease((t-a[0])/max(b[0]-a[0],1e-6),b[4] if len(b)>4 else mode); return tuple(a[i]+(b[i]-a[i])*e for i in(1,2,3))
    return k[-1][1:4]
class Shot:
    def __init__(s,sh,W,H): 
        s.d=sh; s.W,s.H=W,H; s.R=[None if is_photo(L['src']) else Reader(L,sh['full']) for L in sh.get('layers',[])]
        s.st=[np.load(stab_key(L,sh['full'])) if (not is_photo(L['src']) and L.get('stab',1)) else None for L in sh.get('layers',[])]
        s.ev=[None]*len(s.R); s.tk=[track(L,sh['full'],*(L['rect'][2:] if 'rect' in L else (W,H)),s.st[i]) if s.R[i] else None for i,L in enumerate(sh.get('layers',[]))]
    def close(s):
        for r in s.R:
            if r: r.close()
    def layer(s,i,t):
        L=s.d['layers'][i]; x,y,w,h=L.get('rect',(0,0,s.W,s.H)); lt=t-L.get('at',0)
        if is_photo(L['src']): im=photo(L['src'],L.get('grade','day')); 
        else: im=s.R[i].get(lt)
        ih,iw=im.shape[:2]; k=L.get('k') or [(0,.5,.5,1.)]
        cx,cy,vw=keyf(k,t,L.get('ke','io')); vw=vw*iw; sc=w/vw; vh=h/sc
        if vh>ih: sc=h/ih; vw=w/sc; vh=ih
        dx=dy=th=0
        if s.st[i] is not None:
            C=s.st[i]; j=(srct(L,lt)-L['t'])*(60 if L.get('speed',1)<1 else 30); j=clamp(j,0,len(C)-1); a=int(j); b=min(a+1,len(C)-1); dx,dy,th=C[a]+(C[b]-C[a])*(j-a)
            m=44*1.0; vw2=min(vw,iw-2*m); sc=w/vw2; vh=h/sc; 
            if vh>ih-2*m: sc=h/(ih-2*m); vh=ih-2*m; vw2=w/sc
            vw=vw2; mx,my=m,m
        else: mx=my=0
        px=clamp(cx*iw,vw/2+mx,iw-vw/2-mx); py=clamp(cy*ih,vh/2+my,ih-vh/2-my)
        if s.tk[i] is not None:
            j=clamp(t*6,0,len(s.tk[i])-1.001); a=int(j); q=(s.tk[i][a]+(s.tk[i][a+1]-s.tk[i][a])*(j-a))*(1-clamp((t-L.get('tend',99))/.16)); px=clamp(px+q[0],vw/2+mx,iw-vw/2-mx); py=clamp(py+q[1],vh/2+my,ih-vh/2-my)
        sh=0
        if L.get('shake'):
            a0,am=L['shake']; u=t-a0
            if 0<=u<.45: sh=am*math.exp(-u*9); px+=sh*math.sin(u*70); py+=sh*math.cos(u*83)
        ct,sn=math.cos(-th),math.sin(-th)      # output -> source, undoing the measured shake
        A=np.array([[ct/sc,-sn/sc,0],[sn/sc,ct/sc,0]],np.float64)
        c=np.array([w/2,h/2]); A[:,2]=np.array([px-dx,py-dy])-A[:,:2]@c
        o=cv2.warpAffine(im,A,(int(w),int(h)),flags=(cv2.INTER_CUBIC if sc>1.05 else cv2.INTER_LINEAR)|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
        if s.ev[i] is None:
            if L.get('ev') is not None: s.ev[i]=L['ev']
            else:
                m=float(np.median(o[...,1]))/255; tg=.40 if L.get('grade')!='night' else .30
                g=math.log(tg)/math.log(clamp(m,.05,.9)); s.ev[i]=clamp(1+(g-1)*.55,.72,1.22)
            s.lut=getattr(s,'lut',{}); s.lut[i]=(np.power(np.arange(256)/255,s.ev[i])*255+.5).astype(np.uint8)
        elif i not in getattr(s,'lut',{}): pass
        o=cv2.LUT(o,s.lut[i])
        if sc>1.25:
            b=cv2.GaussianBlur(o,(0,0),1.6); o=cv2.addWeighted(o,1.45,b,-.45,0)
        return o
    def frame(s,t,lk,gt):
        d=s.d; full=[L for L in d.get('layers',[]) if 'rect' not in L]
        if d.get('bg')=='black' : f=np.zeros((s.H,s.W,3),np.float32)
        elif full and not d.get('bg'): f=None
        else: f=lk.bokeh(gt)
        for i,L in enumerate(d.get('layers',[])):
            if t<L.get('at',0): continue
            o=s.layer(i,t).astype(np.float32)/255
            if L.get('bwat') is not None and t>=L['bwat']:
                y=(o@np.array([.35,.55,.1],np.float32))[...,None]; o=np.clip((y-.5)*1.15+.5,0,1)*np.array([1.03,.99,.92],np.float32)
            if 'rect' not in L:
                if L.get('gblur'): o=cv2.GaussianBlur(o,(0,0),L['gblur'])
                dk=[q[1] for q in d.get('fx',[]) if q[0]=='dark0']; f=o*(1-dk[0]) if dk else o; continue
            x,y,w,h=map(int,L['rect']); e=ease((t-L.get('at',0))/L.get('ein',.55),'out') if L.get('at',0)>0 or L.get('ein') else 1
            if L.get('frame'):    # printed photo / film frame
                b=L['frame']; card=np.ones((h+2*b,w+2*b,4),np.float32); card[...,:3]=np.array([.965,.94,.885]); card[b:b+h,b:b+w,:3]=o
                sd=np.zeros((h+2*b+80,w+2*b+80,4),np.float32); sd[50:-30,40:-40,3]=.55; sd=cv2.GaussianBlur(sd,(0,0),14); 
                rot=L.get('rot',0)+L.get('drot',0)*t; cx,cy=x+w/2,y+h/2+(1-e)*60
                paste(f,sd,cx,cy+8,e,1+.0*t,rot); paste(f,card,cx,cy,e,1.001,rot)
            else:
                yo=int((1-e)*L.get('slide',0)); 
                y0,y1=max(0,y+yo),min(s.H,y+yo+h)
                if y1>y0: f[y0:y1,x:x+w]=f[y0:y1,x:x+w]*(1-e)+o[y0-y-yo:y1-y-yo]*e
        f=np.ascontiguousarray(f)
        for q in d.get('fx',[]):
            k=q[0]
            if k=='flash' and 0<=t-q[1]<.35: f=f+(1-f)*(1-(t-q[1])/.35)**2*q[2]
            elif k=='leak': f=lk.leak(f,q[1]*(.7+.3*math.sin(gt*1.3)),(t/max(d['dur'],.1)))
            elif k=='snow': f=lk.snow(f,gt,q[1])
            elif k=='dark': f=f*(1-q[1])
            elif k=='grad':   # soft shade under a title: (pos, strength)
                y=np.linspace(0,1,s.H,dtype=np.float32)[:,None,None]; m=ease_np((y-q[1])/(1-q[1])) if q[1]>=0 else ease_np((-q[1]-y)/(-q[1])); f=f*(1-m*q[2])
            elif k=='dark0': pass
            elif k=='bars': b=int(s.H*q[1]*ease(t/.4,'out')); f[:b]=0; f[s.H-b:]=0
            elif k=='vhs': pass
            elif k=='call': q[1](f,t,s,lk)
        if d.get('bloom',.22): f=lk.bloom(f,d.get('bloom',.22))
        for T in d.get('text',[]): draw_text(f,T,t)
        return f
def ease_np(t): t=np.clip(t,0,1); return t*t*(3-2*t)
# ---------------------------------------------------------------- timeline
def layout(shots):
    """start times; a transition of length d overlaps the previous shot's tail"""
    t=0
    for i,s in enumerate(shots):
        s.setdefault('tr',('cut',0)); s['start']=t; t+=s['dur']
        nx=shots[i+1].get('tr',('cut',0)) if i+1<len(shots) else ('cut',0)
        s['tail']=nx[1] if nx[0] in('xf','leak','whip') else 0; s['full']=s['dur']+s['tail']
    return t
def prep_jobs(shots): return [(L,s['full']) for s in shots for L in s.get('layers',[]) if not is_photo(L['src'])]
def prep_one(j): ensure_slo(*j); ensure_stab(*j)
def render(shots,W,H,a,b,out,over=None,crf=15,scale=1,preset='medium'):
    lk=Look(W,H); act={}; p=None
    ow,oh=int(W*scale),int(H*scale)
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{ow}x{oh}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset',preset,'-crf',str(crf),'-threads','2','-g','60','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',out],stdin=subprocess.PIPE)
    for n in range(a,b):
        t=n/FPS; i=max(j for j,s in enumerate(shots) if s['start']<=t+1e-6); s=shots[i]; u=t-s['start']
        for j in list(act):
            if j<i-1 or (j==i-1 and u>=s['tr'][1]): act.pop(j).close()
        def fr(j,tt):
            if j not in act: act[j]=Shot(shots[j],W,H)
            return act[j].frame(tt,lk,t)
        k,d=s['tr']; f=fr(i,u)
        if i and k in('xf','leak','whip') and u<d:
            g=fr(i-1,shots[i-1]['dur']+u); e=ease(u/d)
            if k=='xf': f=g*(1-e)+f*e
            elif k=='leak': e2=ease((u/d-.25)/.5); f=lk.leak(g*(1-e2)+f*e2,1.25*math.sin(math.pi*u/d),u/d)
            else:
                q=int(W*(e if u/d<1 else 1)); bl=int(1+140*math.sin(math.pi*u/d)); m=np.concatenate([g,f],1)[:,q:q+W]; f=cv2.blur(np.ascontiguousarray(m),(bl|1,1))
        elif k=='flash' and u<d: f=f+(1-f)*(1-u/d)**2
        if over: over(f,t,lk)
        o=lk.finish(f,n)
        if scale!=1: o=cv2.resize(o,(ow,oh),interpolation=cv2.INTER_AREA)
        p.stdin.write(o.tobytes())
    p.stdin.close(); p.wait()
    for x in act.values(): x.close()
def still(shots,W,H,t):
    lk=Look(W,H); i=max(j for j,s in enumerate(shots) if s['start']<=t+1e-6); x=Shot(shots[i],W,H); f=lk.finish(x.frame(t-shots[i]['start'],lk,t),1); x.close(); return f
