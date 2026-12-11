"""Original background music for the reel (royalty-free: composed here, rendered with FluidSynth
and the MIT-licensed FluidR3_GM soundfont; drums synthesised in numpy).

Soft modern "beauty lounge" groove, F major, 96 BPM (bar = 2.5 s, so every edit lands on a beat).
Progression (4 bars): Fmaj9 | Dm9 | Bbmaj9 | C9sus4
Arrangement on the video timeline:
  0.0-10.0   intro     felt piano arpeggios + warm pad (morning)
  10.0       beat in   soft kick, rim/snap, round bass (salon door opens - hard cut)
  22.5-55.0  groove    + shaker/hats, electric-piano chords, sparse bell motif
  55.0-62.5  lift      + celesta sparkle (results)
  62.5-      outro     drums out, piano + pad, final Fmaj9 rings out to the fade
"""
import os, subprocess, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P

SR = 48000
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
OUT = os.path.join(P.ASSETS, "music")
TMP = os.path.join(P.WORK, "music")
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
TPB = 480                      # ticks per beat
B = P.BEAT                     # 0.625 s
RNG = np.random.default_rng(7)
LEN = P.END + 3.0              # render a little past the end for the reverb tail

CHORDS = [  # (bass root, chord voicing) per bar, repeating
    (41, [57, 60, 64, 67]),    # Fmaj9   F | A C E G
    (38, [53, 57, 60, 64]),    # Dm9     D | F A C E
    (46, [57, 60, 62, 65]),    # Bbmaj9  Bb| A C D F
    (36, [55, 58, 62, 65]),    # C9sus4  C | G Bb D F
]
NBARS = int(np.ceil(LEN / P.BAR))


def chord(bar):
    return CHORDS[bar % 4]


# ------------------------------------------------------------------ tiny MIDI writer
def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.insert(0, (n & 0x7F) | 0x80)
        n >>= 7
    return bytes(out)


def write_midi(path, notes, program, cc=None):
    """notes: list of (start_beats, dur_beats, pitch, velocity). Format 0, channel 0."""
    ev = []
    for s, d, p, v in notes:
        s = max(0.0, s)
        ev.append((int(round(s * TPB)), 1, bytes([0x90, p, max(1, min(127, int(v)))])))
        ev.append((int(round((s + d) * TPB)), 0, bytes([0x80, p, 0])))
    for t, num, val in (cc or []):
        ev.append((int(round(t * TPB)), 0, bytes([0xB0, num, val])))
    ev.sort(key=lambda e: (e[0], e[1]))
    trk = bytearray()
    trk += vlq(0) + b"\xFF\x51\x03" + struct.pack(">I", int(60e6 / P.BPM))[1:]
    trk += vlq(0) + bytes([0xC0, program])
    trk += vlq(0) + bytes([0xB0, 91, 70]) + vlq(0) + bytes([0xB0, 93, 20])   # reverb / chorus send
    last = 0
    for t, _, data in ev:
        trk += vlq(t - last) + data
        last = t
    trk += vlq(0) + b"\xFF\x2F\x00"
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, TPB))
        f.write(b"MTrk" + struct.pack(">I", len(trk)) + trk)


def render(name, notes, program, gain=0.5, cc=None):
    mid = os.path.join(TMP, name + ".mid")
    wav = os.path.join(TMP, name + ".wav")
    write_midi(mid, notes, program, cc)
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", str(gain), "-r", str(SR), "-F", wav,
                    "-o", "synth.reverb.room-size=0.75", "-o", "synth.reverb.damp=0.35",
                    "-o", "synth.reverb.width=0.9", "-o", "synth.reverb.level=0.6",
                    "-o", "synth.chorus.active=1", SF2, mid], check=True)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    y = np.zeros((int(LEN * SR), 2))
    y[:min(len(x), len(y))] = x[:len(y)]
    return y


def hum(t, v, dt=0.012, dv=6):
    return t + RNG.normal(0, dt / B), v + RNG.normal(0, dv)


def beats(t):
    return t / B


# ------------------------------------------------------------------ parts
def piano_part():
    """Felt-piano arpeggios: whole intro and outro, sparse ornaments in the middle."""
    notes = []
    for bar in range(NBARS):
        t0 = bar * 4
        sec = bar * P.BAR
        root, ch = chord(bar)
        if sec < 10.0 or sec >= 62.5:
            pat = [ch[0] - 12, ch[1], ch[2], ch[3], ch[2] + 12, ch[3], ch[1], ch[2]]
            base_v = 50 if sec < 10.0 else 46
            if sec >= 67.5:   # final chord: one rolled Fmaj9 that rings out
                if sec < 70.0:
                    for k, p in enumerate([41, 48, 57, 60, 64, 67, 72]):
                        notes.append((t0 + k * 0.09, 12.0, p, 52 - k * 2))
                continue
            for k, p in enumerate(pat):
                s, v = hum(t0 + k * 0.5, base_v + (8 if k % 4 == 0 else 0) - k)
                notes.append((s, 1.6, p, v))
        elif 22.5 <= sec < 55.0 and bar % 2 == 1:
            # gentle answering phrase in the gaps (high register, low velocity)
            for k, p in enumerate([ch[3] + 12, ch[2] + 12, ch[1] + 12]):
                s, v = hum(t0 + 2.5 + k * 0.5, 34 - 3 * k)
                notes.append((s, 1.2, p, v))
    return notes


