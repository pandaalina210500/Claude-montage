import json, sys, numpy as np, soundfile as sf, subprocess
sys.path.insert(0,'/tmp/claude-0/s/799893087718/scratchpad/work/tl'); import edl
SR=48000; N=int(SR*edl.END)
VT='/tmp/claude-0/s/799893087718/scratchpad/work/voicetl/'
LINES=json.load(open('/home/user/Claude-montage/production/script/lines.json')); info=json.load(open(VT+'lines.json'))
stems={s:np.zeros(N) for s in ('narrator','daughter','mother','grandfather','husband','son')}
act=np.zeros(N)
for l in LINES:
    x,sr=sf.read(VT+l['id']+'.wav'); assert sr==SR
    if x.ndim>1: x=x.mean(1)
    i=int(round(edl.LINE_START[l['id']]*SR)); j=min(N,i+len(x)); stems[l['speaker']][i:j]+=x[:j-i]
    for a,b in info[l['id']]['segs']: act[i+int(a*SR):min(N,i+int(b*SR))]=1
# ducking envelope (attack 120 ms before speech, release 450 ms)
def smooth(a,att,rel):
    y=np.zeros_like(a); v=0.0; ka=1-np.exp(-1/(att*SR)); kr=1-np.exp(-1/(rel*SR))
    # look-ahead: shift activity earlier by att
    sh=int(att*SR); a=np.r_[a[sh:],np.zeros(sh)]
    for i in range(0,len(a),48):
        x=a[i:i+48].max(); v+= (x-v)*(1-(1-(ka if x>v else kr))**48); y[i:i+48]=v
    return y
duck=smooth(act,0.12,0.45)
music,_=sf.read('music.wav'); fx,_=sf.read('sfx_events.wav'); amb,_=sf.read('sfx_ambience.wav')
music=music[:N]; fx=fx[:N]; amb=amb[:N]
db=lambda d: 10**(d/20)
mg=(db(-2.6)*(1-duck)+db(-10.5)*duck)[:,None]
fg=(db(-4)*(1-duck)+db(-8)*duck)[:,None]
voice=sum(stems.values())
V=np.stack([voice,voice],1)
mixd=V*db(0)+music*mg+fx*fg*db(-3)+amb*db(5)
sf.write('mix_pre.wav',mixd,SR,subtype='PCM_24')
for k,v in stems.items(): sf.write(f'stem_voice_{k}.wav',v,SR,subtype='PCM_24')
sf.write('stem_music_ducked.wav',music*mg,SR,subtype='PCM_24')
sf.write('stem_sfx.wav',fx*fg*db(-3)+amb*db(5),SR,subtype='PCM_24')
print('pre-mix peak',np.abs(mixd).max())
