# decode scenes to memmaps, track phone screen (s4) and the hero frame (s1)
import cv2,numpy as np,json
for k in range(1,6):
    c=cv2.VideoCapture(f'src/s{k}.mp4');F=[]
    while True:
        ok,f=c.read()
        if not ok:break
        F.append(f)
    np.save(f'work/s{k}.npy',np.stack(F));print(k,len(F))
    if k==1: S1=F
    if k==4: S4=F
# phone
R=[]
for f in S4[:74]:
    h=cv2.cvtColor(f,cv2.COLOR_BGR2HSV)
    m=((h[...,0]>112)&(h[...,0]<172)&(h[...,1]>60)&(h[...,2]>55)).astype(np.uint8)
    m[:,480:]=0;m[:300]=0;m[950:]=0
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((7,7)));m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((25,25)))
    n,l,s,_=cv2.connectedComponentsWithStats(m)
    b=max((k for k in range(1,n) if 1.5<s[k][3]/s[k][2]<3),key=lambda k:s[k][4],default=None)
    if b is None: R.append(None);continue
    cnt,_=cv2.findContours((l==b).astype(np.uint8),0,2);r=cv2.minAreaRect(max(cnt,key=cv2.contourArea))
    p=cv2.boxPoints(r);s_=p.sum(1);d=np.diff(p,axis=1)[:,0]
    R.append([p[s_.argmin()].tolist(),p[d.argmin()].tolist(),p[s_.argmax()].tolist(),p[d.argmax()].tolist()])
for i,r in enumerate(R):
    if r: 
        q=np.array(r);w=np.linalg.norm(q[1]-q[0]);h=np.linalg.norm(q[3]-q[0])
        if i%6==0 or i>66: print(i,q.round().tolist(),round(h/w,2))
json.dump(R,open('work/phone.json','w'))
# hero frame in s1: LK + homography from frame 12
g0=cv2.cvtColor(S1[12],cv2.COLOR_BGR2GRAY);mask=np.zeros_like(g0);q0=np.float32([[114,169],[310,199],[310,445],[114,427]]);cv2.fillConvexPoly(mask,q0.astype(int),255)
p0=cv2.goodFeaturesToTrack(g0,200,0.01,6,mask=mask);H=[]
for f in S1[:26]:
    p,st,_=cv2.calcOpticalFlowPyrLK(g0,cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),p0,None,winSize=(31,31),maxLevel=4)
    M,_=cv2.findHomography(p0[st==1],p[st==1],cv2.RANSAC,3)
    H.append(cv2.perspectiveTransform(q0[None],M)[0].tolist())
print(np.round(H[0]).tolist(),np.round(H[-1]).tolist());json.dump(H,open('work/hero.json','w'))
