"""Synthesised foley/ambience, synchronised to the picture edit (times = timeline seconds)."""
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, lfilter
SR=48000; DUR=90.6; N=int(SR*DUR); rng=np.random.default_rng(11)
bus={k:np.zeros(N) for k in ('amb','fx')}
def bp(x,lo,hi,o=2): return sosfilt(butter(o,[lo/(SR/2),min(0.99,hi/(SR/2))],btype='band',output='sos'),x)
def lp(x,f,o=2): return sosfilt(butter(o,f/(SR/2),output='sos'),x)
def hp(x,f,o=2): return sosfilt(butter(o,f/(SR/2),btype='high',output='sos'),x)
def add(name,sig,t,g=1.0):
    i=int(t*SR); j=min(N,i+len(sig)); 
    if i<N: bus[name][i:j]+=g*sig[:j-i]
def tt(d): return np.arange(int(d*SR))/SR
def clink(f=2400,d=0.5,material='glass'):
    t=tt(d); ratios=((1,1,9),(2.32,0.5,14),(4.25,0.3,20),(6.8,0.15,28)) if material=='glass' else ((1,1,22),(2.1,0.6,30),(3.9,0.3,40))
    s=sum(a*np.sin(2*np.pi*f*r*t+rng.uniform(0,6))*np.exp(-t*k) for r,a,k in ratios)
    s+=hp(rng.normal(0,1,len(t)),3000)*np.exp(-t*300)*0.4
    return s*0.5
def bubble_stream(d,density=120,fmin=500,fmax=1400,rise=1.0):
    out=np.zeros(int(d*SR)); n=int(density*d)
    for _ in range(n):
        t0=rng.uniform(0,d-0.04); L=int(rng.uniform(0.01,0.035)*SR); t=np.arange(L)/SR
        f0=rng.uniform(fmin,fmax)*(1+0.3*rise*(t0/d)); f=f0*(1+t*rng.uniform(8,25))
        b=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*rng.uniform(60,140))*rng.uniform(0.3,1)
        i=int(t0*SR); out[i:i+L]+=b
    return out
def pour(d,kind='water'):
    t=tt(d); env=np.minimum(1,t/0.12)*np.minimum(1,(d-t)/0.25)
    hiss=bp(rng.normal(0,1,len(t)),900 if kind!='kettle' else 1500,6000)*(0.35 if kind!='kettle' else 0.55)
    mod=1+0.4*lp(rng.normal(0,1,len(t)),12)*6
    s=(hiss*mod+bubble_stream(d,90 if kind!='kettle' else 140,450,1300,rise=1.5 if kind=='cup' else 0.5)*0.6)*env
    return s*0.6
def sizzle(d):
    t=tt(d); s=hp(rng.normal(0,1,len(t)),2500)*0.15
    crack=np.zeros(len(t)); idx=rng.integers(0,len(t),int(d*180)); crack[idx]=rng.uniform(-1,1,len(idx))
    crack=bp(crack,1500,9000)*3
    env=np.minimum(1,t/0.3)*np.minimum(1,(d-t)/0.4)
    return (s+crack)*env*0.5
def steam(d):
    t=tt(d); s=bp(rng.normal(0,1,len(t)),3000,10000)*(0.5+0.5*np.sin(2*np.pi*0.4*t))**2
    return s*np.minimum(1,t/0.6)*np.minimum(1,(d-t)/0.6)*0.25
def pat(g=1.0):
    t=tt(0.12); s=np.sin(2*np.pi*(140+60*np.exp(-t*60))*t)*np.exp(-t*45)+lp(rng.normal(0,1,len(t)),1500)*np.exp(-t*70)*0.6
    return s*0.5*g
def squish(d):
    t=tt(d); s=lp(rng.normal(0,1,len(t)),900)*(0.5+0.5*np.abs(np.sin(2*np.pi*2.2*t)))**3
    s+=bubble_stream(d,40,200,600)*0.25
    return s*np.minimum(1,t/0.2)*np.minimum(1,(d-t)/0.3)*0.5
def crinkle(d):
    t=tt(d); c=np.zeros(len(t)); idx=rng.integers(0,len(t),int(d*260)); c[idx]=rng.uniform(-1,1,len(idx))*rng.uniform(0.2,1,len(idx))
    return bp(c,2000,9000)*3*np.minimum(1,t/0.05)*np.minimum(1,(d-t)/0.1)*0.35
def pop():
    t=tt(0.25); f=300+500*np.exp(-t*40); s=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*30)
    s+=hp(rng.normal(0,1,len(t)),2000)*np.exp(-t*200)*0.6
    tw=crinkle(0.18)*0.8
    out=np.zeros(int(0.45*SR)); out[:len(tw)]+=tw; out[int(0.18*SR):int(0.18*SR)+len(s)]+=s*0.8
    return out
def oven_door(open_=True):
    t=tt(0.9); creak=bp(rng.normal(0,1,len(t)),300,1200)*(0.5+0.5*np.sin(2*np.pi*(18+10*t)*t))*np.exp(-t*3)*0.4
    thud=np.sin(2*np.pi*70*t)*np.exp(-t*18)*(1 if not open_ else 0.4)
    s=creak+thud*(0.9); 
    if not open_: s=np.r_[np.zeros(int(0.3*SR)),thud[:-int(0.3*SR)]]+creak*0.5
    return s*0.6
