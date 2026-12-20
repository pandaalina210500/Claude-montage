"""Montage compositor: renders any frame of the EDL timeline (1080x1920, RGB).

Pipeline per frame:
  content (video / photo / card / stack / split)  ->  per-shot colour grade
  -> camera move (cover-fit affine, never letterboxed)  ->  shot FX overlays
  -> transition between overlapping shots  ->  global film finish
     (halation glow, vignette, luminance grain).
Everything is procedural; no text, logos or audio are ever produced.
"""
import hashlib, json, math, os, subprocess
import numpy as np
import cv2
from PIL import Image, ImageOps

import edl

W, H, FPS = 1080, 1920, 30
WORK = os.environ.get("WORK", "/tmp/claude-0/s/739895551839/scratchpad/work")
SRC = os.path.join(WORK, "src")
ENH = os.path.join(WORK, "enh")  # retouched photo copies (enhance_photos.py)
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


# ------------------------------------------------------------------ helpers
def clamp01(x):
    return min(max(x, 0.0), 1.0)


def ease(t, kind="inout"):
    t = clamp01(t)
    if kind == "linear":
        return t
    if kind == "out":
        return 1 - (1 - t) ** 3
    if kind == "in":
        return t ** 3
    if kind == "cubic":
        return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    return 0.5 - 0.5 * math.cos(math.pi * t)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp2(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))


def seed_of(s):
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


def speed_at(speed, t):
    if isinstance(speed, (int, float)):
        return float(speed)
    if t <= speed[0][0]:
        return speed[0][1]
    for (t0, s0), (t1, s1) in zip(speed, speed[1:]):
        if t <= t1:
            return s0 + (s1 - s0) * (t - t0) / (t1 - t0)
    return speed[-1][1]


def to_f(img):
    return img.astype(np.float32) * (1.0 / 255.0)


def screen(img, over):
    return img + over - img * over


def luma(img):
    return cv2.transform(img, LUMA.reshape(1, 3)) if img.ndim == 3 else img


