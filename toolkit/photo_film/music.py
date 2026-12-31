"""Original score, 104 BPM, 76 bars + tail. Rendered with FluidSynth (MuseScore_General, MIT)."""
import mido,random,subprocess,numpy as np,os
from scipy.io import wavfile
from scipy.signal import fftconvolve,butter,sosfilt
BPM=104;TPB=480;BAR=4*60/BPM;NB=76;SR=48000;random.seed(7)
SF='/usr/share/sounds/sf2/MuseScore_General_Full.sf2'
tr={}
def note(t,beat,dur,p,v,hum=.012):
    b=max(0,beat+random.gauss(0,hum)*(BPM/60)); tr[t].append((b,max(.05,dur),int(p),int(max(1,min(127,v+random.gauss(0,3))))))
PROG=dict(piano=0,strings=48,slow=49,vln=48,cello=42,spic=45,horn=60,choir=52,harp=46,glock=9,bass=43,timp=47,brass=61)
for k in list(PROG)+['drum']: tr[k]=[]
# chords (D major) : bass pc, triad pcs
C=dict(D=(38,[62,66,69]),AC=(37,[61,64,69]),Bm=(35,[62,66,71]),G=(31,[62,67,71]),DF=(42,[62,66,69]),Em=(40,[64,67,71]),As=(33,[62,64,69]),A=(33,[61,64,69]),FC=(42,[61,66,69]))
P1=['D','AC','Bm','G','G','DF','Em','As']
P2=['Bm','G','D','AC','Bm','G','Em','A']
M1=[[(69,1),(78,2),(76,1)],[(76,2.5),(74,.5),(73,1)],[(74,1),(71,1),(78,2)],[(79,1.5),(78,.5),(74,2)],
    [(71,1),(74,1),(79,2)],[(78,2),(76,1),(74,1)],[(76,1.5),(78,.5),(79,1),(83,1)],[(81,3),(76,1)]]
M2=[[(78,1.5),(76,.5),(74,2)],[(74,1),(79,2),(78,1)],[(81,2),(78,1),(74,1)],[(76,3),(73,1)],
    [(74,1),(78,1),(83,2)],[(83,1),(81,1),(79,2)],[(79,1),(78,1),(76,1),(71,1)],[(76,2),(73,2)]]
sect=[] # (start,progression,melody)
def chord(b,k=0):
    # returns bass, triad for absolute bar b
    if b>=74: c='D'
    elif b==73: c='G'
    elif b==72: c='As'
    else:
        base=[0,4,12,20,30,38,46,54,59,64,69]
        s=max(x for x in base if x<=b); prog={0:P1,4:P1,12:P2,20:P1,30:P1,38:P2,46:P1,54:P1,59:P2,64:P1,69:P1}[s]
        c=prog[(b-s)%8]
        if b in (29,63,11): c='A'
    bs,t=C[c]; return bs,list(t)
def mel(b):
    if b>=72: return None
    base=[4,12,20,30,38,46,54,64,69]; s=max([x for x in base if x<=b],default=None)
    if s is None or 59<=b<64: return None
    m={4:M1,12:M2,20:M1,30:M1,38:M2,46:M1,54:M1,64:M1,69:M1}[s]
    return m[(b-s)%8]
def tp(b): return 2 if 64<=b else 0   # lift to E major for the climax
def lvl(b):
    if b<4:return .30+.05*b
    if b<12:return .5+.02*(b-4)
    if b<30:return .72+.012*(b-12)
    if b<38:return .5+.015*(b-30)
    if b<59:return .64+.01*(b-38)
    if b<64:return .6+.05*(b-59)
    if b<72:return 1.0
    return max(.35,.75-.15*(b-72))
