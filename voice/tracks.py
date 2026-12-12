# -*- coding: utf-8 -*-
"""Lay the recorded lines on each episode's timeline: separate tracks per character
plus the combined dialogue, 48 kHz, ready for the edit and for lip-sync.

    python voice/tracks.py        # after voice/dialogue.py; needs librosa, pyloudnorm, scipy, soundfile

Writes voice/tracks/part<N>_alina.flac, part<N>_claude.flac, part<N>_dialogue.flac and
part<N>_cues.json (where every line starts, for the editor and the lip-sync pass).
Lines never overlap: each one sits inside its own shot.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "storyboard"))
from shots import EPISODES, timeline, voiced  # noqa: E402

SR = 48000
LINE_LUFS = -20.0      # every line at the same loudness, so the two voices sit level
DIALOGUE_LUFS = -16.0  # dialogue stem; music and effects are mixed under it later
NAMES = {"A": "alina", "C": "claude"}


def prepare(path):
    import librosa
    import pyloudnorm
    from scipy.signal import butter, sosfilt
    a, sr = sf.read(os.path.join(ROOT, path), dtype="float32")
    a = librosa.resample(a, orig_sr=sr, target_sr=SR, res_type="soxr_hq")
    a = sosfilt(butter(2, 70, "highpass", fs=SR, output="sos"), a).astype(np.float32)
    meter = pyloudnorm.Meter(SR)
    pad = np.concatenate([a, np.zeros(max(0, int(.5 * SR) - len(a)), np.float32)])
    a *= 10 ** ((LINE_LUFS - meter.integrated_loudness(pad)) / 20)
    f = int(.006 * SR)
    a[:f] *= np.linspace(0, 1, f)
    a[-f:] *= np.linspace(1, 0, f)
    return a


def main():
    import pyloudnorm
    out_dir = os.path.join(HERE, "tracks")
    os.makedirs(out_dir, exist_ok=True)
    for ep in EPISODES:
        tl = timeline(ep)
        n = int(round((tl[-1][1] + tl[-1][2]) * SR))
        tracks = {k: np.zeros(n, np.float32) for k in NAMES}
        cues = []
        for s, t0, d in tl:
            rec = voiced(s)
            if not rec:
                continue
            a = prepare(rec["file"])
            i = int(round((t0 + rec["pre"]) * SR))
            a = a[:max(0, min(len(a), int(round((t0 + d) * SR)) - i))]   # never spill into the next shot
            tracks[rec["who"]][i:i + len(a)] += a
            cues.append(dict(shot=s["id"], who=rec["who"], start=round(i / SR, 3), end=round((i + len(a)) / SR, 3),
                             text=rec["text"]))
        mix = tracks["A"] + tracks["C"]
        g = 10 ** ((DIALOGUE_LUFS - pyloudnorm.Meter(SR).integrated_loudness(mix)) / 20)
        g = min(g, 10 ** (-1 / 20) / max(1e-6, np.abs(mix).max()))   # true-peak headroom
        for k, name in NAMES.items():
            sf.write(os.path.join(out_dir, f"part{ep['n']}_{name}.flac"), tracks[k] * g, SR, subtype="PCM_24")
        sf.write(os.path.join(out_dir, f"part{ep['n']}_dialogue.flac"), mix * g, SR, subtype="PCM_24")
        json.dump(cues, open(os.path.join(out_dir, f"part{ep['n']}_cues.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"part {ep['n']}: {n / SR:.1f}s, {len(cues)} lines, gain {20 * np.log10(g):+.1f} dB")


if __name__ == "__main__":
    main()
