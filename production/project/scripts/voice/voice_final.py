import numpy as np, soundfile as sf, subprocess, os, json, re
OUT='voicefinal'; os.makedirs(OUT,exist_ok=True)
ids='N01 D01 N02 D02 N03 D03 D04 N04 D05 N05 M01 D06 M02 G01 H01 S01 M03 N06 N07'.split()
hp={'N':90,'D':90,'M':85,'G':75,'H':75,'S':100}
info={}
for lid in ids:
    src=f'regen/{lid}.wav' if os.path.exists(f'regen/{lid}.wav') else f'voice48/{lid}_dec.wav'
    hpw=f'{OUT}/{lid}_hp.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-i',src,'-af',f'highpass=f={hp[lid[0]]}:poles=2,highpass=f={hp[lid[0]]}:poles=2','-ar','48000',hpw],check=True)
    x,sr=sf.read(hpw); hop=480
    db=np.array([20*np.log10(np.sqrt(np.mean(x[i*hop:(i+1)*hop]**2))+1e-9) for i in range(len(x)//hop)])
    v=np.where(db>db.max()-30)[0]
    s=max(0,v[0]*hop-int(0.05*sr))
    # extend end while energy above max-45 (natural decay), max 0.25s
    e_idx=v[-1]
    k=e_idx
    while k+1<len(db) and db[k+1]>db.max()-45 and k-e_idx<25: k+=1
    e=min(len(x),(k+1)*hop+int(0.04*sr))
    y=x[s:e].copy()
    f=int(0.01*sr); y[:f]*=np.linspace(0,1,f); f2=int(0.05*sr); y[-f2:]*=np.linspace(1,0,f2)**1.5
    cut=f'{OUT}/{lid}_cut.wav'; sf.write(cut,y,sr)
    # two-pass loudnorm
    r=subprocess.run(['ffmpeg','-hide_banner','-i',cut,'-af','apad=pad_dur=0.5,loudnorm=I=-18:TP=-2:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr
    j=json.loads(r[r.rfind('{'):r.rfind('}')+1])
    fin=f'{OUT}/{lid}.wav'
    af=f"loudnorm=I=-18:TP=-2:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    subprocess.run(['ffmpeg','-v','error','-y','-i',cut,'-af',af,'-ar','48000','-ac','1','-c:a','pcm_s24le',fin],check=True)
    z,_=sf.read(fin); z=z[:len(y)]; sf.write(fin,z,sr,subtype='PCM_24')
    info[lid]=dict(src=src,offset=round(s/sr,3),dur=round(len(z)/sr,3),in_I=float(j['input_i']),peak=round(20*np.log10(np.abs(z).max()),1))
    print(lid,src.split('/')[0],f"cut {s/sr:.2f}-{e/sr:.2f} dur {len(z)/sr:.2f} inI {j['input_i']} peak {info[lid]['peak']}")
json.dump(info,open(f'{OUT}/info.json','w'),indent=1)
print('total',round(sum(v['dur'] for v in info.values()),2))
