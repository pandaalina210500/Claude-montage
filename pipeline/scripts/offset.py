import sys, wave, numpy as np
def load(p):
    w = wave.open(p); n=w.getnframes(); ch=w.getnchannels()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32).reshape(-1,ch)[:,0]
    return a, w.getframerate()
a, sr = load(sys.argv[1])
for p in sys.argv[2:]:
    b, _ = load(p)
    # envelope-based cross-correlation on a 10 s window, +/-100 ms
    seg = slice(int(5*sr), int(15*sr))
    x = np.abs(a[seg]); y = np.abs(b[seg])
    k = 48  # 1 ms bins
    x = x[:len(x)//k*k].reshape(-1,k).mean(1); y = y[:len(y)//k*k].reshape(-1,k).mean(1)
    x = (x-x.mean())/x.std(); y=(y-y.mean())/y.std()
    best = max(range(-100,101), key=lambda L: np.dot(x[max(0,-L):len(x)-max(0,L)], y[max(0,L):len(y)-max(0,-L)]))
    print(p, "offset ms:", best, "len diff samples:", len(b)-len(a))
