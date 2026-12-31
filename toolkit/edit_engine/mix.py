import os,sys,importlib,numpy as np,soundfile as sf,subprocess,json,re
from scipy.signal import butter,sosfilt
S=os.environ.get('EDIT_WORK','.'); SR=48000
M=importlib.import_module(sys.argv[1]); out=sys.argv[2]; LUFS=float(sys.argv[3]) if len(sys.argv)>3 else -15
n=int(M.TOT*SR); og=np.zeros((n,2)); mu=np.zeros((n,2)); fx=np.zeros((n,2)); db=lambda x:10**(x/20)
def hp(x,f): return sosfilt(butter(2,f,'high',fs=SR,output='sos'),x,axis=0)
def rms(x): return float(np.sqrt((x**2).mean())+1e-9)
def put(b,x,t): 
    i=int(t*SR); x=x[max(0,-i):]; i=max(i,0); m=min(len(x),n-i)
    if m>0: b[i:i+m]+=x[:m]
def src(c,t,d,g,fi,fo):
    x,_=sf.read(f'{S}/w/au/{c}_48.wav',start=max(0,int(t*SR)),frames=int(d*SR),dtype='float64',always_2d=True); 
    if x.shape[1]==1: x=np.repeat(x,2,1)
    if len(x)<2000: return x*0
    song=c in getattr(M,'SONG',()); x=hp(x,300 if song else 90)
    x*=np.clip(db(-18)/rms(x),db(-6),db(12))*db(g); a,b=int(fi*SR),int(fo*SR); a=min(a,len(x)//2); b=min(b,len(x)//2); x[:a]*=np.linspace(0,1,a)[:,None]; x[-b:]*=np.linspace(1,0,b)[:,None]; return x
for i,s in enumerate(M.S_):
    if s.get('og') is not None and s['layers']:
        L=s['layers'][0]; d=s['full']; fo=max(.05,s['tail'])
        if L.get('fz'): d=min(d,L['fz']+.05)
        if L['src'][0]!='p': put(og,src(L['src'],L['t'],d,s['og'],max(.04,s['tr'][1] if s['tr'][0] in('xf','leak','whip') else 0),fo if not L.get('fz') else .04),s['start'])
    for t,k,g in s.get('sfx',[]): x,_=sf.read(f'{S}/mus/sfx/{k}.wav'); put(fx,x*db(g),s['start']+t)
for c,t,t0,d,g in getattr(M,'BED',[]): put(og,src(c,t,d,g,.6,.8),t0)
for k,t0,o,e,g,fi,fo in M.MUS:
    f=f'{S}/mus/own/{k}.wav' if '/' not in k else f'{S}/mus/{k[3:]}'; a,r=sf.read(f,always_2d=True); 
    if r!=SR:
        from scipy.signal import resample_poly; a=resample_poly(a,SR,r,axis=0)
    if a.shape[1]==1: a=np.repeat(a,2,1)
    act=np.abs(a).max(1)>db(-45); a=a*db(-19)/rms(a[act]); a=np.tanh(a/.75)*.75      # equal loudness per cue, soft peaks
    x=a[int(o*SR):(int((o+e-t0)*SR) if e else None)].copy()*db(g); 
    if fi: m=int(fi*SR); x[:m]*=np.linspace(0,1,m)[:,None]
    if fo: m=min(int(fo*SR),len(x)); x[-m:]*=np.linspace(1,0,m)[:,None]
    put(mu,x,t0)
def env(x,a=.12,r=.5):
    h=480; e=np.sqrt(np.convolve((x**2).mean(1),np.ones(h*8)/(h*8),'same')[::h]); o=np.zeros_like(e); y=0
    for i,v in enumerate(e): y+=(v-y)*(1-np.exp(-.01/(a if v>y else r))); o[i]=y
    return np.interp(np.arange(len(x)),np.arange(len(o))*h,o)
D=np.clip((20*np.log10(env(og)+1e-6)+34)/12,0,1)*getattr(M,'DUCK',10); D2=np.clip((20*np.log10(env(fx,.01,.2)+1e-6)+26)/12,0,1)*3
mu*=db(-np.maximum(D,D2))[:,None]
x=og+mu+fx*.8; x/=max(1,np.abs(x).max()/.98); m=int(.05*SR); x[-m:]*=np.linspace(1,0,m)[:,None]; sf.write(out+'.pre.wav',x,SR,subtype='FLOAT')
f=f'loudnorm=I={LUFS}:TP=-1.3:LRA=14'; e=subprocess.run(['ffmpeg','-hide_banner','-i',out+'.pre.wav','-af',f+':print_format=json','-f','null','-'],capture_output=True,text=True).stderr; j=json.loads(e[e.rindex('{'):])
g=min(LUFS-float(j['input_i']),12)      # linear gain + true-peak limiter keeps the dynamics
subprocess.run(['ffmpeg','-v','error','-y','-i',out+'.pre.wav','-af',f'volume={g}dB,aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=0,aresample=48000','-c:a','pcm_s16le',out],check=True)
e=subprocess.run(['ffmpeg','-hide_banner','-i',out,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr; print(sys.argv[1],'in',j['input_i'],re.findall(r'I:\s+(\S+) LUFS',e)[-1],'LUFS peak',re.findall(r'Peak:\s+(\S+)',e)[-1],'len',round(len(x)/SR,2))
seg=lambda b:' '.join(f'{20*np.log10(rms(b[i*SR*5:(i+1)*SR*5])):.0f}' for i in range(int(M.TOT/5))); print(' og',seg(og)); print(' mu',seg(mu)); print(' fx',seg(fx))
