import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
SRC='/tmp/claude-0/s/799893087718/scratchpad/work/up/1d7e8449-pYUs4/0012.jpg'
OUT='/tmp/claude-0/s/799893087718/scratchpad/cover/cover.png'
W,H=1080,1920; DY=200
im=cv2.imread(SRC)
# 1) remove the garbled AI watermark (top-right) by inpainting
m=np.zeros(im.shape[:2],np.uint8); cv2.rectangle(m,(1205,35),(1600,530),255,-1)
im=cv2.inpaint(im,m,25,cv2.INPAINT_TELEA)
# 2) scale to width and place lower on the canvas; extend the top with a blurred reflection
s=W/im.shape[1]; img=cv2.resize(im,(W,int(round(im.shape[0]*s))),interpolation=cv2.INTER_AREA)
canvas=np.zeros((H,W,3),np.uint8)
vis=min(img.shape[0],H-DY); canvas[DY:DY+vis]=img[:vis]
top=cv2.flip(img[:DY],0); canvas[:DY]=cv2.GaussianBlur(top,(0,0),18)
# warm grade like the film
x=canvas.astype(np.float32)/255; x=x*np.array([0.985,1,1.02],np.float32); canvas=np.clip(x*255,0,255).astype(np.uint8)
# 3) gradient panels: top (title) and bottom (brand)
yy=np.arange(H,dtype=np.float32)[:,None]
a_top=np.clip(np.where(yy<470,0.86,0.86*(1-(yy-470)/190)),0,0.86)
a_bot=np.clip((yy-1640)/280,0,1)*0.80
col=np.array([28,16,52],np.float32)   # deep burgundy-brown (BGR)
c=canvas.astype(np.float32)
c=c*(1-a_top[...,None])+col*a_top[...,None]
c=c*(1-a_bot[...,None])+col*a_bot[...,None]
canvas=np.clip(c,0,255).astype(np.uint8)
# 4) typography
pil=Image.fromarray(cv2.cvtColor(canvas,cv2.COLOR_BGR2RGB)).convert('RGBA')
txt=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(txt)
SERIF='/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
import glob
fs=[f for f in glob.glob('/usr/share/fonts/**/FreeSerifBold.*',recursive=True)]
TITLE=fs[0] if fs else SERIF
INTER=[f for f in glob.glob('/usr/share/fonts/**/Inter*SemiBold*.[ot]tf',recursive=True)][0]
CREAM=(248,234,206,255); GOLD=(226,182,96,255)
def center(text,font,y,fill,track=0):
    if track:
        ws=[d.textlength(ch,font=font) for ch in text]; tw=sum(ws)+track*(len(text)-1); x=(W-tw)/2
        for ch,w in zip(text,ws): d.text((x,y),ch,font=font,fill=fill); x+=w+track
    else:
        tw=d.textlength(text,font=font); d.text(((W-tw)/2,y),text,font=font,fill=fill)
f_ep=ImageFont.truetype(INTER,38); f_t=ImageFont.truetype(TITLE,132); f_br=ImageFont.truetype(INTER,34)
center('1-БӨЛІМ',f_ep,262,GOLD,track=10)
center('БЕРЕКЕЛІ',f_t,312,CREAM)
center('ДАСТАРХАН',f_t,446,CREAM)
# ornamental divider under the title
yl=612; d.line([(390,yl),(492,yl)],fill=GOLD,width=3); d.line([(588,yl),(690,yl)],fill=GOLD,width=3)
cx=540; d.polygon([(cx,yl-16),(cx+16,yl),(cx,yl+16),(cx-16,yl)],fill=GOLD)
d.polygon([(cx-38,yl-7),(cx-31,yl),(cx-38,yl+7),(cx-45,yl)],fill=GOLD); d.polygon([(cx+38,yl-7),(cx+45,yl),(cx+38,yl+7),(cx+31,yl)],fill=GOLD)
center('RIZYQ SAUDA',f_br,1812,CREAM,track=8)
# soft shadow for legibility
sh=txt.split()[3].filter(ImageFilter.GaussianBlur(6)); shadow=Image.new('RGBA',(W,H),(10,4,8,0)); shadow.putalpha(sh.point(lambda v:int(v*0.75)))
out=Image.alpha_composite(Image.alpha_composite(pil,shadow),txt).convert('RGB')
out.save(OUT); print('saved',TITLE)
