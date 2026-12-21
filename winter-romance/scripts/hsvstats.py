import subprocess, numpy as np, cv2
S='/tmp/claude-0/s/852716883331/scratchpad'
def frame(src,t):
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',f'{S}/src/{src}.mp4','-frames:v','1','-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True).stdout
    return np.frombuffer(raw,np.uint8).reshape(1280,720,3)
# regions (x0,y0,x1,y1) in 720x1280 picked from contact sheets
regs={
 ('A_persona',8.5):{'skin':(300,330,420,450),'brick':(0,0,200,250)},
 ('A_persona',2.0):{'skin':(420,250,560,420),'brick':(0,0,150,200)},
 ('B_img0102',17.8):{'skin':(170,240,330,420),'brick':(520,30,700,250)},
 ('B_img0102',8.0):{'skin':(260,300,400,450),'brick':(560,100,700,350)},
}
for (src,t),rr in regs.items():
    f=frame(src,t); cv2.imwrite(f'{S}/work/hsv_{src[0]}_{t}.jpg', f)
    hsv=cv2.cvtColor(f,cv2.COLOR_BGR2HSV_FULL).astype(float)
    for k,(x0,y0,x1,y1) in rr.items():
        p=hsv[y0:y1,x0:x1].reshape(-1,3)
        rgb=f[y0:y1,x0:x1].reshape(-1,3)[:,::-1].mean(0)/255
        print(src[0],t,k,'H(deg)=%.0f S=%.2f V=%.2f'%(np.median(p[:,0])*360/256,np.median(p[:,1])/255,np.median(p[:,2])/255),'rgb',np.round(rgb,3))
