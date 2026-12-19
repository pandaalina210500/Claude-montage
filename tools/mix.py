"""Audio mix: VO (re-timed per sentence) + music with sidechain ducking + SFX, loudness-normalised.
usage: mix.py v1|v2  -> audio/mix_<v>.wav
"""
import sys, os, json, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import tl
from tl import ROOT, T_B, T_C, T_D, T_CARD, T_FIN, T_CTA

SR = 48000


def load(path, filters=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path]
    if filters:
        cmd += ["-af", filters]
    cmd += ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def db(x):
    return 10 ** (x / 20)


def fade(x, fin=0.01, fout=0.01):
    n = len(x)
    a, b = int(fin * SR), int(fout * SR)
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        x[n - b:] *= np.linspace(1, 0, b)[:, None]
    return x


def place(bus, clip, t, gain=1.0):
    i = int(round(t * SR))
    if i >= len(bus):
        return
    n = min(len(clip), len(bus) - i)
    bus[i:i + n] += clip[:n] * gain


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def onepole(x, att, rel):
    """Envelope follower with separate attack/release (seconds)."""
    a_att = np.exp(-1 / (att * SR / 64)); a_rel = np.exp(-1 / (rel * SR / 64))
    xs = x[::64]
    y = np.zeros_like(xs); v = 0.0
    for i, s in enumerate(xs):
        c = a_att if s > v else a_rel
        v = c * v + (1 - c) * s
        y[i] = v
    return np.interp(np.arange(len(x)), np.arange(len(xs)) * 64, y)


