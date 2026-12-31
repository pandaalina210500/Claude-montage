"""Score for the films: own arrangements of public-domain tunes (Auld Lang Syne, Jingle Bells) and own comedy cues."""
import numpy as np, soundfile as sf, glob, os, subprocess, pretty_midi as pm, functools
from scipy.signal import fftconvolve, butter, sosfilt, resample_poly
S=os.environ.get('EDIT_WORK','.'); SR=48000
rng=np.random.default_rng(5)
P={}
for f in glob.glob(f'{S}/pno/**/*.wav',recursive=True):
    b=os.path.basename(f); P[(int(b[:3]),int(b[b.index('v')+1:b.index('v')+3]))]=f
NT=sorted({k[0] for k in P})
@functools.lru_cache(300)
def smp(n,v):
    x,sr=sf.read(P[(n,v)],dtype='float32',frames=SR*9); 
    a=np.abs(x).max(1); i=int(np.argmax(a>a.max()*.03)); return x[max(0,i-60):]
def piano(notes,L):
    """notes: (t,dur,midi,vel 0..1)"""
    o=np.zeros((int(L*SR)+SR*4,2),np.float32)
    for t,d,n,v in notes:
        b=min(NT,key=lambda k:abs(k-n)); a=smp(b,5); h=smp(b,9); m=min(len(a),len(h)); w=np.clip((v-.35)/.4,0,1)
        x=a[:m]*(1-w)/max(np.abs(a).max(),1e-3)*.5+h[:m]*w/max(np.abs(h).max(),1e-3)*.62
        r=2**((n-b)/12); ln=min(int(m/r),int((d+1.1)*SR)); i=np.arange(ln)*r; j=i.astype(int); j=np.minimum(j,m-2); f=(i-j)[:,None]; y=x[j]*(1-f)+x[j+1]*f
        e=np.ones(ln,np.float32); k=int(d*SR); 
        if k<ln: e[k:]=np.exp(-np.arange(ln-k)/(SR*.22))
        e[-200:]*=np.linspace(1,0,200); s=int((t+rng.normal(0,.006))*SR); s=max(s,0); y=y*e[:,None]*(.35+.8*v)
        o[s:s+ln]+=y[:len(o)-s]
    return o[:int(L*SR)]
def synth(tracks,L,gain=.6):
    """tracks: {(program|'dr'):[(t,d,n,v)]} -> stereo"""
    m=pm.PrettyMIDI(initial_tempo=120)
    for p,ns in tracks.items():
        i=pm.Instrument(0 if p=='dr' else int(p),is_drum=p=='dr')
        for t,d,n,v in ns:
            t=max(0,t+rng.normal(0,.005)); i.notes.append(pm.Note(int(np.clip(v*127+rng.normal(0,3),8,127)),int(n),t,t+max(d,.05)))
        m.instruments.append(i)
    f=f'{S}/w/tmp_{os.getpid()}'; m.write(f+'.mid')
    subprocess.run(['fluidsynth','-ni','-q','-r','48000','-g',str(gain),'-R','0','-C','0','-F',f+'.wav','/usr/share/sounds/sf3/MuseScore_General.sf3',f+'.mid'],check=True,capture_output=True)
    x,_=sf.read(f+'.wav',dtype='float32'); n=int(L*SR); return np.pad(x,((0,max(0,n-len(x))),(0,0)))[:n]
def hall(x,wet=.25,rt=2.2,pre=.02,lo=250,hi=6500):
    n=int(rt*SR); r=np.random.default_rng(1).normal(0,1,(n,2)); r*=10**(-3*np.arange(n)/n)[:,None]; r=sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),r,axis=0)
    r=np.concatenate([np.zeros((int(pre*SR),2)),r]); r/=np.sqrt((r**2).sum(0)); y=np.stack([fftconvolve(x[:,c],r[:,c])[:len(x)] for c in(0,1)],1)
    return (x+wet*y).astype(np.float32)
def eq(x,lo=None,hi=None):
    if lo: x=sosfilt(butter(2,lo,'high',fs=SR,output='sos'),x,axis=0)
    if hi: x=sosfilt(butter(2,hi,'low',fs=SR,output='sos'),x,axis=0)
    return x
def norm(x,db=-3): return (x/np.abs(x).max()*10**(db/20)).astype(np.float32)
def seq(mel,t0,q,tr=0,v=.6,leg=.95): 
    o=[];t=t0
    for n,d in mel:
        if n: o.append((t,d*q*leg,n+tr,v))
        t+=d*q
    return o
