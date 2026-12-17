#!/usr/bin/env python3
"""Mix narration, music and sound design for the film (48 kHz stereo)."""
import os, subprocess, sys
import numpy as np
import pyloudnorm as pyln
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, os.getcwd())
import timeline as T

SR = 48000
N = int((T.FILM_END + 0.5) * SR)
os.makedirs("mix", exist_ok=True)
meter = pyln.Meter(SR)
rng = np.random.default_rng(3)


def decode(path, ch=2):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True).stdout
    x = np.frombuffer(b, np.float32).astype(np.float64)
    return x.reshape(-1, ch)


def db(x):
    return 10 ** (x / 20)


def lufs(x):
    try:
        return meter.integrated_loudness(x)
    except Exception:
        return -70.0


def peaking(f0, gain_db, q):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * A, -2 * np.cos(w), 1 - al * A])
    a = np.array([1 + al / A, -2 * np.cos(w), 1 - al / A])
    return b / a[0], a / a[0]


def env_follow(x, att, rel):
    """Peak envelope with separate attack/release (seconds), on a mono signal."""
    a_a = np.exp(-1 / (att * SR))
    a_r = np.exp(-1 / (rel * SR))
    # block-wise for speed
    hop = 48
    xs = np.abs(x[: len(x) // hop * hop]).reshape(-1, hop).max(1)
    a_a, a_r = a_a ** hop, a_r ** hop
    e = np.zeros_like(xs)
    v = 0.0
    for i, s in enumerate(xs):
        v = a_a * v + (1 - a_a) * s if s > v else a_r * v + (1 - a_r) * s
        e[i] = v
    return np.repeat(e, hop)[: len(x)] if len(e) * hop >= len(x) else np.pad(np.repeat(e, hop), (0, len(x) - len(e) * hop), mode="edge")


def place(track, x, start, gain=1.0, fi=0.0, fo=0.0, maxdur=None):
    if maxdur is not None:
        x = x[: int(maxdur * SR)]
    x = x.copy()
    n = len(x)
    if fi > 0:
        k = min(n, int(fi * SR))
        x[:k] *= (np.linspace(0, 1, k) ** 2)[:, None]
    if fo > 0:
        k = min(n, int(fo * SR))
        x[n - k:] *= (np.linspace(1, 0, k) ** 2)[:, None]
    s = int(round(start * SR))
    e = min(len(track), s + n)
    if e > s:
        track[s:e] += x[: e - s] * gain


# ------------------------------------------------------------------ narration
voice = np.zeros((N, 2))
hp = signal.butter(2, 70, btype="high", fs=SR, output="sos")
eqs = [peaking(280, -1.5, 1.0), peaking(3600, 2.0, 0.9), peaking(9000, 1.0, 0.7)]
segs_mask = np.zeros(N, bool)
for (ln, a, b, st) in T.VO:
    x = decode(f"dl/vo/{ln:02d}.mp3", 1)[:, 0]
    ia = int(a * SR)
    ib = int(b * SR) if b is not None else len(x)
    seg = x[ia:ib].copy()
    k = int(0.012 * SR)
    if a > 0:
        seg[:k] *= np.linspace(0, 1, k)
    if b is not None:
        seg[-k:] *= np.linspace(1, 0, k)
    seg = signal.sosfilt(hp, seg)
    for bq, aq in eqs:
        seg = signal.lfilter(bq, aq, seg)
    s = int(st * SR)
    voice[s:s + len(seg), 0] += seg
    voice[s:s + len(seg), 1] += seg
    segs_mask[s:s + len(seg)] = True

# gentle compression (RMS, ratio 2.2 above -22 dBFS)
mono = voice[:, 0]
e = env_follow(mono, 0.008, 0.18)
lvl = 20 * np.log10(e + 1e-9)
thr, ratio = -22.0, 2.2
gr = np.where(lvl > thr, (lvl - thr) * (1 - 1 / ratio), 0.0)
voice *= db(-gr)[:, None]
# small warm room for cohesion
def small_room(st, seconds=0.9, wet=0.10):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = st.copy() * (1 - wet)
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-6.9 * t / seconds)
        ir = signal.sosfilt(signal.butter(2, 4000, fs=SR, output="sos"), ir)
        ir[: int(0.015 * SR)] = 0
        ir /= np.sqrt(np.sum(ir ** 2))
        out[:, ch] += signal.fftconvolve(st[:, ch], ir)[: len(st)] * wet
    return out


voice = small_room(voice)
L = lufs(voice[segs_mask])
voice *= db(-16.0 - L)
print(f"voice: {L:.1f} LUFS -> -16")

# ------------------------------------------------------------------ music with ducking
music = np.zeros((N, 2))
for (path, st, fin, fi, fo_start, fo_dur, gain) in T.MUSIC:
    x = decode(path, 2)[int(fin * SR):]
    Lm = lufs(x)
    x *= db(-20.0 - Lm)          # each track normalised to -20 LUFS
    tr = np.zeros((N, 2))
    place(tr, x, st, db(gain), fi, 0.0, None)
    s_, e_ = int(fo_start * SR), min(N, int((fo_start + fo_dur) * SR))
    tr[s_:e_] *= (np.linspace(1, 0, e_ - s_) ** 1.6)[:, None]
    tr[e_:] = 0
    music += tr
    print(f"music {os.path.basename(path)}: {Lm:.1f} LUFS")

# speech activity (look-ahead 120 ms) -> ducking curve
act = env_follow(voice[:, 0], 0.005, 0.25)
act = np.clip(20 * np.log10(act + 1e-9), -60, 0)
active = (act > -42).astype(float)
la = int(0.12 * SR)
active = np.concatenate([active[la:], np.zeros(la)])
duck = env_follow(active, 0.06, 0.6)
depth = np.full(N, 7.5)
# lighter ducking on the final line so the music can rise under it
fs, fe = int(121.6 * SR), int(128.4 * SR)
depth[fs:fe] = 5.0
music *= db(-depth * np.clip(duck, 0, 1))[:, None]

# ------------------------------------------------------------------ sound design
sfx = np.zeros((N, 2))
cache = {}
for (name, st, g, fi, fo, md) in T.SFX:
    if name not in cache:
        sr, x = wavfile.read(f"sfx/{name}.wav")
        cache[name] = x.astype(np.float64)
    place(sfx, cache[name], st, db(g), fi, fo, md)
# ambiences sit a touch lower while the narrator speaks
sfx *= db(-3.0 * np.clip(duck, 0, 1))[:, None]

# ------------------------------------------------------------------ master
mixd = voice + music + sfx
# end: everything fades with the picture
s, e = int(T.FADE_OUT_START * SR), int((T.FADE_OUT_END + 0.3) * SR)
mixd[s:e] *= (np.linspace(1, 0, e - s) ** 1.5)[:, None]
mixd[e:] = 0
# soft bus limiter (peak envelope, -1.5 dBFS ceiling) before loudness normalisation
pk = env_follow(np.max(np.abs(mixd), 1), 0.002, 0.12)
ceil = db(-6.0)
g = np.minimum(1.0, ceil / (pk + 1e-9))
mixd *= g[:, None]
for name, arr in (("voice", voice), ("music", music), ("sfx", sfx), ("premaster", mixd)):
    wavfile.write(f"mix/{name}.wav", SR, arr.astype(np.float32))
print("mix lufs (pre):", round(lufs(mixd), 2), "peak dB:", round(20 * np.log10(np.max(np.abs(mixd))), 2))