# ------------------------------------------------------------------ grading
def stats_of(imgs):
    acc = []
    for im in imgs:
        hh, ww = im.shape[:2]
        c = im[hh // 8: hh - hh // 8, ww // 8: ww - ww // 8].reshape(-1, 3).astype(np.float32) / 255
        acc.append(c[:: max(1, len(c) // 60000)])
    a = np.concatenate(acc)
    y = a @ LUMA
    mid = (y > 0.08) & (y < 0.92)
    m = a[mid].mean(0) if mid.sum() > 100 else a.mean(0)
    return dict(median=float(np.median(y)), p95=float(np.percentile(y, 95)),
                p05=float(np.percentile(y, 5)), mean_rgb=[float(x) for x in m])


def build_grade(st, exp=None, sat=0.92, warm=1.0):
    """Per-shot 3-channel LUT: partial white balance -> exposure match ->
    filmic shoulder + soft S-curve -> warm split-tone -> matte black / soft white."""
    m = np.array(st["mean_rgb"], np.float64)
    gains = np.clip((m.mean() / np.maximum(m, 1e-3)) ** 0.38, 0.88, 1.15)
    gains /= float(gains @ LUMA)
    if exp is None:
        exp = float(np.clip((0.44 / max(st["median"], 0.05)) ** 0.6, 0.85, 1.35))
    x = np.arange(256) / 255.0
    ch = []
    for c in range(3):
        v = x * gains[c] * exp
        v = np.where(v > 0.8, 0.8 + 0.25 * np.tanh((v - 0.8) / 0.25), v)
        v = np.clip(v, 0, 1)
        v = 0.7 * v + 0.3 * v * v * (3 - 2 * v)
        if c == 0:
            v = v * (1 + 0.02 * warm) + 0.006 * warm
        elif c == 1:
            v = v + 0.003 * warm
        else:
            v = v * (1 - 0.045 * warm) + 0.03 * (1 - v) ** 3
        v = 0.022 + v * (0.985 - 0.022)
        ch.append(np.clip(v, 0, 1))
    lut = np.round(np.stack(ch, -1) * 255).astype(np.uint8).reshape(1, 256, 3)
    return lut, sat


def apply_grade(img, g):
    lut, sat = g
    out = cv2.LUT(np.ascontiguousarray(img), lut)
    if sat != 1.0:
        gray = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        out = cv2.addWeighted(out, sat, gray, 1 - sat, 0)
    return out


# ------------------------------------------------------------------ geometry
def cover_scale(sw, sh, ow, oh, rot=0.0):
    th = math.radians(rot)
    c, s = abs(math.cos(th)), abs(math.sin(th))
    return max((ow * c + oh * s) / sw, (ow * s + oh * c) / sh)


def cover_matrix(sw, sh, ow, oh, z, cx, cy, rot):
    """Affine that fills (ow,oh) from a (sw,sh) source at zoom z (>=1),
    centred on normalised (cx,cy), rotated by rot degrees; the visible area
    is clamped inside the source so no border can ever appear."""
    th = math.radians(rot)
    c, s = abs(math.cos(th)), abs(math.sin(th))
    scale = cover_scale(sw, sh, ow, oh, rot) * max(z, 1.0)
    bw, bh = (ow * c + oh * s) / scale, (ow * s + oh * c) / scale
    px = min(max(cx * sw, bw / 2), sw - bw / 2)
    py = min(max(cy * sh, bh / 2), sh - bh / 2)
    a, b = math.cos(th) * scale, math.sin(th) * scale
    M = np.array([[a, -b, ow / 2 - (a * px - b * py)],
                  [b, a, oh / 2 - (b * px + a * py)]], np.float64)
    return M, scale


def unsharp(img, sigma=1.8, amount=0.55):
    blur = cv2.GaussianBlur(img, (0, 0), sigma)
    return cv2.addWeighted(img, 1 + amount, blur, -amount, 0)


def warp_cover(img, ow, oh, z, c, r, persp=0.0, sharpen=False):
    """uint8 source -> float32 (oh,ow,3) cover-fit frame."""
    sh, sw = img.shape[:2]
    M, scale = cover_matrix(sw, sh, ow, oh, z, c[0], c[1], r)
    if scale < 0.85:  # pre-shrink with area filter to avoid aliasing
        f = min(1.0, scale * 1.12)
        img = cv2.resize(img, (max(2, round(sw * f)), max(2, round(sh * f))), interpolation=cv2.INTER_AREA)
        sh, sw = img.shape[:2]
        M, scale = cover_matrix(sw, sh, ow, oh, z, c[0], c[1], r)
    flags = cv2.INTER_CUBIC if scale > 1.15 else cv2.INTER_LINEAR
    if abs(persp) > 1e-4:
        M3 = np.vstack([M, [0, 0, 1]])
        inv = np.linalg.inv(M3)
        dst = np.array([[0, 0], [ow, 0], [ow, oh], [0, oh]], np.float64)
        q = (inv @ np.c_[dst, np.ones(4)].T).T[:, :2]
        k = abs(persp) / 2
        if persp > 0:   # shrink left edge -> left side feels closer
            tl, bl = q[0].copy(), q[3].copy()
            q[0], q[3] = tl + (bl - tl) * k, bl + (tl - bl) * k
        else:
            tr, br = q[1].copy(), q[2].copy()
            q[1], q[2] = tr + (br - tr) * k, br + (tr - br) * k
        Hm = cv2.getPerspectiveTransform(q.astype(np.float32), dst.astype(np.float32))
        out = cv2.warpPerspective(img, Hm, (ow, oh), flags=flags, borderMode=cv2.BORDER_REFLECT101)
    else:
        out = cv2.warpAffine(img, M, (ow, oh), flags=flags, borderMode=cv2.BORDER_REFLECT101)
    out = to_f(out)
    if sharpen and scale > 1.3:
        out = unsharp(out, 1.7, 0.5)
    return out


def xform(img, scale=1.0, angle=0.0, dx=0.0, dy=0.0, cx=None, cy=None):
    h, w = img.shape[:2]
    cx = w / 2 if cx is None else cx
    cy = h / 2 if cy is None else cy
    M = cv2.getRotationMatrix2D((cx, cy), angle, scale)
    M[0, 2] += dx
    M[1, 2] += dy
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)


_GRID = {}


def grid(w, h):
    if (w, h) not in _GRID:
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        _GRID[(w, h)] = (gx, gy)
    return _GRID[(w, h)]


# ------------------------------------------------------------------ sources
class Reader:
    """Sequential decoder of an intermediate clip; frames by index."""

    def __init__(self, path, w, h):
        self.w, self.h, self.n = w, h, w * h * 3
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", path, "-vf",
             "scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=rgb24",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.n * 2)
        self.idx, self.buf, self.eof = -1, {}, False

    def get(self, i):
        i = max(int(i), 0)
        while self.idx < i and not self.eof:
            raw = self.p.stdout.read(self.n)
            if len(raw) < self.n:
                self.eof = True
                break
            self.idx += 1
            self.buf[self.idx] = np.frombuffer(raw, np.uint8).reshape(self.h, self.w, 3)
            for k in [k for k in self.buf if k < self.idx - 4]:
                del self.buf[k]
        if i in self.buf:
            return self.buf[i]
        return self.buf[max(self.buf)] if i > self.idx else self.buf[min(self.buf)]

    def close(self):
        try:
            self.p.kill()
            self.p.wait(timeout=5)
        except Exception:
            pass


class VideoContent:
    def __init__(self, spec, dur, cinfo):
        self.spec, self.info, self.dur = spec, cinfo, dur
        self.fps = cinfo["fps"]
        g = spec.get("grade", {})
        self.grade = build_grade(cinfo["stats"], exp=g.get("exp"), sat=g.get("sat", 0.92))
        n = int(dur * 600) + 2
        tt = np.arange(n) / 600.0
        sp = np.array([speed_at(spec.get("speed", 1.0), x) for x in tt])
        if spec.get("freeze") is not None:
            sp[tt >= spec["freeze"]] = 0.0
        self.cum = np.concatenate([[0.0], np.cumsum(sp[:-1]) / 600.0])
        self.rel0 = spec["in_"] - cinfo["t0"]
        self.lowres = cinfo["w"] < 700
        self.interp = self.fps < 45
        self.reader, self.dis, self.flow = None, None, {}
        self._last = None

    def srcpos(self, t):
        return self.rel0 + self.cum[min(max(int(round(t * 600)), 0), len(self.cum) - 1)]

    def _flow_interp(self, i0, a):
        f0 = self.reader.get(i0)
        f1 = self.reader.get(i0 + 1)
        f0 = self.reader.get(i0)
        h, w = f0.shape[:2]
        if i0 not in self.flow:
            self.flow.clear()
            s = min(1.0, 480.0 / w)
            g0 = cv2.cvtColor(cv2.resize(f0, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
            g1 = cv2.cvtColor(cv2.resize(f1, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
            if self.dis is None:
                self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
            f01 = cv2.resize(self.dis.calc(g0, g1, None), (w, h)) / s
            f10 = cv2.resize(self.dis.calc(g1, g0, None), (w, h)) / s
            self.flow[i0] = (f01, f10)
        f01, f10 = self.flow[i0]
        gx, gy = grid(w, h)
        w0 = cv2.remap(f0, gx - a * f01[..., 0], gy - a * f01[..., 1], cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_REPLICATE)
        w1 = cv2.remap(f1, gx - (1 - a) * f10[..., 0], gy - (1 - a) * f10[..., 1], cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_REPLICATE)
        return cv2.addWeighted(w0, 1 - a, w1, a, 0)

    def frame(self, t):
        if self.reader is None:
            self.reader = Reader(self.info["path"], self.info["w"], self.info["h"])
        fpos = self.srcpos(t) * self.fps
        i0 = int(math.floor(fpos))
        a = float(fpos - i0)
        key = (i0, round(a, 2) if self.interp else round(a))
        if self._last is not None and self._last[0] == key:
            return self._last[1]
        if not self.interp or a < 0.1:
            f = self.reader.get(i0 + (1 if (not self.interp and a >= 0.5) else 0))
        elif a > 0.9:
            f = self.reader.get(i0 + 1)
        else:
            f = self._flow_interp(i0, a)
        f = apply_grade(f, self.grade)
        self._last = (key, f)
        return f

    def image(self, t, ow, oh, move, base_z=1.0, small=False):
        f = self.frame(t)
        e = ease(t / self.dur, move["ease"])
        return warp_cover(f, ow, oh, lerp(*move["z"], e) * base_z, lerp2(*move["c"], e),
                          lerp(*move["r"], e), sharpen=not small)

    def close(self):
        if self.reader:
            self.reader.close()
            self.reader = None


class Photo:
    """Photo source with graded, pre-scaled versions cached by scale factor."""
    _cache = {}

    @classmethod
    def get(cls, src):
        if src not in cls._cache:
            cls._cache[src] = Photo(src)
        return cls._cache[src]

    def __init__(self, src):
        path = os.path.join(ENH, src) if os.path.exists(os.path.join(ENH, src)) else os.path.join(SRC, src)
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        self.base = np.asarray(im)
        self.h, self.w = self.base.shape[:2]
        small = cv2.resize(self.base, (max(2, self.w // 4), max(2, self.h // 4)), interpolation=cv2.INTER_AREA)
        self.grade = build_grade(stats_of([small]))
        self.scaled_cache = {}

    def scaled(self, f):
        f = min(1.0, round(f, 2))
        if f not in self.scaled_cache:
            if len(self.scaled_cache) > 3:
                self.scaled_cache.pop(next(iter(self.scaled_cache)))
            img = self.base if f >= 1.0 else cv2.resize(
                self.base, (max(2, round(self.w * f)), max(2, round(self.h * f))), interpolation=cv2.INTER_AREA)
            self.scaled_cache[f] = apply_grade(img, self.grade)
        return self.scaled_cache[f]

    def image(self, t, dur, ow, oh, move, base_z=1.0, persp=None, small=False):
        e = ease(t / dur, move["ease"])
        zmax = max(move["z"]) * base_z
        rmax = max(abs(move["r"][0]), abs(move["r"][1]))
        need = cover_scale(self.w, self.h, ow, oh, rmax) * zmax * 1.04
        img = self.scaled(need)
        p = lerp(*persp, e) if persp else 0.0
        return warp_cover(img, ow, oh, lerp(*move["z"], e) * base_z, lerp2(*move["c"], e),
                          lerp(*move["r"], e), persp=p, sharpen=not small)

    def fit(self, w):
        """Graded photo resized to width w (for cards)."""
        h = max(2, round(w * self.h / self.w))
        img = self.scaled(min(1.0, w / self.w * 1.0001))
        interp = cv2.INTER_AREA if img.shape[1] > w else cv2.INTER_CUBIC
        return cv2.resize(img, (w, h), interpolation=interp)


def blurred_bg(photo_or_frame, t, dur, darken=0.5, seed=0):
    """Soft, dark, slowly drifting background built from the same image."""
    if isinstance(photo_or_frame, Photo):
        e = ease(t / dur)
        small = photo_or_frame.image(t, dur, 270, 480,
                                     dict(z=(1.15, 1.25), c=((0.5, 0.5), (0.5, 0.48)), r=(0, 0), ease="inout"),
                                     small=True)
    else:
        small = photo_or_frame
    small = cv2.GaussianBlur(small, (0, 0), 7)
    g = luma(small)[..., None]
    small = (small * 0.65 + g * 0.35) * darken
    small = small * np.array([1.04, 1.0, 0.93], np.float32)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)


# ------------------------------------------------------------------ sprites & FX
def star_sprite(r=64):
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d = np.hypot(x, y)
    core = np.exp(-(d / 2.0) ** 2) + 0.35 * np.exp(-(d / 7.0) ** 2)
    rays = (np.exp(-np.abs(y) / 1.0) * np.exp(-np.abs(x) / (r * 0.42)) +
            np.exp(-np.abs(x) / 1.0) * np.exp(-np.abs(y) / (r * 0.42)))
    u, v = (x + y) / 1.414, (x - y) / 1.414
    rays2 = (np.exp(-np.abs(u) / 0.9) * np.exp(-np.abs(v) / (r * 0.2)) +
             np.exp(-np.abs(v) / 0.9) * np.exp(-np.abs(u) / (r * 0.2)))
    return np.clip(core + 0.75 * rays + 0.3 * rays2, 0, 1.6).astype(np.float32)


_SPR = {}


def disc_sprite(R):
    R = max(2, int(R))
    if ("disc", R) not in _SPR:
        y, x = np.mgrid[-R - 3:R + 4, -R - 3:R + 4].astype(np.float32)
        d = np.hypot(x, y)
        soft = max(1.2, R * 0.14)
        disc = np.clip((R - d) / soft + 0.5, 0, 1)
        rim = 0.3 * np.exp(-((d - R * 0.88) / (R * 0.12)) ** 2)
        _SPR[("disc", R)] = (disc * (0.8 + rim)).astype(np.float32)
    return _SPR[("disc", R)]


def dot_sprite(sig):
    k = round(sig * 4) / 4
    if ("dot", k) not in _SPR:
        r = int(math.ceil(k * 3.5)) + 1
        y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        _SPR[("dot", k)] = np.exp(-(x * x + y * y) / (2 * k * k)).astype(np.float32)
    return _SPR[("dot", k)]


STAR = star_sprite()
STREAK = None


def add_sprite(img, spr, cx, cy, color, gain):
    if gain <= 0.003:
        return
    sh, sw = spr.shape[:2]
    x0, y0 = int(round(cx - sw / 2)), int(round(cy - sh / 2))
    x1, y1 = x0 + sw, y0 + sh
    ix0, iy0, ix1, iy1 = max(x0, 0), max(y0, 0), min(x1, img.shape[1]), min(y1, img.shape[0])
    if ix0 >= ix1 or iy0 >= iy1:
        return
    s = spr[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0]
    img[iy0:iy1, ix0:ix1] += s[..., None] * (np.asarray(color, np.float32) * gain)


def away_from_faces(rng, n, ex=0.30, ey=0.26, cy=0.44):
    pts = []
    while len(pts) < n:
        x, y = rng.uniform(0.04, 0.96), rng.uniform(0.05, 0.95)
        if ((x - 0.5) / ex) ** 2 + ((y - cy) / ey) ** 2 > 1:
            pts.append((x, y))
    return pts


def fx_sparkle(img, t, dur, seed, density=3.2, gain=1.0):
    rng = np.random.default_rng(seed)
    n = max(4, int(dur * density))
    pts = away_from_faces(rng, n)
    for k, (x, y) in enumerate(pts):
        tc = rng.uniform(0.2, max(0.3, dur - 0.3))
        life = rng.uniform(0.7, 1.2)
        size = rng.uniform(0.35, 0.8)
        ph = (t - tc) / life + 0.5
        if 0 < ph < 1:
            a = math.sin(math.pi * ph) ** 2
            spr = cv2.resize(STAR, None, fx=size, fy=size, interpolation=cv2.INTER_AREA)
            add_sprite(img, spr, x * W, y * H, (1.0, 0.93, 0.80), 0.85 * a * gain)


def fx_dust(img, t, dur, seed, n=55, gain=1.0):
    rng = np.random.default_rng(seed)
    fade = min(1.0, t / 0.6, max(0.0, (dur - t)) / 0.6 + 0.0) if dur > 1.5 else 1.0
    for k in range(n):
        x0, y0 = rng.uniform(0, 1), rng.uniform(0, 1)
        vy = rng.uniform(0.008, 0.03)
        wob, fq, ph = rng.uniform(4, 14), rng.uniform(0.15, 0.4), rng.uniform(0, 6.28)
        big = rng.random() < 0.28
        x = x0 * W + wob * math.sin(fq * 6.28 * t + ph)
        y = ((y0 - vy * t) % 1.0) * H
        tw = 0.6 + 0.4 * math.sin(1.7 * t + ph * 3)
        if big:
            spr = disc_sprite(rng.uniform(4, 10))
            g = rng.uniform(0.04, 0.09)
        else:
            spr = dot_sprite(rng.uniform(0.9, 2.0))
            g = rng.uniform(0.25, 0.55)
        add_sprite(img, spr, x, y, (1.0, 0.92, 0.78), g * tw * fade * gain)


def fx_particles(img, t, dur, seed, n=24, gain=1.0, burst=0.0):
    rng = np.random.default_rng(seed)
    fade = min(1.0, t / 0.6, max(0.0, dur - t) / 0.6) if dur > 1.5 else 1.0
    for k in range(n):
        if rng.random() < 0.65:
            x0 = rng.uniform(0, 0.24) if rng.random() < 0.5 else rng.uniform(0.76, 1.0)
        else:
            x0 = rng.uniform(0, 1)
        y0 = rng.uniform(0.0, 1.0)
        R = rng.uniform(9, 36)
        vy = rng.uniform(0.015, 0.05)
        ph = rng.uniform(0, 6.28)
        g = rng.uniform(0.08, 0.22)
        x = x0 * W + 18 * math.sin(0.35 * 6.28 * t + ph)
        y = ((y0 - vy * t) % 1.0) * H
        if burst:
            dx, dy = x - W / 2, y - H * 0.45
            x, y = x + dx * burst * 0.35, y + dy * burst * 0.35 - burst * 120
        tw = 0.65 + 0.35 * math.sin(2.1 * t + ph)
        add_sprite(img, disc_sprite(R), x, y, (1.0, 0.80, 0.46), g * tw * fade * gain)


def leak_field(t, seed, strength, sweep=None):
    """Warm light-leak layer (computed small, upscaled)."""
    rng = np.random.default_rng(seed)
    sw_, sh_ = 135, 240
    gx, gy = grid(sw_, sh_)
    out = np.zeros((sh_, sw_, 3), np.float32)
    if sweep is None:
        cx = sw_ * (rng.uniform(-0.1, 0.3) + 0.06 * t)
        cy = sh_ * rng.uniform(0.05, 0.3)
        blobs = [(cx, cy, sw_ * 0.55, (1.0, 0.55, 0.22), 1.0),
                 (cx + sw_ * 0.5, cy + sh_ * 0.12, sw_ * 0.35, (1.0, 0.72, 0.45), 0.6)]
    else:
        cx = sw_ * (-0.4 + 1.8 * sweep)
        blobs = [(cx, sh_ * 0.32, sw_ * 0.48, (1.0, 0.52, 0.18), 1.0),
                 (cx - sw_ * 0.45, sh_ * 0.62, sw_ * 0.36, (1.0, 0.38, 0.28), 0.7),
                 (cx + sw_ * 0.3, sh_ * 0.12, sw_ * 0.26, (1.0, 0.85, 0.55), 0.8)]
    for bx, by, r, col, g in blobs:
        f = np.exp(-(((gx - bx) / r) ** 2 + ((gy - by) / (r * 1.4)) ** 2))
        out += f[..., None] * np.array(col, np.float32) * g
    out = np.clip(out * strength, 0, 1)
    return cv2.resize(out, (W, H), interpolation=cv2.INTER_LINEAR)


def fx_leak_soft(img, t, dur, seed):
    breathe = 0.75 + 0.25 * math.sin(t * 1.3)
    return screen(img, leak_field(t, seed, 0.26 * breathe))


def fx_flare(img):
    """Anamorphic streaks on the brightest small highlights (candle flames)."""
    global STREAK
    if STREAK is None:
        y, x = np.mgrid[-14:15, -420:421].astype(np.float32)
        STREAK = (np.exp(-(y / 2.2) ** 2) * np.exp(-np.abs(x) / 150.0)).astype(np.float32)
    small = cv2.resize(img, (135, 240), interpolation=cv2.INTER_AREA)
    y = luma(small).copy()
    for _ in range(4):
        _, mx, _, loc = cv2.minMaxLoc(y)
        if mx < 0.80:
            break
        cx, cy = (loc[0] + 0.5) * 8, (loc[1] + 0.5) * 8
        g = min(0.45, (mx - 0.78) * 2.5)
        add_sprite(img, STREAK, cx, cy, (1.0, 0.72, 0.45), g)
        add_sprite(img, disc_sprite(16), cx, cy, (1.0, 0.8, 0.55), g * 0.25)
        cv2.circle(y, loc, 6, 0, -1)
    return img


def apply_fx(img, names, t, dur, sid):
    for k, n in enumerate(names or []):
        sd = seed_of(sid + n)
        if n == "sparkle":
            fx_sparkle(img, t, dur, sd)
        elif n == "dust":
            fx_dust(img, t, dur, sd)
        elif n == "particles":
            fx_particles(img, t, dur, sd)
        elif n == "leak_soft":
            img = fx_leak_soft(img, t, dur, sd)
        elif n == "flare":
            img = fx_flare(img)
    return img


# ------------------------------------------------------------------ cards
def card_sprite(photo, width_px, style, seed=0):
    rng = np.random.default_rng(seed)
    if style == "polaroid":
        bw = int(width_px * 0.045)
        bb = int(width_px * 0.15)
        iw = width_px - 2 * bw
        img = to_f(photo.fit(iw))
        if iw > photo.w * 1.15:
            img = unsharp(img, 1.4, 0.45)
        ih = img.shape[0]
        ch, cw = ih + bw + bb, width_px
        paper = np.empty((ch, cw, 3), np.float32)
        paper[:] = np.array([0.955, 0.935, 0.895], np.float32)
        paper += rng.normal(0, 0.008, (ch, cw, 1)).astype(np.float32)
        # faint inner shadow around the print
        sh = np.zeros((ch, cw), np.float32)
        sh[bw:bw + ih, bw:bw + iw] = 1
        sh = cv2.GaussianBlur(sh, (0, 0), 3)
        paper *= (1 - 0.12 * sh)[..., None]
        paper[bw:bw + ih, bw:bw + iw] = img
        alpha = np.ones((ch, cw), np.float32)
        a = cv2.GaussianBlur(np.pad(alpha[2:-2, 2:-2], 2), (0, 0), 0.8)
        return paper, a
    img = to_f(photo.fit(width_px))
    if width_px > photo.w * 1.15:
        img = unsharp(img, 1.4, 0.45)
    ch, cw = img.shape[:2]
    fy = 0.07 * cw
    yy = np.arange(ch, dtype=np.float32)
    ay = np.clip(np.minimum(yy, ch - 1 - yy) / fy, 0, 1)
    ay = ay * ay * (3 - 2 * ay)
    alpha = np.repeat(ay[:, None], cw, 1)
    if style == "feather_all":
        xx = np.arange(cw, dtype=np.float32)
        ax = np.clip(np.minimum(xx, cw - 1 - xx) / fy, 0, 1)
        alpha *= (ax * ax * (3 - 2 * ax))[None, :]
    return img, alpha.astype(np.float32)


def place(bg, card, alpha, cx, cy, scale, rot, shadow=0.0):
    ch, cw = card.shape[:2]
    M = cv2.getRotationMatrix2D((cw / 2, ch / 2), -rot, scale)
    M[0, 2] += cx - cw / 2
    M[1, 2] += cy - ch / 2
    a = cv2.warpAffine(alpha, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    c = cv2.warpAffine(card, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    if shadow > 0:
        s = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        s = cv2.GaussianBlur(s, (0, 0), 7)
        M2 = np.float32([[1, 0, 4], [0, 1, 9]])
        s = cv2.warpAffine(s, M2, (W // 4, H // 4))
        s = cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)
        bg = bg * (1 - shadow * s)[..., None]
    a3 = a[..., None]
    return bg * (1 - a3) + c * a3


# ------------------------------------------------------------------ timeline
class Timeline:
    def __init__(self):
        self.tl, self.total = edl.timeline()
        self.nframes = int(round(self.total * FPS))
        self.clips = json.load(open(os.path.join(WORK, "clips.json")))
        self.contents = {}
        self.cards = {}
        self.bgcache = {}

    # -- content factories
    def video(self, cid, spec, dur):
        if cid not in self.contents:
            self.contents[cid] = VideoContent(spec, dur, self.clips[cid])
        return self.contents[cid]

    def release(self, t):
        for k, (s, a, b) in enumerate(self.tl):
            if b < t - 0.1:
                for cid in [c for c in self.contents if c == s["id"] or c.startswith(s["id"] + "_")]:
                    self.contents.pop(cid).close()

    # -- shot renderers
    def render_video(self, s, t):
        v = self.video(s["id"], s, s["dur"])
        fr = s.get("freeze")
        if fr is not None and t >= fr and s.get("freeze_style", "print") == "print":
            return self.freeze_print(v, s, t, fr)
        return v.image(t, W, H, s["move"])

    def freeze_print(self, v, s, t, fr):
        """Freeze frame -> camera flash -> the moment becomes a printed photo."""
        base = v.image(fr, W, H, s["move"])
        k = ease((t - fr) / 0.7, "out")
        bg = blurred_bg(cv2.resize(base, (270, 480), interpolation=cv2.INTER_AREA), 0, 1, darken=0.55)
        bw = int(W * 0.035)
        card = np.empty((H + 2 * bw, W + 2 * bw, 3), np.float32)
        card[:] = np.array([0.955, 0.935, 0.895], np.float32)
        card[bw:bw + H, bw:bw + W] = base
        alpha = np.ones(card.shape[:2], np.float32)
        out = place(bg, card, alpha, W / 2, H / 2 - H * 0.01 * k, lerp(1.0, 0.82, k),
                    lerp(0.0, -2.5, k), shadow=0.5 * k)
        flash = math.exp(-(t - fr) / 0.10) * 0.85
        if flash > 0.01:
            out = screen(np.clip(out, 0, 1), np.full_like(out, flash) * np.array([1.0, 0.97, 0.92], np.float32))
        return out

    def render_photo(self, s, t):
        return Photo.get(s["src"]).image(t, s["dur"], W, H, s["move"], persp=s.get("persp"))

    def card(self, s, key, src, width_px, style):
        if key not in self.cards:
            self.cards[key] = card_sprite(Photo.get(src), width_px, style, seed_of(key))
        return self.cards[key]

    def render_card(self, s, t):
        ph = Photo.get(s["src"])
        dur = s["dur"]
        bg = blurred_bg(ph, t, dur, darken=0.5 if s["style"] == "polaroid" else 0.62)
        smax = max(s["scale"])
        style = s["style"]
        if style == "feather" and s["width"] * min(s["scale"]) < 0.98:
            style = "feather_all"
        card, alpha = self.card(s, s["id"], s["src"], int(W * s["width"] * smax * (s.get("push") or (1, 1))[1]), style)
        smax *= (s.get("push") or (1, 1))[1]
        land = s.get("land", 0.0)
        if land > 0:
            e = ease(t / land, "out")
            sc = lerp(s["scale"][0], s["scale"][1], e)
            rot = lerp(s["rot"][0], s["rot"][1], e)
            drift = ease((t - land) / max(0.1, dur - land))
            sc *= 1 + 0.025 * drift
            rot += 0.6 * drift
            cy = s["pos"][1] * H + (1 - e) * H * 0.06
        else:
            e = ease(t / dur)
            sc = lerp(s["scale"][0], s["scale"][1], e)
            rot = lerp(s["rot"][0], s["rot"][1], e)
            cy = s["pos"][1] * H
        cx = s["pos"][0] * W
        if s.get("pos_end"):
            e2 = ease(t / dur)
            cx = lerp(s["pos"][0], s["pos_end"][0], e2) * W
            cy = lerp(s["pos"][1], s["pos_end"][1], e2) * H
        if s.get("push"):
            sc *= lerp(s["push"][0], s["push"][1], ease((t - land) / max(0.1, dur - land)))
        out = place(bg, card, alpha, cx, cy, sc / smax, rot,
                    shadow=0.55 if s["style"] == "polaroid" else 0.0)
        return out

    def render_stack(self, s, t):
        bg = blurred_bg(Photo.get(s["bg"]), t, s["dur"], darken=0.5)
        out = bg
        cw = int(W * 0.76)
        for k, c in enumerate(s["cards"]):
            if t < c["t"]:
                continue
            card, alpha = self.card(s, f"{s['id']}_{k}", c["src"], cw, "polaroid")
            lt = t - c["t"]
            e = ease(lt / 0.9, "out")
            later = [cc for cc in s["cards"][k + 1:] if t >= cc["t"]]
            dim = 1.0 - 0.18 * min(1.0, sum(ease((t - cc["t"]) / 0.9) for cc in later))
            sc = lerp(1.12, 1.0, e) * (1 + 0.02 * ease((lt - 0.9) / 3))
            rot = lerp(c["rot"][0] * 2.2, c["rot"][1], e)
            sgn = 1 if k % 2 else -1
            cx = W * (0.5 + c["off"][0]) + (1 - e) * sgn * W * 0.35
            cy = H * (0.47 + c["off"][1]) + (1 - e) * H * 0.45
            layer = place(out, card * dim, alpha, cx, cy, sc, rot, shadow=0.6)
            out = layer
        return out

    def render_split(self, s, t):
        n = len(s["panels"])
        gap = 14
        ph = (H - gap * (n - 1)) // n
        dur = s["dur"]
        if s.get("bg"):
            bg = blurred_bg(Photo.get(s["bg"]), t, dur, darken=0.45)
        else:
            p0 = s["panels"][0]
            v = self.video(f"{s['id']}_0", p0, dur)
            bg = blurred_bg(v.image(t, 270, 480, p0["move"], small=True), 0, 1, darken=0.45)
        out = bg.copy()
        for k, p in enumerate(s["panels"]):
            if t < p["t"]:
                continue
            le = ease((t - p["t"]) / 0.55, "out")
            y0 = k * (ph + gap)
            hh = ph if k < n - 1 else H - y0
            if p["kind"] == "video":
                img = self.video(f"{s['id']}_{k}", p, dur).image(t, W, hh, p["move"], base_z=1 / p["crop_w"])
            else:
                img = Photo.get(p["src"]).image(t, dur, W, hh, p["move"], base_z=1 / p["crop_w"])
            off = int(round((1 - le) * W * (-1 if p["enter"] == "left" else 1)))
            if off >= 0:
                out[y0:y0 + hh, off:] = img[:, :W - off]
            else:
                out[y0:y0 + hh, :W + off] = img[:, -off:]
            if abs(off) > 0:  # soft shadow at the moving edge
                edge = off if off > 0 else W + off
                x0, x1 = max(0, edge - 40), min(W, edge + 40)
                if x1 > x0:
                    gx = np.abs(np.arange(x0, x1, dtype=np.float32) - edge) / 40
                    out[y0:y0 + hh, x0:x1] *= (0.65 + 0.35 * gx)[None, :, None]
        return out

    def render_shot(self, s, t):
        kind = s["kind"]
        if kind == "video":
            img = self.render_video(s, t)
        elif kind == "photo":
            img = self.render_photo(s, t)
        elif kind == "card":
            img = self.render_card(s, t)
        elif kind == "stack":
            img = self.render_stack(s, t)
        else:
            img = self.render_split(s, t)
        img = np.ascontiguousarray(img, dtype=np.float32)
        img = apply_fx(img, s.get("fx"), t, s["dur"], s["id"])
        if s["tin"][0] == "fade_in" and t < 0.6:
            img = img * lerp(0.4, 1.0, ease(t / 0.6, "out"))
        fo = s.get("fade_out")
        if fo and t > s["dur"] - fo:
            img = img * (1 - ease((t - (s["dur"] - fo)) / fo))
        return img

    # -- frame
    def frame(self, i):
        t = i / FPS
        act = [(s, a, b) for (s, a, b) in self.tl if a <= t + 1e-9 < b]
        if not act:
            act = [self.tl[-1]]
        if len(act) == 1:
            s, a, b = act[0]
            img = self.render_shot(s, t - a)
        else:
            (sa, aa, ba), (sb, ab, bb) = act[0], act[1]
            kind, td = sb["tin"]
            p = clamp01((t - ab) / td) if td > 0 else 1.0
            img = transition(kind, p,
                             lambda: self.render_shot(sa, t - aa),
                             lambda: self.render_shot(sb, t - ab), seed_of(sb["id"]))
        if i % 15 == 0:
            self.release(t)
        return finish(img, i)


# ------------------------------------------------------------------ transitions
def radial_zoom_blur(img, strength, n=6):
    if strength < 0.004:
        return img
    acc = img.copy()
    for k in range(1, n):
        acc += xform(img, 1 + strength * k / (n - 1))
    return acc / n


def spin_blur(img, angle, zoom, spread):
    n = 5 if spread > 0.5 else 1
    acc = None
    for k in range(n):
        a = angle + (k - (n - 1) / 2) * spread / max(1, n - 1)
        x = xform(img, zoom, a)
        acc = x if acc is None else acc + x
    return acc / n


def burn_field(p, seed):
    """Film burn creeping in from the left edge; peaks (and hides the cut) at p=0.5."""
    rng = np.random.default_rng(seed)
    a = rng.random((6, 4)).astype(np.float32)
    b = rng.random((14, 8)).astype(np.float32)
    n = cv2.resize(a, (135, 240), interpolation=cv2.INTER_CUBIC) * 0.6 + \
        cv2.resize(b, (135, 240), interpolation=cv2.INTER_CUBIC) * 0.4
    gx, gy = grid(135, 240)
    side = 1 - gx / 135.0
    inten = math.sin(math.pi * p)
    f = n * 0.5 + side * 0.85 + 0.08 * (p - 0.5)
    thr = 1.45 - 0.8 * inten
    m = np.clip((f - thr) / 0.32 + 0.5, 0, 1) * inten
    col = np.stack([np.clip(m * 1.25, 0, 1), np.clip(m ** 1.5 * 0.8, 0, 1), np.clip(m ** 3 * 0.55, 0, 1)], -1)
    lift = 0.38 * inten ** 4
    col = np.clip(col + lift * np.array([1.0, 0.8, 0.6], np.float32), 0, 1)
    return cv2.resize(col.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)


def transition(kind, p, A, B, seed):
    if kind in ("cut", "fade_in"):
        return B()
    if kind == "dissolve":
        e = ease(p)
        return cv2.addWeighted(A(), 1 - e, B(), e, 0)
    if kind == "fade_black":
        e = ease(p)
        return cv2.addWeighted(A(), 1 - e, B(), e, 0) * (1 - 0.7 * math.sin(math.pi * p))
    if kind == "flash":
        img = A() if p < 0.5 else B()
        w = (1 - abs(2 * p - 1)) ** 1.4 * 0.92
        return screen(np.clip(img, 0, 1), np.full_like(img, w) * np.array([1.0, 0.97, 0.92], np.float32))
    if kind in ("whip_l", "whip_r", "whip_v"):
        e = ease(p, "cubic")
        a, b = A(), B()
        if kind == "whip_v":
            d = int(round(e * H))
            out = np.empty_like(a)
            out[:H - d] = a[d:]
            out[H - d:] = b[:d]
            k = int(math.sin(math.pi * p) ** 1.5 * 260) | 1
            return cv2.blur(out, (1, k)) if k > 1 else out
        d = int(round(e * W))
        out = np.empty_like(a)
        if kind == "whip_l":
            out[:, :W - d] = a[:, d:]
            out[:, W - d:] = b[:, :d]
        else:
            out[:, d:] = a[:, :W - d]
            out[:, :d] = b[:, W - d:]
        k = int(math.sin(math.pi * p) ** 1.5 * 240) | 1
        return cv2.blur(out, (k, 1)) if k > 1 else out
    if kind == "zoom":
        if p < 0.5:
            q = ease(p * 2, "in")
            return radial_zoom_blur(xform(A(), 1 + 0.45 * q), 0.16 * q)
        q = 1 - ease((p - 0.5) * 2, "out")
        return radial_zoom_blur(xform(B(), 1 + 0.45 * q), 0.16 * q)
    if kind == "spin":
        if p < 0.5:
            q = ease(p * 2, "in")
            return spin_blur(A(), -32 * q, 1 + 0.35 * q, 10 * q)
        q = 1 - ease((p - 0.5) * 2, "out")
        return spin_blur(B(), 32 * q, 1 + 0.35 * q, 10 * q)
    if kind in ("swipe_l", "swipe_r"):
        e = ease(p, "cubic")
        a, b = A(), B()
        d = int(round(e * W))
        par = int(round(e * W * 0.3))
        out = np.empty_like(a)
        if kind == "swipe_l":   # B slides in from the right
            out[:, :W - par] = a[:, par:]
            out[:, W - par:] = a[:, W - 1:W]
            out *= (1 - 0.35 * e)
            if d > 0:
                out[:, W - d:] = b[:, :d]
                edge = W - d
                x0 = max(0, edge - 60)
                if edge > x0:
                    g = (np.arange(x0, edge, dtype=np.float32) - x0) / (edge - x0)
                    out[:, x0:edge] *= (1 - 0.45 * g * g)[None, :, None]
        else:
            out[:, par:] = a[:, :W - par]
            out[:, :par] = a[:, :1]
            out *= (1 - 0.35 * e)
            if d > 0:
                out[:, :d] = b[:, W - d:]
                edge = d
                x1 = min(W, edge + 60)
                if x1 > edge:
                    g = 1 - (np.arange(edge, x1, dtype=np.float32) - edge) / (x1 - edge)
                    out[:, edge:x1] *= (1 - 0.45 * g * g)[None, :, None]
        return out
    if kind == "push_up":
        e = ease(p, "cubic")
        a, b = A(), B()
        d = int(round(e * H))
        out = np.empty_like(a)
        out[:H - d] = a[d:]
        out[H - d:] = b[:d]
        k = int(math.sin(math.pi * p) ** 2 * 70) | 1
        return cv2.blur(out, (1, k)) if k > 1 else out
    if kind == "blur":
        e = ease(p)
        mix = cv2.addWeighted(A(), 1 - e, B(), e, 0)
        s = math.sin(math.pi * p)
        small = cv2.resize(mix, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), 1 + 7 * s)
        bl = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
        return cv2.addWeighted(mix, 1 - s, bl, s, 0)
    if kind == "leak":
        e = ease(p)
        mix = cv2.addWeighted(A(), 1 - e, B(), e, 0)
        return screen(np.clip(mix, 0, 1), leak_field(0, seed, 0.85 * math.sin(math.pi * p) ** 0.8, sweep=p))
    if kind == "burn":
        img = A() if p < 0.5 else B()
        return screen(np.clip(img, 0, 1), burn_field(p, seed))
    if kind == "iris":
        e = ease(p, "cubic")
        a, b = A(), B()
        gx, gy = grid(W, H)
        d = np.sqrt((gx - W * 0.5) ** 2 + (gy - H * 0.45) ** 2)
        r = e * math.hypot(W, H) * 0.58
        m = np.clip((r - d) / 70 + 0.5, 0, 1)
        ring = np.exp(-((d - r) / 26) ** 2) * 0.22 * math.sin(math.pi * p)
        out = a * (1 - m[..., None]) + b * m[..., None]
        return out + ring[..., None] * np.array([1.0, 0.85, 0.6], np.float32)
    if kind == "seamless":
        e = ease(p)
        a = A()
        b = xform(B(), 1 + 0.05 * (1 - e))
        lb = cv2.resize(luma(b), (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        lb = cv2.GaussianBlur(lb, (0, 0), 4)
        thr = 1.25 - 1.5 * e
        m = np.clip((lb - thr) / 0.3 + 0.5, 0, 1)
        m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        return a * (1 - m) + b * m
    if kind == "particles":
        e = ease(p)
        img = cv2.addWeighted(A(), 1 - e, B(), e, 0)
        s = math.sin(math.pi * p)
        img = img + 0.06 * s * np.array([1.0, 0.85, 0.6], np.float32)
        fx_particles(img, p * 1.5, 1.0, seed, n=60, gain=1.7 * s, burst=p)
        fx_sparkle(img, p * 3, 3.0, seed + 1, density=6, gain=s)
        return img
    raise ValueError(kind)


# ------------------------------------------------------------------ finish
_VIG = None


def vignette():
    global _VIG
    if _VIG is None:
        gx, gy = grid(W, H)
        d = ((gx - W / 2) / (W * 0.62)) ** 2 + ((gy - H * 0.47) / (H * 0.62)) ** 2
        _VIG = (1 - 0.30 * np.clip(d, 0, 1.6) ** 1.6 / 1.6 ** 1.6).astype(np.float32)[..., None]
    return _VIG


WARM = np.array([1.0, 0.80, 0.58], np.float32)


def finish(img, i):
    img = np.clip(img, 0, 1.2)
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hl = np.clip(small - 0.70, 0, None)
    hl = cv2.GaussianBlur(hl, (0, 0), 9)
    glow = cv2.resize(hl, (W, H), interpolation=cv2.INTER_LINEAR) * (WARM * 0.55)
    img = screen(np.clip(img, 0, 1), np.clip(glow, 0, 1))
    img = img * vignette()
    rng = np.random.default_rng(1000 + i)
    g = rng.standard_normal((H // 2, W // 2), dtype=np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    y = luma(img)
    amp = 0.022 * np.clip(y * 6, 0, 1) * (1.0 - 0.5 * y)
    img = img + (g * amp)[..., None]
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
