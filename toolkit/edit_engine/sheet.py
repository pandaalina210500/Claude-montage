import sys,importlib,numpy as np,cv2
from concurrent.futures import ProcessPoolExecutor
import engine as e
M=importlib.import_module(sys.argv[1]); fr=[float(x) for x in sys.argv[2].split(',')]; pick=sys.argv[3].split(',') if len(sys.argv)>3 and sys.argv[3] else None
tag=sys.argv[4] if len(sys.argv)>4 else 'x'
def job(i):
    s=M.S_[i]; 
    for L in s.get('layers',[]):
        if not e.is_photo(L['src']): e.prep_one((L,s['full']))
    lk=e.Look(M.W,M.H); X=e.Shot(s,M.W,M.H); o=[]
    for q in fr:
        u=q*s['dur']; t=s['start']+u; f=np.ascontiguousarray(X.frame(u,lk,t)); M.over(f,t,lk); g=lk.finish(f,1); g=cv2.resize(g,None,fx=480/M.W if M.W>M.H else 270/M.W,fy=480/M.W if M.W>M.H else 270/M.W,interpolation=cv2.INTER_AREA).copy()
        cv2.putText(g,f"{s['name']} {t:.1f}",(6,18),0,.55,(255,255,0),2); o.append(g)
    X.close(); return np.concatenate(o,1)
if __name__=='__main__':
    ids=[i for i,s in enumerate(M.S_) if not pick or any(s['name'].startswith(p) for p in pick)]
    with ProcessPoolExecutor(4) as p: R=list(p.map(job,ids))
    c=max(1,(4 if M.W>M.H else 8)//len(fr)); rows=[]
    while len(R)%c: R.append(np.zeros_like(R[0]))
    im=np.concatenate([np.concatenate(R[i:i+c],1) for i in range(0,len(R),c)],0); cv2.imwrite(fe.S+'/w/sh_{tag}.jpg',im[...,::-1],[1,88]); print(im.shape)
