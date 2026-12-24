import sys;sys.path.insert(0,'work')
import render as R;from render import *
def save(x,p):
    g=np.random.default_rng(1).normal(0,.006,(H,W,1)).astype(np.float32);cv2.imwrite(p,(np.clip(x+g,0,1)*255+.5).astype(np.uint8))
def logo(x,y,size=62):
    fl=ImageFont.truetype(SM,size);tr=6;w=sum(fl.getlength(c)+tr for c in LG)+size*.95;cx=540-w/2
    for i,c in enumerate(LG):
        if c!=' ':T(c,SM,size,GOLD if 6<=i<=7 else CREAM,cx,y,0).draw(x,5)
        cx+=fl.getlength(c)+tr
    heart(x,cx+size*.62,y-size*.30,1,size/100)
def topfill(f,n):
    # extend the ceiling upward with a soft dark blur instead of a mirrored copy
    r=f[n:n+60].astype(np.float32).mean(0,keepdims=True);r=cv2.GaussianBlur(r,(0,0),90,sigmaY=1)
    g=f.astype(np.float32);k=np.clip((np.arange(H)-n)/70,0,1)[:,None,None];k=k*k*(3-2*k);v=np.clip(np.arange(H)/n,0,1)[:,None,None]*.75+.1
    return np.uint8(g*k+(r*v)*(1-k))
def calm(x,t,a,b,cx,cy,rx,ry):
    y=x.copy();particles(y,t,a,b);m=np.clip(np.hypot((xx-cx)/rx,(yy-cy)/ry)-1,0,1)[...,None];x[:]=x*(1-m)+y*m
def put(x,*a,**k):T(*a,0,**k).draw(x,5)
if sys.argv[1]=='cover':
    f,_=cam(np.array(S[1][44]),1.0);f=np.roll(f,0,0)
    M=np.float32([[1.0,0,0],[0,1.0,190]]);f=cv2.warpAffine(f,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
    f=topfill(f,190);x=grade(f,0,1.03);calm(x,2.,.8,.07,540,560,230,330);x*=VIG
    x*=1-(.86*np.clip((yy-960)/330,0,1)**1.1)[...,None];x*=1-(.80*np.clip((330-yy)/200,0,1))[...,None]
    logo(x,292,52)
    put(x,'AI арқылы',SB,150,CREAM,540,1180,anchor='c')
    put(x,'табыс табу',SBI,196,GOLD,540,1360,anchor='c',glow=.3)
    x[1432:1435,240:840]=np.float32([.58,.80,.93])*.95
    put(x,'Бастауға арналған 3 қадам',M6,50,CREAM,540,1520,anchor='c')
    save(x,'out/02_REELS_COVER.png')
else:
    t=14.0;ts=2.35;z=1.06;f,M=cam(np.array(S[4][round(ts*24)]),z,(470,300));
    M2=np.float32([[1,0,0],[0,1,300]]);f=cv2.warpAffine(f,M2,(W,H),borderMode=cv2.BORDER_REFLECT);f=topfill(f,300);x=grade(f,-.004,.98)
    q=cv2.transform(PH[round(ts*24)][None],M)[0]+[0,300];c=SCRS[0].astype(np.float32)/255
    cv2.rectangle(c,(150,30),(270,58),(.02,.02,.02),-1);cv2.circle(c,(150,44),14,(.02,.02,.02),-1,cv2.LINE_AA);cv2.circle(c,(270,44),14,(.02,.02,.02),-1,cv2.LINE_AA)
    quad_draw(x,c,PM,q,1,shadow=False);calm(x,6.,.8,.07,540,700,300,420);x*=VIG
    x*=1-(.93*np.clip((yy-960)/260,0,1))[...,None];x*=1-(.5*np.clip((400-yy)/130,0,1)**.8)[...,None]
    logo(x,215)
    put(x,'ЖАҢА REELS',M6,34,GOLD,540,300,anchor='c',track=8)
    put(x,'AI арқылы ақша табуды',SB,92,CREAM,540,1215,anchor='c')
    put(x,'неден бастауға болады?',SBI,100,GOLD,540,1325,anchor='c',glow=.2)
    x[1372:1375,300:780]=np.float32([.58,.80,.93])*.95
    put(x,'3 қарапайым қадам',M6,44,CREAM,540,1446,anchor='c')
    w,h=560,112;m=Image.new('L',(w*2,h*2));ImageDraw.Draw(m).rounded_rectangle((0,0,w*2-1,h*2-1),h,255);m=np.array(m.resize((w,h),Image.LANCZOS),np.float32)[...,None]/255
    X0,Y0=260,1500;x[Y0:Y0+h,X0:X0+w]=x[Y0:Y0+h,X0:X0+w]*(1-m)+(goldgrad(w,h)[...,::-1]/255).astype(np.float32)*m
    b=T('Профильден көр',M6,46,(28,20,16),540,1573,0,anchor='c');b.sh*=0;b.draw(x,5)
    put(x,'@kenesbaialina_2121',M6,36,CREAM,540,1672,anchor='c')
    save(x,'out/03_STORIES.png')
