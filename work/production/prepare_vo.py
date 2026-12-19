# -*- coding: utf-8 -*-
"""Turn the generated voice-over into per-line WAVs + timing for the edit.

Input: audio/vo_job.json  ->  {"lines": [{"key": "S01", "audioUrl": "...", ...}, ...]}
       (or already downloaded audio/vo_raw/<key>.mp3)
Output: audio/vo/<key>.wav (48 kHz stereo, edges trimmed), audio/vo_timing.json
        {key: {"dur": s, "pauses": [[a, b], ...]}}
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402

ROOT = os.path.dirname(HERE)
AUDIO = os.path.join(ROOT, "audio")
RAW = os.path.join(AUDIO, "vo_raw")
OUT = os.path.join(AUDIO, "vo")
KEYS = [k for sc in plan.SCENES for k in sc["vo"]]


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "montage-client/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        f.write(r.read())


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True).stdout.strip())


def pauses(path, noise="-34dB", d=0.14):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return [[round(a, 3), round(b, 3)] for a, b in zip(st, en)]


def main():
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    job_path = os.path.join(AUDIO, "vo_job.json")
    if os.path.exists(job_path):
        job = json.load(open(job_path, encoding="utf-8"))
        for line, key in zip(job["lines"], KEYS):
            download(line["audioUrl"], os.path.join(RAW, key + ".mp3"))
    timing = {}
    for key in KEYS:
        src = os.path.join(RAW, key + ".mp3")
        dst = os.path.join(OUT, key + ".wav")
        # trim leading/trailing silence (keep 60 ms), gentle high-pass, 48 kHz stereo
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,"
              "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,"
              "highpass=f=70")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", af, "-ar", "48000", "-ac", "2",
                        "-c:a", "pcm_s24le", dst], check=True)
        timing[key] = dict(dur=round(duration(dst), 3), pauses=pauses(dst))
        print(key, timing[key]["dur"], len(timing[key]["pauses"]), "pauses")
    json.dump(timing, open(os.path.join(AUDIO, "vo_timing.json"), "w"), indent=1)
    print("total voice:", round(sum(v["dur"] for v in timing.values()), 2), "s")


if __name__ == "__main__":
    main()
