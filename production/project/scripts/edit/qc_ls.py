import sys; sys.path.insert(0,'.'); import render_tl as R, edl, cv2, numpy as np
which=[int(x) for x in sys.argv[1].split(',')] if len(sys.argv)>1 else [i for i,s in enumerate(edl.SHOTS) if s['ls']]
for idx in which:
    sh=edl.SHOTS[idx]; lip=R.LipShot(sh); tiles=[]
    n=int(round((sh['t1']-sh['t0'])*30))
    for k in range(0,n,3):
        t=sh['t0']+k/30
        img,ci,p=R.plain(sh,t); out=lip.apply(img,t,ci,p)
        x0,y0,Wc,H,kk=ci; L,Rr,sag,T,sc=lip.at(p)
        c=((L+Rr)/2-[x0,y0])*kk; Wm=np.linalg.norm(Rr-L)*kk
        a=int(c[0]-1.1*Wm); b=int(c[1]-0.8*Wm); crop=out[max(0,b):b+int(1.8*Wm),max(0,a):a+int(2.2*Wm)]
        tl=cv2.resize(crop,(176,144)); n_=int(np.clip(round((t-lip.ts[0])*30),0,len(lip.o)-1))
        cv2.rectangle(tl,(0,138),(int(176*lip.o[n_]),143),(0,255,0),-1)
        cv2.putText(tl,f'{t:.2f} o{lip.o[n_]:.2f}',(2,12),0,0.4,(0,255,255),1); tiles.append(tl)
    while len(tiles)%10: tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(f'qc/ls_{idx:02d}.jpg',np.vstack([np.hstack(tiles[i:i+10]) for i in range(0,len(tiles),10)]))
    print('qc',sh['name'],flush=True)
