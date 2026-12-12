import sys, numpy as np, librosa
for p in sys.argv[1:]:
    y, sr = librosa.load(p, sr=16000)
    f0, vf, vp = librosa.pyin(y, fmin=70, fmax=500, sr=sr, frame_length=1024, hop_length=160)
    hop = 0.01; step = 25
    out = []
    for i in range(0, len(f0), step):
        seg = f0[i:i+step]; seg = seg[~np.isnan(seg)]
        out.append(f"{int(np.median(seg)) if len(seg)>3 else '.'}")
    print(p.split('/')[-1], ' '.join(out))
