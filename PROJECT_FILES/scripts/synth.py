"""Small procedural synth toolkit (numpy/scipy) for original score + SFX.
All signals: float32 stereo arrays shape (n, 2) at SR."""
import numpy as np
from scipy import signal

SR = 48000
rng = np.random.default_rng(7)


def t_(dur):
    return np.arange(int(dur * SR)) / SR


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def env_adsr(n, a=0.01, d=0.1, s=0.7, r=0.2, sr=SR):
    a_n, d_n, r_n = int(a * sr), int(d * sr), int(r * sr)
    s_n = max(n - a_n - d_n - r_n, 0)
    e = np.concatenate([
        np.linspace(0, 1, max(a_n, 1), endpoint=False),
        np.linspace(1, s, max(d_n, 1), endpoint=False),
        np.full(s_n, s),
        np.linspace(s, 0, max(r_n, 1)),
    ])
    if len(e) < n:
        e = np.pad(e, (0, n - len(e)))
    return e[:n]


def lp(x, fc, order=2):
    fc = min(fc, SR / 2 * 0.95)
    sos = signal.butter(order, fc, 'low', fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0)


def hp(x, fc, order=2):
    sos = signal.butter(order, fc, 'high', fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0)


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, min(hi, SR / 2 * 0.95)], 'band', fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0)


def saw(f, t, phase=0.0):
    return 2 * ((f * t + phase) % 1.0) - 1


def stereo(x, pan=0.0):
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([x * l, x * r], axis=1).astype(np.float32)


def place(buf, x, start):
    i = int(round(start * SR))
    if i >= len(buf):
        return
    if i < 0:
        x = x[-i:]
        i = 0
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n]


# ---------------- instruments ----------------

def pad(notes, dur, cutoff=1800, detune=0.08, attack=0.6, release=0.8, amp=0.06):
    t = t_(dur + release)
    out = np.zeros((len(t), 2), np.float32)
    for k, n in enumerate(notes):
        f = midi(n)
        for j, dt in enumerate((-detune, 0.0, detune)):
            ff = f * 2 ** (dt / 12)
            x = saw(ff, t, rng.random())
            out += stereo(x, pan=(-0.6 + 0.6 * j) * 0.8)
    out = lp(out, cutoff, 2)
    e = env_adsr(len(t), attack, 0.3, 0.85, release)
    return (out * e[:, None] * amp / max(len(notes), 1) * 3).astype(np.float32)


def epiano(note, dur, amp=0.18, pan=0.0, bright=1.0):
    """FM electric-piano-ish tone."""
    t = t_(dur + 1.2)
    f = midi(note)
    idx = bright * 2.2 * np.exp(-t * 3.0)
    x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    x += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6)
    e = np.exp(-t * 1.4) * np.minimum(t / 0.004, 1)
    rel = np.ones_like(t)
    cut = int(dur * SR)
    rel[cut:] = np.exp(-(t[cut:] - dur) * 8)
    return stereo(x * e * rel * amp, pan)


def pluck(note, dur=0.35, amp=0.16, pan=0.0, bright=0.5):
    """Karplus-Strong pluck."""
    f = midi(note)
    N = int(SR / f)
    n = int((dur + 0.4) * SR)
    buf = rng.uniform(-1, 1, N)
    buf = lp(buf, 2000 + 8000 * bright, 1) if N > 20 else buf
    out = np.zeros(n)
    b = buf.copy()
    decay = 0.996
    for i in range(0, n, N):
        seg = b[:min(N, n - i)]
        out[i:i + len(seg)] = seg
        b = decay * 0.5 * (b + np.roll(b, -1))
    e = np.ones(n)
    cut = int(dur * SR)
    e[cut:] = np.exp(-np.arange(n - cut) / SR * 18)
    return stereo(out * e * amp, pan)


def bass(note, dur, amp=0.22, drive=1.6):
    t = t_(dur + 0.08)
    f = midi(note)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    x = np.tanh(drive * x) / np.tanh(drive)
    e = env_adsr(len(t), 0.005, 0.12, 0.75, 0.08)
    return stereo(x * e * amp, 0.0)


def kick(amp=0.55):
    t = t_(0.45)
    f = 48 + 110 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 7.5)
    x += 0.15 * rng.uniform(-1, 1, len(t)) * np.exp(-t * 300)
    return stereo(np.tanh(1.5 * x) * amp, 0)


def clap(amp=0.22):
    t = t_(0.35)
    nz = rng.uniform(-1, 1, len(t))
    e = np.zeros_like(t)
    for off in (0.0, 0.011, 0.022):
        e += np.exp(-np.clip(t - off, 0, None) * 90) * (t >= off)
    e += 0.6 * np.exp(-t * 14) * (t >= 0.03)
    x = bp(nz, 900, 3200) * e
    return stereo(x * amp * 2.2, 0.05)


def hat(amp=0.06, open_=False, pan=0.25):
    t = t_(0.25 if open_ else 0.07)
    x = hp(rng.uniform(-1, 1, len(t)), 7500, 2)
    x *= np.exp(-t * (12 if open_ else 70))
    return stereo(x * amp, pan)


def shaker(amp=0.035, pan=-0.3):
    t = t_(0.09)
    x = bp(rng.uniform(-1, 1, len(t)), 5000, 11000)
    e = np.sin(np.pi * np.clip(t / 0.09, 0, 1)) ** 2
    return stereo(x * e * amp, pan)


def snap(amp=0.12, pan=0.2):
    t = t_(0.12)
    x = bp(rng.uniform(-1, 1, len(t)), 1800, 5000) * np.exp(-t * 60)
    x += 0.4 * np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 90)
    return stereo(x * amp, pan)