def pad_part():
    notes, cc = [], []
    for bar in range(NBARS):
        sec = bar * P.BAR
        if sec >= 70.0:
            break
        root, ch = chord(bar)
        if sec >= 67.5:
            root, ch = CHORDS[0]
        v = 40 if sec < 10 else (46 if sec < 62.5 else 40)
        for p in [root + 12] + ch:
            notes.append((bar * 4 + 0.02, 4.0 if sec < 67.5 else 10.0, p, v))
    # slow swell at the very start
    for i in range(16):
        cc.append((i * 0.25, 7, int(30 + 70 * i / 15)))
    return notes, cc


def bass_part():
    notes = []
    for bar in range(NBARS):
        sec = bar * P.BAR
        if not (10.0 <= sec < 62.5):
            continue
        root, _ = chord(bar)
        r = root - 12 if root > 40 else root
        patt = [(0, 1.4, r, 84), (1.5, 0.45, r, 64), (2.5, 0.9, r + 7, 72), (3.5, 0.45, r + 12, 60)]
        if sec < 22.5:
            patt = [(0, 2.3, r, 80), (2.5, 1.3, r + 7, 66)]
        for s, d, p, v in patt:
            s, v = hum(bar * 4 + s, v, 0.006, 4)
            notes.append((s, d, p, v))
    return notes


def epiano_part():
    notes = []
    for bar in range(NBARS):
        sec = bar * P.BAR
        if not (22.5 <= sec < 62.5):
            continue
        _, ch = chord(bar)
        for s in (0.0, 1.5, 2.5):          # soft syncopated chord stabs
            for k, p in enumerate(ch):
                ss, v = hum(bar * 4 + s + k * 0.012, 44 if s == 0 else 36, 0.006, 3)
                notes.append((ss, 0.9 if s else 1.4, p, v))
    return notes


MOTIF = [  # bell motif over one 4-bar cycle: (beat, pitch)
    (0.0, 84), (1.5, 81), (2.0, 79), (6.5, 77), (7.0, 76), (12.0, 81), (13.5, 79), (14.0, 77), (14.5, 72),
]


def bells_part():
    notes = []
    for bar in range(0, NBARS, 4):
        sec = bar * P.BAR
        if 22.5 <= sec < 62.5:
            vel = 46 if sec < 55 else 56
            for b, p in MOTIF:
                s, v = hum(bar * 4 + b, vel, 0.008, 4)
                notes.append((s, 1.5, p, v))
    # lift: celesta sparkle 55-62.5 (rising arpeggio each bar)
    for bar in range(22, 25):
        _, ch = chord(bar)
        for k, p in enumerate([ch[0] + 24, ch[1] + 24, ch[2] + 24, ch[3] + 24]):
            s, v = hum(bar * 4 + 2 + k * 0.25, 40 + 4 * k, 0.005, 3)
            notes.append((s, 1.0, p, v))
    return notes


# ------------------------------------------------------------------ synthesised drums
def env(n, a, d):
    t = np.arange(n) / SR
    return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)


def kick():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 46 + 80 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env(n, 0.001, 0.16)
    x += 0.15 * RNG.normal(0, 1, n) * env(n, 0.0005, 0.004)
    return x * 0.9


def snap():
    n = int(0.35 * SR)
    noise = RNG.normal(0, 1, n)
    x = bandpass(noise, 1200, 5200) * env(n, 0.001, 0.05)
    x += 0.25 * np.sin(2 * np.pi * 330 * np.arange(n) / SR) * env(n, 0.001, 0.03)
    return x * 0.45


def shaker():
    n = int(0.12 * SR)
    x = bandpass(RNG.normal(0, 1, n), 5000, 12000) * env(n, 0.012, 0.03)
    return x * 0.22


def hat():
    n = int(0.08 * SR)
    x = bandpass(RNG.normal(0, 1, n), 7000, 16000) * env(n, 0.0008, 0.018)
    return x * 0.2


def swell(dur):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    x = bandpass(RNG.normal(0, 1, n), 2000, 11000) * (t ** 2.2) * 0.18
    x[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    return x


def bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))


