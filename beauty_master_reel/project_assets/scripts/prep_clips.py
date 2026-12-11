"""Stage 1: colour-grade every clip and build intermediates for the renderer.

* 'nearest' scenes -> graded 24 fps lossless intermediate
* 'mci' scenes     -> graded + motion-compensated interpolation to 96 fps, so slowed shots
                      play smoothly instead of stuttering on repeated frames
* clip 6 is split at its three internal hard cuts first, so interpolation never blends two shots
Output: WORK/inter/<name>.mkv  (x264 crf 6, yuv444p)
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P

OUT = os.path.join(P.WORK, "inter")
os.makedirs(OUT, exist_ok=True)
MCI = "minterpolate=fps=96:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none"


def grade(n):
    g = P.GRADE[n]
    return (f"colorchannelmixer=rr={g['r']}:bb={g['b']},eq=saturation={g['sat']}:gamma={g['gamma']},"
            f"curves=all='{P.CURVE}'")


def src(n):
    return P.CLIPS[n].get("clean") or os.path.join(P.UPLOADS, P.CLIPS[n]["file"])


def job(name, n, vf):
    out = os.path.join(OUT, name + ".mkv")
    if os.path.exists(out):
        return name, "cached"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src(n), "-an", "-vf", vf + ",format=yuv444p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "6", "-threads", "2", out + ".tmp.mkv"]
    subprocess.run(cmd, check=True)
    os.replace(out + ".tmp.mkv", out)
    return name, "ok"


jobs = []
for sc in P.SCENES:
    n = sc["clip"]
    if "shots" in sc:
        for k, shot in enumerate(P.CLIPS[n]["shots"]):
            f0, f1 = round(shot[0] * P.FPS), round(shot[1] * P.FPS)
            vf = f"trim=start_frame={f0}:end_frame={f1},setpts=PTS-STARTPTS,{grade(n)},{MCI}"
            jobs.append((f"s{sc['n']:02d}_{k}", n, vf))
    else:
        vf = grade(n) + ("," + MCI if sc["interp"] == "mci" else "")
        jobs.append((f"s{sc['n']:02d}", n, vf))

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as ex:
        for name, st in ex.map(lambda j: job(*j), jobs):
            print(name, st, flush=True)
