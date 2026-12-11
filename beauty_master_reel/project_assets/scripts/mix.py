"""Stage 3: audio mix and final mux.

Layers
  1. Kazakh voiceover (final_voiceover.wav, -16 LUFS per line)
  2. Original background music, ducked automatically under every voiceover phrase
  3. Subtle original salon ambience from the clips (time-stretched to follow each scene's speed ramp)
Master: -14 LUFS integrated, true peak <= -1 dBTP, AAC 320 kb/s 48 kHz stereo.
"""
import os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P
from render import pchip

SR = 48000
N = int(P.END * SR)


def run_f32(args, inp=None):
    return subprocess.run(args, input=inp, capture_output=True, check=True).stdout


def lufs(x):
    x = np.asarray(x, np.float32)
    ch = 2 if x.ndim == 2 else 1
    err = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", str(ch), "-i", "-",
                          "-af", "ebur128=framelog=quiet:peak=true", "-f", "null", "-"],
                         input=x.tobytes(), capture_output=True).stderr.decode()
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1])
    tp = re.findall(r"Peak:\s+(-?[\d.inf]+) dBFS", err)
    return I, (float(tp[-1]) if tp else None)


def clip_audio(n, s0, s1, tempo):
    path = os.path.join(P.UPLOADS, P.CLIPS[n]["file"])
    chain = [f"atrim={s0}:{s1}", "asetpts=PTS-STARTPTS", "highpass=f=110", "lowpass=f=12000"]
    t = tempo
    while t < 0.5:
        chain.append("atempo=0.5")
        t /= 0.5
    if abs(t - 1) > 1e-3:
        chain.append(f"atempo={t:.5f}")
    raw = run_f32(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-af", ",".join(chain),
                   "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def ambience():
    bus = np.zeros((N, 2))
    for sc in P.SCENES:
        n = sc["clip"]
        if n not in P.AMBIENCE:
            continue
        w0, w1 = P.scene_window(sc)
        ks = sc["remap"]
        f = pchip([k[0] for k in ks], [k[1] for k in ks])
        bounds = [k[0] for k in ks]
        layer = np.zeros((N, 2))
        for ta, tb in zip(bounds, bounds[1:]):
            sa, sb = f(ta), f(tb)
            if sb - sa < 0.05:            # freeze-frame tail: no new sound
                continue
            seg = clip_audio(n, sa, sb, (sb - sa) / (tb - ta))
            s = int((w0 + ta) * SR)
            L = min(len(seg), int((tb - ta) * SR) + int(0.03 * SR), N - s)
            seg = seg[:L].copy()
            x = int(0.03 * SR)
            seg[:x] *= np.linspace(0, 1, x)[:, None]
            seg[-x:] *= np.linspace(1, 0, x)[:, None]
            layer[s:s + L] += seg
        # scene edges: follow the picture (dissolve length or a short 80 ms fade on cuts)
        t = np.arange(N) / SR
        fin = max(sc["xin"], 0.08)
        fout = max(sc["xout"], 0.08)
        g = np.clip((t - w0) / fin, 0, 1) * np.clip((w1 - t) / fout, 0, 1)
        bus += layer * g[:, None] * P.AMBIENCE[n]
    return bus


def duck_gain(vo, depth_db=-10.0, attack=0.06, release=0.55, look=0.10):
    hop = int(0.005 * SR)
    frames = len(vo) // hop
    rms = np.sqrt((vo[:frames * hop].reshape(frames, hop) ** 2).mean(1) + 1e-12)
    active = (20 * np.log10(rms) > -45).astype(float)
    # bridge short pauses between words so the music does not pump
    k = int(0.80 / 0.005)
    act = np.convolve(active, np.ones(k), "same") > 0
    lk = int(look / 0.005)
    act = np.concatenate([act[lk:], np.zeros(lk, bool)])            # look-ahead
    target = np.where(act, 10 ** (depth_db / 20), 1.0)
    g = np.empty_like(target)
    cur = 1.0
    a_up, a_dn = np.exp(-0.005 / release), np.exp(-0.005 / attack)
    for i, tg in enumerate(target):
        c = a_dn if tg < cur else a_up
        cur = tg + (cur - tg) * c
        g[i] = cur
    return np.interp(np.arange(len(vo)), np.arange(frames) * hop + hop / 2, g)


def main():
    vo = np.load(os.path.join(P.WORK, "vo_track.npy")).astype(np.float64)[:N]
    vo = np.pad(vo, (0, N - len(vo)))
    music = np.load(os.path.join(P.WORK, "music_bed.npy")).astype(np.float64)[:N]
    music = np.pad(music, ((0, N - len(music)), (0, 0)))
    amb = ambience()

    mI, _ = lufs(music)
    music *= 10 ** ((-23.5 - mI) / 20)           # bed level before ducking
    g = duck_gain(vo)
    music_d = music * g[:, None]
    aI, _ = lufs(amb)
    amb *= 10 ** ((-35.0 - aI) / 20) if np.isfinite(aI) else 1.0

    mix = np.stack([vo, vo], 1) + music_d + amb
    I, tp = lufs(mix)
    mix *= 10 ** ((-14.0 - I) / 20)
    np.save(os.path.join(P.WORK, "mix_prelimit.npy"), mix.astype(np.float32))
    # true-peak safe limiter (4x oversampled), then verify
    out_wav = os.path.join(P.WORK, "mix_master.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-af", "aresample=192000,alimiter=limit=0.83:attack=3:release=60:level=false,aresample=48000",
                    "-c:a", "pcm_s24le", out_wav], input=mix.astype(np.float32).tobytes(), check=True)
    raw = run_f32(["ffmpeg", "-v", "error", "-i", out_wav, "-f", "f32le", "-"])
    fin = np.frombuffer(raw, np.float32).reshape(-1, 2)
    I2, tp2 = lufs(fin)
    vI, _ = lufs(vo)
    print(f"music bed {mI:.1f} -> -23.5 LUFS (ducked {lufs(music_d)[0]:.1f}), ambience -> -35 LUFS, VO {vI:.1f}")
    print(f"master: {I2:.1f} LUFS integrated, true peak {tp2} dBTP")
    np.save(os.path.join(P.WORK, "duck_gain.npy"), g[::480].astype(np.float32))


def mux():
    out_wav = os.path.join(P.WORK, "mix_master.wav")
    final = os.path.join(P.ROOT, "final_beauty_reel.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(P.WORK, "picture.mp4"), "-i", out_wav,
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart",
                    "-metadata", "title=Beauty Master — Instagram Reel", "-metadata:s:a:0", "language=kaz",
                    final], check=True)
    print("wrote", final)


if __name__ == "__main__":
    if "--mux-only" not in sys.argv:
        main()
    if "--audio-only" not in sys.argv:
        mux()
