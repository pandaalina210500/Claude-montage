import sys, os, json, numpy as np, cv2, soundfile as sf, subprocess, collections, time
W_='/tmp/claude-0/s/799893087718/scratchpad/work/'
sys.path.insert(0,W_+'anim'); sys.path.insert(0,W_+'ls'); sys.path.insert(0,W_+'tl')
import mouthanim as M, lstrack as LT, lsshot as LS, edl
OW,OH=1080,1920
NOLS=os.environ.get('NO_LIPSYNC')=='1'   # 1 = no mouth animation; open-mouth shots get a still (frozen) mouth
CI=json.load(open(W_+'clipinfo.json'))
GEO=json.load(open(W_+'ls/closed_geo.json'))
GEO['B'].update(L=[167.5,233.5],R=[207,219.5],sag=3.0)
OPEN={'Fmil_open':dict(clip=edl.F,ref=158,L=[229,276],R=[275,279],sag=1.5,g0=6.5,lip_h=7,chin=26),
      'Khus':dict(clip=edl.K,ref=0,L=[333,159],R=[353,158],sag=2.0,g0=4.0,lip_h=3,chin=14,ell_w=1.15,ell_dx=0.12)}
# ---------- SR frame cache ----------
class LRU(collections.OrderedDict):
    def __init__(s,n): super().__init__(); s.n=n
    def get_(s,k,fn):
        if k in s: s.move_to_end(k); return s[k]
        v=fn(); s[k]=v
        if len(s)>s.n: s.popitem(last=False)
        return v
SRC=LRU(10); FLOW=LRU(16)
def sr(clip,i,blur):
    def ld():
        pf=f'{W_}up_fix/{clip}/{i:04d}.jpg'
        im=cv2.imread(pf if os.path.exists(pf) else f'{W_}up/{clip}/{i:04d}.jpg')
        if blur>0.3: im=cv2.GaussianBlur(im,(0,0),blur)
        return im
    return SRC.get_((clip,i,round(blur,1)),ld)
DIS=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
def flow(clip,i):
    def calc():
        fr=LT.src_frames(clip); g0=cv2.cvtColor(fr[i],cv2.COLOR_BGR2GRAY); g1=cv2.cvtColor(fr[i+1],cv2.COLOR_BGR2GRAY)
        return DIS.calc(g0,g1,None)
    return FLOW.get_((clip,i),calc)
def ease(x): x=np.clip(x,0,1); return x*x*(3-2*x)
def crop_at(sh,t):
    a=ease((t-sh['t0'])/max(1e-3,sh['t1']-sh['t0']))
    c=np.array(sh['c0'],float)*(1-a)+np.array(sh['c1'],float)*a
    cx,cy,H=c; Wc=H*9/16
    w,h=CI[sh['clip']]['w'],CI[sh['clip']]['h']
    Wc=min(Wc,w); H=Wc*16/9
    if H>h: H=h; Wc=H*9/16
    x0=np.clip(cx-Wc/2,0,w-Wc); y0=np.clip(cy-H/2,0,h-H)
    return x0,y0,Wc,H
def src_pos(sh,t):
    n=CI[sh['clip']]['n']
    p=(sh['src_in']+(t-sh['t0'])*sh['speed'])*24
    return float(np.clip(p,0,n-1))