def scrape(d):
    t=tt(d); return bp(rng.normal(0,1,len(t)),1200,5000)*(0.6+0.4*np.sin(2*np.pi*7*t))*np.minimum(1,t/0.05)*np.minimum(1,(d-t)/0.1)*0.25
def rustle(d):
    t=tt(d); s=bp(rng.normal(0,1,len(t)),1500,8000)*np.abs(lp(rng.normal(0,1,len(t)),20))*8
    return s*np.minimum(1,t/0.05)*np.minimum(1,(d-t)/0.1)*0.25
def whoosh(d=1.2):
    t=tt(d); env=np.sin(np.pi*t/d)**2
    s=np.zeros(len(t)); x=rng.normal(0,1,len(t))
    for k in range(6):
        a,b=int(k*len(t)/6),int((k+1)*len(t)/6); f=400+2200*np.sin(np.pi*(a+b)/2/len(t))
        s[a:b]=bp(x,f*0.6,f*1.6)[a:b]
    return s*env*0.4
# ---------------- ambience ----------------
room=lp(np.cumsum(rng.normal(0,1,N))/300,350); room=room-lp(room,20); room/=np.abs(room).max()
amb_env=np.interp(np.arange(N)/SR,[0,2.2,3.0,64,67.9,68.4,80,84,90.6],[0,0,1,1,0.9,1.25,1.25,0.6,0.0])
bus['amb']+=room*amb_env*0.06
# soft kitchen clinks scattered in kitchen scenes (avoid dialogue peaks lightly)
for t0 in (5.2,18.6,24.8,33.6,52.9):
    add('amb',clink(rng.uniform(1800,2600),0.4,'ceramic'),t0,0.10)
# family table: cups touching / cutlery
for t0 in (68.2,69.9,71.6,73.9,75.6,77.4,78.8,79.7,81.0):
    add('amb',clink(rng.uniform(1900,3000),0.5,rng.choice(['glass','ceramic'])),t0,0.12)
# ---------------- events synced to picture ----------------
add('fx',sizzle(2.6),0.0,0.9); add('fx',steam(3.0),0.0,0.8)
add('fx',crinkle(0.6),8.1,0.8)                       # DIL handles AL-BADR pack
add('fx',squish(3.4),11.9,0.7)                       # mixing mince
for t0 in (15.9,16.5,17.2,17.7,18.3,18.9): add('fx',pat(rng.uniform(0.6,1.0)),t0,0.9)   # forming samsa / dough
add('fx',oven_door(True),19.45,0.9); add('fx',scrape(0.8),20.1,0.8)                  # tray into oven
add('fx',oven_door(False),21.2,0.8)
oven_hum=lp(rng.normal(0,1,int(1.4*SR)),200)*0.4*np.minimum(1,tt(1.4)/0.3)*np.minimum(1,(1.4-tt(1.4))/0.3); add('fx',oven_hum,21.15,0.8)
add('fx',steam(3.4),22.5,0.5)                         # MIL smells the steam
add('fx',sizzle(1.4),29.65,0.5); add('fx',steam(1.4),29.65,0.5)
add('fx',pop(),34.55,0.8)                             # gherkin jar opening
add('fx',clink(3200,0.3,'glass'),36.2,0.35)            # fork tick on jar
add('fx',clink(3400,0.3,'glass'),39.0,0.4)
add('fx',bubble_stream(0.25,40,300,700)*0.5,39.4,0.6)  # wet gherkin
add('fx',clink(2100,0.45,'ceramic'),41.35,0.6)         # gherkin into ceramic bowl
add('fx',pop(),42.3,0.6)                              # jam jar
add('fx',clink(3600,0.35,'glass'),42.75,0.35)          # spoon in jam jar
add('fx',bubble_stream(1.8,25,250,520)*0.6,43.7,0.7)  # viscous jam drip
add('fx',clink(2900,0.6,'glass'),45.4,0.45)            # spoon on glass bowl
add('fx',pour(3.2,'water'),45.95,0.75)                # compote poured
add('fx',pop(),49.45,0.6)                             # VIT-VIT opened
add('fx',clink(2500,0.5,'glass'),53.2,0.4)             # glass set down
add('fx',rustle(0.5),55.4,0.7); add('fx',rustle(0.4),56.6,0.6); add('fx',rustle(0.5),57.7,0.6)   # tea leaves
add('fx',rustle(0.7),58.3,0.5)                        # ELEGANT box
add('fx',pour(2.6,'kettle'),60.0,0.8)                 # boiling water into teapot
add('fx',clink(1700,0.5,'ceramic'),62.75,0.5)          # teapot lid
add('fx',pour(1.1,'cup'),63.0,0.6)                    # tea into cup
add('fx',pour(1.6,'cup'),78.0,0.35)                   # DIL pours tea at table
add('fx',whoosh(1.6),79.6,0.5)                        # pull back to finale
fx=bus['fx']; amb=bus['amb']
for nm,x in (('sfx_events.wav',fx),('sfx_ambience.wav',amb)):
    st=np.stack([x,x],1)
    sf.write(nm,st,SR,subtype='PCM_24')
print('peaks',np.abs(fx).max(),np.abs(amb).max())