def reverb(x, seconds=1.8, wet=0.22, predelay=0.02, tone=6000):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    irs = []
    for ch in range(2):
        ir = rng.uniform(-1, 1, n) * np.exp(-t * 6.9 / seconds)
        ir = lp(ir, tone, 1)
        ir = np.concatenate([np.zeros(int(predelay * SR)), ir])
        irs.append(ir / np.sqrt(np.sum(ir ** 2)))
    y = np.stack([signal.fftconvolve(x[:, ch], irs[ch])[:len(x)] for ch in range(2)], axis=1)
    return ((1 - wet) * x + wet * y).astype(np.float32)


# ---------------- SFX ----------------

def sfx_whoosh(dur=0.7, lo=300, hi=6000, amp=0.35, rev=False):
    t = t_(dur)
    nz = rng.uniform(-1, 1, len(t))
    # sweep a band through the noise with a time-varying 2nd-order filter (block-wise)
    out = np.zeros_like(nz)
    blocks = 64
    edges = np.linspace(0, len(t), blocks + 1).astype(int)
    zi = None
    for b in range(blocks):
        p = b / (blocks - 1)
        fc = lo * (hi / lo) ** (p if not rev else 1 - p)
        sos = signal.butter(2, [fc / 1.6, min(fc * 1.6, SR / 2 * 0.9)], 'band', fs=SR, output='sos')
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, nz[edges[b]:edges[b + 1]], zi=zi)
        out[edges[b]:edges[b + 1]] = seg
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    if rev:
        e = e * np.linspace(0.6, 1, len(t))
    x = out * e
    x = x / (np.max(np.abs(x)) + 1e-9)
    L = x * np.linspace(0.3, 1.0, len(t))
    R = x * np.linspace(1.0, 0.3, len(t))
    return (np.stack([L, R], 1) * amp).astype(np.float32)


def sfx_pop(amp=0.3, f0=900, f1=300):
    t = t_(0.12)
    f = f1 + (f0 - f1) * np.exp(-t * 60)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)
    return stereo(x * amp, 0)


def sfx_click(amp=0.18, pan=0.0, f=3200):
    t = t_(0.03)
    x = bp(rng.uniform(-1, 1, len(t)), f * 0.6, f * 1.6) * np.exp(-t * 400)
    x += 0.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 600)
    return stereo(x * amp, pan)


def sfx_keyboard(dur=1.2, amp=0.12):
    buf = np.zeros((int((dur + 0.1) * SR), 2), np.float32)
    tt = 0.0
    while tt < dur:
        place(buf, sfx_click(amp * rng.uniform(0.6, 1.0), rng.uniform(-0.4, 0.4), rng.uniform(1800, 3500)), tt)
        tt += rng.uniform(0.06, 0.16)
    return buf


def sfx_notify(amp=0.16):
    buf = np.zeros((int(0.9 * SR), 2), np.float32)
    for k, (n, s) in enumerate(((88, 0.0), (95, 0.11))):
        t = t_(0.7)
        f = midi(n)
        x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2.01 * f * t)) * np.exp(-t * 7) * np.minimum(t / 0.003, 1)
        place(buf, stereo(x * amp, 0.15), s)
    return reverb(buf, 0.8, 0.25)


def sfx_scratch(music_snippet, amp=0.5):
    """Record scratch: play a short music snippet with wobbling speed + noise."""
    dur = 0.45
    n = int(dur * SR)
    t = np.arange(n) / SR
    speed = 1.0 - 1.9 * np.sin(np.pi * t / dur) ** 1.2  # forward -> backward -> forward
    pos = np.cumsum(speed) + len(music_snippet) * 0.6
    pos = np.clip(pos, 0, len(music_snippet) - 2)
    i0 = pos.astype(int)
    fr = pos - i0
    y = music_snippet[i0] * (1 - fr)[:, None] + music_snippet[i0 + 1] * fr[:, None]
    nz = bp(rng.uniform(-1, 1, n), 1500, 6000) * np.abs(np.gradient(speed)) * 400
    y = y + stereo(nz * 0.08, 0)
    e = np.minimum(t / 0.005, 1) * np.exp(-np.clip(t - 0.3, 0, None) * 20)
    y = y * e[:, None]
    y = y / (np.max(np.abs(y)) + 1e-9)
    return (y * amp).astype(np.float32)


def sfx_riser(dur=1.2, amp=0.2):
    t = t_(dur)
    w = sfx_whoosh(dur, 200, 9000, 1.0)
    tone = np.sin(2 * np.pi * np.cumsum(200 + 600 * (t / dur) ** 2) / SR) * 0.3
    x = w + stereo(tone, 0)
    e = (t / dur) ** 2
    return (x * e[:, None] * amp).astype(np.float32)


def sfx_impact(amp=0.5):
    t = t_(1.6)
    f = 40 + 60 * np.exp(-t * 10)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.5)
    x += lp(rng.uniform(-1, 1, len(t)), 1200, 2) * np.exp(-t * 9) * 0.5
    return reverb(stereo(np.tanh(1.4 * x) * amp, 0), 2.0, 0.3)


def sfx_shimmer(dur=1.5, amp=0.08, root=84):
    buf = np.zeros((int((dur + 1.5) * SR), 2), np.float32)
    notes = [root, root + 4, root + 7, root + 11, root + 12, root + 16]
    for k, n in enumerate(notes):
        place(buf, epiano(n, 0.4, amp, pan=-0.5 + k * 0.2, bright=0.4), k * dur / len(notes))
    return reverb(buf, 2.2, 0.45)
