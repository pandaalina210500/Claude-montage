import sys, wave, numpy as np
def load(p):
    w = wave.open(p); n = w.getnframes(); ch = w.getnchannels(); sr = w.getframerate()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)/32768
    a = a.reshape(-1, ch)[:,0]
    return a, sr
def bandpass_energy(a, sr, lo, hi, win=0.05):
    hop = int(sr*win); nfft = 4096
    frames = len(a)//hop
    out = []
    f = np.fft.rfftfreq(nfft, 1/sr); m = (f>=lo)&(f<hi)
    for i in range(frames):
        seg = a[i*hop:i*hop+nfft]
        if len(seg) < nfft: seg = np.pad(seg,(0,nfft-len(seg)))
        sp = np.abs(np.fft.rfft(seg*np.hanning(nfft)))**2
        out.append(10*np.log10(sp[m].sum()+1e-12))
    return np.array(out)
ref, sr = load(sys.argv[1])
e = bandpass_energy(ref, sr, 300, 3400)
thr = np.percentile(e, 15)
gaps = e <= thr
for p in sys.argv[1:]:
    a, sr = load(p)
    ev = bandpass_energy(a, sr, 300, 3400)
    lo = bandpass_energy(a, sr, 20, 120)
    hi = bandpass_energy(a, sr, 4000, 12000)
    sp = np.percentile(ev, 90); nz = np.median(ev[gaps[:len(ev)]])
    print(f"{p.split('/')[-1]:28s} speech90={sp:6.1f} gapNoise={nz:6.1f} SNR~{sp-nz:5.1f} dB | rumble(20-120)={np.median(lo):6.1f} | 4-12k speech={np.percentile(hi,90):6.1f} gap={np.median(hi[gaps[:len(hi)]]):6.1f}")
if len(sys.argv)==2:
    t = np.arange(len(e))*0.05
    # print gap segments
    segs=[]; start=None
    for i,g in enumerate(gaps):
        if g and start is None: start=i
        if (not g) and start is not None:
            if i-start>=4: segs.append((t[start],t[i]))
            start=None
    print("gaps:", [(round(a,2),round(b,2)) for a,b in segs])
