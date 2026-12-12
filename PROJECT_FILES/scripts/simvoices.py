import warnings; warnings.filterwarnings('ignore')
import numpy as np, librosa, json, glob, sys
from resemblyzer import VoiceEncoder
enc = VoiceEncoder('cpu', verbose=False)
L = json.load(open('lines.json'))
emb = {'A':[], 'C':[]}
cache={}
for spk, segs in L.items():
    for c,s,e in segs:
        if c not in cache: cache[c]=librosa.load(f'audio/{c}.wav', sr=16000)[0]
        y=cache[c][int(s*16000):int(e*16000)]
        emb[spk].append((f'{c}@{s}', enc.embed_utterance(y)))
cent = {k: np.mean([v for _,v in vs],0) for k,vs in emb.items()}
cent = {k: v/np.linalg.norm(v) for k,v in cent.items()}
print('== per-line speaker verification (sim to Alina / Claude centroids)')
for spk in 'AC':
    for name,v in emb[spk]:
        a,c = float(v@cent['A']), float(v@cent['C'])
        flag = '' if (a>c)==(spk=='A') else '  <-- MISMATCH'
        print(f'{spk} {name:16s} A={a:.3f} C={c:.3f}{flag}')
print('== candidate voices')
for f in sorted(glob.glob('voices/*.mp3')+glob.glob('voices/*.wav')):
    y=librosa.load(f, sr=16000)[0][:16000*20]
    v=enc.embed_utterance(y)
    tgt = 'A' if '/F_' in f or '_F_' in f else 'C'
    print(f'{f:40s} target={tgt} sim={float(v@cent[tgt]):.3f}  other={float(v@cent["C" if tgt=="A" else "A"]):.3f}')
np.save('centroids.npy', np.stack([cent['A'], cent['C']]))
