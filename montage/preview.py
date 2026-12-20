"""Fast QC preview: render every Nth frame plus every transition midpoint,
in parallel, and tile them into timestamped contact sheets."""
import os, sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/s/739895551839/scratchpad/work/preview"
STEP = int(sys.argv[2]) if len(sys.argv) > 2 else 15


def job(frames):
    import cv2
    cv2.setNumThreads(1)
    import engine
    tl = engine.Timeline()
    for i in frames:
        f = tl.frame(i)
        cv2.imwrite(os.path.join(OUT, f"f{i:05d}.jpg"), cv2.cvtColor(f, cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 88])
    return len(frames)


if __name__ == "__main__":
    import edl
    os.makedirs(OUT, exist_ok=True)
    tl, total = edl.timeline()
    n = int(round(total * 30))
    fr = set(range(0, n, STEP))
    for s, a, b in tl[1:]:
        td = s["tin"][1]
        if td > 0:
            fr.add(int(round((a + td * 0.5) * 30)))
    fr = sorted(fr)
    k = 4
    chunks = [fr[j * len(fr) // k:(j + 1) * len(fr) // k] for j in range(k)]
    with Pool(k) as p:
        print(sum(p.map(job, chunks)), "frames")
