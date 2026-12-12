"""2D painterly mouth animation driven by dialogue audio.
Geometry (source px, reference frame): L, R corners; sag (lip-line sag below chord, px);
g0 baseline opening (px, 0 = closed); lip_h lower-lip thickness (px); chin distance (px)."""
import numpy as np, cv2, librosa

# ---------------- audio -> visemes ----------------
BILAB='мбпМБП'
def visemes(wav, sr, frame_times, words=None, lead=0.035):
    hop=int(sr*0.005); n_fft=2048
    S=np.abs(librosa.stft(wav.astype(np.float32),n_fft=n_fft,hop_length=hop,win_length=int(sr*0.03)))**2
    f=librosa.fft_frequencies(sr=sr,n_fft=n_fft)
    band=lambda a,b: 10*np.log10(S[(f>=a)&(f<b)].sum(0)+1e-10)
    E=band(200,2200); lo=band(250,900); hi=band(900,3000); HF=band(3500,9000)
    emax=np.percentile(E,98)
    o=np.clip((E-(emax-22))/18,0,1)**1.7
    # syllable contrast: emphasise local peaks
    k=24; Em=np.convolve(E,np.ones(k)/k,mode='same')
    o=np.clip(o*(0.75+0.25*np.clip((E-Em)/6+0.5,0,1.5)),0,1)
    fric=np.clip((HF-E+22)/14,0,1)
    o=o*(1-0.55*fric)
    # bilabial closures at word starts
    t5=np.arange(len(o))*0.005
    if words:
        for w,a,b in words:
            if w and w[0] in BILAB:
                o[(t5>=a-0.03)&(t5<=a+0.045)]*=0.08
    # attack/release
    y=np.zeros_like(o); v=0
    for i,x in enumerate(o):
        v+= (x-v)*(0.45 if x>v else 0.2); y[i]=v
    ratio=lo-hi; voiced=o>0.3
    if voiced.sum()>10:
        p30,p85=np.percentile(ratio[voiced],30),np.percentile(ratio[voiced],85)
        r=np.clip((ratio-p30)/max(1e-3,p85-p30),0,1)*np.clip(o*2,0,1)
    else: r=np.zeros_like(o)
    r=np.convolve(r,np.ones(12)/12,mode='same')
    out_o=[];out_r=[]
    for t in frame_times:
        a=int((t+lead-0.017)/0.005); b=int((t+lead+0.017)/0.005)+1
        a=max(0,min(len(y)-1,a)); b=max(a+1,min(len(y),b))
        seg=y[a:b]; out_o.append(0.35*seg.max()+0.65*seg.mean()); out_r.append(r[a:b].mean())
    return np.array(out_o),np.array(out_r)

