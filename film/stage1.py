"""Stage 1: per-piece intermediates: trim, speed, 24->30 fps motion interpolation,
grade, Lanczos upscale to 1080x1920 + light adaptive sharpening."""
import glob, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
import edl, grade

SRC = sys.argv[1]
OUT = sys.argv[2]
only = set(sys.argv[3:])
os.makedirs(OUT, exist_ok=True)


def render(p):
    pid, cid, t0, t1, smap = p
    src = glob.glob(os.path.join(SRC, f"{cid}-*.mp4"))[0]
    dur = edl.piece_duration(p)
    vf = ",".join([
        f"trim=start={t0}:end={t1}", "setpts=PTS-STARTPTS",
        f"setpts='{edl.setpts_expr(p)}'",
        "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none",
        grade.chain(cid),
        f"scale={edl.W}:{edl.H}:force_original_aspect_ratio=increase:flags=lanczos,crop={edl.W}:{edl.H}",
        "cas=strength=0.3",
        f"trim=end={dur:.6f}",
    ])
    out = os.path.join(OUT, f"{pid}.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-vf", vf,
                    "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "10",
                    "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                    "-color_trc", "bt709", "-color_range", "tv", "-an", out], check=True)
    n = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                                     "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", out]).strip())
    return pid, dur, n


todo = [p for p in edl.PIECES if not only or p[0] in only]
with ThreadPoolExecutor(4) as ex:
    for pid, dur, n in ex.map(render, todo):
        print(f"{pid}: {dur:.3f}s expected {round(dur*30)} frames, got {n}", flush=True)
