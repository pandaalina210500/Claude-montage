import numpy as np, soundfile as sf
from scipy import signal
S='/tmp/claude-0/s/852716883331/scratchpad'
x,sr=sf.read(f'{S}/music/winter_raw.wav'); assert sr==48000
def biquad_peak(f0,gdb,q):
    A=10**(gdb/40); w=2*np.pi*f0/sr; al=np.sin(w)/(2*q)
    b=[1+al*A,-2*np.cos(w),1-al*A]; a=[1+al/A,-2*np.cos(w),1-al/A]; return np.array(b)/a[0],np.array(a)/a[0]
def biquad_hshelf(f0,gdb,s=0.8):
    A=10**(gdb/40); w=2*np.pi*f0/sr; al=np.sin(w)/2*np.sqrt((A+1/A)*(1/s-1)+2); c=np.cos(w)
    b=[A*((A+1)+(A-1)*c+2*np.sqrt(A)*al),-2*A*((A-1)+(A+1)*c),A*((A+1)+(A-1)*c-2*np.sqrt(A)*al)]
    a=[(A+1)-(A-1)*c+2*np.sqrt(A)*al,2*((A-1)-(A+1)*c),(A+1)-(A-1)*c-2*np.sqrt(A)*al]
    return np.array(b)/a[0],np.array(a)/a[0]
hp=signal.butter(2,35,'highpass',fs=sr,output='sos')
y=signal.sosfiltfilt(hp,x,axis=0)
for b,a in (biquad_peak(300,-2.0,0.9),biquad_hshelf(9000,2.0)):
    y=signal.lfilter(b,a,y,axis=0)
# synthetic hall IR (decorrelated stereo), RT60 ~2.4 s, damped highs, 22 ms pre-delay
rng=np.random.default_rng(3); n=int(2.8*sr); t=np.arange(n)/sr
env=np.exp(-6.91*t/2.4)
ir=rng.standard_normal((n,2))*env[:,None]
lp=signal.butter(1,5500,'lowpass',fs=sr,output='sos'); ir=signal.sosfilt(lp,ir,axis=0)
hp2=signal.butter(2,220,'highpass',fs=sr,output='sos'); ir=signal.sosfilt(hp2,ir,axis=0)
ir=np.vstack([np.zeros((int(0.022*sr),2)),ir]); ir/=np.sqrt((ir**2).sum(0))
wet=np.stack([signal.fftconvolve(y[:,c],ir[:,c])[:len(y)] for c in range(2)],1)
wet*=np.sqrt((y**2).mean())/np.sqrt((wet**2).mean()+1e-12)
y=y+0.22*wet
# timeline: 28.0 s, music bar 1 at t=0; cosine fade-out 26.3->28.0, 8 ms fade-in
L=int(28.0*sr); y=y[:L]
fi=int(0.008*sr); y[:fi]*=np.linspace(0,1,fi)[:,None]
f0,f1=int(26.3*sr),L; ramp=0.5*(1+np.cos(np.linspace(0,np.pi,f1-f0))); y[f0:f1]*=ramp[:,None]
y/=np.abs(y).max()/0.7
sf.write(f'{S}/music/winter_premaster.wav',y.astype(np.float32),sr,subtype='FLOAT')
print('ok', y.shape[0]/sr)