C4,D4,E4,F4,G4,A4,B4,C5,D5=60,62,64,65,67,69,70,72,74      # B4 = B-flat
AULD_V=[(C4,1),(F4,1.5),(F4,.5),(F4,1),(A4,1),(G4,1.5),(F4,.5),(G4,1),(A4,1),(F4,1.5),(F4,.5),(A4,1),(C5,1),(D5,3),(D5,1),(C5,1.5),(A4,.5),(A4,1),(F4,1),(G4,1.5),(F4,.5),(G4,1),(A4,1),(F4,1.5),(D4,.5),(D4,1),(C4,1),(F4,3)]
AULD_C=[(D5,1),(C5,1.5),(A4,.5),(A4,1),(F4,1),(G4,1.5),(F4,.5),(G4,1),(D5,1),(C5,1.5),(A4,.5),(A4,1),(C5,1),(D5,3),(D5,1),(C5,1.5),(A4,.5),(A4,1),(F4,1),(G4,1.5),(F4,.5),(G4,1),(A4,1),(F4,1.5),(D4,.5),(D4,1),(C4,1),(F4,3)]
# per bar: list of (bass, chord notes, beats)
CH=dict(F=(41,[53,57,60]),C=(36,[52,55,60]),CE=(40,[55,60,64]),Dm=(38,[53,57,62]),Bb=(46,[53,58,62]),FA=(45,[53,60,65]),Gm=(43,[55,58,62]),C7=(36,[55,58,64]),G7=(43,[53,59,62]),A7=(45,[55,61,64]))
AH=[[('F',4)],[('CE',4)],[('Dm',2),('FA',2)],[('Bb',4)],[('F',2),('FA',2)],[('Gm',2),('C7',2)],[('Bb',2),('C7',2)],[('F',4)]]
def arps(H,t0,q,v=.36,oct=0):
    o=[];t=t0
    for bar in H:
        for c,b in bar:
            bs,ch=CH[c]; p=[bs,ch[0],ch[1],ch[2],ch[2]+(12 if ch[2]<60 else ch[0]+12-ch[2]),ch[2],ch[1],ch[2]]
            for i in range(int(b*2)): o.append((t+i*q/2,(b*2-i)*q/2*.98 if i<4 else q*.8,p[i%8]+oct,v*(1.15 if i==0 else .85+.1*(i%2==0))))
            t+=b*q
    return o
def pads(H,t0,q,v=.4,up=0):
    o=[];t=t0
    for bar in H:
        for c,b in bar:
            bs,ch=CH[c]
            for n in ch: o.append((t,b*q*1.03,n+up,v))
            t+=b*q
    return o
def basses(H,t0,q,v=.5):
    o=[];t=t0
    for bar in H:
        for c,b in bar: o.append((t,b*q,CH[c][0],v)); t+=b*q
    return o
# ---------------------------------------------------------------- cues
def cue_warm(q=60/76,verse=True):
    """4 bar opening, 8 bar verse (piano + strings), last bar rings"""
    B=4*q; I=[[('F',4)],[('Dm',4)],[('Bb',4)],[('C7',4)]]; L=12*B+3
    pn=arps(I,0,q,.30)+arps(AH,4*B,q,.34)
    cel=[(i*B+j*q,q*2,n,.34) for i,ns in enumerate([(84,81,77,81),(81,77,74,77),(82,77,74,77),(79,76,72,76)]) for j,n in enumerate(ns)]
    mel=seq(AULD_V,4*B-q,q,12,.58)+seq(AULD_V,4*B-q,q,0,.40)
    st=pads(I,0,q,.22)+pads(AH,4*B,q,.36); vc=basses(AH,4*B,q,.45); hi=seq(AULD_V[14:],8*B-q,q,12,.42,1.02)
    x=piano(pn+mel,L); y=synth({8:cel,48:st+vc,49:hi},L,.55); return norm(hall(x*.9+y*1.1,.30,2.6))
