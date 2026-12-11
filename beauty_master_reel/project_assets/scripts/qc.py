"""Final quality control of final_beauty_reel.mp4.

* technical: resolution, fps, codecs, duration, size, loudness / true peak
* every 0.5 s contact sheets (whole film), one sheet per subtitle (placement check)
* frame-difference scan: every big jump must be a planned cut, no flashes / black frames inside
"""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P

FINAL = os.path.join(P.ROOT, "final_beauty_reel.mp4")
QC = os.path.join(P.ASSETS, "qc")
os.makedirs(QC, exist_ok=True)


def probe():
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", FINAL],
                                  capture_output=True, check=True).stdout)
    v = [s for s in j["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in j["streams"] if s["codec_type"] == "audio"][0]
    info = dict(video=f"{v['codec_name']} {v.get('profile')} {v['width']}x{v['height']} {v['pix_fmt']} "
                      f"{v['r_frame_rate']} fps, {v.get('color_space')}/{v.get('color_primaries')}",
                frames=int(v.get("nb_frames", 0)),
                audio=f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch {int(a.get('bit_rate', 0)) // 1000} kb/s",
                duration=float(j["format"]["duration"]), size_mb=int(j["format"]["size"]) / 1e6,
                bitrate_mbps=int(j["format"]["bit_rate"]) / 1e6)
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", FINAL, "-map", "0:a", "-af", "ebur128=peak=true:framelog=quiet",
                          "-f", "null", "-"], capture_output=True).stderr.decode()
    info["loudness_lufs"] = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1])
    info["lra_lu"] = float(re.findall(r"LRA:\s+(-?[\d.]+) LU", err)[-1])
    info["true_peak_dbtp"] = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)[-1])
    return info


def frames_small(w=180, h=320):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", FINAL, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def grab(t, w=540):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", FINAL, "-frames:v", "1",
                          "-vf", f"scale={w}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return Image.fromarray(np.frombuffer(raw, np.uint8).reshape(-1, w, 3))


def sheet(images, labels, cols, path):
    w, h = images[0].size
    rows = (len(images) + cols - 1) // cols
    out = Image.new("RGB", (cols * (w + 4), rows * (h + 22)), "white")
    d = ImageDraw.Draw(out)
    for k, (im, lab) in enumerate(zip(images, labels)):
        x, y = (k % cols) * (w + 4), (k // cols) * (h + 22)
        out.paste(im, (x, y + 20))
        d.text((x + 3, y + 4), lab, fill="black")
    out.save(path, quality=86)


def main():
    info = probe()
    for k, v in info.items():
        print(f"{k:16s} {v}")
    fr = frames_small()
    t = np.arange(len(fr)) / P.FPS
    # whole film, every 0.5 s
    idx = list(range(0, len(fr), 12))
    for part in range(0, len(idx), 48):
        sel = idx[part:part + 48]
        sheet([Image.fromarray(fr[i]) for i in sel], [f"{t[i]:.1f}s" for i in sel], 12,
              os.path.join(QC, f"film_every_0.5s_{part // 48 + 1}.jpg"))
    # frame-difference scan
    small = fr[:, ::4, ::4].astype(np.float32)
    d = np.abs(np.diff(small, axis=0)).mean((1, 2, 3))
    luma = fr.mean((1, 2, 3))
    cuts = sorted({sc["cut_in"] for sc in P.SCENES if sc["xin"] == 0 and sc["cut_in"] > 0} |
                  {31.875, 35.0, 37.5})
    jumps = [(round((i + 1) / P.FPS, 3), round(float(d[i]), 1)) for i in np.where(d > 18)[0]]
    unexpected = [j for j in jumps if min(abs(j[0] - c) for c in cuts) > 0.05]
    print("hard cuts planned:", cuts)
    print("big frame jumps  :", jumps)
    print("unexpected jumps :", unexpected)
    dark = [round(x, 2) for x in t[(luma < 12)]]
    print("near-black frames:", dark[:6], "...", dark[-6:], f"({len(dark)})")
    # subtitle placement sheet
    ev = json.load(open(os.path.join(P.WORK, "subtitle_events.json")))
    ims = [grab((e["s"] + e["e"]) / 2, 360) for e in ev]
    sheet(ims, [f"{(e['s'] + e['e']) / 2:.1f}s sc{e['scene']}" for e in ev], 9, os.path.join(QC, "subtitles_check.jpg"))
    # one representative frame per scene (all 11 clips present)
    reps = [grab((sc["cut_in"] + sc["cut_out"]) / 2, 360) for sc in P.SCENES]
    sheet(reps, [f"scene {sc['n']} / clip {sc['clip']}" for sc in P.SCENES], 11, os.path.join(QC, "all_11_clips.jpg"))
    json.dump(dict(info=info, unexpected_jumps=unexpected, big_jumps=jumps), open(os.path.join(QC, "qc_report.json"), "w"),
              indent=1)


if __name__ == "__main__":
    main()
