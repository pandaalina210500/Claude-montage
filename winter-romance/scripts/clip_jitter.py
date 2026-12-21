import sys, numpy as np, cv2, subprocess
from scipy.ndimage import gaussian_filter1d
S='/tmp/claude-0/s/852716883331/scratchpad'
def frames(p):
    raw=subprocess.run(['ffmpeg','-v','error','-i',p,'-vf','scale=540:960','-f','rawvideo','-pix_fmt','gray','-'],capture_output=True).stdout; n=540*960
    return [np.frombuffer(raw[i:i+n],np.uint8).reshape(960,540) for i in range(0,len(raw)-n+1,n)]
def jit(fr):
    path=[(0,0)]
    for a,b in zip(fr,fr[1:]):
        p0=cv2.goodFeaturesToTrack(a,400,0.01,6); p1,st,_=cv2.calcOpticalFlowPyrLK(a,b,p0,None); g=st.ravel()==1
        m,_=cv2.estimateAffinePartial2D(p0[g],p1[g],method=cv2.RANSAC,ransacReprojThreshold=1.5)
        path.append((path[-1][0]+m[0,2],path[-1][1]+m[1,2]))
    p=np.array(path); hf=p-np.stack([gaussian_filter1d(p[:,i],4,mode='nearest') for i in range(2)],1)
    return np.sqrt((hf**2).sum(1)).mean()*2
for sid in sys.argv[1:]:
    a=jit(frames(f'{S}/clips_nostab/{sid}.mov')); b=jit(frames(f'{S}/clips/{sid}.mov'))
    print(f'{sid}: no-stab {a:5.2f}px  stab {b:5.2f}px  -> {(1-b/a)*100:+4.0f}% shake removed')