for b in range(NB):
    B=b*4; bs,t=chord(b); T=tp(b); L=lvl(b); bs+=T; t=[x+T for x in t]; bb=bs if bs>=33 else bs+12
    m=mel(b)
    # ---- piano
    if b<4:
        for i,(p) in enumerate([bb+12,t[0],t[1],t[2],t[0]+12,t[2],t[1],t[2]]): note('piano',B+i*.5,1.6,p,44+b*3+(6 if i==4 else 0),.02)
    elif b<74:
        drive=12<=b<30 or 46<=b<59 or 64<=b<72
        note('piano',B,3.8,bb+12 if bb<36 else bb,50+38*L-14); 
        if drive or b>=38: note('piano',B,3.8,bb+(0 if bb<36 else -12) if bb>=36 else bb,46+34*L-14)
        pat=[t[0],t[2],t[1]+12,t[2],t[0]+12,t[2],t[1]+12,t[2]] if drive else [t[0],t[1],t[2],t[0]+12,t[2],t[1],t[2],t[1]]
        for i,p in enumerate(pat): note('piano',B+i*.5,1.0,p,34+34*L+(9 if i%4==0 else 0),.009)
    elif b==74:
        for i,p in enumerate([bb,bb+12,t[0],t[1],t[2],t[0]+12,t[1]+12,t[0]+24]): note('piano',B+i*.42,9,p,58-i*2,.01)
    # ---- melody
    if m:
        pos=B
        for p,d in m:
            p+=T
            if b<12 or 30<=b<38 or 12<=b<20: note('piano',pos,d*1.05,p,66+22*L)
            if 38<=b<46: note('cello',pos,d*1.04,p-12,78+18*L); note('piano',pos,d,p,58+18*L)
            if 8<=b<12: note('cello',pos,d*1.04,p-12,70)
            if 20<=b<30 or 46<=b<59 or 64<=b: note('vln',pos,d*1.06,p,72+30*L); note('piano',pos,d,p,56+30*L)
            if 24<=b<30 or 54<=b<59 or 64<=b: note('vln',pos,d*1.06,p+12 if p<82 else p,58+24*L)
            if 50<=b<59 or 64<=b: note('horn',pos,d*1.05,p-12,62+28*L)
            pos+=d
    # ---- pads
    if b>=2:
        for p in t: note('slow',B-.1,4.3,p-(0 if b<12 else 12)*0,30+48*L)
        if b>=4: note('slow',B-.1,4.3,bb+(12 if bb<36 else 0),36+48*L)
        if b>=20 and not 30<=b<38 and not 59<=b<62:
            for p in t: note('strings',B-.05,4.1,p+12 if p<66 else p,26+48*L)
    if b>=12: note('bass',B,3.9 if not(12<=b<30) else 1.9,bb-(12 if bb>=40 else 0),50+44*L)
    if 12<=b<30 or 46<=b<59 or 64<=b<72: note('bass',B+2,1.9,bb-(12 if bb>=40 else 0),44+40*L)
    # ---- pulse strings
    if 14<=b<30 or 48<=b<59 or 62<=b<72:
        for i in range(8): note('spic',B+i*.5,.4,[t[0],t[2],t[1],t[2]][i%4],48+40*L+(14 if i%2==0 else 0),.006)
    if 59<=b<64:
        for i in range(8):
            q=[t[0],t[1],t[2],t[0]+12,t[1]+12,t[0]+12,t[2],t[1]][i]; note('harp',B+i*.5,2,q+0,60+22*L)
        for i,q in ((0,t[2]+12),(1.5,t[0]+24),(3,t[1]+12)): note('glock',B+i,1.5,q,44+12*L)
        note('cello',B,3.9,t[1]-0,60+20*L)
    if 30<=b<38 or b<4:
        if b%2==0:
            for i in range(6): note('harp',B+i*.25,2,[t[0],t[1],t[2],t[0]+12,t[1]+12,t[2]+12][i],34+16*L)
    if 64<=b<72:
        for p in t: note('choir',B-.05,4.2,p,62+30); note('brass',B,3.7,p-12,66)
        note('horn',B,3.8,bb+12,70)
    if b in(73,74):
        for p in t: note('choir',B,4 if b==73 else 7,p,50)
    if b==74:
        for p in [bb,bb+12]+t+[t[0]+12]: note('slow',B,8.5,p,60); 
    # ---- percussion (GM kit)
    d=lambda pos,n,v: note('drum',B+pos,.3,n,v,.004)
    if 12<=b<30:
        d(0,36,62+26*L); d(2,36,52+24*L); 
        if b>=16: d(2.5,36,40+20*L)
        if b>=14:
            for i in range(8): d(i*.5,70,30+18*L+(10 if i%2 else 0))
        if b>=20: d(1,39,26);d(3,39,30);d(1,38,34+14*L);d(3,38,38+14*L)
        if b%4==3: d(3,41,60);d(3.5,41,70)
    if 46<=b<59:
        d(0,36,56+22*L);d(2,36,48+20*L)
        for i in range(8): d(i*.5,70,26+16*L+(9 if i%2 else 0))
        if b>=54: d(1,38,40);d(3,38,44)
    if 62<=b<64:
        for i in range(8): d(i*.5,41,38+(b-62)*20+i*3)
        if b==63:
            for i in range(8): d(2+i*.25,38,34+i*8)
    if 64<=b<72:
        d(0,36,104);d(1.5,36,72);d(2,36,92);d(1,38,72);d(3,38,78);d(0,41,86)
        for i in range(8): d(i*.5,70,46+(10 if i%2 else 0))
        if b%2==1: d(3,41,88);d(3.25,43,80);d(3.5,41,96);d(3.75,41,100)
    if b in(12,20,30,46,64,68,69,72): d(0,49,{12:58,20:66,30:46,46:58,64:104,68:78,69:92,72:84}[b])
    if b in(64,68,69,72,74): 
        note('timp',B,3,bb if bb>=36 else bb+12,{74:60}.get(b,104))
    if b in(11,19,29,45,63):
        for i in range(16): note('timp',B+i*.25,.3,45+(T if b>=64 else 0),24+i*(5 if b in(29,63) else 3.4),.003)
