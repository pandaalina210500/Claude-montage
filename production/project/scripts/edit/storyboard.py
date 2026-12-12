import sys; sys.path.insert(0,'.'); import render_tl as R, edl, cv2, numpy as np
tiles=[]
for i,sh in enumerate(edl.SHOTS):
    t=(sh['t0']+sh['t1'])/2
    img,_,_=R.plain(sh,t); img=R.grade(img)
    tl=cv2.resize(img,(180,320)); cv2.putText(tl,sh['name'][:22],(2,12),0,0.33,(0,255,255),1); tiles.append(tl)
while len(tiles)%10: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite('storyboard.jpg',np.vstack([np.hstack(tiles[i:i+10]) for i in range(0,len(tiles),10)]))
