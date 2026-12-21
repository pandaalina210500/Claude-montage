import subprocess, numpy as np, sys
S='/tmp/claude-0/s/852716883331/scratchpad'
def frame(src,t):
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',f'{S}/src/{src}.mp4','-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
    return np.frombuffer(raw,np.uint8).reshape(1280,720,3).astype(np.float32)/255
pts={'A_persona':[0.5,1.5,2.9,5.0,6.5,8.5,10.0],'B_img0102':[0.8,1.8,8.0,10.0,17.0,18.5,20.0,27.0]}
for src,ts in pts.items():
    for t in ts:
        f=frame(src,t)
        low=f[800:,:,:].reshape(-1,3)
        mx=low.max(1); mn=low.min(1); lum=low.mean(1)
        snow=low[(lum>np.percentile(lum,60))&((mx-mn)<0.12)]
        allp=f.reshape(-1,3); L=0.2126*allp[:,0]+0.7152*allp[:,1]+0.0722*allp[:,2]
        # pink roses: r high, g low, b mid
        r,g,b=allp[:,0],allp[:,1],allp[:,2]
        pink=allp[(r>0.6)&(r-g>0.25)&(b>g)]
        print(f"{src[:1]} {t:5.1f} snow rgb={np.round(snow.mean(0),3)} n={len(snow)} | L p5={np.percentile(L,5):.3f} p50={np.percentile(L,50):.3f} p95={np.percentile(L,95):.3f} p99.5={np.percentile(L,99.5):.3f} clip={np.mean(L>0.98):.3f} | pink={np.round(pink.mean(0),3) if len(pink) else None}")
