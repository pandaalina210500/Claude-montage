"""Original procedural score (royalty-free, generated here): warm Kazakh-inspired dombra + sybyzgy-style flute + strings pad.
6/8, dotted-quarter = 66 bpm, D major pentatonic."""
import numpy as np, soundfile as sf
from scipy.signal import lfilter, butter, sosfilt
SR=48000; DUR=90.6; N=int(SR*DUR)
rng=np.random.default_rng(7)
E8=60/66/3            # eighth-note duration (s)
BAR=6*E8
def midi(m): return 440*2**((m-69)/12)
def ks(freq,dur,bright=0.5,decay=0.996,amp=1.0):
    n=int(SR*dur); P=int(round(SR/freq))
    x=np.zeros(n); burst=rng.uniform(-1,1,P)
    b,a=butter(1,min(0.99,0.15+0.8*bright)); burst=lfilter(b,a,burst)
    x[:P]=burst
    den=np.zeros(P+2); den[0]=1; den[P]=-0.5*decay; den[P+1]=-0.5*decay
    y=lfilter([1],den,x)
    y*=np.exp(-np.arange(n)/SR*1.2)
    return amp*y/ (np.abs(y).max()+1e-9)
def add(buf,sig,t,gain=1.0):
    i=int(t*SR); 
    if i>=len(buf): return
    j=min(len(buf),i+len(sig)); buf[i:j]+=gain*sig[:j-i]
