"""Repair AI-generated 'HAVI' label text to the correct 'NAVI' brand on G (gherkin/jam) SR frames:
detect the blue oval badges, find the white letter 'H' and redraw it as 'N' (crossbar removed, diagonal added)."""
import cv2, numpy as np, sys, os
def is_H(g):
    hh,hw=g.shape
    if hh<4 or hw<4: return False
    c3=max(1,hw//4); left=g[:,:c3].mean(); right=g[:,-c3:].mean(); mid=g[:,c3:-c3] if hw>2*c3 else g
    mt=mid[:hh//4].mean(); mb=mid[-hh//4:].mean(); mm=mid[hh*3//8:hh*5//8].mean()
    return left>0.6 and right>0.6 and mt<0.35 and mb<0.35 and mm>0.45 and 0.45<hw/hh<1.2
def find_H(img,relaxed=False):
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV); Hh,S,V=cv2.split(hsv)
    blue=((Hh>=98)&(Hh<=128)&(S>110)&(V>35)&(V<215)).astype(np.uint8)
    white=((S<80)&(V>165)).astype(np.uint8) if not relaxed else ((S<115)&(V>125)).astype(np.uint8)
    m,l2,s2,_=cv2.connectedComponentsWithStats(white)
    out=[]
    for j in range(1,m):
        x,y,w,h,a=s2[j]
        if h<18 or h>500 or a<0.25*w*h: continue
        g=(l2[y:y+h,x:x+w]==j).astype(np.uint8)
        if not is_H(g): continue
        # must sit on a blue badge: ring around letter mostly blue
        ex=int(0.35*h); X0=max(0,x-ex); Y0=max(0,y-ex); X1=min(img.shape[1],x+w+ex); Y1=min(img.shape[0],y+h+ex)
        ring=np.ones((Y1-Y0,X1-X0),bool); ring[y-Y0:y-Y0+h,x-X0:x-X0+w]=False
        nonw=ring&(white[Y0:Y1,X0:X1]==0)
        if nonw.sum()<10 or blue[Y0:Y1,X0:X1][nonw].mean()<0.55: continue
        # letters to the right with similar height: A, V/Y, I
        right=[(s2[k][0],k) for k in range(1,m) if s2[k][0]>x+w*0.8 and s2[k][0]<x+w*5 and abs(s2[k][1]-y)<0.3*h and 0.7*h<s2[k][3]<1.35*h]
        right.sort(); third=None
        if len(right)>=2:
            k=right[1][1]; tx,ty,tw,th,_=s2[k]
            if tx+tw<img.shape[1]-2: third=(tx,ty,tw,th,(l2[ty:ty+th,tx:tx+tw]==k).astype(np.uint8))
        out.append((x,y,w,h,(X0,Y0,X1-X0,Y1-Y0),third))
    if not out and not relaxed: return find_H(img,True)
    return out
def fixV(img,box):
    x,y,w,h,cm=box; pad=max(3,int(0.1*h))
    sub=img[y-pad:y+h+pad,x-pad:x+w+pad]; roi=sub.astype(np.float32)
    hsv=cv2.cvtColor(sub,cv2.COLOR_BGR2HSV); white=((hsv[...,1]<115)&(hsv[...,2]>125)).astype(np.uint8)
    g=white[pad:pad+h,pad:pad+w]
    g=cm.astype(np.uint8); top=g[int(0.15*h)]>0
    runs=[];i=0
    while i<w:
        if top[i]:
            j=i
            while j<w and top[j]: j+=1
            runs.append((i,j)); i=j
        else: i+=1
    if len(runs)<2 or (runs[-1][0]-runs[0][1])<0.25*w: return img
    sw=float(np.mean([b-a for a,b in (runs[0],runs[-1])]))
    xl=runs[0][0]; xr=runs[-1][1]
    # Y has a vertical stem in its lower part; skip if lower half already tapers like a V
    lower=g[int(h*0.7):]; widths=lower.sum(1)
    if widths.size==0 or widths.std()>0.25*max(1,widths.mean()): return img
    bluecol=np.median(roi[white==0],axis=0); whitecol=np.median(roi[white==1],axis=0)
    m=np.zeros(white.shape,np.float32); m[pad:pad+h,pad:pad+w]=cm
    m=cv2.dilate(m,np.ones((5,5),np.uint8))
    m=cv2.GaussianBlur(m,(0,0),0.8)[...,None]
    roi=roi*(1-m)+bluecol*m
    ss=4; dm=np.zeros((roi.shape[0]*ss,roi.shape[1]*ss),np.uint8); cx=pad+(xl+xr)/2; bw=sw*0.95
    for poly in ([[pad+xl,pad],[pad+xl+sw,pad],[cx+bw/2,pad+h],[cx-bw/2,pad+h]],[[pad+xr-sw,pad],[pad+xr,pad],[cx+bw/2,pad+h],[cx-bw/2,pad+h]]):
        cv2.fillConvexPoly(dm,(np.array(poly,np.float32)*ss).astype(np.int32),255)
    d=cv2.resize(dm,(roi.shape[1],roi.shape[0]),interpolation=cv2.INTER_AREA).astype(np.float32)[...,None]/255
    roi=roi*(1-d)+whitecol*d
    img=img.copy(); img[y-pad:y+h+pad,x-pad:x+w+pad]=np.clip(roi,0,255).astype(np.uint8); return img
def fix(img,boxes):
    img=img.copy()
    for (x,y,w,h,badge,third) in boxes:
        if third is not None and third[3]>70: img=fixV(img,third)
        pad=max(2,int(0.08*h))
        roi=img[y-pad:y+h+pad,x-pad:x+w+pad].astype(np.float32)
        hsv=cv2.cvtColor(img[y-pad:y+h+pad,x-pad:x+w+pad],cv2.COLOR_BGR2HSV)
        white=((hsv[...,1]<115)&(hsv[...,2]>125)).astype(np.uint8)
        # stem width from left column run
        g=white[pad:pad+h,pad:pad+w]; prof=g.mean(0); sw=int(max(2,np.argmax(prof<0.5) if (prof<0.5).any() else w//3))
        sw=int(np.clip(sw,0.18*w,0.36*w))
        bluecol=np.median(roi[white==0],axis=0) if (white==0).sum()>10 else np.array([120,40,20],np.float32)
        whitecol=np.median(roi[white==1],axis=0)
        # paint the gap between stems blue (removes crossbar), keep stems
        mask=np.zeros(roi.shape[:2],np.float32)
        cv2.rectangle(mask,(pad+sw,pad-1),(pad+w-sw-1,pad+h),1.0,-1)
        mask=cv2.GaussianBlur(mask,(0,0),0.8)[...,None]
        roi=roi*(1-mask)+bluecol*mask
        # diagonal stroke top-left -> bottom-right (N), drawn at 4x supersampling
        ss=4; dm=np.zeros((roi.shape[0]*ss,roi.shape[1]*ss),np.uint8)
        poly=np.array([[pad,pad],[pad+sw*1.15,pad],[pad+w,pad+h],[pad+w-sw*1.15,pad+h]],np.float32)*ss
        cv2.fillConvexPoly(dm,poly.astype(np.int32),255)
        # restore stems over diagonal ends
        dmask=cv2.resize(dm,(roi.shape[1],roi.shape[0]),interpolation=cv2.INTER_AREA).astype(np.float32)[...,None]/255
        roi=roi*(1-dmask)+whitecol*dmask
        stems=np.zeros(roi.shape[:2],np.float32); stems[pad:pad+h,pad:pad+sw]=g[:,:sw]; stems[pad:pad+h,pad+w-sw:pad+w]=g[:,w-sw:]
        stems=cv2.GaussianBlur(stems,(0,0),0.6)[...,None]
        roi=roi*(1-stems)+whitecol*stems
        img[y-pad:y+h+pad,x-pad:x+w+pad]=np.clip(roi,0,255).astype(np.uint8)
    return img
if __name__=='__main__':
    src,dst,frames=sys.argv[1],sys.argv[2],sys.argv[3]
    os.makedirs(dst,exist_ok=True); a,b=map(int,frames.split('-')); log=[]
    for i in range(a,b+1):
        im=cv2.imread(f'{src}/{i:04d}.jpg'); bx=find_H(im)
        if bx: cv2.imwrite(f'{dst}/{i:04d}.jpg',fix(im,bx),[cv2.IMWRITE_JPEG_QUALITY,95])
        log.append((i,len(bx)))
    print(log)
