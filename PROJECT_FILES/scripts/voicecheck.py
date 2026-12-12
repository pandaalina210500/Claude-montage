import warnings; warnings.filterwarnings('ignore')
import numpy as np, librosa, json, sys
from resemblyzer import VoiceEncoder
enc = VoiceEncoder('cpu', verbose=False)
sr=16000
res={}
for i in range(1,10):
    y,_=librosa.load(f'audio/clip0{i}.wav',sr=sr)
    f0,vf,_=librosa.pyin(y,fmin=70,fmax=500,sr=sr,frame_length=1024,hop_length=160)
    # label 0.25s windows by median F0
    lab=[]
    for j in range(0,len(f0),25):
        s=f0[j:j+25]; s=s[~np.isnan(s)]
        lab.append(None if len(s)<5 else ('A' if np.median(s)>185 else 'C' if np.median(s)<170 else None))
    for spk in 'AC':
        idx=[k for k,l in enumerate(lab) if l==spk]
        if len(idx)<6: continue
        chunks=np.concatenate([y[k*4000:(k+1)*4000] for k in idx])
        res[f'{spk}{i}']=enc.embed_utterance(chunks)
keys=sorted(res, key=lambda k:(k[0],int(k[1:])))
print('     '+' '.join(f'{k:>5}' for k in keys))
for a in keys:
    print(f'{a:>5}'+' '.join(f'{float(np.dot(res[a],res[b])):5.2f}' for b in keys))
