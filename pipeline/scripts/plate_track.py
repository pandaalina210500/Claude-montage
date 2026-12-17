import sys, subprocess, numpy as np, cv2, json
src, out = sys.argv[1], sys.argv[2]; W,H=720,1280
p = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-f","rawvideo","-pix_fmt","gray","-"], stdout=subprocess.PIPE)
tpl0 = None; cx, cy, sc = 364.5, 728.5, 1.0; rec=[]; fr=0
while True:
    b = p.stdout.read(W*H)
    if len(b)<W*H: break
    g = np.frombuffer(b,np.uint8).reshape(H,W).astype(np.float32)
    if tpl0 is None:
        tpl0 = g[716:741, 304:425].copy()
    best=(-2,None)
    for s in np.arange(sc-0.04, sc+0.041, 0.01):
        t = cv2.resize(tpl0, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        th, tw = t.shape
        x0=int(cx-tw/2-40); y0=int(cy-th/2-40); x1=int(cx+tw/2+40); y1=int(cy+th/2+40)
        x0=max(0,x0); y0=max(0,y0); x1=min(W,x1); y1=min(H,y1)
        r = cv2.matchTemplate(g[y0:y1,x0:x1], t, cv2.TM_CCOEFF_NORMED)
        _,mv,_,ml = cv2.minMaxLoc(r)
        if mv>best[0]: best=(mv,(x0+ml[0]+tw/2, y0+ml[1]+th/2, s))
    score,(nx,ny,ns)=best
    cx,cy,sc = nx,ny,ns
    rec.append([fr,cx,cy,sc,score]); fr+=1
json.dump(rec, open(out,"w"))
a=np.array(rec); print("frames",len(a),"score min/median",a[:,4].min().round(3),np.median(a[:,4]).round(3),"scale range",a[:,3].min().round(2),a[:,3].max().round(2), "x range", a[:,1].min().round(), a[:,1].max().round(), "y range", a[:,2].min().round(), a[:,2].max().round())
