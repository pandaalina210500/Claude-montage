import numpy as np, soundfile as sf, subprocess, json, os
SR=48000
info=json.load(open('voicefinal/info.json'))
words=json.load(open('regen/words.json'))
os.makedirs('voicetl',exist_ok=True)
NARR_TEMPO=1.06
def segs_of(x):
    hop=480; db=np.array([20*np.log10(np.sqrt(np.mean(x[i*hop:(i+1)*hop]**2))+1e-9) for i in range(len(x)//hop)])
    v=db>db.max()-30; s=[];i=0
    while i<len(v):
        if v[i]:
            j=i
            while j<len(v) and v[j]: j+=1
            s.append([i/100,j/100]); i=j
        else: i+=1
    m=[]
    for a in s:
        if m and a[0]-m[-1][1]<0.15: m[-1][1]=a[1]
        else: m.append(a)
    return [a for a in m if a[1]-a[0]>=0.06]
out={}
for lid,inf in info.items():
    x,_=sf.read(f'voicefinal/{lid}.wav')
    # piecewise time map: list of (src_t, dst_t) knots
    knots=[(0.0,0.0)]
    segs=segs_of(x); pieces=[]; cur=0.0; removed=0.0
    for a,b in zip(segs[:-1],segs[1:]):
        gap=b[0]-a[1]
        if gap>0.5 and lid[0]!='N':
            cut=gap-0.38; c0=a[1]+0.19; c1=c0+cut
            pieces.append((cur,c0)); knots.append((c0,c0-removed)); removed+=cut; knots.append((c1,c0-removed+0.0)); cur=c1
    pieces.append((cur,len(x)/SR)); knots.append((len(x)/SR,len(x)/SR-removed))
    xf=int(0.02*SR); y=np.zeros(0)
    for (p0,p1) in pieces:
        seg=x[int(p0*SR):int(p1*SR)].copy()
        if len(y):
            ov=min(xf,len(seg),len(y)); w=np.linspace(0,1,ov)
            y[-ov:]=y[-ov:]*(1-w)+seg[:ov]*w; y=np.concatenate([y,seg[ov:]])
        else: y=seg
    tempo=NARR_TEMPO if lid[0]=='N' else 1.0
    tmp=f'voicetl/{lid}_a.wav'; sf.write(tmp,y,SR,subtype='PCM_24')
    fin=f'voicetl/{lid}.wav'
    if tempo!=1.0:
        subprocess.run(['ffmpeg','-v','error','-y','-i',tmp,'-af',f'atempo={tempo}','-c:a','pcm_s24le',fin],check=True)
    else: os.replace(tmp,fin)
    z,_=sf.read(fin)
    # map raw word times -> final: raw -> (minus trim offset) -> knots -> /tempo
    def mapt(t):
        t=t-inf['offset']
        ks=np.array(knots)
        return float(np.interp(t,ks[:,0],ks[:,1]))/tempo
    w=[[a,round(max(0,mapt(b)),3),round(max(0,mapt(c)),3)] for a,b,c in words.get(lid,[])]
    out[lid]=dict(dur=round(len(z)/SR,3),tempo=tempo,removed=round(removed,3),words=w,segs=[[round(a/tempo,2),round(b/tempo,2)] for a,b in segs_of(z)*0] or [[round(a,2),round(b,2)] for a,b in segs_of(z)])
    print(lid,f"dur {out[lid]['dur']:.2f} removed {removed:.2f} tempo {tempo}",out[lid]['segs'])
json.dump(out,open('voicetl/lines.json','w'),ensure_ascii=False,indent=1)