def render(k):
    mid=mido.MidiFile(ticks_per_beat=TPB);x=mido.MidiTrack();mid.tracks.append(x)
    x.append(mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(BPM)))
    ch=9 if k=='drum' else 0
    ev=[(0,0,mido.Message('program_change',program=0 if k=='drum' else PROG[k],channel=ch)),(0,0,mido.Message('control_change',control=91,value=0,channel=ch)),(0,0,mido.Message('control_change',control=93,value=0,channel=ch))]
    if k=='drum': ev[0]=(0,0,mido.Message('program_change',program=48,channel=9))
    if k in('piano','harp'):
        for b in range(NB-2): ev+= [(int((b*4+.08)*TPB),0,mido.Message('control_change',control=64,value=100)),(int((b*4+3.93)*TPB),0,mido.Message('control_change',control=64,value=0))]
        ev.append((int((74*4+.05)*TPB),0,mido.Message('control_change',control=64,value=110)))
    for b,d,p,v in tr[k]:
        ev.append((int(b*TPB),2,mido.Message('note_on',note=p,velocity=v,channel=ch)));ev.append((int((b+d)*TPB),1,mido.Message('note_off',note=p,velocity=0,channel=ch)))
    ev.sort(key=lambda e:(e[0],e[1]));last=0
    for a,_,m in ev: x.append(m.copy(time=a-last));last=a
    x.append(mido.MetaMessage('end_of_track',time=TPB*8)); mid.save(f'aud/{k}.mid')
    subprocess.run(['fluidsynth','-ni','-q','-g','.6','-r',str(SR),'-R','0','-C','0','-F',f'aud/{k}.wav',SF,f'aud/{k}.mid'],check=True,capture_output=True)
    _,w=wavfile.read(f'aud/{k}.wav'); w=w.astype(np.float32)/32768
    n=int((NB*BAR+4)*SR); o=np.zeros((n,2),np.float32); o[:min(n,len(w))]=w[:n]; return o
# level (target rms-ish weights), pan, low-cut, reverb send, highcut
MIX=dict(piano=(1.45,-.05,45,.22,0),strings=(.42,.1,150,.5,9000),slow=(.36,-.08,110,.55,7500),vln=(.85,-.22,220,.45,14000),cello=(.8,.2,90,.45,8000),spic=(.95,-.15,160,.35,0),
 horn=(.55,.18,110,.55,6500),choir=(.46,0,160,.6,8500),harp=(.7,.25,120,.45,0),glock=(.5,.3,500,.6,0),bass=(.6,.05,32,.18,3000),timp=(.8,0,38,.4,0),brass=(.42,-.1,130,.5,6500),drum=(2.1,0,34,.22,0))
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex: ST=dict(zip(MIX,ex.map(render,MIX)))
rng=np.random.default_rng(3); RL=int(3.0*SR); tt=np.arange(RL)/SR
ir=rng.standard_normal((RL,2))*np.exp(-tt*6.9/2.6)[:,None]; ir=sosfilt(butter(2,[260,7500],'band',fs=SR,output='sos'),ir,axis=0); ir[:int(.02*SR)]*=np.linspace(0,1,int(.02*SR))[:,None]; ir/=np.sqrt((ir**2).sum(0))
ir=np.vstack([np.zeros((int(.022*SR),2)),ir]).astype(np.float32)
dry=0;send=0
for k,(g,pan,lo,rv,hi) in MIX.items():
    w=ST[k]; a=np.abs(w); r=np.sqrt((w[a.max(1)>.001]**2).mean()) if (a.max(1)>.001).any() else 1
    w=w*(.085/r)*g
    w=sosfilt(butter(2,lo,'high',fs=SR,output='sos'),w,axis=0)
    if hi: w=sosfilt(butter(1,hi,'low',fs=SR,output='sos'),w,axis=0)
    w=w*np.array([1-max(0,pan),1+min(0,pan)]); print(k,round(float(r),4),len(tr[k]))
    dry=dry+w; send=send+w*rv
wet=np.stack([fftconvolve(send[:,c],ir[:,c])[:len(dry)] for c in(0,1)],1)
mix=dry+wet*.62
hs=sosfilt(butter(1,2600,'high',fs=SR,output='sos'),mix,axis=0);mix=mix+hs*.9
# air swells into section changes
n=len(mix);
for b in(12,30,64,69):
    L=int(BAR*1.0*SR);e=int(b*BAR*SR);nz=rng.standard_normal((L,2));nz=sosfilt(butter(2,[1500,9000],'band',fs=SR,output='sos'),nz,axis=0)
    mix[e-L:e]+=nz*(np.linspace(0,1,L)**3)[:,None]*(.05 if b!=64 else .08)
# macro dynamics keep the arc; soft bus compression
env=np.sqrt(fftconvolve((mix**2).mean(1),np.ones(int(.12*SR))/int(.12*SR),'same').clip(0)); g=np.where(env>.12,(np.maximum(env,1e-6)/.12)**-.18,1); mix*=g[:,None]
mix=np.tanh(mix*1.15)/1.15
mix[-int(3*SR):]*=(np.linspace(1,0,int(3*SR))**1.5)[:,None]
mix/=np.abs(mix).max()*1.12
wavfile.write('aud/mix.wav',SR,(mix*32767).astype(np.int16)); print('dur',n/SR)
