"""Face-motion tracking (similarity, LK optical flow) + lip-line refinement for closed mouths."""
import sys, numpy as np, cv2
sys.path.insert(0,'/tmp/claude-0/s/799893087718/scratchpad/work/anim'); import lipline
U='/root/.claude/uploads/7eb840ad-95cd-5df6-bcc9-fc06fb96cd2a/'
UP='/tmp/claude-0/s/799893087718/scratchpad/work/up/'
_cache={}
def src_frames(clip):
    if clip not in _cache:
        cap=cv2.VideoCapture(U+clip+'.mp4'); fr=[]
        while True:
            ok,f=cap.read()
            if not ok: break
            fr.append(f)
        _cache[clip]=fr
    return _cache[clip]
def sr_frame(clip,i): return cv2.imread(f'{UP}{clip}/{i:04d}.jpg')

def apply(T,p): p=np.asarray(p,float); return T[:,:2]@p+T[:,2]
def compose(A,B):  # A after B
    A3=np.vstack([A,[0,0,1]]); B3=np.vstack([B,[0,0,1]]); return (A3@B3)[:2]
def region_mask(shape,T,c,W,open_mouth):
    m=np.zeros(shape[:2],np.uint8)
    # face region around mouth in ref coords: from -1.1W above to +1.0W below, +-1.15W wide
    pts=np.array([[c[0]-1.15*W,c[1]-1.1*W],[c[0]+1.15*W,c[1]-1.1*W],[c[0]+1.15*W,c[1]+1.0*W],[c[0]-1.15*W,c[1]+1.0*W]])
    pp=np.array([apply(T,p) for p in pts]).astype(np.int32); cv2.fillConvexPoly(m,pp,255)
    if open_mouth:
        cc=apply(T,c); s=np.sqrt(abs(np.linalg.det(T[:,:2])))
        cv2.ellipse(m,(int(cc[0]),int(cc[1]+0.15*W*s)),(int(0.7*W*s),int(0.55*W*s)),0,0,360,0,-1)
    return m
def est(g0,g1,mask):
    p0=cv2.goodFeaturesToTrack(g0,250,0.005,3,mask=mask,blockSize=5)
    if p0 is None or len(p0)<6: return None
    p1,st,_=cv2.calcOpticalFlowPyrLK(g0,g1,p0,None,winSize=(21,21),maxLevel=3)
    pb,st2,_=cv2.calcOpticalFlowPyrLK(g1,g0,p1,None,winSize=(21,21),maxLevel=3)
    ok=(st[:,0]==1)&(st2[:,0]==1)&(np.linalg.norm(pb-p0,axis=2)[:,0]<0.6)
    if ok.sum()<6: return None
    A,inl=cv2.estimateAffinePartial2D(p0[ok],p1[ok],method=cv2.RANSAC,ransacReprojThreshold=1.0)
    return A
def track(clip, idxs, ref, L, R, sag, open_mouth=False, refine=True):
    """idxs: source frame index per output frame. ref: source frame index with geometry (source px).
    Returns per output frame dict arrays: L,R,sag,T (ref->frame) in source px."""
    fr=src_frames(clip); L=np.array(L,float); R=np.array(R,float); W=np.linalg.norm(R-L); c=(L+R)/2
    uniq=sorted(set(idxs)|{ref}); lo,hi=min(uniq),max(uniq)
    gray={i:cv2.cvtColor(fr[i],cv2.COLOR_BGR2GRAY) for i in range(lo,hi+1)}
    T={ref:np.array([[1,0,0],[0,1,0]],float)}
    for direction in (1,-1):
        i=ref
        while lo<=i+direction<=hi:
            j=i+direction
            A=est(gray[i],gray[j],region_mask(gray[i].shape,T[i],c,W,open_mouth))
            if A is None: A=np.array([[1,0,0],[0,1,0]],float)
            T[j]=compose(A,T[i]); i=j
    geo={}
    for i in range(lo,hi+1):
        Li=apply(T[i],L); Ri=apply(T[i],R); s=np.sqrt(abs(np.linalg.det(T[i][:,:2]))); geo[i]=[Li,Ri,sag*s]
    if refine and not open_mouth:
        # sequential lip-line tracking: predict with frame-to-frame motion, correct with detection on SR frame
        def det(i,Li,Ri,sg):
            im=sr_frame(clip,i)
            if im is None: return None
            r=lipline.detect(im,(Li+Ri)/2*4,np.linalg.norm(Ri-Li)*4,(Li*4,Ri*4,sg*4))
            if r is None: return None
            L2,R2,sag2,stg=r; L2=L2/4; R2=R2/4; sag2=sag2/4
            Wp=np.linalg.norm(Ri-Li); W2=np.linalg.norm(R2-L2)
            if abs(W2-Wp)>0.3*Wp or np.linalg.norm((L2+R2)/2-(Li+Ri)/2)>0.3*Wp: return None
            return L2,R2,sag2
        for direction in (1,-1):
            i=ref; cur=[L.copy(),R.copy(),sag]
            while lo<=i+direction<=hi:
                j=i+direction
                rel=compose(T[j],np.linalg.inv(np.vstack([T[i],[0,0,1]]))[:2])
                s=np.sqrt(abs(np.linalg.det(rel[:,:2])))
                pL,pR,ps=apply(rel,cur[0]),apply(rel,cur[1]),cur[2]*s
                d=det(j,pL,pR,ps)
                if d is not None: pL,pR,ps=0.3*pL+0.7*d[0],0.3*pR+0.7*d[1],0.4*ps+0.6*d[2]
                cur=[pL,pR,ps]; geo[j]=[pL,pR,ps]; i=j
    # temporal smoothing over source frames
    ks=list(range(lo,hi+1)); arr=np.array([np.r_[geo[k][0],geo[k][1],geo[k][2]] for k in ks])
    if len(ks)>=3:
        pad=np.pad(arr,((1,1),(0,0)),mode='edge'); arr=(pad[:-2]+2*pad[1:-1]+pad[2:])/4
    out=dict(L=[],R=[],sag=[],T=[],scale=[])
    for i in idxs:
        a=arr[i-lo]; out['L'].append(a[:2]); out['R'].append(a[2:4]); out['sag'].append(a[4]); out['T'].append(T[i])
        out['scale'].append(np.sqrt(abs(np.linalg.det(T[i][:,:2]))))
    return {k:np.array(v) for k,v in out.items()}