def reverb(x, secs=1.6, mix=0.18):
    n = int(secs * SR)
    ir = RNG.normal(0, 1, (n, 2)) * np.exp(-np.arange(n) / SR / (secs / 6.9))[:, None]
    ir[:, 0] = bandpass(ir[:, 0], 200, 9000)
    ir[:, 1] = bandpass(ir[:, 1], 200, 9000)
    ir /= np.sqrt((ir ** 2).sum(0))
    L = len(x) + n
    N = 1 << int(np.ceil(np.log2(L)))
    wet = np.stack([np.fft.irfft(np.fft.rfft(x[:, c], N) * np.fft.rfft(ir[:, c], N), N)[:len(x)] for c in (0, 1)], 1)
    return x + mix * wet


def drums():
    out = np.zeros((int(LEN * SR), 2))

    def put(sample, t, gain=1.0, pan=0.0):
        s = int(round((t + RNG.normal(0, 0.003)) * SR))
        e = min(len(out), s + len(sample))
        if s >= len(out):
            return
        out[s:e, 0] += sample[:e - s] * gain * (1 - pan) ** 0.5
        out[s:e, 1] += sample[:e - s] * gain * (1 + pan) ** 0.5

    K, S = kick(), snap()
    for bar in range(NBARS):
        t0 = bar * P.BAR
        if not (10.0 <= t0 < 62.5):
            continue
        full = t0 >= 22.5
        put(K, t0, 1.0)
        put(K, t0 + 2.5 * B, 0.8)
        if full and bar % 2 == 1:
            put(K, t0 + 3.75 * B, 0.45)
        put(S, t0 + 1 * B, 0.9 if full else 0.7, -0.1)
        put(S, t0 + 3 * B, 0.9 if full else 0.7, -0.1)
        if full:
            for k in range(16):
                put(shaker(), t0 + k * B / 4, (0.9 if k % 2 == 0 else 0.55) * (1.0 if k % 4 else 0.7), 0.35)
            for k in range(8):
                put(hat(), t0 + k * B / 2 + B / 4, 0.6, -0.3)
    # soft riser into the beat drop at 10.0 and into the lift at 55.0
    sw = swell(1.25)
    put(np.asarray(sw), 10.0 - 1.25, 1.0)
    put(np.asarray(swell(1.25)), 55.0 - 1.25, 0.7)
    return reverb(out, 1.4, 0.22)


def build():
    pad_notes, pad_cc = pad_part()
    stems = {
        "piano": render("piano", piano_part(), 0, gain=0.55),
        "pad": render("pad", pad_notes, 89, gain=0.32, cc=pad_cc),
        "bass": render("bass", bass_part(), 33, gain=0.55),
        "epiano": render("epiano", epiano_part(), 4, gain=0.35),
        "bells": render("bells", bells_part(), 8, gain=0.33),
        "drums": drums(),
    }
    level = {"piano": 1.8, "pad": 0.85, "bass": 0.9, "epiano": 0.85, "bells": 0.9, "drums": 0.17}
    mix = sum(stems[k] * level[k] for k in stems)
    # tame low-mid mud below the voice, gentle high shelf for air
    for c in (0, 1):
        X = np.fft.rfft(mix[:, c])
        f = np.fft.rfftfreq(len(mix), 1 / SR)
        g = 1 - 0.3 * np.exp(-((np.log2(np.maximum(f, 1) / 300)) ** 2) / 0.5)    # -3 dB @ 300 Hz
        g *= 1 / (1 + (30 / np.maximum(f, 1)) ** 4)                               # sub-sonic cut
        mix[:, c] = np.fft.irfft(X * g, len(mix))
    t = np.arange(len(mix)) / SR
    fade_in = np.clip(t / 1.5, 0, 1) ** 1.5
    fade_out = np.clip((P.END - t) / (P.END - 66.0), 0, 1) ** 1.3
    mix *= (fade_in * fade_out)[:, None]
    mix = mix[:int(P.END * SR)]
    mix /= np.abs(mix).max() / 0.7
    for k, v in stems.items():
        np.save(os.path.join(TMP, f"stem_{k}.npy"), v[:int(P.END * SR)].astype(np.float32))
    np.save(os.path.join(P.WORK, "music_bed.npy"), mix.astype(np.float32))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", os.path.join(OUT, "background_music_original.wav")],
                   input=mix.astype(np.float32).tobytes(), check=True)
    # keep the score for reference / re-orchestration
    for k in ("piano", "pad", "bass", "epiano", "bells"):
        os.replace(os.path.join(TMP, k + ".mid"), os.path.join(OUT, f"score_{k}.mid"))
    print("music rendered", mix.shape, "peak", np.abs(mix).max())


if __name__ == "__main__":
    build()
