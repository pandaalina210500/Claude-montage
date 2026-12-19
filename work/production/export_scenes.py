# -*- coding: utf-8 -*-
"""Cut the CLEAN master into SCENE_01..SCENE_12.mp4 at the scene boundaries of the final timeline.

Each scene file is the finished, graded, mixed scene (no burned subtitles), frame-accurate
(re-encoded), so it can be reused on its own.
"""
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
FINAL = os.path.join(ROOT, "final")
OUT = os.path.join(FINAL, "scenes")


def main():
    tl = json.load(open(os.path.join(BUILD, "timeline_final.json"), encoding="utf-8"))
    src = os.path.join(FINAL, "ALINA_AI_CREATOR_CLEAN.mp4")
    os.makedirs(OUT, exist_ok=True)
    for sc in tl["scenes"]:
        n = int(sc["id"][1:])
        t0, t1 = sc["start"], sc["end"]
        if n == len(tl["scenes"]):
            t1 = tl["duration"]
        out = os.path.join(OUT, f"SCENE_{n:02d}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0:.3f}", "-i", src, "-t", f"{t1 - t0:.3f}",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "18M", "-bufsize", "36M",
                        "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", "30",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                        "-af", f"afade=t=in:d=0.04,afade=t=out:st={max(0.0, t1 - t0 - 0.06):.3f}:d=0.06",
                        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", out], check=True)
        print(f"{os.path.basename(out)}  {t0:7.2f} - {t1:7.2f}  ({t1 - t0:5.2f}s)")


if __name__ == "__main__":
    main()
