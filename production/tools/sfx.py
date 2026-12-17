#!/usr/bin/env python3
"""Synthesize the film's sound-design elements (48 kHz stereo float WAV)."""
import os, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
OUT = sys.argv[1] if len(sys.argv) > 1 else "sfx"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def t_axis(d):
    return np.arange(int(d * SR)) / SR


def noise(n, color="white"):
    w = rng.standard_normal(n)
    if color == "white":
        return w
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    spec = np.fft.rfft(w)
    if color == "pink":
        spec /= np.sqrt(f)
    elif color == "brown":
        spec /= f
    x = np.fft.irfft(spec, n)
    return x / (np.std(x) + 1e-9)


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def lp(x, fc, order=2):
    sos = signal.butter(order, fc, btype="low", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def hp(x, fc, order=2):
    sos = signal.butter(order, fc, btype="high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def smooth_rand(n, rate_hz, lo=0.0, hi=1.0):
    """Smooth random curve with features at roughly rate_hz."""
    from scipy.interpolate import PchipInterpolator
    k = max(3, int(n / SR * rate_hz) + 3)
    pts = rng.random(k)
    xs = np.linspace(0, n, k)
    c = PchipInterpolator(xs, pts)(np.arange(n))
    return lo + (hi - lo) * np.clip(c, 0, 1)


def tv_bandpass(x, centers, q=1.4, block=512):
    """Time-varying band-pass (block-wise biquad with state carry-over)."""
    y = np.zeros_like(x)
    zi = np.zeros((1, 2))
    for s in range(0, len(x), block):
        fc = float(np.clip(centers[min(s, len(centers) - 1)], 40, SR / 2.3))
        bw = fc / q
        lo, hi = max(20, fc - bw / 2), min(SR / 2.1, fc + bw / 2)
        b, a = signal.butter(1, [lo, hi], btype="band", fs=SR)
        sos = signal.tf2sos(b, a)
        if zi.shape[0] != sos.shape[0]:
            zi = np.zeros((sos.shape[0], 2))
        y[s:s + block], zi = signal.sosfilt(sos, x[s:s + block], zi=zi)
    return y


def reverb(st, seconds=2.2, wet=0.35, damp=3500, predelay=0.012):
    """Simple stereo convolution reverb (decorrelated decaying noise IR)."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros((st.shape[0] + n, 2))
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-6.9 * t / seconds)
        ir = lp(ir, damp)
        ir[: int(predelay * SR)] = 0
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
        cv = signal.fftconvolve(st[:, ch], ir)
        out[: len(cv), ch] = cv[: out.shape[0]]
    dry = np.zeros_like(out)
    dry[: st.shape[0]] = st
    return dry * (1 - wet) + out * wet


def stereo(x, width=0.0, pan=0.0):
    if width > 0:
        d = int(width * SR / 1000)
        xr = np.concatenate([np.zeros(d), x])[: len(x)]
    else:
        xr = x
    gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    return np.stack([x * gl * 1.414, xr * gr * 1.414], 1)


def fade(x, fi=0.05, fo=0.2):
    n = x.shape[0]
    e = np.ones(n)
    a, b = int(fi * SR), int(fo * SR)
    if a:
        e[:a] = np.linspace(0, 1, a) ** 2
    if b:
        e[-b:] = np.minimum(e[-b:], np.linspace(1, 0, b) ** 2)
    return x * (e[:, None] if x.ndim == 2 else e)


def save(name, st, peak_db=-3.0):
    st = np.asarray(st, dtype=np.float64)
    if st.ndim == 1:
        st = stereo(st)
    pk = np.max(np.abs(st)) + 1e-9
    st = st / pk * 10 ** (peak_db / 20)
    wavfile.write(os.path.join(OUT, name + ".wav"), SR, st.astype(np.float32))
    print(name, f"{st.shape[0]/SR:.2f}s")


# ---------------------------------------------------------------- wind (dawn)
def make_wind(d=32.0, seed_off=0):
    n = int(d * SR)
    chans = []
    for ch in range(2):
        base = noise(n, "pink")
        gust = smooth_rand(n, 0.18, 0.25, 1.0) ** 1.6
        centers = 380 + 900 * smooth_rand(n, 0.12) * gust
        body = tv_bandpass(base, centers, q=0.9)
        whistle = tv_bandpass(noise(n), 650 + 700 * smooth_rand(n, 0.1), q=14) * 0.35
        low = lp(noise(n, "brown"), 160) * 0.5
        chans.append((body * gust + whistle * gust ** 2 + low * (0.5 + 0.5 * gust)))
    return fade(np.stack(chans, 1), 1.5, 1.5)


save("wind_dawn", make_wind(32.0))

# ---------------------------------------------------------------- cave room tone
def make_cave(d=24.0):
    n = int(d * SR)
    chans = []
    for ch in range(2):
        rumble = lp(noise(n, "brown"), 110) * 1.0
        air = tv_bandpass(noise(n, "pink"), 300 + 250 * smooth_rand(n, 0.08), q=2.0) * 0.30
        chans.append(rumble * smooth_rand(n, 0.1, 0.7, 1.0) + air)
    st = np.stack(chans, 1)
    return fade(reverb(st, 2.8, 0.45, 1800)[:n], 1.5, 1.5)


save("cave_room", make_cave())

# ---------------------------------------------------------------- water drip (one)
def drip_dry(pitch=1.0, level=1.0):
    d = 0.09
    t = t_axis(d)
    f = (900 + 1500 * (t / d) ** 0.6) * pitch
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 0.018)
    click = np.zeros_like(x)
    click[:40] = rng.standard_normal(40) * np.linspace(1, 0, 40) * 0.3
    return (x + click) * level


def make_drip(pitch=1.0, tail=2.4, pan=0.0):
    x = drip_dry(pitch)
    pad = np.zeros(int(0.05 * SR))
    st = stereo(np.concatenate([pad, x, np.zeros(int(0.2 * SR))]), 0.4, pan)
    return reverb(st, tail, 0.55, 4200, 0.02)


save("drip_a", make_drip(1.0, 2.6, -0.2))
save("drip_b", make_drip(0.82, 2.6, 0.25))
save("drip_c", make_drip(1.18, 2.0, 0.05))

# ---------------------------------------------------------------- sword whoosh
def make_whoosh(d=1.15, peak=0.62, f0=250, f1=2600):
    n = int(d * SR)
    t = np.arange(n) / SR
    env = np.exp(-((t - peak) / 0.13) ** 2) + 0.12 * np.exp(-((t - peak) / 0.35) ** 2)
    pos = np.clip((t - peak + 0.25) / 0.5, 0, 1)
    centers = f0 + (f1 - f0) * np.sin(np.pi * pos) ** 1.3
    x = tv_bandpass(noise(n, "pink"), centers, q=1.6, block=256) * env
    pan = np.clip((t - peak) / 0.3, -1, 1)
    st = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
    return reverb(st, 1.4, 0.25, 5000)


save("whoosh", make_whoosh())

# ---------------------------------------------------------------- dramatic hit
def make_hit(d=4.5):
    n = int(d * SR)
    t = np.arange(n) / SR
    f = 32 + 48 * np.exp(-t / 0.18)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 1.1)
    sub = lp(noise(n, "brown"), 90) * np.exp(-t / 0.6) * 0.6
    trans = hp(noise(n), 1200) * np.exp(-t / 0.012) * 0.35
    body = bp(noise(n, "pink"), 120, 900) * np.exp(-t / 0.09) * 0.6
    x = boom + sub + trans + body
    st = stereo(x, 0.3)
    return fade(reverb(st, 3.6, 0.38, 2400)[:n], 0.0, 0.8)


save("hit_low", make_hit())

# ---------------------------------------------------------------- blade "shing" (soft)
def make_shing(d=2.6):
    n = int(d * SR)
    t = np.arange(n) / SR
    partials = [(2210, 0.9, 1.0), (3470, 0.7, 0.75), (4950, 0.5, 0.6), (6620, 0.35, 0.45), (8150, 0.25, 0.35)]
    x = np.zeros(n)
    att = np.clip(t / 0.18, 0, 1) ** 2  # scraped onset
    for f, a, dec in partials:
        x += a * np.sin(2 * np.pi * f * t * (1 + 0.0015 * np.sin(2 * np.pi * 5 * t))) * np.exp(-np.maximum(t - 0.18, 0) / dec)
    scrape = hp(noise(n), 3000) * np.exp(-((t - 0.1) / 0.09) ** 2) * 0.5
    x = x * att * 0.25 + scrape
    return reverb(stereo(x, 0.5, 0.15), 2.0, 0.4, 7000)


save("shing", make_shing())

# ---------------------------------------------------------------- candle out
def make_candle(d=3.0):
    n = int(d * SR)
    t = np.arange(n) / SR
    flutter = bp(noise(n), 80, 600) * (0.25 + 0.2 * np.sin(2 * np.pi * 7 * t)) * np.clip(1 - (t - 0.7) / 0.05, 0, 1)
    flutter *= np.clip(t / 0.4, 0, 1)
    puff = lp(noise(n, "pink"), 900) * np.exp(-((t - 0.78) / 0.07) ** 2) * 2.2
    fizz = hp(noise(n), 2500) * np.exp(-np.maximum(t - 0.8, 0) / 0.25) * (t > 0.8) * 0.18
    x = flutter * 0.35 + puff + fizz
    return fade(reverb(stereo(x, 0.4), 2.2, 0.35, 2500)[:n], 0.1, 0.6)


save("candle_out", make_candle())

# ---------------------------------------------------------------- earth rumble + crack
def make_rumble(d=7.5, crack_at=2.4):
    n = int(d * SR)
    t = np.arange(n) / SR
    swell = np.clip(t / crack_at, 0, 1) ** 2 * (t < crack_at) + (t >= crack_at) * np.exp(-(t - crack_at) / 1.6)
    rumble = lp(noise(n, "brown"), 95) * (0.3 + 1.2 * swell)
    crackles = np.zeros(n)
    dens = np.clip(t / crack_at, 0, 1) ** 2 * 60 * (t < crack_at + 0.6)
    k = 0
    while k < n:
        rate = dens[k] + 0.5
        k += int(SR * rng.exponential(1 / rate))
        if k >= n:
            break
        L = int(SR * rng.uniform(0.004, 0.02))
        seg = rng.standard_normal(min(L, n - k)) * np.exp(-np.arange(min(L, n - k)) / (L / 4))
        crackles[k:k + len(seg)] += seg * rng.uniform(0.2, 1.0)
    crackles = bp(crackles, 300, 3500) * 0.5
    big = (bp(noise(n, "pink"), 60, 2500) * np.exp(-np.maximum(t - crack_at, 0) / 0.35) * (t >= crack_at)) * 1.4
    thump = np.sin(2 * np.pi * np.cumsum(40 + 40 * np.exp(-np.maximum(t - crack_at, 0) / 0.2)) / SR) * np.exp(-np.maximum(t - crack_at, 0) / 0.7) * (t >= crack_at) * 1.2
    x = rumble + crackles + big + thump
    return fade(reverb(stereo(x, 0.6), 2.5, 0.3, 2200)[:n], 0.4, 1.2)


save("rumble_crack", make_rumble())

# ---------------------------------------------------------------- water: bubbles / spring / river
def bubbles(n, rate, fmin=250, fmax=1100, level=1.0):
    x = np.zeros(n)
    k = int(rng.uniform(0, 0.2) * SR)
    while k < n:
        L = int(SR * rng.uniform(0.012, 0.05))
        f0 = rng.uniform(fmin, fmax)
        tt = np.arange(L) / SR
        f = f0 * (1 + 2.5 * tt / (L / SR))
        seg = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (L / SR / 3)) * rng.uniform(0.2, 1.0)
        e = min(n, k + L)
        x[k:e] += seg[: e - k]
        k += int(SR * rng.exponential(1 / rate))
    return x * level


def make_spring(d=9.0):
    n = int(d * SR)
    t = np.arange(n) / SR
    grow = np.clip(t / 3.0, 0, 1)
    chans = []
    for ch in range(2):
        flow = tv_bandpass(noise(n, "pink"), 900 + 700 * smooth_rand(n, 1.5), q=0.8) * (0.2 + 0.8 * grow)
        gurg = bubbles(n, 18, 200, 700, 0.6) * grow
        fizz = hp(noise(n), 4000) * 0.05 * grow
        chans.append(flow + gurg + fizz)
    return fade(reverb(np.stack(chans, 1), 1.6, 0.25, 4500)[:n], 0.8, 1.5)


save("spring", make_spring())


def make_river(d=26.0):
    n = int(d * SR)
    chans = []
    for ch in range(2):
        flow = tv_bandpass(noise(n, "pink"), 700 + 900 * smooth_rand(n, 0.6), q=0.7)
        low = lp(noise(n, "brown"), 180) * 0.6
        bub = bubbles(n, 10, 300, 1200, 0.45)
        chans.append(flow + low + bub)
    st = np.stack(chans, 1)
    return fade(reverb(st, 3.2, 0.5, 2600)[:n], 2.0, 2.0)


save("river_underground", make_river())

# ---------------------------------------------------------------- bucket: drips & slosh & rope
def make_bucket(d=26.0):
    n = int(d * SR)
    st = np.zeros((n + SR * 3, 2))
    # sloshing water inside bucket
    for ch in range(2):
        slosh = tv_bandpass(noise(n, "pink"), 500 + 500 * smooth_rand(n, 0.9), q=1.0)
        st[:n, ch] += slosh * smooth_rand(n, 0.35, 0.15, 0.55) * 0.5
    # drips from bucket falling back to the well
    k = int(0.8 * SR)
    while k < n - SR:
        dry = drip_dry(rng.uniform(0.7, 1.25), rng.uniform(0.35, 1.0))
        pan = rng.uniform(-0.5, 0.5)
        s = stereo(dry, 0.3, pan)
        st[k:k + len(dry)] += s
        k += int(SR * rng.uniform(0.35, 1.4))
    # rope creaks (stick-slip pulse trains)
    for at in (2.0, 7.5, 13.2, 19.0):
        L = int(SR * rng.uniform(0.35, 0.6))
        tt = np.arange(L) / SR
        rate = 90 + 80 * np.sin(np.pi * tt / tt[-1])
        ph = np.cumsum(rate) / SR
        pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(float)
        creak = bp(pulses, 400, 2600) * np.sin(np.pi * tt / tt[-1]) * 2.0
        i = int(at * SR)
        st[i:i + L] += stereo(creak, 0.2, 0.1)
    out = reverb(st, 2.4, 0.4, 4000)[:n]
    return fade(out, 0.5, 2.0)


save("bucket_well", make_bucket())

# ---------------------------------------------------------------- reverse swell (before title)
def make_swell(d=3.2):
    n = int(d * SR)
    t = np.arange(n) / SR
    x = bp(noise(n, "pink"), 300, 9000) * np.exp(-t / 0.5)
    tone = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / 1.2) for f in (220, 330, 440, 660)) * 0.15
    st = reverb(stereo(x * 0.5 + tone, 0.6), 2.6, 0.7, 6000)[:n]
    return fade(st[::-1], 0.3, 0.02)


save("swell_reverse", make_swell())

# ---------------------------------------------------------------- distant birds (very sparse)
def make_birds(d=14.0):
    n = int(d * SR)
    x = np.zeros(n)
    k = int(1.0 * SR)
    while k < n - SR:
        notes = rng.integers(2, 5)
        f0 = rng.uniform(2800, 4200)
        for j in range(notes):
            L = int(SR * rng.uniform(0.05, 0.11))
            tt = np.arange(L) / SR
            f = f0 * (1 + rng.uniform(-0.25, 0.35) * tt / tt[-1])
            seg = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1]) ** 2
            if k + L < n:
                x[k:k + L] += seg * rng.uniform(0.4, 1)
            k += L + int(SR * rng.uniform(0.04, 0.12))
        k += int(SR * rng.uniform(1.5, 4.0))
    st = reverb(stereo(x, 0.8, rng.uniform(-0.6, 0.6)), 2.8, 0.6, 7000)[:n]
    return fade(st, 0.5, 1.0)


save("birds_far", make_birds())