# ---------------- renderer ----------------
def smoothstep(x): x=np.clip(x,0,1); return x*x*(3-2*x)
INTERIOR=dict(dark=(24,16,52),tongue=(70,60,160),teeth=(226,232,238),line=(30,22,60))  # BGR
def render(img, L, R, sag, g0, lip_h, chin, g, r, style=None, upper_raise=0.10):
    """img: BGR uint8 (any scale); all geometry in img px. g: target opening px at centre. r: roundness 0..1"""
    st=dict(INTERIOR); st.update(style or {})
    L=np.array(L,float); R=np.array(R,float); W=np.linalg.norm(R-L)
    if W<4: return img
    ex=(R-L)/W; ey=np.array([-ex[1],ex[0]])
    if ey[1]<0: ey=-ey
    # ROI
    pts=np.array([L-0.6*W*ex-0.6*W*ey, R+0.6*W*ex-0.6*W*ey, L-0.6*W*ex+(chin+g+0.2*W)*ey, R+0.6*W*ex+(chin+g+0.2*W)*ey])
    x0,y0=np.floor(pts.min(0)).astype(int); x1,y1=np.ceil(pts.max(0)).astype(int)
    H,Wi=img.shape[:2]; x0=max(0,x0); y0=max(0,y0); x1=min(Wi,x1); y1=min(H,y1)
    if x1-x0<4 or y1-y0<4: return img
    yy,xx=np.mgrid[y0:y1,x0:x1].astype(np.float32)
    px=xx-L[0]; py=yy-L[1]
    u=(px*ex[0]+py*ex[1])/W; v=px*ey[0]+py*ey[1]
    uc=np.clip(u,0,1)
    vU=sag*4*uc*(1-uc)
    p=np.sin(np.pi*uc)**0.85
    p=np.where((u<0)|(u>1),0,p)
    gu=g*p; g0u=g0*p
    wide=np.exp(-((u-0.5)/0.5)**2)
    d=v-(vU+gu)                      # distance below new interior bottom
    a=smoothstep(d/(2*lip_h+1e-3))
    jcol=(1-a)*p+a*wide
    dec=1-smoothstep((d-lip_h)/max(1.0,chin-lip_h))
    shift=(g-g0)*jcol*dec
    src_v=np.where(d>=0, v-shift, v)
    interior=(v>=vU)&(d<0)
    if g0>0.8:
        rel=v-vU; kk=0.75
        comp=rel*np.where(gu>1e-3,g0u/np.maximum(gu,1e-3),0)          # compress uniformly when closing
        top=kk*g0u; ext=np.where(rel<top, rel, top+(rel-top)*(1-kk)*g0u/np.maximum(gu-top,1e-3))  # keep teeth, stretch bottom
        src_rel=np.where(gu<=g0u, comp, ext)
        src_v=np.where(interior, vU+src_rel, src_v)
    # upper lip slight raise when opening wider than baseline
    up=(v<vU)&(v>vU-0.35*W)
    rise=upper_raise*max(0,g-g0)*p*(1-smoothstep((vU-v)/(0.35*W)))
    src_v=np.where(up, v+rise, src_v)
    # roundness: narrow mouth horizontally
    band=(1-smoothstep((-(v)-0.15*W)/(0.25*W)))*(1-smoothstep((v-(vU+gu)-0.45*W)/(0.3*W)))
    band*=np.exp(-((u-0.5)/0.9)**2)
    src_u=0.5+(u-0.5)*(1+0.22*r*band)
    sx=L[0]+src_u*W*ex[0]+src_v*ey[0]; sy=L[1]+src_u*W*ex[1]+src_v*ey[1]
    roi=img[y0:y1,x0:x1]
    full=img
    warped=cv2.remap(full,sx.astype(np.float32),sy.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
    out=warped.astype(np.float32)
    if g0<=0.8 and g>0.5:
        lw=max(1.0,W*0.012)
        top=v-vU-lw*0.6; bot=(vU+gu)-v
        alpha=np.clip(np.minimum(top,bot)/1.2,0,1)*(gu>0.6)
        rel=np.clip((v-vU)/np.maximum(gu,1e-3),0,1)
        col=np.array(st['dark'],np.float32)[None,None]*np.ones_like(out)
        # tongue towards bottom centre
        tg=np.clip((rel-0.55)/0.45,0,1)*np.exp(-((u-0.5)/0.22)**2)*smoothstep((g/W-0.15)/0.15)
        col=col*(1-0.75*tg[...,None])+np.array(st['tongue'],np.float32)*(0.75*tg[...,None])
        # upper teeth band
        tt=np.minimum(0.34*gu,0.075*W)
        teeth=(v-vU>=lw*0.3)&(v-vU<tt)&(u>0.14)&(u<0.86)
        ta=np.clip((tt-(v-vU))/1.2,0,1)*np.clip((v-vU-lw*0.3)/1.0,0,1)*smoothstep((g/W-0.08)/0.1)*np.sin(np.pi*uc)**0.5
        tcol=np.array(st['teeth'],np.float32)*(0.92+0.08*np.cos((u-0.5)*np.pi)[...,None])
        col=col*(1-ta[...,None]*teeth[...,None])+tcol*(ta[...,None]*teeth[...,None])
        out=out*(1-alpha[...,None])+col*alpha[...,None]
    if g0>0.8 and g>g0+0.5:
        # newly opened space below the upper teeth: dark mouth interior with tongue hint
        lw=max(1.0,W*0.012); rel=v-vU
        a0=np.clip((rel-0.75*g0u-lw)/1.5,0,1)*np.clip(((vU+gu)-v-1.2*lw)/1.5,0,1)*(gu>g0u+0.5)
        a0=a0*smoothstep((g-g0)/(0.06*W))*np.sin(np.pi*uc)**0.4
        relb=np.clip((rel-0.75*g0u)/np.maximum(gu-0.75*g0u,1e-3),0,1)
        col=np.array(st['dark'],np.float32)[None,None]*np.ones_like(out)
        tg=np.clip((relb-0.5)/0.5,0,1)*np.exp(-((u-0.5)/0.22)**2)*smoothstep(((g-g0)/W-0.1)/0.12)
        col=col*(1-0.7*tg[...,None])+np.array(st['tongue'],np.float32)*(0.7*tg[...,None])
        out=out*(1-a0[...,None])+col*a0[...,None]
    res=img.copy(); res[y0:y1,x0:x1]=np.clip(out,0,255).astype(np.uint8)
    return res
