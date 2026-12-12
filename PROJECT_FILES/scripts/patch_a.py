"""Native Alina 'а' (from clip05 'а если') pitched up to the clip04 intonation -> patches/final/p_alina_a.wav"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, soundfile as sf
from patches import rubber, SR  # noqa
x, sr = sf.read('audio/clip05_48k.wav', dtype='float32'); x = x if x.ndim == 1 else x.mean(1)
assert sr == SR
seg = x[int(0.25 * SR):int(0.55 * SR)]
up = rubber(seg, pitch_semi=12 * np.log2(258 / 203))
a = up[int((0.345 - 0.25) * SR):int((0.452 - 0.25) * SR)].copy()
n = int(0.006 * SR); a[:n] *= np.linspace(0, 1, n)
sf.write('patches/final/p_alina_a.wav', a, SR, subtype='FLOAT')
m = json.load(open('patches/final/meta.json'))
m['p_alina_a'] = dict(dur=len(a) / SR, f0_from=203.0, f0_to=258.0, src='clip05 0.345-0.452 (native Alina)')
json.dump(m, open('patches/final/meta.json', 'w'), indent=1)
print('p_alina_a', len(a) / SR)