def main():
    ver = sys.argv[1]
    P = tl.configure(ver)
    end = P["END"]
    T_D, T_CARD, T_FIN, T_CTA = P["T_D"], P["T_CARD"], P["T_FIN"], P["T_CTA"]
    N = int(round(end * SR))

    # ---------------- voice-over: cut at gap midpoints, re-time per sentence
    vo = load(tl.VO_FILE, "highpass=f=75,equalizer=f=250:t=q:w=1.2:g=-1.5,equalizer=f=4200:t=q:w=1.5:g=1.8,"
                          "acompressor=threshold=-21dB:ratio=2.6:attack=6:release=90:makeup=2.2")
    sp = tl.SENT_SPEECH
    cuts = [0.0] + [(sp[i][1] + sp[i + 1][0]) / 2 for i in range(len(sp) - 1)] + [len(vo) / SR]
    vobus = np.zeros((N, 2), np.float32)
    for i in range(len(sp)):
        if tl.VO_OFF[i] is None:          # sentence removed in this version
            continue
        a, b = int(cuts[i] * SR), int(cuts[i + 1] * SR)
        seg = fade(vo[a:b].copy(), 0.015, 0.03)
        place(vobus, seg, cuts[i] + tl.VO_OFF[i])
    vobus *= db(-16.5 - rms_db(vobus[np.abs(vobus).max(1) > 0.003]))   # speech-active RMS -> -18 dBFS

    # subtle room so the voice sits inside the music (very light early reflections)
    room = np.zeros_like(vobus)
    for dly, g in ((0.023, 0.10), (0.041, 0.07), (0.067, 0.045), (0.093, 0.03)):
        d = int(dly * SR)
        room[d:] += vobus[:-d] * g
    room[:, 0], room[:, 1] = room[:, 0] * 1.0, np.roll(room[:, 1], 37)
    vobus += room

    # ---------------- music
    mus = load(ROOT + "/music/music_a.mp3")
    musbus = np.zeros((N, 2), np.float32)
    if P["MUSIC_CUT"]:
        # remove exactly one 4-bar phrase, cutting on two matching downbeats with a short equal-power crossfade
        c0, c1 = (int(round(x * SR)) for x in P["MUSIC_CUT"])
        xf = int(0.03 * SR)
        w = np.sin(np.linspace(0, np.pi / 2, xf))[:, None]
        joint = mus[c0:c0 + xf] * w[::-1] + mus[c1:c1 + xf] * w
        mus_v = np.concatenate([mus[:c0], joint, mus[c1 + xf:]])
    else:
        mus_v = mus
    m = mus_v[:N].copy()
    if ver == "v1":
        m = m[:N]
        k0, k1 = int(34.0 * SR), N
        m[k0:k1] *= np.linspace(1, 0, k1 - k0)[:, None] ** 1.5
    place(musbus, m, 0.0)
    if ver == "v2":
        # gentle reprise of the bell intro under the call-to-action
        rep = mus[int(0.55 * SR):int(5.6 * SR)].copy()
        rep = fade(rep, 0.9, 0.5)
        place(musbus, rep, T_CTA + 0.5, db(-3))
    musbus *= db(-17.5 - rms_db(mus[int(8 * SR):int(30 * SR)]))       # music body RMS -> -17.5 dBFS (before ducking)

    # ---------------- sidechain ducking from the VO
    env = np.abs(vobus).max(1)
    act = (onepole(env, 0.005, 0.05) > 0.02).astype(np.float32)
    # lookahead 60 ms
    la = int(0.06 * SR)
    act = np.maximum(act, np.concatenate([act[la:], np.zeros(la, np.float32)]))
    sm = onepole(act, 0.08, 0.45)
    duck_m = db(-11.5 * sm)[:, None]
    duck_s = db(-8.0 * sm)[:, None]
    musbus *= duck_m

    # ---------------- SFX
    S = {}
    for k in ("chime", "seal", "whoosh", "riser", "door", "bells", "toast", "paper", "sparkle", "ding", "fireworks"):
        x = load(f"{ROOT}/sfx/{k}.mp3")
        x *= db(-20.0 - rms_db(x[np.abs(x).max(1) > 0.002]))  # normalise active RMS to -20 dBFS
        S[k] = fade(x, 0.004, 0.08)
    cues = [
        (0.05, "chime", -5), (0.30, "sparkle", -11),
        (T_B - 0.10, "whoosh", -12),
        (4.22, "seal", -6), (4.30, "sparkle", -10), (4.52, "whoosh", -10),
        (5.25, "riser", -12), (7.15, "whoosh", -10), (7.45, "door", -10),
        (T_D - 0.05, "bells", -11), (11.15, "toast", -13),
        (12.38, "paper", -11), (12.50, "sparkle", -13), (13.55, "ding", -15),
        (16.70, "sparkle", -13), (16.95, "ding", -13),
        (20.00, "sparkle", -15), (23.60, "sparkle", -14), (26.35, "sparkle", -15),
        (27.00, "riser", -13), (28.75, "whoosh", -10),
        (T_FIN - 0.05, "fireworks", -8), (31.45, "fireworks", -8), (32.05, "chime", -7),
    ]
    if ver == "v2":
        A = P["APPEAR"]
        cues = [
            (0.05, "chime", -5), (0.30, "sparkle", -11),
            (T_B - 0.10, "whoosh", -12),
            (4.22, "seal", -6), (4.30, "sparkle", -10), (4.52, "whoosh", -10),
            (5.25, "riser", -12), (7.15, "whoosh", -10), (7.45, "door", -10),
            (T_D - 0.05, "bells", -11), (T_D + 0.12, "toast", -13),
            (T_CARD + 0.03, "paper", -11), (T_CARD + 0.15, "sparkle", -13),
            (A["host1"] - 0.10, "sparkle", -13), (P["HOST_BURST"] + 0.10, "ding", -13),
            (A["div3"], "sparkle", -15), (A["close1"] + 0.05, "sparkle", -14),
            (T_FIN - 2.15, "riser", -13), (T_FIN - 0.40, "whoosh", -10),
            (T_FIN - 0.05, "fireworks", -8), (T_FIN + 2.30, "fireworks", -8), (T_FIN + 2.90, "chime", -7),
            (T_CTA + 0.40, "sparkle", -11), (T_CTA + 1.20, "ding", -11),
        ]
    sfxbus = np.zeros((N, 2), np.float32)
    for t, k, g in cues:
        if t < end:
            place(sfxbus, S[k], t, db(g))
    sfxbus *= duck_s

    mix = vobus + musbus + sfxbus
    # final fades
    k0 = int((end - (1.0 if ver == "v1" else 0.6)) * SR)
    mix[k0:] *= np.linspace(1, 0, N - k0)[:, None] ** 1.3
    mix[:int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))[:, None]

    raw = ROOT + f"/audio/mix_{ver}_raw.wav"
    import soundfile as sf
    sf.write(raw, mix, SR, subtype="FLOAT")
    # two-pass loudness normalisation to -14 LUFS / -1 dBTP
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.0:LRA=9:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    js = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    af = (f"loudnorm=I=-14:TP=-1.0:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:"
          f"measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000")
    out = ROOT + f"/audio/mix_{ver}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", af, "-ar", "48000", "-c:a", "pcm_s24le", out], check=True)
    # stems for QA
    sf.write(ROOT + f"/audio/stem_vo_{ver}.wav", vobus, SR, subtype="FLOAT")
    print("in:", js["input_i"], js["input_tp"], "->", out)


if __name__ == "__main__":
    main()
