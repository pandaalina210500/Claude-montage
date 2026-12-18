#!/usr/bin/env python3
"""Sound for "THE SECRET OF THE SEVEN ROBBERS": voice, music, effects, mix.

Outputs (48 kHz, 80.000 s, in OUT_DIR):
  mix.wav               final stereo mix, -14 LUFS, true peak under -1 dBTP
  stem_voice.wav        narration as heard in the mix (EQ, compression, hall)
  stem_music.wav        music with the ducking under the voice
  stem_sfx.wav          sound-effects layer
  voiceover_clean.wav   narration alone, dry (no reverb, no music), -16 LUFS
"""
import os, sys, json, subprocess
import numpy as np
from scipy import signal
from timeline import *

SR = 48000
N = int(TOTAL_FRAMES / FPS * SR)               # 3 840 000 samples = 80.000 s
AUDIO = os.environ.get("MONTAGE_AUDIO", os.path.join(ROOT, "assets", "audio"))
SFX = os.path.join(AUDIO, "sfxlib")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WORK, "mix")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- utilities
def decode(path, ch=2):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(ch),
                        "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, ch).T.astype(np.float64)

_cache = {}
def sfx(name):
    if name not in _cache:
        _cache[name] = decode(os.path.join(SFX, name + ".wav"), 1)[0]
    return _cache[name]

def db(g): return 10 ** (g / 20)

def biquad(kind, f0, q=0.707, gain=0.0):
    A = 10 ** (gain / 40); w = 2 * np.pi * f0 / SR; c, s = np.cos(w), np.sin(w); al = s / (2 * q)
    if kind == "lp":   b = [(1 - c) / 2, 1 - c, (1 - c) / 2]; a = [1 + al, -2 * c, 1 - al]
    elif kind == "hp": b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]; a = [1 + al, -2 * c, 1 - al]
    elif kind == "peak":
        b = [1 + al * A, -2 * c, 1 - al * A]; a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind in ("lowshelf", "highshelf"):
        sq = 2 * np.sqrt(A) * al; sg = 1 if kind == "lowshelf" else -1
        b = [A * ((A + 1) - sg * (A - 1) * c + sq), sg * 2 * A * ((A - 1) - sg * (A + 1) * c),
             A * ((A + 1) - sg * (A - 1) * c - sq)]
        a = [(A + 1) + sg * (A - 1) * c + sq, -sg * 2 * ((A - 1) + sg * (A + 1) * c),
             (A + 1) + sg * (A - 1) * c - sq]
    b, a = np.array(b) / a[0], np.array(a) / a[0]
    return np.concatenate([b, a])[None, :]

def filt(x, *stages):
    sos = np.concatenate(stages, 0)
    return signal.sosfilt(sos, x, axis=-1)

def lp(x, f, q=0.707): return filt(x, biquad("lp", f, q))
def hp(x, f, q=0.707): return filt(x, biquad("hp", f, q))

def resample(x, rate):
    """play faster (rate>1, higher pitch) or slower."""
    if abs(rate - 1) < 1e-4: return x
    n = int(len(x) / rate)
    return np.interp(np.arange(n) * rate, np.arange(len(x)), x)

def env_follow(x, att, rel):
    """peak envelope with attack/release in seconds (mono)."""
    a, r = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    y = np.abs(x)
    # fast IIR by block processing on 1 ms frames
    hop = 48; m = len(y) // hop
    fr = y[:m * hop].reshape(m, hop).max(1)
    out = np.zeros(m); e = 0
    ah, rh = a ** hop, r ** hop
    for i, v in enumerate(fr):
        e = ah * e + (1 - ah) * v if v > e else rh * e + (1 - rh) * v
        out[i] = e
    return np.interp(np.arange(len(y)), np.arange(m) * hop + hop / 2, out)