JC=[(A4,1),(A4,1),(A4,2)]*2+[(A4,1),(C5,1),(F4,1.5),(G4,.5),(A4,4),(B4,1),(B4,1),(B4,1.5),(B4,.5),(B4,1),(A4,1),(A4,1),(A4,.5),(A4,.5)]
J1=JC+[(A4,1),(G4,1),(G4,1),(A4,1),(G4,2),(C5,2)]; J2=JC+[(C5,1),(C5,1),(B4,1),(G4,1),(F4,4)]
JV=[(C4,1),(A4,1),(G4,1),(F4,1),(C4,3),(C4,.5),(C4,.5),(C4,1),(A4,1),(G4,1),(F4,1),(D4,4),(D4,1),(B4,1),(A4,1),(G4,1),(E4,4),(C5,1),(C5,1),(B4,1),(G4,1),(A4,4),
    (C4,1),(A4,1),(G4,1),(F4,1),(C4,4),(C4,1),(A4,1),(G4,1),(F4,1),(D4,3),(D4,1),(D4,1),(B4,1),(A4,1),(G4,1),(C5,1),(C5,1),(C5,1),(C5,1),(D5,1),(C5,1),(B4,1),(G4,1),(F4,2),(C5,2)]
HC=['F','F','F','F','Bb','F','G7','C7','F','F','F','F','Bb','F','C7','F']; HV=['F','F','F','Bb','Bb','C7','C7','F']*2
def jingle(form,q=60/192):
    """form: list of 'i' (4 bars), 'c' (16), 'h' (last 8 of chorus), 'v' (16), 'e' (2 bar button)"""
    B=4*q; tr={}; add=lambda k,ns: tr.setdefault(k,[]).extend(ns); t=0; pn=[]; pos=[]
    def groove(H,t0,full=1.):
        for i,c in enumerate(H):
            bs,ch=CH[c]; nx=CH[H[(i+1)%len(H)]][0]; b=t0+i*B; hi=[n+12 for n in ch]
            add(32,[(b,q*1.6,bs if bs>=40 else bs+12,.72),(b+2*q,q*1.6,(bs+7 if bs<43 else bs-5),.66)])
            pn.extend([(b+q,q*.55,n,.42*full) for n in hi]+[(b+3*q,q*.55,n,.46*full) for n in hi])
            add('dr',[(b+j*q,.1,54,.30+.16*(j%2)) for j in range(4)]+[(b+j*q+q*.62,.1,54,.18) for j in range(4)])      # sleigh-like tambourine
            add('dr',[(b,.1,36,.55),(b+2*q,.1,36,.5),(b+q,.1,38,.30*full+.12),(b+3*q,.1,38,.34*full+.12)]+[(b+j*q,.1,42,.34) for j in range(4)])
            if i%8==7: add('dr',[(b+(2+j*.5)*q,.1,[50,48,47,45][j],.5) for j in range(4)])
    for f in form:
        pos.append((f,t))
        if f=='i':
            groove(['F','Dm','Gm','C7'],t,.7); add(9,seq([(A4,1),(A4,1),(A4,2),(F4,1),(F4,1),(F4,2),(G4,1),(A4,1),(B4,2),(C5,1),(B4,1),(G4,2)],t,q,24,.55)); t+=4*B
        elif f in 'ch':
            H=HC if f=='c' else HC[8:]; m=J1+J2 if f=='c' else J2; groove(H,t); big='c' in form[:form.index(f)] or form.count('c')>1 and len(pos)>3 or f=='h'
            add(9,seq(m,t,q,24,.60)); add(45,seq(m,t,q,12,.72,.5)); 
            if big: add(61,seq(m,t,q,0,.70,.8)); add(48,[(t+i*B,B,n+12,.42) for i,c in enumerate(H) for n in CH[c][1]]); add('dr',[(t,.5,49,.6)])
            else: add(48,[(t+i*B,B,n+12,.26) for i,c in enumerate(H) for n in CH[c][1]])
            t+=len(H)*B
        elif f=='v':
            groove(HV,t,.8); add(71,seq(JV,t,q,12,.70,.85)); add(45,[(t+i*B+j*q,q*.4,CH[c][1][j%3]+12,.45) for i,c in enumerate(HV) for j in range(4)])
            add(73,seq(JV[22:],t+8*B,q,24,.45,.9)); t+=16*B
        elif f=='e':
            for j,(d,ns) in enumerate([(0,(65,69,72,77)),(2,(67,70,76,79)),(4,(65,69,72,77))]):
                add(61,[(t+d*q,q*(.6 if j<2 else 2.5),n,.8) for n in ns]); add(9,[(t+d*q,q,n+12,.6) for n in ns[2:]]); add('dr',[(t+d*q,.1,36,.8),(t+d*q,.4,49 if j==2 else 38,.6)]); pn.extend([(t+d*q,q*(.6 if j<2 else 3),n,.7) for n in ns]); add(32,[(t+d*q,q*(1 if j<2 else 3),41 if j!=1 else 48,.8)])
            t+=2*B
    L=t+2; y=synth(tr,L,.5)+piano(pn,L)*.55; return norm(hall(y,.16,1.3)),pos
