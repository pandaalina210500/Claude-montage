import sys, cv2, numpy as np
clip,fi,x0,y0,x1,y1,out=sys.argv[1],int(sys.argv[2]),*map(int,sys.argv[3:7]),sys.argv[7]
im=cv2.imread(f'/tmp/claude-0/s/799893087718/scratchpad/work/up/{clip}/{fi:04d}.jpg')
S=4; k=8
c=im[y0*S:y1*S,x0*S:x1*S].copy(); c=cv2.resize(c,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
ov=c.copy()
for x in range(x0,x1):
    if x%5==0:
        X=(x-x0)*k; cv2.line(ov,(X,0),(X,c.shape[0]),(0,255,255) if x%10==0 else (255,255,0),1)
        cv2.putText(c,str(x),(X+2,12),0,0.38,(0,255,255),1)
for y in range(y0,y1):
    if y%5==0:
        Y=(y-y0)*k; cv2.line(ov,(0,Y),(c.shape[1],Y),(0,255,255) if y%10==0 else (255,255,0),1)
        cv2.putText(c,str(y),(2,Y-2),0,0.38,(0,255,255),1)
c=cv2.addWeighted(c,0.6,ov,0.4,0)
cv2.imwrite(out,c)
