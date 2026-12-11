"""Build scene-by-scene Kazakh voiceover segments and the timeline-synced voiceover track.

Per take: decode -> 80 Hz high-pass -> gentle compression -> normalise to -16 LUFS.
Each segment is saved on its own (voiceover_segments/VOxx.wav) and placed at its scene's
time on the timeline (final_voiceover.wav, same length as the video).
"""
import os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P

SR = 48000
TAKES = os.path.join(P.ASSETS, "voiceover_takes_raw")
SEG = os.path.join(P.ASSETS, "voiceover_segments")
os.makedirs(SEG, exist_ok=True)
TARGET_LUFS = -16.0


def decode(path, af="anull"):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-af", af, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def write_wav(path, x, channels=1):
    x = np.clip(x, -1, 1).astype(np.float32)
    if channels == 2:
        x = np.repeat(x[:, None], 2, axis=1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(channels), "-i", "-",
                    "-c:a", "pcm_s24le", path], input=x.tobytes(), check=True)


def lufs(x):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", p)[-1])


def fade(x, fin=0.010, fout=0.060):
    x = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    x[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    x[len(x) - b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x


def build():
    chain = "highpass=f=80:poles=2,acompressor=threshold=-20dB:ratio=2:attack=8:release=150:makeup=1"
    track = np.zeros(int(P.END * SR) + SR)
    report = []
    cache = {}
    for i, v in enumerate(P.VO):
        if v["take"] not in cache:
            x = decode(os.path.join(TAKES, v["take"] + ".mp3"), chain)
            g = 10 ** ((TARGET_LUFS - lufs(x)) / 20)   # one gain per take keeps split lines consistent
            cache[v["take"]] = x * g
        x = cache[v["take"]]
        fs = v.get("file_start", 0.0)
        fe = v.get("file_end", len(x) / SR)
        seg = fade(x[int(fs * SR):int(fe * SR)], fout=0.04 if "file_end" in v else 0.06)
        name = f"VO{v['n']:02d}{v.get('part', 'a') if (v['n'] == 2) else ''}.wav"
        write_wav(os.path.join(SEG, name), seg)
        s = int(round(v["at"] * SR))
        track[s:s + len(seg)] += seg
        peak = 20 * np.log10(np.abs(seg).max())
        report.append((name, v["take"], v["at"], v["at"] + len(seg) / SR, peak))
    track = track[:int(P.END * SR)]
    write_wav(os.path.join(P.ROOT, "final_voiceover.wav"), track, channels=2)
    np.save(os.path.join(P.WORK, "vo_track.npy"), track.astype(np.float32))
    for r in report:
        print("%-9s %-6s %6.2f -> %6.2f s  peak %5.1f dBFS" % r)
    print("voiceover track LUFS %.1f, length %.2f s" % (lufs(track), len(track) / SR))


if __name__ == "__main__":
    build()
