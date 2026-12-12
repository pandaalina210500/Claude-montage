"""Restore the swallowed '-шь' endings with each character's own native 'ш':
   Alina 'начинае|шь' (clip02) <- 'ш' of Alina's 'немножко' (clip08 8.232-8.292, stretched to 90 ms)
   Claude 'дума|ешь'  (clip06) <- 'ш' of Claude's 'шедевр'  (clip06 7.088-7.163)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, soundfile as sf
from patches import rubber, SR  # noqa


def native(c, a, b):
    x, sr = sf.read(f'audio/{c}_48k.wav', dtype='float32'); x = x if x.ndim == 1 else x.mean(1)
    return x[int(a * SR):int(b * SR)].copy()


def fade(x, fi, fo):
    n = int(fi * SR); x[:n] *= np.linspace(0, 1, n) ** 1.5
    n = int(fo * SR); x[-n:] *= np.linspace(1, 0, n) ** 1.5
    return x


m = json.load(open('patches/final/meta.json'))
a = native('clip08', 8.200, 8.320)                         # with margins for the stretcher
a = rubber(a, 0.0, tempo=0.060 / 0.090)                    # 60 ms -> 90 ms of frication
k0 = int((8.232 - 8.200) / (0.060 / 0.090) * SR); a = a[k0:k0 + int(0.090 * SR)]
a = fade(a, 0.015, 0.025)
sf.write('patches/final/p_alina_sh.wav', a, SR, subtype='FLOAT')
m['p_alina_sh'] = dict(dur=len(a) / SR, src="clip08 8.232-8.292 (Alina 'немножко'), stretched x1.5")
c = fade(native("clip06", 7.083, 7.178), 0.012, 0.02)
sf.write('patches/final/p_claude_sh.wav', c, SR, subtype='FLOAT')
m['p_claude_sh'] = dict(dur=len(c) / SR, src="clip06 7.083-7.178 (Claude 'шедевр')")
json.dump(m, open('patches/final/meta.json', 'w'), indent=1)
print(m['p_alina_sh'], m['p_claude_sh'])