def fades(x, fi=0.0, fo=0.0):
    x = x.copy(); n = x.shape[-1]
    if fi > 0:
        k = min(n, int(fi * SR)); x[..., :k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
    if fo > 0:
        k = min(n, int(fo * SR)); x[..., n - k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    return x

def pan2(x, p):
    """mono -> stereo, constant power, p in [-1, 1]."""
    th = (p + 1) * np.pi / 4
    return np.vstack([x * np.cos(th), x * np.sin(th)])

def ir_hall(rt60=1.8, pre=0.025, bright=5500, seed=1):
    r = np.random.default_rng(seed); n = int(rt60 * SR)
    t = np.arange(n) / SR
    e = np.exp(-6.91 * t / rt60) * (1 - np.exp(-t / 0.012))
    irs = []
    for ch in range(2):
        v = r.standard_normal(n) * e
        v = lp(v, bright) ; v = hp(v, 180)
        v = np.concatenate([np.zeros(int(pre * SR)), v])
        irs.append(v / np.sqrt(np.sum(v ** 2)))
    return np.vstack(irs)

HALL = ir_hall()
BIG = ir_hall(3.2, 0.04, 4200, seed=3)

def reverb(st, ir=HALL):
    if st.ndim == 1: st = np.vstack([st, st])
    return np.vstack([signal.fftconvolve(st[c], ir[c])[:st.shape[1] + ir.shape[1]] for c in range(2)])

class Bus:
    def __init__(self): self.x = np.zeros((2, N + SR * 4))
    def add(self, st, t):
        i = int(round(t * SR)); st = np.atleast_2d(st)
        if st.shape[0] == 1: st = np.vstack([st[0], st[0]]) * 0.7071
        if i < 0: st = st[:, -i:]; i = 0
        n = min(st.shape[1], self.x.shape[1] - i)
        if n > 0: self.x[:, i:i + n] += st[:, :n]

def cue(bus, name, t, gain=0.0, pan=0.0, at=None, rate=1.0, lpf=None, hpf=None,
        fi=0.0, fo=0.02, start=0.0, length=None, wet=0.0, ir=None):
    """place a library sound. at='peak' (or seconds) aligns that point of the sound to t."""
    x = sfx(name)
    x = x[int(start * SR):]
    if length: x = x[:int(length * SR)]
    x = resample(x, rate)
    if lpf: x = lp(x, lpf)
    if hpf: x = hp(x, hpf)
    x = fades(x, fi, fo) * db(gain)
    off = 0.0
    if at == "peak":
        hop = SR // 100; m = len(x) // hop
        off = np.argmax([np.sum(x[k * hop:(k + 1) * hop] ** 2) for k in range(m)]) / 100
    elif at is not None:
        off = at
    st = pan2(x, pan)
    if wet > 0:
        rv = reverb(x, ir if ir is not None else HALL) * wet
        st = np.pad(st, ((0, 0), (0, rv.shape[1] - st.shape[1]))) + rv
    bus.add(st, t - off)

# ---------------------------------------------------------------- synthesis
def hoof(strength, dist):
    """one hoof strike on dry steppe earth."""
    n = int(0.16 * SR); t = np.arange(n) / SR
    f = 70 + 40 * rng.random()
    thump = np.sin(2 * np.pi * f * t * (1 - 0.35 * t / 0.16)) * np.exp(-t / 0.035)
    grit = rng.standard_normal(n) * np.exp(-t / 0.012)
    grit = filt(grit, biquad("hp", 900), biquad("lp", 4500 - 2500 * dist))
    x = (thump * 0.9 + grit * (0.45 - 0.25 * dist)) * strength
    return lp(x, 2500 - 1500 * dist)

def gallop(t0, t1, horses=7, tempo=2.25, gain_curve=None, dist_curve=None, spread=0.8):
    """four-beat gallop of several horses. gain/dist curves: functions of time (s)."""
    bus = Bus()
    for h in range(horses):
        period = 1 / (tempo * (0.93 + 0.14 * rng.random()))
        pan = (h / (horses - 1) - 0.5) * 2 * spread if horses > 1 else 0
        t = t0 + rng.random() * period
        while t < t1:
            g = gain_curve(t) if gain_curve else 1.0
            d = dist_curve(t) if dist_curve else 0.3
            for k, (o, a) in enumerate(zip((0, 0.075, 0.17, 0.235), (0.7, 0.8, 1.0, 0.85))):
                tt = t + o * period / 0.42 + rng.normal(0, 0.004)
                if tt < t1:
                    bus.add(pan2(hoof(a * g * (0.8 + 0.4 * rng.random()), d), pan), tt)
            t += period
    return bus.x

def chime(freq, dur=2.6, gain=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    partials = [(1, 1.0, 1.0), (2.0, 0.35, 0.6), (3.01, 0.18, 0.4), (4.18, 0.10, 0.3), (5.43, 0.05, 0.2)]
    x = sum(a * np.sin(2 * np.pi * freq * m * t + rng.random() * 6) * np.exp(-t / (dur * d * 0.35))
            for m, a, d in partials)
    x *= (1 - np.exp(-t / 0.002))
    return x * gain / 1.7

def sparkles(t0, t1, density, fmin=2200, fmax=7000, gain=-30):
    bus = Bus(); t = t0
    while t < t1:
        t += rng.exponential(1 / density)
        f = np.exp(rng.uniform(np.log(fmin), np.log(fmax)))
        n = int(0.25 * SR); tt = np.arange(n) / SR
        x = np.sin(2 * np.pi * f * tt) * np.exp(-tt / rng.uniform(0.03, 0.09)) * db(gain + rng.uniform(-6, 3))
        bus.add(pan2(x, rng.uniform(-0.9, 0.9)), t)
    return bus.x

def shimmer_pad(t0, t1, notes, gain=-30):
    n = int((t1 - t0) * SR); t = np.arange(n) / SR
    x = np.zeros((2, n))
    for i, f in enumerate(notes):
        for c in range(2):
            det = 1 + (c - 0.5) * 0.004 + 0.0015 * i
            trem = 0.6 + 0.4 * np.sin(2 * np.pi * (0.15 + 0.07 * i) * t + i + c)
            x[c] += np.sin(2 * np.pi * f * det * t) * trem
    air = rng.standard_normal((2, n)); air = filt(air, biquad("hp", 6000), biquad("lp", 12000)) * 0.15
    x = x / len(notes) + air
    return fades(x * db(gain), (t1 - t0) * 0.4, (t1 - t0) * 0.35)

def note(name, octave):
    k = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"].index(name)
    return 440 * 2 ** ((k - 9) / 12 + (octave - 4))

# ================================================================ VOICE
def compress(x, thr=-24, ratio=2.6, att=0.004, rel=0.09, knee=6):
    e = env_follow(x, att, rel); ed = 20 * np.log10(e + 1e-9)
    over = ed - thr
    gr = np.where(over <= -knee / 2, 0, np.where(over >= knee / 2, over * (1 - 1 / ratio),
                  (over + knee / 2) ** 2 / (2 * knee) * (1 - 1 / ratio)))
    return x * db(-gr)

def deess(x, f=6500, thr=-32, amount=5):
    s = filt(x, biquad("hp", f, 0.8))
    e = 20 * np.log10(env_follow(s, 0.002, 0.05) + 1e-9)
    g = db(-np.clip((e - thr) * 0.6, 0, amount))
    return x - s + s * g

def speech_rms(x):
    hop = SR // 50; m = len(x) // hop
    r = np.sqrt(np.mean(x[:m * hop].reshape(m, hop) ** 2, 1))
    act = r > r.max() * db(-30)
    return np.sqrt(np.mean(r[act] ** 2))

voice_dry = np.zeros(N + SR * 4)
for i, fn in enumerate(NARRATION_FILES):
    v = decode(os.path.join(AUDIO, "vo", fn), 1)[0]
    v = filt(v, biquad("hp", 70), biquad("lowshelf", 150, gain=2.5), biquad("peak", 340, 1.1, -2.0),
             biquad("peak", 3000, 0.9, 1.5), biquad("highshelf", 11000, gain=1.0))
    v = deess(compress(v))
    v *= db(-20) / speech_rms(v)                      # every line at the same spoken level
    v = fades(v, 0.01, 0.04)
    k = int(round(NARRATION_START[i] * SR))
    voice_dry[k:k + len(v)] += v

voice_mix = np.vstack([voice_dry, voice_dry]) + reverb(hp(voice_dry, 250))[:, :voice_dry.shape[0]] * db(-17)
voice_env = env_follow(voice_dry, 0.01, 0.35)          # used to duck music and effects

# ================================================================ MUSIC
music = decode(os.path.join(AUDIO, "music", "music_v1.mp3"), 2)
music = np.pad(music, ((0, 0), (0, max(0, N + SR * 4 - music.shape[1]))))[:, :N + SR * 4]
music = filt(music, biquad("peak", 2600, 0.8, -1.5))   # make room for the voice
# fade the tail so the final chord lands inside 80.0 s
t = np.arange(music.shape[1]) / SR
music *= np.where(t < 78.6, 1, np.where(t < 80.0, np.cos(np.clip((t - 78.6) / 1.4, 0, 1) * np.pi / 2) ** 1.5, 0))
music *= db(-3.0)
vact = np.clip((20 * np.log10(voice_env + 1e-9) + 46) / 12, 0, 1)   # 0 = silence, 1 = speech
vact = signal.fftconvolve(vact, np.ones(SR // 10) / (SR // 10), mode="same")
music_duck = db(-9.0 * vact)
music *= music_duck

# ================================================================ EFFECTS
fx = Bus()
X = lambda *a, **k: cue(fx, *a, **k)

# --- S1  0-8  the ancient steppe
X("nature-gentle-wind-in-grass-0722", 0.0, -9, fi=1.6, fo=1.6, length=9.3)
X("nature-desert-wind-0725", 0.0, -17, fi=2.5, fo=2.0, lpf=1800, length=9.0)
X("boom-sub-bass-drop-0171", 0.45, -6)
X("boom-deep-boom-with-granular-tail-1171", 0.45, -11, wet=0.35, ir=BIG)
X("nature-distant-wolf-howl-0790", 5.6, -27, pan=-0.55, lpf=2600, wet=0.5, ir=BIG)
X("whoosh-reverse-cymbal-swell-0008", 8.0, -15, at="peak")            # light sweep into S2
X("whoosh-rising-reveal-whoosh-1024", 8.0, -12, at="peak", pan=0.2)
X("ding-magic-dust-transition-0015", 7.95, -20, wet=0.3)

# --- S2  8-16  the seven robbers
fx.add(gallop(8.0, 16.3, gain_curve=lambda t: db(-20 + 6 * min(1, (t - 8) / 6)),
              dist_curve=lambda t: 0.55 - 0.3 * min(1, (t - 8) / 7)), 0)
X("nature-horse-hoofbeats-0780", 8.6, -15, pan=-0.4, fi=0.3, fo=0.4)
X("nature-horse-hoofbeats-0780", 11.0, -14, pan=0.45, rate=1.05, fi=0.2, fo=0.4)
X("nature-horse-hoofbeats-0780", 13.3, -13, pan=-0.1, rate=0.96, fi=0.2, fo=0.5)
X("nature-horse-neigh-0772", 10.2, -19, pan=0.6, wet=0.25)
X("foley-leather-coat-pulled-tight-1473", 9.6, -15, pan=-0.3)
X("foley-leather-coat-pulled-tight-1473", 12.9, -16, pan=0.35, rate=0.92)
for k, tt in enumerate((9.34, 10.68, 12.01, 13.34)):                 # low drums on the bar grid
    X("boom-hollow-cinematic-tom-hit-1178", tt, -11 + k, wet=0.25, ir=BIG)
X("fun-deep-tom-roll-to-accent-4136", 16.0, -9, at="peak", wet=0.2)  # roll into the cut
X("boom-arena-drum-double-strike-3716", 16.0, -10, at="peak")
X("boom-sub-bass-drop-0171", 16.0, -9)

# --- S3  16-24  the leader watching the village
X("nature-wind-across-reeds-0730", 16.0, -14, fi=0.8, fo=1.5, length=8.6)
X("nature-skyscraper-gap-gusts-with-loose-rattles-2573", 16.2, -22, fi=1.5, fo=1.5, lpf=2500, length=8.0)
X("horror-whistle-wind-sharp-accent-3910", 17.2, -24, pan=0.5, lpf=5000, wet=0.4)
X("nature-sheep-bleat-0774", 18.6, -28, pan=0.55, lpf=2200, wet=0.6, ir=BIG)
X("nature-cow-lowing-0773", 20.9, -29, pan=0.35, lpf=1600, wet=0.6, ir=BIG)
X("nature-campfire-crackle-burst-0791", 19.5, -31, pan=0.5, lpf=3000, wet=0.4)
X("whoosh-thunder-body-distant-reverse-bloom-4194", 24.0, -14, at="peak")   # dark wipe
X("boom-arena-drum-reverse-lead-and-hit-3726", 24.0, -11, at="peak")

# --- S4  24-32  the raid
fx.add(gallop(24.0, 32.4, horses=7, tempo=2.45, gain_curve=lambda t: db(-15.5),
              dist_curve=lambda t: 0.15, spread=0.95), 0)
X("nature-horse-hoofbeats-0780", 24.2, -13, pan=0.5, fi=0.05, fo=0.4)
X("nature-horse-hoofbeats-0780", 27.4, -15, pan=-0.6, rate=1.04, fo=0.4)
X("nature-horse-hoofbeats-0780", 29.8, -15, pan=0.2, rate=0.97, fo=0.6)
X("reaction-sharp-gasp-solo-3381", 24.18, -15, pan=-0.45, wet=0.2)      # the frightened woman
X("nature-horse-neigh-0772", 24.75, -14, pan=0.55, wet=0.2)
X("whoosh-abrasive-sand-close-pass-3807", 25.4, -14, pan=-0.6, at="peak")
X("whoosh-abrasive-sand-close-pass-3807", 27.9, -17, pan=0.6, at="peak", rate=0.9)
X("whoosh-abrasive-sand-close-pass-3807", 30.4, -17, pan=-0.2, at="peak", rate=1.1)
X("reaction-crowd-cheer-0252", 25.6, -30, rate=0.84, lpf=900, hpf=200, wet=0.7, ir=BIG, fi=0.4, fo=0.8)  # far-off commotion
X("reaction-losing-groan-two-people-3431", 27.1, -26, pan=-0.6, lpf=2500, wet=0.5)
X("nature-sheep-bleat-0774", 26.3, -23, pan=0.7, wet=0.3)
X("nature-cow-lowing-0773", 28.4, -23, pan=-0.7, wet=0.35)
X("nature-sheep-bleat-0774", 30.1, -23, pan=-0.3, rate=1.12, wet=0.3)
X("fun-goat-scream-01", 29.3, -30, pan=0.75, lpf=3500, wet=0.5)
X("boom-hollow-cinematic-tom-hit-1178", 25.35, -14, wet=0.2, ir=BIG)
X("boom-hollow-cinematic-tom-hit-1178", 28.02, -14, wet=0.2, ir=BIG)
X("whoosh-desert-blast-sweep-into-vacuum-3831", 32.0, -10, at="peak")   # dust transition
X("whoosh-abrasive-sand-sweep-into-vacuum-3837", 32.0, -14, at="peak", pan=0.3)

# --- S5  32-40  leaving with the loot
fx.add(gallop(32.0, 39.5, horses=7, tempo=1.65, gain_curve=lambda t: db(-15 - 9 * (t - 32) / 7.5),
              dist_curve=lambda t: 0.3 + 0.55 * (t - 32) / 7.5, spread=0.7), 0)
X("nature-sheep-bleat-0774", 33.4, -22, pan=-0.5, wet=0.3)
X("nature-cow-lowing-0773", 35.1, -25, pan=0.5, wet=0.4)
X("nature-sheep-bleat-0774", 36.9, -26, pan=0.3, rate=0.94, wet=0.4, lpf=3000)
X("foley-leather-coat-pulled-tight-1473", 33.0, -16, pan=0.4)
X("foley-leather-coat-pulled-tight-1473", 35.9, -18, pan=-0.4, rate=1.08)
X("foley-barn-door-ease-open-1609", 34.6, -27, pan=-0.2, lpf=2000)      # creaking pack-ropes
X("nature-open-barn-gusts-with-loose-rattles-2574", 33.0, -24, fi=3.0, fo=1.0, length=8.0)
X("nature-beach-hut-rolling-gusts-2558", 35.5, -21, fi=2.5, fo=1.0, length=5.6, lpf=3000)
X("whoosh-thunder-body-distant-reverse-bloom-4194", 40.0, -13, at="peak", rate=0.92)  # into midnight
X("boom-sub-bass-drop-0171", 40.0, -8)

# --- S6  40-48  the mysterious night (lightning at 40.92, 44.21, 46.67 s)
X("nature-skyscraper-gap-gusts-with-loose-rattles-2573", 39.9, -16, fi=1.0, fo=1.0, length=8.4)
X("nature-desert-wind-0725", 40.2, -17, fi=2.0, fo=0.8, length=8.0)
X("nature-thunder-clap-storm-02", 40.95, -7, at=0.01, wet=0.3, ir=BIG)
X("nature-thunder-clap-storm-01", 44.26, -6, at=0.19, wet=0.3, ir=BIG, pan=-0.2)
X("nature-thunder-clap-01", 46.70, -5, at=0.32, wet=0.25, ir=BIG, pan=0.2)
X("boom-earthquake-sustained-tremor-3881", 42.2, -13, fi=0.8, fo=1.2)
X("boom-cinematic-impact-01", 41.0, -17, lpf=900, fi=0.5, fo=1.5)
X("fun-expanding-energy-ring-0034", 45.3, -21, wet=0.4, ir=BIG)
X("ding-magic-seal-breaking-0038", 46.9, -24, wet=0.4)
X("whoosh-cinematic-bass-riser-0002", 48.0, -11, at="peak")
X("boom-riser-ending-in-a-hard-hit-0006", 48.0, -10, at="peak")
X("boom-dramatic-reveal-01", 48.0, -9, at="peak", wet=0.3, ir=BIG)   # blue-white flash

# --- S7  48-55.4  the ascension
X("whoosh-breaking-surf-rising-spiral-4178", 50.9, -15, at="peak", pan=-0.3)
X("whoosh-crumpled-foil-rising-spiral-4173", 53.0, -19, at="peak", pan=0.35)
X("whoosh-bowed-string-texture-riser-0004", 49.8, -20, at="peak")
X("nature-desert-wind-0725", 48.0, -22, fi=0.3, fo=3.0, length=6.0, hpf=400)
fx.add(sparkles(48.6, 55.4, 5, gain=-33), 0)
X("whoosh-soft-air-riser-0001", 55.6, -17, at="peak")
X("ding-magic-dust-transition-0015", 55.5, -16, wet=0.4)              # golden particle transition

# --- S8  55.4-63.5  the transformation
X("boom-deep-boom-with-granular-tail-1171", 55.75, -9, wet=0.5, ir=BIG)
X("boom-sub-bass-drop-0171", 55.75, -11)
X("ding-hollow-cathedral-shimmer-0045", 56.0, -15, wet=0.4, ir=BIG)
X("fun-sparkling-frost-spread-0042", 57.6, -19, at="peak", wet=0.3)
fx.add(sparkles(56.0, 63.4, 9, 2600, 8500, gain=-32), 0)
fx.add(shimmer_pad(56.0, 64.0, [note("F#", 6), note("A#", 6), note("C#", 7), note("D#", 7)], gain=-36), 56.0)
X("whoosh-reverse-cymbal-swell-0008", 63.5, -17, at="peak")
X("ding-crystal-twinkle-0013", 63.45, -17, wet=0.4)

# --- S9  63.5-71.4  the seven stars: seven chimes, one for each star
for k, (nm, o, tt) in enumerate([("D#", 6, 64.05), ("F#", 6, 64.85), ("G#", 6, 65.65), ("A#", 6, 66.45),
                                  ("C#", 7, 67.25), ("D#", 7, 68.05), ("F#", 7, 68.85)]):
    c = chime(note(nm, o), 2.8, db(-27 - 0.5 * k))
    st = pan2(c, -0.6 + 1.2 * k / 6)
    fx.add(st + reverb(c, BIG)[:, :st.shape[1]] * 0.45, tt)
fx.add(sparkles(63.5, 71.2, 4, 3000, 9000, gain=-35), 0)
fx.add(shimmer_pad(63.0, 72.0, [note("D#", 5), note("F#", 5), note("A#", 5), note("D#", 6)], gain=-38), 63.0)
X("whoosh-reverse-cymbal-swell-0008", 71.45, -18, at="peak")          # cosmic light transition
X("ding-hollow-cathedral-shimmer-0045", 71.4, -19, wet=0.5, ir=BIG)

# --- S10  71.4-80  the eternal legend
X("nature-gentle-wind-in-grass-0722", 71.1, -14, fi=1.5, fo=2.2, length=8.9)
X("nature-wind-across-reeds-0730", 72.0, -24, fi=2.0, fo=2.0, length=8.0, lpf=2500)
X("nature-horse-hoofbeats-0780", 73.2, -27, start=1.1, length=0.75, lpf=1500, pan=-0.35, fi=0.05, fo=0.3)
X("nature-horse-neigh-0772", 74.6, -29, pan=-0.35, lpf=2200, wet=0.45, ir=BIG, rate=0.95)
X("foley-leather-coat-pulled-tight-1473", 75.6, -27, pan=-0.3, lpf=4000)
X("boom-muffled-impact-under-speech-1172", 77.3, -12, wet=0.5, ir=BIG)    # closing title
X("boom-deep-boom-with-granular-tail-1171", 77.3, -16, wet=0.6, ir=BIG)
for nm, o, d in [("D#", 5, 0.0), ("A#", 5, 0.05), ("F#", 6, 0.1)]:
    c = chime(note(nm, o), 3.0, db(-31))
    fx.add(pan2(c, 0) + reverb(c, BIG)[:, :len(c)] * 0.5, 77.3 + d)

sfx_bus = fx.x
sfx_bus *= db(-5.0 * vact)[None, :sfx_bus.shape[1]]       # effects sit beneath the narration

# ================================================================ MIX + MASTER
def cut(x): return x[..., :N]
voice_mix, music, sfx_bus = cut(voice_mix), cut(music), cut(sfx_bus)
# overall fade (no click at the head, smooth fade to silence at 80 s)
tt = np.arange(N) / SR
master_env = np.clip(tt / 0.25, 0, 1) * np.where(tt < 79.0, 1, np.cos(np.clip((tt - 79.0) / 1.0, 0, 1) * np.pi / 2))
stems = {"voice": voice_mix * master_env, "music": music * master_env, "sfx": sfx_bus * master_env}
mix = sum(stems.values())

def write(path, x):
    x = np.asarray(x, np.float32)
    if x.ndim == 1: x = np.vstack([x, x])
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                        "-c:a", "pcm_s24le", path], input=x.T.tobytes(), check=True)

def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    I = float(tail.split("I:")[1].split("LUFS")[0]); TP = float(tail.split("Peak:")[1].split("dBFS")[0])
    return I, TP

tmp = os.path.join(OUT, "_premix.wav"); write(tmp, mix)
I, TP = loudness(tmp)
g = db(-14.0 - I)
print(f"premix {I:.1f} LUFS, TP {TP:.1f} -> gain {20*np.log10(g):+.1f} dB")
for k in stems: stems[k] *= g
mix *= g
write(tmp, mix)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af",
                "alimiter=limit=0.84:attack=3:release=60:level=false:asc=1,aresample=48000",
                "-c:a", "pcm_s24le", os.path.join(OUT, "mix.wav")], check=True)
os.remove(tmp)
for k, v in stems.items():
    write(os.path.join(OUT, f"stem_{k}.wav"), v)

clean = voice_dry[:N]
write(tmp, clean); I2, _ = loudness(tmp); os.remove(tmp)
write(os.path.join(OUT, "voiceover_clean.wav"), clean * db(-16 - I2))
I, TP = loudness(os.path.join(OUT, "mix.wav"))
print(f"final mix {I:.1f} LUFS, true peak {TP:.1f} dBTP")
json.dump({"integrated_lufs": I, "true_peak_dbtp": TP}, open(os.path.join(OUT, "loudness.json"), "w"))
