"""Stage 2: render the timeline in parallel chunks and join them losslessly.

usage: python3 render.py [--start S] [--end S] [--workers N] [--out FILE]
Output: H.264 High, yuv420p BT.709, 1080x1920, 30 fps, NO audio stream.
"""
import argparse, os, subprocess, sys, time
from multiprocessing import Process

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W, H, FPS = 1080, 1920, 30
X264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high",
        "-level:v", "4.1", "-maxrate", "18M", "-bufsize", "36M", "-g", "60",
        "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-color_range", "tv"]


def worker(k, f0, f1, out):
    import cv2
    cv2.setNumThreads(1)
    import engine
    tl = engine.Timeline()
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-an", "-vf",
         "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p", "-threads", "2"] + X264 + [out],
        stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(f0, f1):
        enc.stdin.write(tl.frame(i).tobytes())
        if (i - f0) % 60 == 0:
            el = time.time() - t0
            print(f"[w{k}] frame {i} ({i - f0}/{f1 - f0}) {el:.0f}s", flush=True)
    enc.stdin.close()
    enc.wait()
    print(f"[w{k}] done in {time.time() - t0:.0f}s", flush=True)


def main():
    import edl
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="out.mp4")
    a = ap.parse_args()
    _, total = edl.timeline()
    n = int(round(total * FPS))
    f0 = int(round(a.start * FPS))
    f1 = n if a.end is None else min(n, int(round(a.end * FPS)))
    tmp = os.path.splitext(a.out)[0] + "_parts"
    os.makedirs(tmp, exist_ok=True)
    k = max(1, a.workers)
    edges = [f0 + (f1 - f0) * j // k for j in range(k + 1)]
    parts, procs = [], []
    for j in range(k):
        part = os.path.join(tmp, f"part{j:02d}.mp4")
        parts.append(part)
        p = Process(target=worker, args=(j, edges[j], edges[j + 1], part))
        p.start()
        procs.append(p)
    for p in procs:
        p.join()
        if p.exitcode != 0:
            sys.exit(f"worker failed: {p.exitcode}")
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for part in parts:
            f.write(f"file '{os.path.abspath(part)}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-an", "-movflags", "+faststart", a.out], check=True)
    print("wrote", a.out, f"frames {f0}-{f1}")


if __name__ == "__main__":
    main()
