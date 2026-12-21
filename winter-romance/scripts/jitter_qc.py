import sys, json, subprocess, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0,'/tmp/claude-0/s/852716883331/scratchpad/scripts')
import render_clips as rc
S='/tmp/claude-0/s/852716883331/scratchpad'
def track_file(path, t0, t1, scale=(540,960)):
    cmd=['ffmpeg','-v','error','-ss',str(t0),'-t',str(t1-t0),'-i',path,'-vf',f'scale={scale[0]}:{scale[1]}','-f','rawvideo','-pix_fmt','gray','-']
    raw=subprocess.run(cmd,capture_output=True).stdout; n=scale[0]*scale[1]
    fr=[np.frombuffer(raw[i:i+n],np.uint8).reshape(scale[1],scale[0]) for i in range(0,len(raw)-n+1,n)]
    path_=[(0,0,0)]
    for a,b in zip(fr,fr[1:]):
        p0=cv2.goodFeaturesToTrack(a,300,0.01,6); p1,st,_=cv2.calcOpticalFlowPyrLK(a,b,p0,None); g=st.ravel()==1
        m,_=cv2.estimateAffinePartial2D(p0[g],p1[g],method=cv2.RANSAC,ransacReprojThreshold=1.5)
        x,y,r=path_[-1]; path_.append((x+m[0,2],y+m[1,2],r+np.arctan2(m[1,0],m[0,0])))
    p=np.array(path_)
    return p
def jitter(p):  # high-frequency residual (px at 1080-wide reference)
    hf=p[:,:2]-np.stack([gaussian_filter1d(p[:,i],4,mode='nearest') for i in range(2)],1)
    return np.sqrt((hf**2).sum(1)).mean()*(1080/540)
for sh in rc.SHOTS:
    if not sh.get('stab'): continue
    t0,t1=sh['t0']+0.05,sh['t1']-0.05
    out=jitter(track_file(f'{S}/out/WINTER_ROMANCE_FINAL.mp4',t0,t1))
    # same content without stabilisation: source segment retimed identically
    s0=sh['s_in']+(t0-sh['t0'])*sh['speed']; s1=sh['s_in']+(t1-sh['t0'])*sh['speed']
    tmp=f'{S}/work/nostab_{sh["id"]}.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',str(s0),'-t',str(s1-s0),'-i',rc.SRC[sh['src']],'-vf',f'setpts=PTS/{sh["speed"]},fps=30','-an','-c:v','libx264','-crf','12',tmp])
    src=jitter(track_file(tmp,0,99))
    print(f"{sh['id']}: shake before {src:4.1f}px -> after {out:4.1f}px  ({(1-out/src)*100:3.0f}% less)")
