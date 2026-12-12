"""Run H->N (and Y->V) repair over a frame range with temporal propagation of missed detections."""
import sys, os, cv2, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import havi2navi as HN
src,dst,rng=sys.argv[1],sys.argv[2],sys.argv[3]; a,b=map(int,rng.split('-')); os.makedirs(dst,exist_ok=True)
CUTS=[72,108,156]
imgs={i:cv2.imread(f'{src}/{i:04d}.jpg') for i in range(a,b+1)}
det={i:HN.find_H(imgs[i]) for i in imgs}
def seg_of(i): return sum(1 for c in CUTS if i>=c)
def propagate(order):
    tracks=[]; res={}
    for i in order:
        cur=list(det[i]); used=[]
        newtracks=[]
        for tr in tracks:
            if tr['seg']!=seg_of(i): continue
            x,y,w,h=tr['box']
            m=[d for d in cur if abs(d[0]-x)<0.8*w and abs(d[1]-y)<0.8*h]
            if m:
                d=m[0]; tr.update(box=d[:4],tpl=imgs[i][d[1]:d[1]+d[3],d[0]:d[0]+d[2]].copy(),d=d,miss=0); used.append(d); newtracks.append(tr); continue
            # template search
            r=int(max(30,0.7*h)); X0=max(0,x-r); Y0=max(0,y-r); X1=min(imgs[i].shape[1],x+w+r); Y1=min(imgs[i].shape[0],y+h+r)
            area=imgs[i][Y0:Y1,X0:X1]
            if area.shape[0]<=h or area.shape[1]<=w: continue
            sc=cv2.matchTemplate(area,tr['tpl'],cv2.TM_CCOEFF_NORMED); _,mx,_,loc=cv2.minMaxLoc(sc)
            if mx<0.55 or tr['miss']>12: continue
            nx,ny=X0+loc[0],Y0+loc[1]; dx,dy=nx-x,ny-y
            d=tr['d']; third=None
            if d[5] is not None: tx,ty,tw,th,cm=d[5]; third=(tx+dx,ty+dy,tw,th,cm)
            bx=d[4]; nd=(nx,ny,w,h,(bx[0]+dx,bx[1]+dy,bx[2],bx[3]),third)
            tr.update(box=(nx,ny,w,h),d=nd,miss=tr['miss']+1); used.append(nd); newtracks.append(tr)
        for d in cur:
            if not any(u is d for u in used):
                newtracks.append(dict(box=d[:4],tpl=imgs[i][d[1]:d[1]+d[3],d[0]:d[0]+d[2]].copy(),d=d,miss=0,seg=seg_of(i))); used.append(d)
        tracks=newtracks; res[i]=used
    return res
fw=propagate(range(a,b+1)); bw=propagate(range(b,a-1,-1))
log=[]
for i in range(a,b+1):
    boxes=list(fw[i])
    for d in bw[i]:
        if not any(abs(d[0]-e[0])<0.5*d[2] and abs(d[1]-e[1])<0.5*d[3] for e in boxes): boxes.append(d)
    if boxes: cv2.imwrite(f'{dst}/{i:04d}.jpg',HN.fix(imgs[i],boxes),[cv2.IMWRITE_JPEG_QUALITY,95])
    log.append(len(boxes))
print(''.join(map(str,log)))
