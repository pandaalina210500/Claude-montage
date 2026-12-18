#!/usr/bin/env python3
"""Picture pipeline: camera moves, colour grade, atmosphere, particles and transitions.

usage: render_video.py OUT_DIR [first_frame last_frame_exclusive] [--still N ...]
Writes OUT_DIR/seg_<first>.mp4 (no text: titles and subtitles are burnt in later
by libass from subtitles.ass, so typography stays editable).
"""
import math, os, subprocess, sys, json
import numpy as np
import cv2
from timeline import *

cv2.setNumThreads(1)
RNG = np.random.default_rng(7)

# ----------------------------------------------------------------------------- helpers
def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)

def ease_in_out(t):
    t = min(max(t, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * t)

def lerp(a, b, t):
    return a + (b - a) * t

def probe_size(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    w, h = out.strip().split("\n")[0].split(",")
    return int(w), int(h)

_cache = {}
def load_clip(path):
    if path not in _cache:
        if len(_cache) >= 3:
            _cache.pop(next(iter(_cache)))
        w, h = probe_size(path)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        _cache[path] = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    return _cache[path]

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
XN, YN = XX / W, YY / H                      # 0..1 coordinates

def noise_texture(h, w, octaves=((8, 1.0), (16, 0.5), (32, 0.25)), seed=0):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    norm = 0
    for cells, amp in octaves:
        small = rng.random((max(2, int(cells * h / w)), cells)).astype(np.float32)
        acc += amp * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
        norm += amp
    acc /= norm
    acc = (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)
    return acc

MIST = noise_texture(H, W * 2, ((5, 1.0), (11, 0.55), (23, 0.3)), seed=1)
DUST = noise_texture(H, W * 2, ((9, 1.0), (21, 0.6), (47, 0.35), (95, 0.2)), seed=2)
GRAIN = [RNG.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(12)]

def vignette(strength, inner=0.38):
    r = np.sqrt(((XN - 0.5) / 0.5) ** 2 * 0.85 + ((YN - 0.5) / 0.5) ** 2 * 0.75)
    v = np.clip((r - inner) / (1.25 - inner), 0, 1)
    return (1 - strength * v * v)[..., None].astype(np.float32)

VIGN = {s: vignette(s) for s in (0.25, 0.32, 0.4, 0.48)}

def sprite(radius):
    k = int(radius * 3) | 1
    k = max(k, 3)
    g = cv2.getGaussianKernel(k, radius)
    return (g @ g.T / (g @ g.T).max()).astype(np.float32)
SPRITES = {r: sprite(r) for r in (0.8, 1.2, 1.8, 2.6, 4.0, 7.0)}

def stamp(layer, x, y, r, a):
    sp = SPRITES[r]
    k = sp.shape[0] // 2
    xi, yi = int(round(x)), int(round(y))
    x0, x1, y0, y1 = xi - k, xi + k + 1, yi - k, yi + k + 1
    if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
        return
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1 = sp.shape[1] - max(0, x1 - W)
    sy1 = sp.shape[0] - max(0, y1 - H)
    layer[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] += a * sp[sy0:sy1, sx0:sx1]

# ----------------------------------------------------------------------------- grading
def build_lut(p):
    """Per-channel 1D LUT: exposure, lift/gain tint, gamma, S-contrast."""
    x = np.linspace(0, 1, 1024, dtype=np.float32)
    luts = []
    for c in range(3):
        y = x * p.get("exposure", 1.0) * p.get("gain", (1, 1, 1))[c]
        lift = p.get("lift", (0, 0, 0))[c]
        y = y + lift * (1 - y)
        y = np.clip(y, 0, 1) ** (1.0 / p.get("gamma", (1, 1, 1))[c])
        k = p.get("contrast", 0.15)
        y = y - k * np.sin(2 * np.pi * y) / (2 * np.pi)
        luts.append(np.clip(y, 0, 1).astype(np.float32))
    return np.stack(luts)

def apply_lut(img, lut):
    idx = np.clip(img * 1023 + 0.5, 0, 1023).astype(np.int16)
    out = np.empty_like(img)
    for c in range(3):
        out[..., c] = lut[c][idx[..., c]]
    return out

def luminance(img):
    return img[..., 0] * 0.2126 + img[..., 1] * 0.7152 + img[..., 2] * 0.0722

def grade(img, p, lut):
    img = apply_lut(img, lut)
    L = luminance(img)[..., None]
    img = L + (img - L) * p.get("sat", 1.0)
    sh = np.array(p.get("shadow_tint", (-0.012, 0.0, 0.03)), np.float32)
    hi = np.array(p.get("high_tint", (0.035, 0.018, -0.025)), np.float32)
    img = img + (1 - L) ** 2 * sh + L ** 2 * hi
    return img

def bloom(img, strength, thr, tint=(1.0, 0.85, 0.6), star=0.0):
    if strength <= 0 and star <= 0:
        return img
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    L = luminance(small)
    hl = np.clip((L - thr) / (1 - thr + 1e-6), 0, 1) ** 1.5
    out = img
    if strength > 0:
        b1 = cv2.GaussianBlur(hl, (0, 0), 3)
        b2 = cv2.GaussianBlur(hl, (0, 0), 12)
        b = cv2.resize(0.6 * b1 + 0.9 * b2, (W, H), interpolation=cv2.INTER_LINEAR)
        out = out + strength * b[..., None] * np.array(tint, np.float32)
    if star > 0:   # 4-point glints on small bright stars
        half = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        Lh = luminance(half)
        pts = np.clip((Lh - 0.72) / 0.28, 0, 1) ** 2
        pts = pts - cv2.GaussianBlur(pts, (0, 0), 6) * 0.9          # keep only small points
        pts = np.clip(pts, 0, 1)
        n = 41
        kern = np.exp(-np.abs(np.arange(n) - n // 2) / 5.0).astype(np.float32)
        kern /= kern.sum() / 3.0
        g = cv2.filter2D(pts, -1, kern[None, :]) + cv2.filter2D(pts, -1, kern[:, None])
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        out = out + star * g[..., None] * np.array((1.0, 0.9, 0.7), np.float32)
    return out

def grain(img, f, amount):
    g = cv2.resize(GRAIN[f % len(GRAIN)], (W, H), interpolation=cv2.INTER_LINEAR)
    L = luminance(img)
    w = amount * (0.35 + 0.65 * 4 * L * (1 - L))
    return img + (g * w)[..., None]

# ----------------------------------------------------------------------------- atmosphere layers
def mist_layer(img, t_frames, amount, color, band=(0.45, 0.85), speed=0.6, tex=MIST, scale_y=1.0):
    off = int(t_frames * speed) % W
    n = tex[:, off:off + W]
    y0, y1 = band
    mask = np.clip((YN - y0) / 0.12, 0, 1) * np.clip((y1 - YN) / 0.12, 0, 1)
    a = (amount * mask * (n ** 1.6))[..., None]
    return img * (1 - a) + np.array(color, np.float32) * a

def dust_layer(img, t_frames, amount, color=(0.78, 0.62, 0.44), band=(0.5, 1.05), speed=2.0, rise=0.8):
    off = int(t_frames * speed) % W
    n = DUST[:, off:off + W]
    n = np.roll(n, -int(t_frames * rise) % H, axis=0)
    mask = np.clip((YN - band[0]) / 0.18, 0, 1) * np.clip((band[1] - YN) / 0.1, 0, 1)
    a = (amount * mask * np.clip(n * 1.4 - 0.25, 0, 1) ** 1.3)[..., None]
    return img * (1 - a) + np.array(color, np.float32) * a

class Particles:
    """Floating motes / magic particles, deterministic per scene."""
    def __init__(self, n, seed, kind="motes", area=(0, 0, 1, 1)):
        r = np.random.default_rng(seed)
        self.n, self.kind = n, kind
        x0, y0, x1, y1 = area
        self.x = r.uniform(x0, x1, n) * W
        self.y = r.uniform(y0, y1, n) * H
        self.vx = r.normal(0.4, 0.5, n)
        self.vy = r.normal(-0.25, 0.3, n)
        self.size = r.choice([0.8, 1.2, 1.2, 1.8, 1.8, 2.6, 4.0, 7.0], n, p=[.2, .2, .15, .15, .1, .1, .06, .04])
        self.bri = r.uniform(0.15, 0.6, n)
        self.phase = r.uniform(0, 6.28, n)
        self.tw = r.uniform(0.05, 0.25, n)
        self.radius = r.uniform(0.05, 0.42, n)
        self.ang = r.uniform(0, 6.28, n)
        self.speed = r.uniform(0.012, 0.035, n)
        self.rise = r.uniform(2.0, 6.0, n)
        self.col = r.random(n)

    def render(self, f, intensity, gold=(1.0, 0.8, 0.45), blue=(0.6, 0.8, 1.0), mix_blue=0.0):
        lg = np.zeros((H, W), np.float32)
        lb = np.zeros((H, W), np.float32)
        for i in range(self.n):
            if self.kind == "motes":
                x = (self.x[i] + self.vx[i] * f + 18 * math.sin(f * 0.02 + self.phase[i])) % (W + 40) - 20
                y = (self.y[i] + self.vy[i] * f + 10 * math.sin(f * 0.03 + self.phase[i] * 2)) % (H + 40) - 20
                trail = 0
            elif self.kind == "spiral":   # rising vortex around the frame centre
                a = self.ang[i] + self.speed[i] * f * 2.2
                yy = (self.y[i] - self.rise[i] * f) % (H * 1.1) - H * 0.05
                rr = self.radius[i] * W * (0.55 + 0.45 * yy / H)
                x = W * 0.5 + rr * math.cos(a)
                y = yy + 0.18 * rr * math.sin(a)
                trail = 3
            else:                          # "twinkle": static stars that flicker
                x, y, trail = self.x[i], self.y[i], 0
            b = self.bri[i] * (1 - self.tw[i] + self.tw[i] * math.sin(f * 0.25 + self.phase[i] * 3))
            if self.kind == "twinkle":
                b = self.bri[i] * max(0.0, math.sin(f * 0.07 + self.phase[i] * 5)) ** 6
            tgt = lb if self.col[i] < mix_blue else lg
            stamp(tgt, x, y, self.size[i], b * intensity)
            for k in range(1, trail + 1):  # short motion trail
                a2 = self.ang[i] + self.speed[i] * (f - k * 1.5) * 2.2
                yy2 = (self.y[i] - self.rise[i] * (f - k * 1.5)) % (H * 1.1) - H * 0.05
                rr2 = self.radius[i] * W * (0.55 + 0.45 * yy2 / H)
                stamp(tgt, W * 0.5 + rr2 * math.cos(a2), yy2 + 0.18 * rr2 * math.sin(a2),
                      0.8 if self.size[i] < 2 else 1.2, b * intensity * (0.55 ** k))
        return lg[..., None] * np.array(gold, np.float32) + lb[..., None] * np.array(blue, np.float32)

# ----------------------------------------------------------------------------- scene looks
# Shared palette: navy shadows, warm-gold highlights, earth mid-tones, icy celestial blues.
LOOK = {
    1:  dict(exposure=1.0, contrast=0.16, sat=0.95, lift=(0.0, 0.004, 0.018), gamma=(1.0, 1.0, 1.02),
             gain=(1.03, 1.0, 0.96), bloom=(0.22, 0.72, (1.0, 0.78, 0.5)), vign=0.32, grain=0.012),
    2:  dict(exposure=1.0, contrast=0.26, sat=0.93, lift=(0.0, 0.004, 0.02), gain=(1.03, 1.0, 0.95),
             bloom=(0.18, 0.75, (1.0, 0.75, 0.45)), vign=0.4, grain=0.013),
    3:  dict(exposure=0.93, contrast=0.3, sat=0.92, lift=(0.0, 0.004, 0.022), gamma=(1.0, 0.98, 0.98),
             gain=(1.05, 1.0, 0.93), high_tint=(0.05, 0.025, -0.03), bloom=(0.2, 0.72, (1.0, 0.72, 0.4)),
             vign=0.48, grain=0.013),
    4:  dict(exposure=0.98, contrast=0.24, sat=0.94, lift=(0.0, 0.004, 0.02), gain=(1.03, 1.0, 0.95),
             bloom=(0.2, 0.74, (1.0, 0.72, 0.42)), vign=0.4, grain=0.014),
    5:  dict(exposure=0.98, contrast=0.22, sat=0.94, lift=(0.0, 0.004, 0.02), gain=(1.03, 1.0, 0.95),
             bloom=(0.2, 0.74, (1.0, 0.74, 0.45)), vign=0.4, grain=0.013),
    6:  dict(exposure=0.97, contrast=0.24, sat=0.98, lift=(0.0, 0.006, 0.03), gamma=(0.98, 1.0, 1.04),
             gain=(0.94, 1.0, 1.08), shadow_tint=(-0.02, -0.004, 0.04), high_tint=(0.0, 0.02, 0.04),
             bloom=(0.32, 0.62, (0.6, 0.8, 1.0)), vign=0.45, grain=0.013),
    7:  dict(exposure=1.0, contrast=0.2, sat=1.0, lift=(0.0, 0.006, 0.028), gain=(1.0, 1.0, 1.03),
             shadow_tint=(-0.018, -0.002, 0.036), bloom=(0.38, 0.66, (0.95, 0.85, 0.75)), vign=0.4, grain=0.012),
    8:  dict(exposure=1.0, contrast=0.18, sat=1.0, lift=(0.0, 0.004, 0.024), gain=(1.02, 1.0, 1.0),
             shadow_tint=(-0.016, -0.002, 0.034), bloom=(0.42, 0.6, (1.0, 0.82, 0.55)), star=0.32,
             vign=0.4, grain=0.011),
    9:  dict(exposure=1.0, contrast=0.18, sat=1.0, lift=(0.0, 0.004, 0.024), gain=(1.02, 1.0, 1.0),
             shadow_tint=(-0.016, -0.002, 0.034), bloom=(0.4, 0.6, (1.0, 0.82, 0.55)), star=0.3,
             vign=0.4, grain=0.011),
    10: dict(exposure=1.0, contrast=0.18, sat=0.97, lift=(0.0, 0.004, 0.024), gain=(1.02, 1.0, 0.99),
             shadow_tint=(-0.016, -0.002, 0.034), bloom=(0.3, 0.64, (1.0, 0.82, 0.58)), star=0.22,
             vign=0.42, grain=0.012),
}
LUTS = {k: build_lut(v) for k, v in LOOK.items()}

# camera: (zoom_start, zoom_end, focus_start(x,y), focus_end(x,y)) in source-normalised coords
CAMERA = {
    1:  (1.00, 1.07, (0.50, 0.56), (0.50, 0.53)),
    2:  (1.02, 1.07, (0.50, 0.46), (0.50, 0.44)),
    3:  (1.00, 1.09, (0.42, 0.42), (0.38, 0.36)),
    4:  (1.03, 1.08, (0.50, 0.50), (0.50, 0.47)),
    5:  (1.03, 1.06, (0.52, 0.50), (0.48, 0.50)),
    6:  (1.00, 1.07, (0.50, 0.55), (0.50, 0.42)),
    7:  (1.03, 1.09, (0.50, 0.58), (0.50, 0.42)),
    8:  (1.00, 1.05, (0.50, 0.45), (0.50, 0.42)),
    9:  (1.00, 1.05, (0.50, 0.42), (0.50, 0.40)),
    10: (1.07, 1.00, (0.48, 0.48), (0.50, 0.50)),
}

PARTS = {
    1: Particles(90, 11, "motes", (0, 0.35, 1, 1)),
    2: Particles(70, 12, "motes", (0, 0.4, 1, 1)),
    3: Particles(80, 13, "motes", (0, 0.3, 1, 1)),
    5: Particles(60, 15, "motes", (0, 0.4, 1, 1)),
    6: Particles(60, 16, "motes", (0, 0.0, 1, 1)),
    7: Particles(170, 17, "spiral", (0, 0, 1, 1.1)),
    8: Particles(120, 18, "twinkle", (0, 0.0, 1, 0.7)),
    9: Particles(140, 19, "twinkle", (0, 0.0, 1, 0.75)),
    10: Particles(70, 20, "twinkle", (0, 0.0, 1, 0.5)),
}
BURST = Particles(220, 33, "spiral", (0.1, 0.1, 0.9, 1.0))

# lightning flicker patterns inside scene 6 (local frame -> intensity)
LIGHTNING = {}
for start, pat in ((22, [0.55, 0.15, 1.0, 0.45, 0.2, 0.08]), (101, [0.8, 0.25, 0.6, 0.2, 0.07]),
                   (160, [0.4, 0.9, 0.3, 0.1])):
    for i, v in enumerate(pat):
        LIGHTNING[start + i] = v
SKY = np.clip((0.62 - YN) / 0.45, 0, 1)[..., None] ** 1.2

# ----------------------------------------------------------------------------- per-scene frame
def camera_matrix(scene, local, n, src_w, src_h, extra_zoom=1.0, shake=(0.0, 0.0)):
    z0, z1, f0, f1 = CAMERA[scene]
    t = ease_in_out(local / max(1, n - 1))
    z = lerp(z0, z1, t) * extra_zoom
    fx, fy = lerp(f0[0], f1[0], t) * src_w, lerp(f0[1], f1[1], t) * src_h
    s = max(W / src_w, H / src_h) * z
    hw, hh = W / (2 * s), H / (2 * s)
    fx = min(max(fx, hw), src_w - hw)
    fy = min(max(fy, hh), src_h - hh)
    return np.float32([[s, 0, W / 2 - s * fx + shake[0]], [0, s, H / 2 - s * fy + shake[1]]])

def scene_frame(sc, out_f):
    sid = sc["id"]
    local = out_f - sc["start"]
    n = sc["length"]
    clip = load_clip(sc["src"])
    src = clip[min(sc["src_offset"] + local, len(clip) - 1)]
    sh, sw = src.shape[:2]
    p = LOOK[sid]
    lut = LUTS[sid]

    extra_zoom, shake = 1.0, (0.0, 0.0)
    if sid == 3 and local < 10:                       # drum-hit zoom kick
        extra_zoom = 1.0 + 0.035 * (1 - ease_in_out(local / 10))
    if sid == 4:                                       # galloping camera shake
        shake = (2.2 * math.sin(local * 1.9) + 1.3 * math.sin(local * 3.7 + 1),
                 1.8 * math.sin(local * 2.3 + 2) + 1.1 * math.sin(local * 4.1))
    M = camera_matrix(sid, local, n, sw, sh, extra_zoom, shake)
    img = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT101)
    img = img.astype(np.float32) / 255.0
    # gentle sharpening to compensate the 1.5x upscale
    img = img + 0.35 * (img - cv2.GaussianBlur(img, (0, 0), 1.3))

    # time-varying grade tweaks
    if sid == 5 and local > 100:                      # sunset sliding into midnight
        k = ease_in_out((local - 100) / (n - 100))
        p = dict(p, exposure=lerp(0.98, 0.62, k), sat=lerp(0.94, 0.8, k),
                 gain=(lerp(1.03, 0.9, k), lerp(1.0, 0.97, k), lerp(0.95, 1.12, k)),
                 lift=(0.0, lerp(0.004, 0.008, k), lerp(0.02, 0.04, k)))
        lut = build_lut(p)
    img = grade(img, p, lut)

    # atmosphere per scene
    if sid == 1:
        img = mist_layer(img, local, 0.22, (0.95, 0.78, 0.6), band=(0.42, 0.72), speed=0.5)
    elif sid == 2:
        img = dust_layer(img, local, 0.32, band=(0.55, 1.05), speed=1.2, rise=0.6)
    elif sid == 3:
        img = mist_layer(img, local, 0.16, (0.9, 0.7, 0.55), band=(0.4, 0.62), speed=0.4)
    elif sid == 4:
        img = dust_layer(img, local, 0.42, band=(0.5, 1.05), speed=2.6, rise=1.0)
    elif sid == 5:
        img = dust_layer(img, local, 0.3, band=(0.55, 1.05), speed=1.5, rise=0.7)
    elif sid == 6:
        img = mist_layer(img, local, 0.22, (0.45, 0.6, 0.85), band=(0.68, 1.05), speed=1.0)
        li = LIGHTNING.get(local, 0.0)
        if li:
            img = img + li * (0.42 * SKY * np.array((0.75, 0.88, 1.0), np.float32) + 0.07)
    elif sid == 10:
        img = mist_layer(img, local, 0.12, (0.5, 0.6, 0.8), band=(0.62, 0.85), speed=0.4)

    # particles
    if sid in PARTS:
        pr = PARTS[sid]
        if sid == 7:
            inten = 0.9 * smooth(local / 20)
            img = img + pr.render(local, inten, mix_blue=0.45)
        elif sid in (8, 9, 10):
            img = img + pr.render(local, 0.9 if sid != 10 else 0.6, gold=(1.0, 0.9, 0.75))
        elif sid == 6:
            img = img + pr.render(local, 0.35, gold=(0.55, 0.75, 1.0))
        else:
            img = img + pr.render(local, 0.55)

    bs, bt, btint = p["bloom"]
    img = bloom(img, bs, bt, btint, p.get("star", 0.0))
    return img, p

# ----------------------------------------------------------------------------- full frame with transitions
NAVY = np.array((0.012, 0.02, 0.05), np.float32)

def render_frame(f):
    scenes = scene_at(f)
    if len(scenes) == 1:
        img, p = scene_frame(scenes[0], f)
    else:   # cross-dissolve
        a_sc, b_sc = scenes
        a, p = scene_frame(a_sc, f)
        b, pb = scene_frame(b_sc, f)
        s0, s1 = b_sc["start"], a_sc["start"] + a_sc["length"]
        t = ease_in_out((f - s0 + 0.5) / (s1 - s0))
        img = a * (1 - t) + b * t
        mid = 1 - abs(2 * t - 1)
        if b_sc["id"] == 8:      # golden particle burst
            img = img + BURST.render(f - s0 + 30, 1.2 * mid, mix_blue=0.3)
            img = bloom(img, 0.35 * mid, 0.55, (1.0, 0.8, 0.5))
        elif b_sc["id"] == 9:
            img = bloom(img, 0.3 * mid, 0.55, (1.0, 0.85, 0.6))
        elif b_sc["id"] == 10:   # soft cosmic light
            glow = np.exp(-(((XN - 0.5) / 0.45) ** 2 + ((YN - 0.3) / 0.35) ** 2))[..., None]
            img = img + 0.22 * mid * glow * np.array((0.7, 0.82, 1.0), np.float32)
        p = pb if t > 0.5 else p

    # --- hard-cut transitions -------------------------------------------------
    c = TRANSITIONS["t1_light_sweep"]                 # diagonal golden light sweep
    if c - 12 <= f < c + 10:
        t = (f - (c - 12)) / 22.0
        pos = lerp(-0.4, 1.4, ease_in_out(t))
        d = (XN * 0.55 + YN * 0.45) - pos
        band = np.exp(-(d / 0.16) ** 2)[..., None]
        peak = math.exp(-((f - c + 0.5) / 3.2) ** 2)
        img = img + band * (0.55 + 0.4 * peak) * np.array((1.0, 0.82, 0.55), np.float32)
        img = img + peak * 0.42 * np.array((1.0, 0.86, 0.62), np.float32)
    c = TRANSITIONS["t2_drum_cut"]                    # exposure punch on the drum hit
    if c <= f < c + 6:
        img = img * (1 + 0.28 * (1 - (f - c) / 6) ** 2)
    c = TRANSITIONS["t3_dark_wipe"]                   # directional shadow wipe
    if c - 9 <= f < c + 9:
        if f < c:
            front = lerp(-0.25, 1.25, ease_in_out((f - (c - 9) + 1) / 9))
            dark = np.clip((front - XN) / 0.25, 0, 1)          # darkness grows from the left
        else:
            front = lerp(-0.25, 1.25, ease_in_out((f - c + 1) / 9))
            dark = np.clip((XN - (front - 0.25)) / 0.25, 0, 1)  # darkness leaves to the right
        dark = (dark * 0.9)[..., None]
        img = img * (1 - dark) + NAVY * dark
    c = TRANSITIONS["t4_dust"]                        # dust burst
    if c - 8 <= f < c + 10:
        a = smooth((f - (c - 8)) / 8) if f < c else 1 - smooth((f - c) / 10)
        a = 0.9 * a
        k = int(9 + 40 * a) | 1
        img = img * (1 - a * 0.6) + cv2.blur(img, (k, 3)) * (a * 0.6)
        off = int((f - c + 8) * 55) % W
        n = np.roll(DUST[:, off:off + W], int((f - c) * 18), axis=0)
        dmask = np.clip(n * 1.6 - 0.2, 0, 1)[..., None]
        col = np.array((0.74, 0.58, 0.4), np.float32) * (0.75 + 0.35 * dmask)
        img = img * (1 - a * dmask) + col * (a * dmask)
    c = TRANSITIONS["t5_midnight"]                    # dip through midnight blue
    if c - 7 <= f < c + 9:
        a = smooth((f - (c - 7) + 1) / 7) if f < c else 1 - smooth((f - c + 1) / 9)
        img = img * (1 - 0.8 * a) + np.array((0.025, 0.042, 0.1), np.float32) * (0.8 * a)
    c = TRANSITIONS["t6_flash"]                       # blue-white flash on the music hit
    if c - 6 <= f < c + 12:
        if f < c:
            a = 0.92 * ((f - (c - 6) + 1) / 6) ** 2
        else:
            a = 0.95 * math.exp(-(f - c) / 3.2)
        img = img * (1 - a) + np.array((0.86, 0.93, 1.0), np.float32) * a

    # finishing: vignette, grain, global fades
    img = img * VIGN[min(VIGN, key=lambda v: abs(v - p.get("vign", 0.4)))]
    img = grain(img, f, p.get("grain", 0.012))
    if f < 15:
        img = img * ease_in_out((f + 1) / 15)
    if f >= TOTAL_FRAMES - 18:
        img = img * ease_in_out((TOTAL_FRAMES - 1 - f) / 17)
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)

# ----------------------------------------------------------------------------- driver
def encode_range(out_dir, a, b):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"seg_{a:04d}.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "9", "-pix_fmt", "yuv444p", "-x264-params", "keyint=48", path], stdin=subprocess.PIPE)
    for f in range(a, b):
        enc.stdin.write(render_frame(f).tobytes())
        if (f - a) % 48 == 0:
            print(f"[{a}-{b}] frame {f}", flush=True)
    enc.stdin.close()
    enc.wait()
    return path

if __name__ == "__main__":
    out_dir = sys.argv[1]
    if "--still" in sys.argv:
        os.makedirs(out_dir, exist_ok=True)
        for s in sys.argv[sys.argv.index("--still") + 1:]:
            f = int(s)
            cv2.imwrite(os.path.join(out_dir, f"still_{f:04d}.png"), cv2.cvtColor(render_frame(f), cv2.COLOR_RGB2BGR))
            print("still", f, flush=True)
    else:
        a, b = int(sys.argv[2]), int(sys.argv[3])
        encode_range(out_dir, a, b)
