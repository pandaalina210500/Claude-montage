"""Stage 1: cut every used video segment into an SDR intermediate clip.

* iPhone HLG/HDR MOVs -> zscale linearise -> Hable tone-map -> BT.709 SDR,
  autorotated to portrait, 1080x1920 (4K source -> 1440x2560 for headroom).
* Low-res MP4s stay at native size (the compositor upscales once, with
  sharpening); shaky ones are stabilised with vid.stab first.
* Audio is dropped everywhere (the final video is silent).
Also writes stats.json with per-content colour statistics for grading.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from edl import SHOTS  # noqa: E402

WORK = os.environ.get("WORK", "/tmp/claude-0/s/739895551839/scratchpad/work")
SRC = os.path.join(WORK, "src")
CLIPS = os.path.join(WORK, "clips")
os.makedirs(CLIPS, exist_ok=True)

TONEMAP = ("zscale=tin=arib-std-b67:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=100,"
           "format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def speed_at(speed, t):
    if isinstance(speed, (int, float)):
        return float(speed)
    pts = speed
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, s0), (t1, s1) in zip(pts, pts[1:]):
        if t <= t1:
            return s0 + (s1 - s0) * (t - t0) / (t1 - t0)
    return pts[-1][1]


def src_span(spec, dur):
    """Seconds of source consumed by a shot of `dur` seconds."""
    freeze = spec.get("freeze")
    n, acc, dt = int(dur * 120) + 1, 0.0, 1 / 120
    for i in range(n):
        t = i * dt
        if freeze is not None and t >= freeze:
            break
        acc += speed_at(spec.get("speed", 1.0), t) * dt
    return acc


def contents():
    """Yield (content_id, spec, shot_dur) for every video content."""
    for s in SHOTS:
        if s["kind"] == "video":
            yield s["id"], s, s["dur"]
        elif s["kind"] == "split":
            for k, p in enumerate(s["panels"]):
                if p["kind"] == "video":
                    yield f"{s['id']}_{k}", p, s["dur"]


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,r_frame_rate,color_transfer", "-of", "json", path])
    st = json.loads(out)["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    return st, float(num) / float(den), st["r_frame_rate"]


def make_clip(cid, spec, dur):
    src = os.path.join(SRC, spec["src"])
    st, fps, fps_str = probe(src)
    margin = 0.4
    t0 = max(0.0, spec["in_"] - margin)
    span = src_span(spec, dur) + 2 * margin + 0.2
    out = os.path.join(CLIPS, f"{cid}.mp4")
    hdr = st.get("color_transfer") == "arib-std-b67"
    if hdr:
        big = max(st["width"], st["height"]) >= 3000
        w, h = (1440, 2560) if big else (1080, 1920)
        vf = f"{TONEMAP},scale={w}:{h}:flags=lanczos,fps={fps_str}"
    else:
        vf = f"fps={fps_str}"
    if spec.get("stab"):
        trf = os.path.join(CLIPS, f"{cid}.trf")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{span:.3f}",
                        "-i", src, "-vf", f"{vf},vidstabdetect=shakiness=7:accuracy=15:result={trf}",
                        "-f", "null", "-"], check=True)
        vf = f"{vf},vidstabtransform=input={trf}:smoothing=18:optzoom=1:interpol=bicubic"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{span:.3f}", "-i", src,
           "-an", "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "11",
           "-g", "15", "-pix_fmt", "yuv420p", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-colorspace", "bt709", out]
    subprocess.run(cmd, check=True)
    st2, fps2, _ = probe(out)
    return cid, dict(path=out, t0=t0, fps=fps2, w=int(st2["width"]), h=int(st2["height"]),
                     src=spec["src"], in_=spec["in_"])


def frame_stats(path, times, w, h):
    vals = []
    for t in times:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path,
                                       "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        if len(raw) < w * h * 3:
            continue
        vals.append(np.frombuffer(raw[: w * h * 3], np.uint8).reshape(h, w, 3))
    return stats_of(vals)


def stats_of(imgs):
    """Robust colour statistics on the central region (mid-tones only)."""
    acc = []
    for im in imgs:
        hh, ww = im.shape[:2]
        c = im[hh // 8: hh - hh // 8, ww // 8: ww - ww // 8].reshape(-1, 3).astype(np.float32) / 255
        acc.append(c[:: max(1, len(c) // 60000)])
    a = np.concatenate(acc)
    luma = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    mid = (luma > 0.08) & (luma < 0.92)
    m = a[mid].mean(0) if mid.sum() > 100 else a.mean(0)
    return dict(median=float(np.median(luma)), p95=float(np.percentile(luma, 95)),
                p05=float(np.percentile(luma, 5)), mean_rgb=[float(x) for x in m])


if __name__ == "__main__":
    jobs = list(contents())
    print(len(jobs), "video contents")
    info = {}
    with ThreadPoolExecutor(4) as ex:
        for cid, d in ex.map(lambda j: make_clip(*j), jobs):
            info[cid] = d
            print("clip", cid, d["w"], d["h"], round(d["fps"], 3))
    # colour stats sampled across each clip's used range
    for cid, spec, dur in jobs:
        d = info[cid]
        span = src_span(spec, dur)
        rel0 = spec["in_"] - d["t0"]
        ts = [rel0 + span * k / 4 for k in range(5)]
        d["stats"] = frame_stats(d["path"], ts, d["w"], d["h"])
    json.dump(info, open(os.path.join(WORK, "clips.json"), "w"), indent=1)
    print("done")