GX,GY=np.meshgrid(np.arange(OW,dtype=np.float32),np.arange(OH,dtype=np.float32))
def plain(sh,t):
    clip=sh['clip']; x0,y0,Wc,H=crop_at(sh,t); k=OW/Wc
    sx=(x0+GX/k).astype(np.float32); sy=(y0+GY/k).astype(np.float32)
    f=4.0/k  # SR px per output px
    blur=0.45*(f-1.0) if f>1.15 else 0
    p=src_pos(sh,t); i0=int(np.floor(p)); a=p-i0; n=CI[clip]['n']
    cut=(i0+1) in edl.CUTS.get(clip,[])
    if a<0.04 or i0+1>=n or cut or sh['speed']>0.97:
        i=int(round(p)) if not cut else (i0 if a<0.5 else i0+1)
        i=min(n-1,i)
        img=cv2.remap(sr(clip,i,blur),sx*4,sy*4,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
        return img,(x0,y0,Wc,H,k),p
    if a>0.96:
        img=cv2.remap(sr(clip,i0+1,blur),sx*4,sy*4,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT); return img,(x0,y0,Wc,H,k),p
    F=flow(clip,i0)
    fx=cv2.remap(F[...,0],sx,sy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    fy=cv2.remap(F[...,1],sx,sy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    I0=cv2.remap(sr(clip,i0,blur),(sx-a*fx)*4,(sy-a*fy)*4,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    I1=cv2.remap(sr(clip,i0+1,blur),(sx+(1-a)*fx)*4,(sy+(1-a)*fy)*4,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    return np.clip((1-a)*I0+a*I1,0,255).astype(np.uint8),(x0,y0,Wc,H,k),p
# ---------- lip-sync per shot ----------
class LipShot:
    def __init__(self,sh):
        spec=sh['ls']; key=spec['geo']; line=spec['line']
        if key in OPEN: g=OPEN[key]; mode='open'
        else: g=dict(GEO[key]); mode='closed'; g['g0']=0
        self.mode=mode; clip=sh['clip']; self.clip=clip
        n_out=int(round((sh['t1']-sh['t0'])*30))+2
        self.ts=sh['t0']+np.arange(n_out)/30
        self.ps=np.array([src_pos(sh,t) for t in self.ts])
        lo=int(np.floor(self.ps.min())); hi=min(CI[clip]['n']-1,int(np.ceil(self.ps.max())))
        idxs=list(range(lo,hi+1))
        L=np.array(g['L']); R=np.array(g['R']); Wm=np.linalg.norm(R-L)
        self.geo=LT.track(clip,idxs,g['ref'],L,R,g['sag'],open_mouth=(mode=='open'))
        self.lo=lo; self.g=g; self.Wm=Wm
        self.lip_h=g.get('lip_h',0.17*Wm); self.chin=g.get('chin',0.75*Wm); self.g0=g['g0']
        x,srate=sf.read(LS.VT+line+'.wav'); info=LS.LINES[line]
        ft=self.ts-edl.LINE_START[line]
        o,r=M.visemes(x,srate,ft,words=info.get('words'))
        act=LS.activity(ft,info['segs'])
        self.o=o*act; self.r=r*act; self.act=act
        self.refimg=cv2.imread(f"{W_}up/{clip}/{g['ref']:04d}.jpg") if mode=='open' else None
    def at(self,p):
        q=p-self.lo; i=int(np.clip(np.floor(q),0,len(self.geo['L'])-1)); j=min(i+1,len(self.geo['L'])-1); a=float(np.clip(q-i,0,1))
        G=self.geo; lerp=lambda k: G[k][i]*(1-a)+G[k][j]*a
        return lerp('L'),lerp('R'),lerp('sag'),lerp('T'),lerp('scale')
    def apply(self,img,t,cropinfo,p,gk=0.28):
        x0,y0,Wc,H,k=cropinfo
        n=int(round((t-self.ts[0])*30)); n=int(np.clip(n,0,len(self.o)-1))
        L,R,sag,T,sc=self.at(p)
        Lo=(L-[x0,y0])*k; Ro=(R-[x0,y0])*k; Wo=np.linalg.norm(Ro-Lo)
        o=self.o[n]; act=self.act[n]
        if self.mode=='closed':
            g=gk*Wo*o; g0=0
        else:
            g0=self.g0*sc*k; g=act*(0.15*g0+gk*Wo*o)+(1-act)*g0
            # freeze source mouth: transplant reference mouth region
            A=np.zeros((2,3)); A[:,:2]=k*T[:,:2]/4.0; A[:,2]=k*(T[:,2]-[x0,y0])
            warped=cv2.warpAffine(self.refimg,A,(OW,OH),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
            c=(np.array(self.g['L'])+np.array(self.g['R']))/2
            cc=(T[:,:2]@c+T[:,2]-[x0,y0])*k; ang=np.degrees(np.arctan2(T[1,0],T[0,0]))
            Wm=self.Wm*sc*k
            m=np.zeros((OH,OW),np.float32)
            ew=self.g.get('ell_w',0.78); edx=self.g.get('ell_dx',0.0)
            cv2.ellipse(m,(int(cc[0]+edx*Wm),int(cc[1]+0.25*g0)),(int(ew*Wm),int(0.42*Wm+g0+self.lip_h*sc*k)),ang,0,360,1.0,-1)
            m=cv2.GaussianBlur(m,(0,0),max(2,0.12*Wm))[...,None]
            img=(img.astype(np.float32)*(1-m)+warped.astype(np.float32)*m).astype(np.uint8)
            if NOLS: return img
        return M.render(img,Lo,Ro,sag*k,g0,self.lip_h*sc*k,self.chin*sc*k,g,self.r[n])
# ---------- grading ----------
_vig=None
def grade(img):
    global _vig
    if _vig is None:
        yy,xx=np.mgrid[0:OH,0:OW].astype(np.float32); r=np.sqrt(((xx-OW/2)/(OW/2))**2*0.8+((yy-OH/2)/(OH/2))**2)
        _vig=(1-0.16*np.clip(r-0.35,0,None)**1.6)[...,None].astype(np.float32)
    x=img.astype(np.float32)/255
    x=x+0.05*(x-0.5)*(1-np.abs(2*x-1))          # gentle S-curve
    x=x*np.array([0.985,1.0,1.02],np.float32)    # warm (BGR)
    x=x*_vig
    return np.clip(x*255,0,255).astype(np.uint8)
def shot_frame(sh,t,lip):
    img,ci,p=plain(sh,t)
    if lip is not None: img=lip.apply(img,t,ci,p)
    return img
def main(out,t_from=0,t_to=edl.END,only=None,step=1,pngdir=None):
    shots=edl.SHOTS; lips={}
    for idx,sh in enumerate(shots):
        if sh['ls'] and (only is None or idx in only) and (not NOLS or sh['ls']['geo'] in OPEN):
            t=time.time(); lips[idx]=LipShot(sh); print('lip',sh['name'],round(time.time()-t,1),'s',flush=True)
    pipe=None
    if out:
        pipe=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{OW}x{OH}','-r','30','-i','-',
              '-c:v','libx264','-preset','medium','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',out],stdin=subprocess.PIPE)
    N=int(round(edl.END*30)); t0=time.time()
    for fi in range(int(round(t_from*30)),min(N,int(round(t_to*30))),step):
        t=fi/30
        k=max(i for i,s in enumerate(shots) if s['t0']<=t+1e-6)
        if only is not None and k not in only: continue
        sh=shots[k]
        img=shot_frame(sh,t,lips.get(k))
        if sh['xfade']>0 and t<sh['t0']+sh['xfade'] and k>0:
            w=ease((t-sh['t0'])/sh['xfade']); prev=shots[k-1]
            pimg=shot_frame(prev,t,None)
            img=(pimg.astype(np.float32)*(1-w)+img.astype(np.float32)*w).astype(np.uint8)
        img=grade(img)
        if pipe: pipe.stdin.write(img.tobytes())
        if pngdir: cv2.imwrite(f'{pngdir}/{fi:05d}.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,90])
        if fi%150==0: print(fi,round(t,2),sh['name'][:30],round(time.time()-t0,1),flush=True)
    if pipe: pipe.stdin.close(); pipe.wait()
if __name__=='__main__':
    import argparse; ap=argparse.ArgumentParser(); ap.add_argument('--out'); ap.add_argument('--from',dest='f',type=float,default=0); ap.add_argument('--to',type=float,default=edl.END)
    ap.add_argument('--only',type=str); ap.add_argument('--step',type=int,default=1); ap.add_argument('--png')
    a=ap.parse_args(); only=set(map(int,a.only.split(','))) if a.only else None
    if a.png: os.makedirs(a.png,exist_ok=True)
    main(a.out,a.f,a.to,only,a.step,a.png)
