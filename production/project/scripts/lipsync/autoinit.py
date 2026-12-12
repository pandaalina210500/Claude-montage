import sys, numpy as np, cv2, torch, json
sys.path.insert(0,'.'); sys.path.insert(0,'../w2l'); sys.path.insert(0,'../anim'); import s3fd, lipline, lstrack as LT
torch.set_num_threads(2)
net=s3fd.load('/tmp/claude-0/s/799893087718/scratchpad/weights/s3fd.pth')
specs=json.load(open('closed_refs.json'))
tiles=[]; res={}
for name,(clip,ref,anchor) in specs.items():
    f=LT.src_frames(clip)[ref]; b=s3fd.detect(net,f,0.3)
    c=np.stack([(b[:,0]+b[:,2])/2,(b[:,1]+b[:,3])/2],1); k=int(np.argmin(np.linalg.norm(c-np.array(anchor),axis=1)))
    x0,y0,x1,y1=b[k,:4]; w=x1-x0; h=y1-y0
    cx,cy=(x0+x1)/2,y0+0.80*h; W=0.40*w
    im=LT.sr_frame(clip,ref)
    best=None
    for dy in np.arange(-0.12,0.13,0.04)*h:
        for dx in np.arange(-0.15,0.16,0.05)*w:
            r=lipline.detect(im,((cx+dx)*4,(cy+dy)*4),W*4,None,band=0.10)
            if r is None: continue
            L,R,sg,st=r; wl=np.linalg.norm(R-L)/4
            score=st*min(1,wl/(0.3*w))
            if best is None or score>best[0]: best=(score,L/4,R/4,sg/4)
    _,L,R,sg=best; res[name]=dict(clip=clip,ref=ref,L=L.round(1).tolist(),R=R.round(1).tolist(),sag=round(float(sg),1),box=[float(x0),float(y0),float(x1),float(y1)])
    vis=im.copy(); xs=np.linspace(0,1,30)
    pts=np.stack([L[0]+(R[0]-L[0])*xs, L[1]+(R[1]-L[1])*xs+sg*4*xs*(1-xs)],1)*4
    cv2.polylines(vis,[pts.astype(np.int32)],False,(0,255,0),2)
    cc=((L+R)/2*4).astype(int); Wv=int(w*4*0.6)
    t=cv2.resize(vis[max(0,cc[1]-Wv):cc[1]+Wv,max(0,cc[0]-Wv):cc[0]+Wv],(260,260)); cv2.putText(t,name,(3,14),0,0.5,(255,255,0),1); tiles.append(t)
    print(name,res[name])
json.dump(res,open('closed_geo.json','w'),indent=1)
while len(tiles)%5: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite('autoinit.jpg',np.vstack([np.hstack(tiles[i:i+5]) for i in range(0,len(tiles),5)]))