def cue_wait(L):
    """quiet suspended strings + clock before midnight, lots of room for voices"""
    q=60/76; B=4*q; n=int(L/B)+1; H=[[('F',4)],[('Dm',4)],[('Bb',4)],[('C7',4)]]*(n//4+1); H=H[:n]
    st=pads(H,0,q,.30,12)+[(i*B,B,CH[h[0][0]][0]+12,.34) for i,h in enumerate(H)]
    ce=[(i*B+j*q*2,q*2,[89,84,81,86,82,77][(i*2+j)%6],.24) for i in range(n) for j in range(2)]
    x=synth({48:st,8:ce},L+3,.5); return norm(hall(x,.4,3.0),-6)
def cue_midnight(q=60/84):
    """bells, then Auld Lang Syne chorus, full strings + piano; 8 bars"""
    B=4*q; L=8*B+4+q; t0=q
    be=[(0,3,65,.8),(0,3,77,.55),(t0+4*B,3,65,.45)]; mel=seq(AULD_C,0,q,12,.62,1.02); lo=seq(AULD_C,0,q,0,.55,1.02)
    x=piano(arps(AH,t0,q,.46)+seq(AULD_C,0,q,12,.62)+seq(AULD_C,0,q,24,.40),L)
    y=synth({14:be,48:pads(AH,t0,q,.5)+basses(AH,t0,q,.6)+lo,49:mel,9:seq(AULD_C,0,q,24,.35),60:pads(AH[4:],t0+4*B,q,.42),'dr':[(t0,.5,49,.45),(t0+4*B,.5,49,.45)]},L,.55); return norm(hall(x*.7+y,.32,2.6))
def cue_final(q=60/63):
    """slow piano, strings enter at bar 5, last chord rings"""
    B=4*q; L=9*B+6; pick=q
    mel=seq(AULD_V,0,q*1.0,12,.50)
    x=piano(arps(AH[:7],pick,q,.28)+mel+[(pick+7*B,q*8,n,.36) for n in(41,53,57,60,65)]+[(pick+7*B+q*2+j*q*.75,q*7,n,.30) for j,n in enumerate((69,72,77,81,84,89))],L)
    y=synth({48:pads(AH[4:7],pick+4*B,q,.30)+basses(AH[4:7],pick+4*B,q,.34)+[(pick+7*B,q*7,n,.28) for n in(53,57,60)],49:seq(AULD_V[14:-1],4*B+pick-q,q,12,.30,1.03),8:[(pick+7*B+q*2+j*q*.75,q*3,n+12,.25) for j,n in enumerate((69,72,77,81))]},L,.5); return norm(hall(x+y*.9,.34,3.0))
def cue_doom(L=15):
    """mock-serious documentary opening"""
    q=1.5; dr=[(0,7,38,.6),(0,7,45,.5),(0,7,50,.42),(5,5,36,.6),(5,5,43,.5),(5,5,48,.4),(10,5,34,.65),(10,5,41,.55),(10,5,46,.45),(10,5,50,.42)]
    ti=[(t,.6,n,v) for t,n,v in[(0,38,.8),(5,36,.8),(10,34,.85),(4.4,38,.4),(4.7,38,.5),(9.4,36,.45),(9.7,36,.55)]]; hi=[(1.5,3,69,.4),(6.5,3,67,.42),(11.3,3.5,65,.5),(11.3,3.5,62,.4)]
    x=synth({48:dr,43:[(t,d,n-0,v) for t,d,n,v in dr if n<40],47:ti,60:hi},L,.6); return norm(hall(x,.4,3.2))
def cue_spy(bars=12,q=60/168):
    """own agent-style riff (7/8-feel accents over 4/4), not the film theme"""
    B=4*q; tr={}; a=lambda k,n:tr.setdefault(k,[]).extend(n); R=[(0,40),(1.5,40),(2.5,43),(3,45),(3.5,46)]; R2=[(0,40),(1.5,40),(2.5,38),(3,39),(3.5,40)]
    for i in range(bars):
        r=R if i%2==0 else R2; a(33,[(i*B+t*q,q*.45,n,.85) for t,n in r]); a(45,[(i*B+t*q,q*.3,n+12,.6) for t,n in r]); a('dr',[(i*B+j*q*.5,.05,42 if j%2 else 44,.35) for j in range(8)]+[(i*B,.1,36,.7),(i*B+1.5*q,.1,36,.5),(i*B+q,.1,37,.5),(i*B+3*q,.1,37,.55)]+[(i*B+t*q,.1,n,.5) for t,n in[(.5,60),(2,61),(2.25,60),(3.5,60)]])
        if i>=2 and i%4 in(2,3): a(61,[(i*B+t*q,q*d,n,.7) for t,d,n in([(0,.4,76),(.5,.4,75),(1,1.6,71)] if i%4==2 else[(0,.4,74),(.5,.4,73),(1,2.4,70)])]); 
        if i>=4: a(59,[(i*B+2.5*q,q*.3,n,.5) for n in(64,67,71)])
    L=bars*B+2.5; a(61,[(bars*B,.35,n,.9) for n in(52,59,64,67,71)]); a('dr',[(bars*B,.4,49,.8),(bars*B,.1,36,.9)]); a(33,[(bars*B,.4,40,.9)])
    return norm(hall(synth(tr,L,.55),.14,1.0))
def cue_sad(L=9):
    """lonely violin for the black-and-white drama"""
    q=.72; m=[(74,1.5),(77,.5),(81,2),(79,.5),(77,.5),(76,1),(74,2.5),(73,1),(74,3)]
    return norm(hall(synth({40:seq(m,.15,q,0,.75,1.03),48:[(0,3*q+.2,n,.34) for n in(50,53,57)]+[(4*q,2.4*q,n,.34) for n in(45,55,61)]+[(6*q+.1,4.8*q,n,.34) for n in(50,53,57)]},L,.6),.4,2.8))
def cue_sneak(bars=8,q=60/112):
    """pizzicato tiptoe + bassoon"""
    B=4*q; tr={}; a=lambda k,n:tr.setdefault(k,[]).extend(n)
    for i in range(bars):
        r=[50,53,57,53] if i%4 in(0,1) else [48,52,55,52] if i%4==2 else [45,49,52,57]
        a(45,[(i*B+j*q,q*.4,n,.68) for j,n in enumerate(r)]+[(i*B+(j+.5)*q,q*.3,r[j]+12,.42) for j in(1,3)]); a(32,[(i*B,q*.6,r[0]-12,.6),(i*B+2*q,q*.6,r[2]-12,.5)])
        m=[[(62,1),(61,.5),(62,.5),(65,1),(0,1)],[(64,1),(62,.5),(61,.5),(62,2)],[(60,1),(59,.5),(60,.5),(64,1),(0,1)],[(61,.5),(62,.5),(63,.5),(64,.5),(69,2)]][i%4]; a(70,seq(m,i*B,q,-0,.62,.6)); a('dr',[(i*B+q,.1,76,.35),(i*B+3*q,.1,77,.35)])
    return norm(hall(synth(tr,bars*B+1.5,.6),.2,1.2))
def cue_trombone():
    x=synth({57:[(0,.42,58,.75),(.48,.42,57,.75),(.96,.42,56,.78),(1.44,1.5,55,.85)]},3.6,.7); t=np.arange(len(x))/SR; k=t>1.9
    y=x.copy(); w=.0035*np.sin(2*np.pi*5.5*t)*np.clip((t-1.7)/.3,0,1); i=np.clip((t-w)*SR,0,len(x)-2); j=i.astype(int); y=x[j]*(1-(i-j))[:,None]+x[j+1]*(i-j)[:,None]
    return norm(hall(y,.18,1.0))
if __name__=='__main__':
    O=f'{S}/mus/own'; os.makedirs(O,exist_ok=True); w=lambda n,x: (sf.write(f'{O}/{n}.wav',x,SR),print(n,round(len(x)/SR,2),flush=True))
    import sys,json; J=sys.argv[1:] or ['warm','jf','jr','jb','wait','mid','fin','doom','spy','sad','sneak','tromb']; pos={}
    for j in J:
        if j=='warm': w(j,cue_warm())
        elif j=='jq': x,p=jingle(['i','c','v','e']); w(j,x); print(p)
        elif j=='jk': x,p=jingle(['i','c','e'],.3); w(j,x)
        elif j=='jf': x,p=jingle(['i','c','v','h','e']); w(j,x); print(p)
        elif j=='jr': x,p=jingle(['i','c','h','e'],60/200); w(j,x); print(p)
        elif j=='jb': x,p=jingle(['c','v','e']); w(j,x); print(p)
        else: w(j,dict(wait=lambda:cue_wait(24),mid=cue_midnight,fin=cue_final,doom=cue_doom,spy=cue_spy,sad=cue_sad,sneak=cue_sneak,tromb=cue_trombone)[j]())
