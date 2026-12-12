import numpy as np, cv2
def detect(img_sr, c_pred, W_pred, prev=None, S=4, band=0.13, thr=0.38):
    """img_sr: SR frame (x4). c_pred, W_pred in SR px. prev: (L,R,sag) previous in SR px.
    returns (L,R,sag,strength) in SR px or None"""
    cx,cy=c_pred; hw=int(0.95*W_pred); hh=int(0.42*W_pred)
    x0,y0=int(cx-hw),int(cy-hh); x1,y1=int(cx+hw),int(cy+hh)
    H,Wd=img_sr.shape[:2]; x0=max(0,x0); y0=max(0,y0); x1=min(Wd,x1); y1=min(H,y1)
    roi=img_sr[y0:y1,x0:x1]
    g=cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY).astype(np.float32)
    g=cv2.GaussianBlur(g,(0,0),1.5)
    skin=np.median(g)
    D=np.clip(skin-g,0,255)
    # ridge enhancement: dark line thinner than ~0.06W
    k=max(3,int(0.05*W_pred)|1)
    D=D-cv2.blur(D,(1,k*3))*0.5
    h,w=D.shape
    if prev is not None:
        L,R,sag=prev
        xs=np.arange(w)+x0
        u=np.clip((xs-L[0])/max(1,(R[0]-L[0])),0,1)
        yc=L[1]+(R[1]-L[1])*u+sag*4*u*(1-u)-y0
    else:
        yc=np.full(w,cy-y0)
    win=int(band*W_pred)
    ys=np.zeros(w); s=np.zeros(w)
    for x in range(w):
        a=int(max(0,yc[x]-win)); b=int(min(h,yc[x]+win+1))
        if b-a<3: continue
        col=D[a:b,x]; j=int(np.argmax(col)); ys[x]=a+j; s[x]=col[j]
    if s.max()<8: return None
    valid=s>thr*np.percentile(s,95)
    # contiguous run nearest to predicted centre
    cxl=int(cx-x0); runs=[];i=0
    while i<w:
        if valid[i]:
            j=i
            while j<w and (valid[j] or (j+1<w and valid[j+1]) or (j+2<w and valid[j+2])): j+=1
            runs.append((i,j)); i=j
        else: i+=1
    if not runs: return None
    best=min(runs,key=lambda r: 0 if r[0]<=cxl<=r[1] else min(abs(r[0]-cxl),abs(r[1]-cxl)))
    a,b=best
    if b-a<0.3*W_pred: return None
    xx=np.arange(a,b); wts=s[a:b]
    co=np.polyfit(xx,ys[a:b],2,w=np.sqrt(np.maximum(wts,1e-3)))
    yl=np.polyval(co,a); yr=np.polyval(co,b-1); ym=np.polyval(co,(a+b-1)/2)
    L=np.array([a+x0,yl+y0]); R=np.array([b-1+x0,yr+y0]); sag=ym-(yl+yr)/2
    return L,R,sag,float(np.mean(wts))
