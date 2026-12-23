"""Instagram highlight covers in the price-list style (1080x1920, object inside the central circle).
usage: highlights.py <art_dir> <out_dir>"""
import sys,os
import numpy as np
from PIL import Image,ImageDraw
art,out=sys.argv[1:3]
# file, object, size of its longest side in px
SET=[("01-price","tenge",620),("02-photo","lens",700),("03-video","play",690),("04-design","glyph",600),("05-zharnama","bottle_solo",720),("06-ai-business","network_solo",800),
 ("07-shop","bag",680),("08-combo","gift",680),("09-pikirler","bubble",680),("10-suraq-zhauap","question",660),("11-tapsyrys","plane",740),("12-men-turaly","heart_solo",660)]
W,H=1080,1920
y,x=np.mgrid[0:H,0:W]; d=np.hypot(x-W*.5,y-H*.5)/760
g=np.clip(1-d,0,1)**1.5; rgb=np.stack([10+52*g,10+53*g,11+57*g],-1)
rgb+=np.random.default_rng(1).uniform(-.8,.8,(H,W,1))          # dither against banding
BG=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
os.makedirs(out,exist_ok=True); R=[]
for name,obj,size in SET:
    a=Image.open(f"{art}/{obj}.png").convert('RGBA'); a=a.crop(a.getbbox()); k=size/max(a.size); a=a.resize((round(a.width*k),round(a.height*k)),Image.LANCZOS)
    r=max(np.hypot(px-a.width/2,py-a.height/2) for px,py in np.argwhere(np.array(a)[...,3].T>40)[::97])
    assert r<470,(name,r)                                       # stays inside the round crop
    c=BG.copy(); c.paste(a,((W-a.width)//2,(H-a.height)//2),a); c.save(f"{out}/{name}.png"); R.append(c)
# profile preview: real on-screen size (x2)
S=Image.new('RGB',(6*250+50,560),(0,0,0)); m=Image.new('L',(800,800)); ImageDraw.Draw(m).ellipse((0,0,799,799),fill=255); m=m.resize((200,200),Image.LANCZOS)
for i,c in enumerate(R):
    q=c.crop((0,420,1080,1500)).resize((200,200),Image.LANCZOS); S.paste(q,(50+i%6*250,50+i//6*260),m)
S.save(f"{out}/_preview.png")