# chords: (root midi, quality)
PROG=[(50,'M'),(47,'m'),(43,'M'),(45,'M')]   # D Bm G A (2 bars each)
def chord_at(bar):
    return PROG[(bar//2)%4]
def triad(root,q): return [root,root+(4 if q=='M' else 3),root+7]
dombra=np.zeros(N); flute=np.zeros(N); pad=np.zeros(N); drum=np.zeros(N); bell=np.zeros(N)
nbars=int(DUR/BAR)+1
# ---- section intensity (0..1) over time
def intensity(t):
    pts=[(0,0.35),(7.5,0.5),(34,0.6),(64,0.7),(77,0.85),(85,1.0),(88.5,0.9),(90.6,0.6)]
    ts,vs=zip(*pts); return float(np.interp(t,ts,vs))
FINAL_BAR=int(87.3/BAR)
for bar in range(nbars):
    t0=bar*BAR
    if t0>DUR: break
    root,q=chord_at(bar)
    if bar>=FINAL_BAR: root,q=(50,'M')
    it=intensity(t0)
    # dombra strum pattern on eighths: accents
    pat=[1.0,0,0.55,0.8,0,0.6] if bar>1 else [0.8,0,0,0.6,0,0]
    if bar>=FINAL_BAR+1: pat=[1.0,0,0,0,0,0]
    for k,acc in enumerate(pat):
        if acc==0: continue
        tt=t0+k*E8+rng.normal(0,0.004)
        notes=[root+12,root+19] if k%3==0 else [root+19,root+24]
        for s,m in enumerate(notes):
            add(dombra,ks(midi(m),1.6,bright=0.35+0.3*acc,decay=0.997),tt+0.012*s,0.32*acc*(0.7+0.3*it))
    # pad: sustained chord, slow attack
    if bar>=2:
        tri=triad(root+12,q)
        L=int(BAR*SR); tt=np.arange(L)/SR
        env=np.minimum(1,tt/0.6)*np.minimum(1,(BAR-tt)/0.4+0.6)
        s=np.zeros(L)
        for m in tri+[root]:
            for det in (-0.08,0.08):
                f=midi(m)*2**(det/12); ph=rng.uniform(0,2*np.pi)
                s+=np.sin(2*np.pi*f*tt+ph)+0.35*np.sin(4*np.pi*f*tt+ph)+0.15*np.sin(6*np.pi*f*tt+ph)
        add(pad,s*env/8,t0,0.11*it)
    # frame drum on beats 1 and 4 from bar 4
    if 4<=bar<FINAL_BAR+1:
        for k,g in ((0,1.0),(3,0.55)):
            L=int(0.35*SR); tt=np.arange(L)/SR
            f=95*np.exp(-tt*9)+55; s=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt*10)
            nz=rng.normal(0,1,L)*np.exp(-tt*40)*0.25
            add(drum,s+nz,t0+k*E8,0.22*g*it)
# ---- flute melody (pentatonic phrases), placed mostly in dialogue gaps
D=62; scale={1:62,2:64,3:66,5:69,6:71,8:74,9:76,10:78}
phrases=[ (2.6,[(5,2),(6,1),(8,3),(6,2),(5,1),(3,3)]),
          (31.0,[(3,1),(5,1),(6,2),(5,2)]),
          (38.2,[(8,1),(6,1),(5,2)]),
          (63.9,[(5,1),(6,1),(8,2),(9,2),(8,3)]),
          (77.0,[(5,2),(6,1),(8,3),(9,2),(8,1),(6,3),(5,2),(6,1),(5,3)]),
          (82.5,[(8,2),(9,1),(10,3),(9,2),(8,1),(9,3),(8,6)])]
def flute_note(m,dur,amp):
    L=int((dur+0.25)*SR); tt=np.arange(L)/SR; f=midi(m)
    vib=1+0.006*np.sin(2*np.pi*5.2*tt)*np.minimum(1,tt/0.3)
    ph=2*np.pi*np.cumsum(f*vib)/SR
    s=np.sin(ph)+0.25*np.sin(2*ph)+0.08*np.sin(3*ph)
    br=rng.normal(0,1,L); b,a=butter(2,[f*0.8/(SR/2),min(0.99,f*3/(SR/2))],btype='band'); br=lfilter(b,a,br)*0.3
    env=np.minimum(1,tt/0.06)*np.clip((dur+0.2-tt)/0.25,0,1)
    return (s+br)*env*amp
for start,ph in phrases:
    t=start
    for deg,ln in ph:
        add(flute,flute_note(scale[deg],ln*E8*0.98,1.0),t,0.07*intensity(t)); t+=ln*E8
# ---- logo bell / shimmer at reveal
for k,m in enumerate([86,90,93,98]):
    L=int(3.5*SR); tt=np.arange(L)/SR; f=midi(m)
    s=sum(a*np.sin(2*np.pi*f*r*tt)*np.exp(-tt*d) for r,a,d in ((1,1,1.2),(2.76,0.4,2.5),(5.4,0.2,4),(8.9,0.08,6)))
    add(bell,s,85.3+k*0.14,0.05)
# final low chord ring (D)
L=int(5*SR); tt=np.arange(L)/SR
for m in (38,50,57,62,66):
    add(pad,np.sin(2*np.pi*midi(m)*tt)*np.minimum(1,tt/0.8)*np.exp(-tt*0.35),86.2,0.06)
mix=dombra*1.0+flute+pad+drum+bell
# gentle reverb: sum of decaying delays (simple FDN-ish)
def reverb(x,mix=0.18):
    y=np.zeros_like(x)
    for d,g in ((0.029,0.5),(0.037,0.45),(0.051,0.4),(0.067,0.35),(0.083,0.3),(0.113,0.25)):
        n=int(d*SR); den=np.zeros(n+1); den[0]=1; den[n]=-g*0.85
        y+=lfilter([1],den,x)
    sos=butter(2,6000/(SR/2),output='sos'); y=sosfilt(sos,y)
    return x+mix*y/6
mix=reverb(mix)
# fade in/out
mix*=np.minimum(1,np.arange(N)/(0.4*SR)); mix[-int(1.2*SR):]*=np.linspace(1,0,int(1.2*SR))**1.5
mix=mix/np.abs(mix).max()*0.6
st=np.stack([mix,mix],1)
# slight stereo: dombra left-ish, flute right-ish
st[:,0]+=0.08*dombra/np.abs(mix).max(); st[:,1]+=0.08*flute/np.abs(mix).max()
st=st/np.abs(st).max()*0.7
sf.write('music.wav',st,SR,subtype='PCM_24')
print('music done',st.shape)
