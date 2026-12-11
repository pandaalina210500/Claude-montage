"""Stage 2: assemble the 1080x1920 / 24 fps picture.

For every output frame: time-remap each visible scene (monotone cubic speed ramps), sub-pixel
Ken Burns reframe (bicubic), dissolves, gentle vignette, fades, then burn the Kazakh subtitles.
Frames are streamed to ffmpeg (H.264 High, BT.709). Audio is muxed later by mix.py.
"""
import os, subprocess, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P

INTER = os.path.join(P.WORK, "inter")
OUT_VIDEO = os.path.join(P.WORK, "picture.mp4")
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


# ---------------------------------------------------------------- helpers
def pchip(xk, yk):
    """Fritsch-Carlson monotone cubic interpolation -> callable."""
    xk, yk = np.asarray(xk, float), np.asarray(yk, float)
    h = np.diff(xk)
    d = np.diff(yk) / h
    m = np.zeros_like(yk)
    if len(xk) == 2:
        m[:] = d[0]
    else:
        m[0], m[-1] = d[0], d[-1]
        for i in range(1, len(xk) - 1):
            if d[i - 1] * d[i] <= 0:
                m[i] = 0
            else:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        x = float(np.clip(x, xk[0], xk[-1]))
        i = min(np.searchsorted(xk, x, side="right") - 1, len(xk) - 2)
        t = (x - xk[i]) / h[i]
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]
    return f


