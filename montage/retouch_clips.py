"""Stage 1b: light, temporally stable beauty retouch of every intermediate clip.

clips/<cid>.mp4  ->  clips_rt/<cid>.mp4   (clips/ and the Drive sources stay untouched)

* low-resolution phone clips (464x832) are first cleaned and upscaled 2x
  (hqdn3d denoise -> Lanczos -> CAS sharpening) so faces have enough pixels;
* every frame goes through beauty.VideoRetoucher (tracked landmarks, EMA-smoothed
  masks and per-face gains, so the retouch does not flicker);
* clips.json is updated in place (paths, size, colour stats); the previous
  version is kept as clips_orig.json.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beauty  # noqa: E402
from prep import contents, frame_stats, probe, src_span  # noqa: E402

WORK = os.environ.get("WORK", "/tmp/claude-0/s/739895551839/scratchpad/work")
OUT = os.path.join(WORK, "clips_rt")
QC = os.path.join(WORK, "clips_rt_qc")


def one(job):
    cid, d = job
    t = time.time()
    src = d["path"]
    st, fps, fps_str = probe(src)
    w, h = int(st["width"]), int(st["height"])
    pre = ""
    if w < 700:
        w, h = w * 2, h * 2
        pre = f"hqdn3d=1.5:1.5:4:4,scale={w}:{h}:flags=lanczos,cas=strength=0.35,"
    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", src, "-vf",
         pre + "scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=rgb24",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=w * h * 6)
    out = os.path.join(OUT, f"{cid}.mp4")
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
         "-r", fps_str, "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "11", "-g", "15",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    rt = beauty.VideoRetoucher(w, h)
    n, deltas, mid, cover = 0, [], None, 0
    nbytes = w * h * 3
    n_mid = 60
    while True:
        raw = dec.stdout.read(nbytes)
        if len(raw) < nbytes:
            break
        fr = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
        res = rt.process(fr, round(n * 1000.0 / fps))
        enc.stdin.write(np.ascontiguousarray(res).tobytes())
        deltas.append(float(np.abs(res.astype(np.int16) - fr).mean()))
        cover += any(t.strength > 0.5 for t in rt.tracks)
        if rt.tracks and (mid is None or (n == n_mid)):
            mid = (fr.copy(), res.copy(), [tr.pts.copy() for tr in rt.tracks])
        n += 1
    rt.close()
    dec.wait()
    enc.stdin.close()
    enc.wait()
    if mid is not None:
        save_qc(cid, *mid)
    dl = np.array(deltas)
    jump = float(np.abs(np.diff(dl)).max()) if len(dl) > 1 else 0.0
    return cid, dict(path=out, w=w, h=h, frames=n, faces=len(rt.tracks), cover=round(cover / max(n, 1), 2),
                     sec=round(time.time() - t, 1),
                     delta_mean=round(float(dl.mean()), 3) if len(dl) else 0, delta_jump=round(jump, 3))


def save_qc(cid, before, after, faces):
    import cv2
    from PIL import Image
    h, w = before.shape[:2]
    f = 760 / h
    sm = lambda x: cv2.resize(x, (round(w * f), 760), interpolation=cv2.INTER_AREA)
    tiles = [np.hstack([sm(before), np.full((760, 8, 3), 255, np.uint8), sm(after)])]
    for p in faces[:3]:
        s = beauty.face_size(p)
        c = p[beauty.FACE_OVAL].mean(0)
        r = int(0.8 * s)
        x0, y0 = int(max(0, c[0] - r)), int(max(0, c[1] - r))
        x1, y1 = int(min(w, c[0] + r)), int(min(h, c[1] + r))
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        cb = cv2.resize(before[y0:y1, x0:x1], (372, 372), interpolation=cv2.INTER_CUBIC)
        ca = cv2.resize(after[y0:y1, x0:x1], (372, 372), interpolation=cv2.INTER_CUBIC)
        pair = np.vstack([cb, np.full((16, 372, 3), 255, np.uint8), ca])
        tiles.append(np.pad(pair, ((0, 760 - pair.shape[0]), (8, 0), (0, 0))))
    Image.fromarray(np.hstack(tiles)).save(os.path.join(QC, f"{cid}.jpg"), quality=88)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(QC, exist_ok=True)
    cj = os.path.join(WORK, "clips.json")
    orig = os.path.join(WORK, "clips_orig.json")
    if not os.path.exists(orig):
        shutil.copy(cj, orig)
    info = json.load(open(orig))
    only = sys.argv[1:]
    jobs = [(k, v) for k, v in info.items() if not only or k in only]
    jobs.sort(key=lambda kv: -os.path.getsize(kv[1]["path"]))
    cur = json.load(open(cj))
    with ProcessPoolExecutor(4) as ex:
        for cid, r in ex.map(one, jobs):
            print(cid, json.dumps(r), flush=True)
            cur[cid].update(path=r["path"], w=r["w"], h=r["h"])
    specs = {cid: (spec, dur) for cid, spec, dur in contents()}
    for cid, _ in jobs:
        d = cur[cid]
        spec, dur = specs[cid]
        span = src_span(spec, dur)
        rel0 = spec["in_"] - d["t0"]
        d["stats"] = frame_stats(d["path"], [rel0 + span * k / 4 for k in range(5)], d["w"], d["h"])
    json.dump(cur, open(cj, "w"), indent=1)
    print("done")


if __name__ == "__main__":
    main()
