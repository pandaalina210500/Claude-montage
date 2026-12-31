import numpy as np, soundfile as sf, os
from scipy.signal import butter,sosfilt
SR=48000; O=os.environ.get('EDIT_WORK','.')+'/mus/sfx'; os.makedirs(O,exist_ok=True); r=np.random.default_rng(3)
def bp(x,a,b): return sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
def lp(x,a): return sosfilt(butter(2,a,'low',fs=SR,output='sos'),x)
def T(d): return np.arange(int(d*SR))/SR
def W(n,x,p=-3):
    x=np.asarray(x); x=x/np.abs(x).max()*10**(p/20); k=min(400,len(x)//4); x[-k:]*=np.linspace(1,0,k); sf.write(f'{O}/{n}.wav',np.stack([x,x],1).astype('float32'),SR)
ch=lambda f: 2*np.pi*np.cumsum(f)/SR
def sweep(d,f0,f1,shape):      # moving band-pass noise by crossfading fixed bands
    t=T(d); n=r.normal(0,1,len(t)); fs=np.geomspace(200,9000,14); c=f0*(f1/f0)**(t/d); y=0
    for f in fs: y=y+bp(n,f*.8,min(f*1.25,20000))*np.exp(-(np.log2(c/f)/.6)**2)
    return y*shape(t/d)
W('whoosh',sweep(.38,400,5000,lambda u:np.sin(np.pi*u)**2),-6)
W('rewind',np.concatenate([sweep(.35,3000,900,lambda u:.6+.4*np.sin(u*90))+.35*np.sin(ch(900+700*np.sin(T(.35)*70)+1500*(1-T(.35)/.35)))*.4]),-8)
def boom(d,f0,f1,cl):
    t=T(d); return np.tanh(2.2*np.sin(ch(f1+(f0-f1)*np.exp(-t*14)))*np.exp(-t*3.2/d*1.4))+cl*lp(r.normal(0,1,len(t)),900)*np.exp(-t*40)
W('boom',boom(1.3,150,46,.9),-1); W('boomsoft',lp(boom(1.6,95,40,.2),700),-3)
t=T(.62); sg=np.where(t<.2,1,np.where(t<.36,-1,1)); f=np.abs(np.interp(t,[0,.09,.2,.28,.36,.5,.62],[300,2600,250,2200,300,3200,120])); W('scratch',np.tanh((np.sign(np.sin(ch(f)))*.35+np.sin(ch(f*1.5))*.4+bp(r.normal(0,1,len(t)),900,6000)*.9)*np.interp(t,[0,.05,.2,.24,.36,.4,.55,.62],[0,1,.3,1,.3,1,.8,0])),-3)
t=T(.16); W('shutter',bp(r.normal(0,1,len(t)),1500,9000)*(np.exp(-t*90)+.8*np.exp(-np.clip(t-.07,0,1)*110)*(t>.07)),-5)
t=T(1.4); W('ding',sum(a*np.sin(2*np.pi*f*t)*np.exp(-t*k) for f,a,k in[(1568,1,3.4),(3136,.4,6),(4704,.2,9),(2093,.6,3.4)])*np.minimum(t*400,1),-6)
t=T(.55); W('boing',np.sin(ch(180+160*np.exp(-t*3)*(1+.5*np.sin(2*np.pi*16*t))+120*t))*np.exp(-t*5)+.3*np.sin(ch(2*(180+160*np.exp(-t*3)*(1+.5*np.sin(2*np.pi*16*t)))))*np.exp(-t*7),-5)
t=T(.10); W('pop',np.sin(ch(380+900*t/.1))*np.exp(-t*30)*np.minimum(t*900,1),-5)
t=T(.18); W('clap',bp(r.normal(0,1,len(t)),900,5000)*np.exp(-t*55)+.5*np.sin(2*np.pi*620*t)*np.exp(-t*60),-3)
t=T(.42); W('msg',np.sin(2*np.pi*np.where(t<.11,880,1318)*t)*np.where(t<.11,np.exp(-t*12),np.exp(-(t-.11)*11))*np.minimum(t*500,1),-6)
t=T(.62); W('error',sum(np.sin(2*np.pi*f*t)*a for f,a in[(311,1),(233,.9),(466,.4)])*np.where(t<.18,np.exp(-t*6),np.exp(-(t-.18)*7))*np.minimum(t*300,1),-6)
t=T(2.6); W('cricket',np.sin(2*np.pi*4300*t+.6*np.sin(2*np.pi*9*t))*np.clip(np.sin(2*np.pi*28*t),0,1)**1.5*(((t%.86)<.30)*1.)*np.interp(t,[0,.15,2.2,2.6],[0,1,1,0]),-12)