def load(name):
    path = os.path.join(INTER, name + ".mkv")
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                                    "stream=width,height,r_frame_rate", "-of", "json", path],
                                   capture_output=True, check=True).stdout)["streams"][0]
    w, h = pr["width"], pr["height"]
    num, den = map(int, pr["r_frame_rate"].split("/"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    return arr, num / den


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def reframe(img, z, cx, cy, min_x0=0):
    """Cover-fit the source into 1080x1920 at zoom z around centre (cx, cy) (fractions)."""
    h, w = img.shape[:2]
    s0 = max(P.W / w, P.H / h)
    rw, rh = P.W / (s0 * z), P.H / (s0 * z)
    x0 = min(max(cx * w - rw / 2, float(min_x0)), w - rw)
    y0 = min(max(cy * h - rh / 2, 0.0), h - rh)
    sx, sy = rw / P.W, rh / P.H
    im = Image.fromarray(img)
    out = im.transform((P.W, P.H), Image.AFFINE, (sx, 0, x0, 0, sy, y0), resample=Image.BICUBIC)
    return np.asarray(out, dtype=np.float32)


def kb_at(kb, u):
    z0, z1, cx0, cy0, cx1, cy1 = kb
    return z0 + (z1 - z0) * u, cx0 + (cx1 - cx0) * u, cy0 + (cy1 - cy0) * u


# ---------------------------------------------------------------- subtitles
def wrap(text, font, maxw):
    """Explicit '|' breaks win; short text stays on one line; otherwise balanced 2-line split
    that prefers breaking after punctuation and never starts a line with a dash."""
    if "|" in text:
        return [l.strip() for l in text.split("|")]
    words = text.split()
    width = lambda s: font.getlength(s)
    if width(text) <= maxw or len(words) < 3:
        return [text]
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        cost = max(width(a), width(b))
        if words[k - 1][-1] in ",.—!…:":
            cost -= 100
        if words[k] == "—":
            cost += 400
        if best is None or cost < best[0]:
            best = (cost, [a, b])
    return best[1]


def subtitle_image(text, size=54):
    font = ImageFont.truetype(FONT, size)
    lines = wrap(text, font, 780)
    asc, desc = font.getmetrics()
    lh = int(size * 1.28)
    tw = max(int(font.getlength(l)) for l in lines)
    padx, pady = 34, 20
    bw, bh = tw + 2 * padx, lh * len(lines) + 2 * pady - (lh - (asc + desc))
    W, H = bw + 40, bh + 40
    box = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    d.rounded_rectangle((20, 20, 20 + bw, 20 + bh), radius=26, fill=(18, 14, 12, 112))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(shadow), ImageDraw.Draw(txt)
    for i, l in enumerate(lines):
        y = 20 + pady + i * lh
        x = 20 + bw / 2
        ds.text((x, y + 2), l, font=font, fill=(0, 0, 0, 150), anchor="ma")
        dt.text((x, y), l, font=font, fill=(255, 255, 255, 255), anchor="ma")
    shadow = shadow.filter(ImageFilter.GaussianBlur(3))
    out = Image.alpha_composite(Image.alpha_composite(box, shadow), txt)
    return np.asarray(out, dtype=np.float32) / 255.0, lines


def subtitle_events():
    ev = []
    for v in P.VO:
        fs = v.get("file_start", 0.0)
        for text, cs, ce in v["chunks"]:
            ev.append(dict(text=text, s=v["at"] + cs - fs - 0.06, e=v["at"] + ce - fs + 0.18, scene=v["n"]))
    ev.sort(key=lambda e: e["s"])
    for a, b in zip(ev, ev[1:]):
        if a["e"] > b["s"] - 0.02:
            a["e"] = b["s"] - 0.02
    return ev


SUB_FADE = 0.10
SUB_CX, SUB_BOTTOM = 520, 1505          # clear of the Reels caption area and the right-hand buttons


def overlay_sub(frame, sub, alpha):
    img = sub["img"]
    h, w = img.shape[:2]
    x0 = int(sub.get("cx", SUB_CX) - w / 2)
    y0 = int(sub.get("bottom", SUB_BOTTOM) - h + 20)
    a = img[..., 3:4] * alpha
    region = frame[y0:y0 + h, x0:x0 + w]
    region[:] = region * (1 - a) + img[..., :3] * 255.0 * a


# ---------------------------------------------------------------- main render
def build_vignette():
    y, x = np.mgrid[0:P.H, 0:P.W].astype(np.float32)
    r = np.sqrt(((x - P.W / 2) / (P.W * 0.62)) ** 2 + ((y - P.H * 0.47) / (P.H * 0.62)) ** 2)
    return (1 - 0.16 * np.clip(r, 0, 1.3) ** 2.4)[..., None].astype(np.float32)


def motion(arr, fps):
    """Mean abs difference between neighbouring *original* frames (1/4 res)."""
    step = int(round(fps / P.FPS))
    o = arr[::step, ::4, ::4].astype(np.float32)
    return np.abs(np.diff(o, axis=0)).mean((1, 2, 3))


def pick(arr, fps, d, src_t):
    """Frame index for source time src_t; real frames where motion is too fast to interpolate."""
    if fps <= P.FPS + 1e-6:
        return int(min(max(round(src_t * fps), 0), len(arr) - 1))
    step = int(round(fps / P.FPS))
    p = src_t * P.FPS
    k = int(np.floor(p))
    if 0 <= k < len(d) and d[k] > P.MCI_MAX_MOTION:
        return int(min(round(p) * step, len(arr) - 1))
    return int(min(max(round(src_t * fps), 0), len(arr) - 1))


def scene_sources(sc):
    """Return list of (local_start, local_end, frames, fps, remap_fn, kb, interp, motion)."""
    norm = P.MCI_MAX_MOTION / sc.get("mci_max", P.MCI_MAX_MOTION)   # per-scene tolerance
    if "shots" in sc:
        out = []
        for k, (ls, le, s0, s1, interp, kb) in enumerate(sc["shots"]):
            arr, fps = load(f"s{sc['n']:02d}_{k}")
            n24 = round((s1 - s0) * 24)                 # original frames in this shot
            span = (n24 - 1) / 24.0                     # time of its last original frame
            out.append((ls, le, arr, fps, pchip([ls, le], [0.0, span]), kb, interp, motion(arr, fps) * norm))
        return out
    arr, fps = load(f"s{sc['n']:02d}")
    ks = sc["remap"]
    w0, w1 = P.scene_window(sc)
    return [(0.0, w1 - w0, arr, fps, pchip([k[0] for k in ks], [k[1] for k in ks]), sc["kb"], sc["interp"],
             motion(arr, fps) * norm)]


def render(preview=None):
    nframes = int(round(P.END * P.FPS))
    vign = build_vignette()
    subs = subtitle_events()
    for s in subs:
        s["img"], s["lines"] = subtitle_image(s["text"])
        pos = P.SUB_POS.get(s["scene"], {})
        s["bottom"], s["cx"] = pos.get("bottom", SUB_BOTTOM), pos.get("cx", SUB_CX)
    with open(os.path.join(P.WORK, "subtitle_events.json"), "w") as f:
        json.dump([{k: s[k] for k in ("text", "s", "e", "scene", "lines")} for s in subs], f, ensure_ascii=False, indent=1)

    frames_wanted = range(nframes) if preview is None else preview
    enc = None
    if preview is None:
        enc = subprocess.Popen([
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{P.W}x{P.H}",
            "-r", str(P.FPS), "-i", "-",
            "-vf", "unsharp=5:5:0.35:5:5:0,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high", "-level", "4.1",
            "-maxrate", "9M", "-bufsize", "18M", "-g", "48", "-bf", "2", "-tune", "film",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-movflags", "+faststart", OUT_VIDEO], stdin=subprocess.PIPE)

    cache = {}
    previews = {}
    for i in frames_wanted:
        t = i / P.FPS
        layers = []
        for sc in P.SCENES:
            w0, w1 = P.scene_window(sc)
            if not (w0 - 1e-6 <= t < w1 - 1e-6):
                continue
            if sc["n"] not in cache:
                cache[sc["n"]] = scene_sources(sc)
            for k in [k for k in list(cache) if P.SCENES[k - 1]["cut_out"] + 1.0 < t]:
                del cache[k]                              # free scenes we are done with
            tau = t - w0
            for ls, le, arr, fps, remap, kb, interp, d in cache[sc["n"]]:
                if not (ls - 1e-6 <= tau < le - 1e-6):
                    continue
                src_t = remap(tau)
                idx = pick(arr, fps, d, src_t)
                u = (tau - ls) / (le - ls)
                z, cx, cy = kb_at(kb, u)
                img = reframe(arr[idx], z, cx, cy, sc.get("min_x0", 0))
                # dissolve weight
                wgt = 1.0
                if sc["xin"] and t < sc["cut_in"] + sc["xin"] / 2:
                    wgt = smooth((t - (sc["cut_in"] - sc["xin"] / 2)) / sc["xin"])
                if sc["xout"] and t > sc["cut_out"] - sc["xout"] / 2:
                    wgt = min(wgt, 1 - smooth((t - (sc["cut_out"] - sc["xout"] / 2)) / sc["xout"]))
                layers.append((wgt, img))
        tot = sum(w for w, _ in layers)
        frame = sum(w * img for w, img in layers) / max(tot, 1e-6)
        frame *= vign
        g = 1.0
        if t < P.FADE_IN:
            g = smooth(t / P.FADE_IN)
        if t > P.FADE_OUT[0]:
            g = 1 - smooth((t - P.FADE_OUT[0]) / (P.FADE_OUT[1] - P.FADE_OUT[0] - 1 / P.FPS))
        frame *= g
        for s in subs:
            if s["s"] <= t <= s["e"]:
                a = min(1.0, (t - s["s"]) / SUB_FADE, (s["e"] - t) / SUB_FADE)
                overlay_sub(frame, s, max(0.0, a))
        out = np.clip(frame + 0.5, 0, 255).astype(np.uint8)
        if enc:
            enc.stdin.write(out.tobytes())
            if i % 96 == 0:
                print(f"frame {i}/{nframes}", flush=True)
        else:
            previews[i] = out
    if enc:
        enc.stdin.close()
        enc.wait()
    return previews


if __name__ == "__main__":
    render()
