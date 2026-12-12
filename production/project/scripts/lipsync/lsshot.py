"""Per-shot lip-sync: tracking + audio-driven mouth rendering on SR (x4) frames."""
import sys, json, numpy as np, cv2, soundfile as sf
sys.path.insert(0,'/tmp/claude-0/s/799893087718/scratchpad/work/anim'); sys.path.insert(0,'/tmp/claude-0/s/799893087718/scratchpad/work/ls')
import mouthanim as M, lstrack as LT
VT='/tmp/claude-0/s/799893087718/scratchpad/work/voicetl/'
LINES=json.load(open(VT+'lines.json'))
S=4
def activity(t,segs,ramp=0.06):
    a=np.zeros_like(t)
    for s0,s1 in segs:
        a=np.maximum(a,np.clip(np.minimum((t-(s0-0.05))/ramp,((s1+0.03)-t)/ramp),0,1))
    return a
class Shot:
    def __init__(self, clip, idxs, ref, L, R, sag, line, t_line, mode='closed', g0=0, lip_h=None, chin=None, gk=0.28, open_k=(0.15,1.0), style=None):
        """idxs: source frame per output frame; t_line: audio time (s, in processed line) for output frame 0."""
        self.clip=clip; self.idxs=list(idxs); self.mode=mode; self.ref=ref
        W=np.linalg.norm(np.array(R)-np.array(L))
        self.lip_h=lip_h if lip_h else 0.17*W; self.chin=chin if chin else 0.75*W; self.g0=g0; self.style=style
        self.geo=LT.track(clip,self.idxs,ref,L,R,sag,open_mouth=(mode=='open'))
        x,sr=sf.read(VT+line+'.wav'); info=LINES[line]
        ft=t_line+np.arange(len(self.idxs))/30
        o,r=M.visemes(x,sr,ft,words=info.get('words'))
        act=activity(ft,info['segs'])
        self.o=o*act; self.r=r*act; self.act=act; self.ft=ft
        Ws=np.linalg.norm(self.geo['R']-self.geo['L'],axis=1)
        sc=self.geo['scale']
        if mode=='closed':
            self.g=gk*Ws*S*self.o
        else:
            a,b=open_k; self.g=act*(a*g0*sc*S+b*gk*Ws*S*self.o)+(1-act)*g0*sc*S
        self.refimg=LT.sr_frame(clip,ref) if mode=='open' else None
        self.Lref=np.array(L); self.Rref=np.array(R)
    def frame(self,k,img=None):
        i=self.idxs[k]
        im=LT.sr_frame(self.clip,i) if img is None else img
        G=self.geo; L=G['L'][k]*S; R=G['R'][k]*S; sag=G['sag'][k]*S; sc=G['scale'][k]
        if self.mode=='open':
            T=G['T'][k].copy(); T[:,2]*=S
            if i!=self.ref:
                warped=cv2.warpAffine(self.refimg,T,(im.shape[1],im.shape[0]),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
                W=np.linalg.norm(self.Rref-self.Lref)*S; c=(self.Lref+self.Rref)/2*S
                m=np.zeros(im.shape[:2],np.float32)
                cc=T[:,:2]@c+T[:,2]; ang=np.degrees(np.arctan2(T[1,0],T[0,0]))
                ax=(int(0.78*W*sc),int((0.42*W+self.g0*S+self.lip_h*S)*sc))
                cv2.ellipse(m,(int(cc[0]),int(cc[1]+0.25*self.g0*S*sc)),ax,ang,0,360,1.0,-1)
                m=cv2.GaussianBlur(m,(0,0),max(2,0.12*W*sc))[...,None]
                im=(im.astype(np.float32)*(1-m)+warped.astype(np.float32)*m).astype(np.uint8)
        g=self.g[k]
        return M.render(im,L,R,sag,self.g0*S*sc if self.mode=='open' else 0,self.lip_h*S*sc,self.chin*S*sc,g,self.r[k],style=self.style)
    def qc_sheet(self,path,step=2,ks=None,cols=8):
        ks=ks if ks is not None else range(0,len(self.idxs),step); tiles=[]
        for k in ks:
            f=self.frame(k); G=self.geo; c=(G['L'][k]+G['R'][k])/2*S; W=np.linalg.norm(G['R'][k]-G['L'][k])*S
            x0=int(c[0]-1.0*W); y0=int(c[1]-0.7*W); crop=f[max(0,y0):y0+int(1.5*W),max(0,x0):x0+int(2*W)]
            t=cv2.resize(crop,(240,180)); cv2.putText(t,f'{k} {self.o[k]:.2f}',(3,14),0,0.5,(255,255,0),1); tiles.append(t)
        while len(tiles)%cols: tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(path,np.vstack([np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]))
def idx_map(t_in,speed,n,nsrc):
    return [min(nsrc-1,int(round((t_in+k/30*speed)*24))) for k in range(n)]
