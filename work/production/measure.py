# -*- coding: utf-8 -*-
"""Objective checks of the finished files -> build/measurements.json (used by the QC report)."""
import json
import os
import re
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "production"))
FINAL = os.path.join(ROOT, "final")
AUDIO = os.path.join(ROOT, "audio")
SUBS = os.path.join(ROOT, "subs")
BUILD = os.path.join(ROOT, "build")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    js = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next(s for s in js["streams"] if s["codec_type"] == "video")
    a = next((s for s in js["streams"] if s["codec_type"] == "audio"), {})
    return dict(file=os.path.basename(path), size_mb=round(int(js["format"]["size"]) / 1e6, 1),
                duration=round(float(js["format"]["duration"]), 2), bitrate_mbps=round(int(js["format"]["bit_rate"]) / 1e6, 2),
                vcodec=v["codec_name"], profile=v.get("profile"), width=v["width"], height=v["height"],
                fps=v["r_frame_rate"], pix_fmt=v["pix_fmt"], frames=int(v.get("nb_frames", 0)),
                acodec=a.get("codec_name"), sample_rate=a.get("sample_rate"), channels=a.get("channels"))


def ebur(path):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    tail = err[err.rfind("Summary:"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", tail).group(1))
    return dict(integrated_lufs=g("I"), lra=g("LRA"), true_peak_dbfs=g("Peak"))


def video_checks(path):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf",
               "cropdetect=limit=24:round=2:reset=0,blackdetect=d=0.2:pix_th=0.06,freezedetect=n=0.0008:d=1.2",
               "-an", "-f", "null", "-"]).stderr
    crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", err)
    last = crops[-1] if crops else None
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
    freezes = re.findall(r"freeze_start: ([\d.]+)", err)
    fends = re.findall(r"freeze_duration: ([\d.]+)", err)
    return dict(cropdetect=("x".join(last[:2]) if last else None), black_segments=black,
                freezes=[(float(s), float(d)) for s, d in zip(freezes, fends)])


def balance(timeline="timeline_final.json"):
    import finish
    tl = json.load(open(os.path.join(BUILD, timeline), encoding="utf-8"))
    total, vo, temp, have = finish.mix(tl)
    bed = total - vo
    sr = finish.SR
    w = sr // 2
    rows = []
    for i in range(0, len(vo) - w, w):
        v = float(np.sqrt(np.mean(vo[i:i + w] ** 2)))
        b = float(np.sqrt(np.mean(bed[i:i + w] ** 2)))
        if v > 0.02:
            rows.append(20 * np.log10(v / max(b, 1e-6)))
    rows = np.array(rows)
    return dict(voice_over_bed_db_median=round(float(np.median(rows)), 1),
                voice_over_bed_db_p10=round(float(np.percentile(rows, 10)), 1), windows=len(rows),
                music_is_temp=temp)


def subs(name="ALINA_SUBTITLES.srt"):
    srt = open(os.path.join(SUBS, name), encoding="utf-8").read().strip().split("\n\n")
    ev = []
    for blk in srt:
        ls = blk.split("\n")
        t = re.findall(r"(\d+):(\d+):(\d+),(\d+)", ls[1])
        sec = [int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000 for h, m, s, ms in t]
        ev.append((sec[0], sec[1], ls[2:]))
    overl = sum(1 for a, b in zip(ev, ev[1:]) if b[0] < a[1])
    durs = [b - a for a, b, _ in ev]
    cps = [len(" ".join(x)) / max(0.1, b - a) for a, b, x in ev]
    allowed = set("абвгдеёжзийклмнопрстуфхцчшщъыьэюяәғқңөұүһі"
                  "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯӘҒҚҢӨҰҮҺІ"
                  "AI0123456789 ,.!?—…-«»:")
    odd = sorted({c for _, _, x in ev for line in x for c in line if c not in allowed})
    return dict(events=len(ev), max_lines=max(len(x) for _, _, x in ev), max_chars_line=max(len(l) for _, _, x in ev for l in x),
                min_dur=round(min(durs), 2), max_cps=round(max(cps), 1), mean_cps=round(float(np.mean(cps)), 1),
                overlaps=overl, unexpected_chars=odd)


def main():
    m = {}
    for name in ("ALINA_AI_CREATOR_FINAL.mp4", "ALINA_AI_CREATOR_CLEAN.mp4"):
        m[name] = probe(os.path.join(FINAL, name))
    m["mix"] = ebur(os.path.join(AUDIO, "FINAL_AUDIO_MIX.wav"))
    m["final_audio"] = ebur(os.path.join(FINAL, "ALINA_AI_CREATOR_FINAL.mp4"))
    m["video_checks_clean"] = video_checks(os.path.join(FINAL, "ALINA_AI_CREATOR_CLEAN.mp4"))
    m["balance"] = balance()
    m["subtitles"] = subs()
    json.dump(m, open(os.path.join(BUILD, "measurements.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
