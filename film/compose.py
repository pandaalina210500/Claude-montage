#!/usr/bin/env python3
"""Stage 2: composite the graded 1080x1920 pieces into the final film.

Transitions (gold sweep, red-thread wipe, light leaks, navy nightfall, memory
flash, heart match), soft bloom, navy vignette, gold dust, animated title and
finale text. Frames are processed as float RGB in numpy/OpenCV and piped to
x264.

  compose.py PIECES TEXT OUT.mp4 [--range F0 F1] [--stills F,F,...]
"""
import argparse
import math
import os
import subprocess
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edl  # noqa: E402

W, H, FPS = edl.W, edl.H, edl.FPS
cv2.setNumThreads(2)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

GOLD = np.array([1.0, 0.80, 0.47], np.float32)
CREAM = np.array([1.0, 0.95, 0.86], np.float32)
CHAMPAGNE = np.array([1.0, 0.92, 0.79], np.float32)
NAVY = np.array([0.045, 0.065, 0.19], np.float32)
THREAD = np.array([0.80, 0.035, 0.09], np.float32)
THREAD_HI = np.array([1.0, 0.42, 0.40], np.float32)
RED_GLOW = np.array([1.0, 0.26, 0.24], np.float32)


# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return smooth((t - a) / (b - a))


def bump(u):
    return math.sin(math.pi * clamp(u))


def screen(base, layer):
    return base + layer - base * layer


def zoom(s, cx, cy):
    return np.array([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)], [0, 0, 1]], np.float64)


def warp(img, M):
    return cv2.warpAffine(img, M[:2].astype(np.float32), (W, H), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_REFLECT_101)


def draw_particles(xs, ys, rs, als, core_col=CREAM, halo_col=GOLD, halo=1.0):
    """Soft glittering dots: crisp core + soft halo, as an additive RGB layer."""
    layer = np.zeros((H, W), np.float32)
    S = 16
    for x, y, r, a in zip(xs, ys, rs, als):
        if a < 0.01 or x < -40 or x > W + 40 or y < -40 or y > H + 40:
            continue
        cv2.circle(layer, (int(x * S), int(y * S)), max(int(r * S), 10), float(min(a, 1.0)), -1,
                   cv2.LINE_AA, 4)
    core = cv2.GaussianBlur(layer, (0, 0), 0.8)
    small = cv2.resize(layer, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 2.2)
    hal = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR) * (3.0 * halo)
    out = core[..., None] * core_col + hal[..., None] * halo_col
    np.clip(out, 0, 1, out=out)
    return out


# ---------------------------------------------------------------- particles
class Dust:
    """Slow floating gold dust and a few big soft bokeh discs."""

    def __init__(self, seed, n, n_bokeh, y_range=(0, H)):
        r = np.random.default_rng(seed)
        self.x = r.uniform(0, W, n)
        self.y = r.uniform(*y_range, n)
        self.vx = r.uniform(-8, 8, n)
        self.vy = r.uniform(-34, -10, n)
        self.r = 0.8 + 2.6 * r.random(n) ** 3
        self.b = r.uniform(0.35, 1.0, n)
        self.ph = r.uniform(0, 2 * np.pi, n)
        self.fr = r.uniform(0.6, 2.2, n)
        self.sw = r.uniform(6, 22, n)
        self.bx = r.uniform(0, W, n_bokeh)
        self.by = r.uniform(*y_range, n_bokeh)
        self.br = r.uniform(14, 34, n_bokeh)
        self.bb = r.uniform(0.05, 0.13, n_bokeh)
        self.bvy = r.uniform(-14, -4, n_bokeh)
        self.bph = r.uniform(0, 2 * np.pi, n_bokeh)

    def layer(self, t, k):
        x = self.x + self.vx * t + self.sw * np.sin(self.ph + 0.7 * t)
        y = (self.y + self.vy * t) % H
        a = k * self.b * (0.45 + 0.55 * np.sin(self.ph + 2 * np.pi * self.fr * t) ** 2)
        L = draw_particles(x, y, self.r, a, halo=0.8)
        # bokeh discs, drawn soft at quarter res
        b = np.zeros((H // 4, W // 4), np.float32)
        S = 16
        by = (self.by + self.bvy * t) % H
        ba = k * self.bb * (0.6 + 0.4 * np.sin(self.bph + 0.9 * t))
        for x0, y0, r0, a0 in zip(self.bx, by, self.br, ba):
            cv2.circle(b, (int(x0 / 4 * S), int(y0 / 4 * S)), int(r0 / 4 * S), float(a0), -1, cv2.LINE_AA, 4)
        b = cv2.GaussianBlur(b, (0, 0), 1.1)
        b = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
        return np.clip(L + b[..., None] * GOLD, 0, 1)


# ---------------------------------------------------------------- transitions
class Dissolve:
    def __init__(self, n, seed):
        self.n = n

    def xforms(self, u):
        return None, None

    def apply(self, A, B, u, tt):
        a = smooth(u)
        return cv2.addWeighted(A, 1 - a, B, a, 0)


class GoldSweep(Dissolve):
    """A diagonal wave of golden glitter rises through the frame and leaves the next scene behind it."""

    def __init__(self, n, seed):
        super().__init__(n, seed)
        self.g = (1 - YY / H) * 0.78 + (XX / W) * 0.22
        r = np.random.default_rng(seed)
        m = 800
        self.px = r.uniform(-20, W + 20, m)
        self.py = r.uniform(-20, H + 20, m)
        self.pg = (1 - self.py / H) * 0.78 + (self.px / W) * 0.22
        self.pr = 0.9 + 3.6 * r.random(m) ** 3
        self.pb = r.uniform(0.55, 1.0, m)
        self.pvy = r.uniform(-90, -20, m)
        self.pvx = r.uniform(-20, 20, m)
        self.ph = r.uniform(0, 2 * np.pi, m)

    def apply(self, A, B, u, tt):
        e = -0.32 + 1.64 * smooth(u)
        m = np.clip((e - self.g) / 0.26 + 0.5, 0, 1)
        m = m * m * (3 - 2 * m)
        out = A + (B - A) * m[..., None]
        env = bump(u)
        band = np.exp(-((self.g - e) / 0.12) ** 2)
        out = screen(out, band[..., None] * (GOLD * (0.30 * env)))
        w = np.exp(-((self.pg - e) / 0.075) ** 2)
        a = self.pb * w * (0.5 + 0.5 * np.sin(self.ph + 18 * tt) ** 2) * (0.35 + 0.65 * env)
        L = draw_particles(self.px + self.pvx * tt, self.py + self.pvy * tt, self.pr, a)
        return screen(out, L)


class ThreadWipe(Dissolve):
    """A red yarn thread sweeps across the frame; the grown-up world is revealed behind it."""

    def __init__(self, n, seed):
        super().__init__(n, seed)
        self.tilt, self.amp, self.lam = -0.17, 30.0, 860.0
        r = np.random.default_rng(seed)
        m = 240
        self.su = np.sort(r.uniform(0.04, 0.96, m))
        self.sy = r.uniform(0, H, m)
        self.svx = r.uniform(-90, -10, m)
        self.svy = r.uniform(-50, 15, m)
        self.sr = 0.8 + 2.8 * r.random(m) ** 3
        self.sb = r.uniform(0.5, 1.0, m)
        self.sj = r.uniform(-10, 10, m)
        self.rows = np.arange(H, dtype=np.float32)

    def base(self, u):
        u = np.clip(u, 0, 1)
        return -400 + (W + 800) * (u * u * (3 - 2 * u))

    def xc(self, y, u):
        return self.base(u) + self.tilt * (y - H / 2) + self.amp * np.sin(2 * np.pi * y / self.lam + 5.0 * u)

    def apply(self, A, B, u, tt):
        y = self.rows
        xc = self.xc(y, u)[:, None]
        slope = self.tilt + self.amp * (2 * np.pi / self.lam) * np.cos(2 * np.pi * y / self.lam + 5.0 * u)
        inv = (1 / np.sqrt(1 + slope ** 2)).astype(np.float32)[:, None]
        perp = (XX - xc) * inv
        m = np.clip(-perp / 46 + 0.5, 0, 1)
        out = A + (B - A) * m[..., None]
        ad = np.abs(perp)
        # contact shadow, wide warm glow, red glow
        sh = np.exp(-((perp - 10) / 9) ** 2) * 0.32
        out *= (1 - sh)[..., None]
        out = screen(out, np.exp(-(ad / 95) ** 2)[..., None] * (GOLD * 0.17)
                     + np.exp(-(ad / 24) ** 2)[..., None] * (RED_GLOW * 0.55))
        # the yarn itself: rounded body, plied twist, soft specular
        rad = 7.0
        body = np.clip(rad + 0.8 - ad, 0, 1)
        nn = np.clip(ad / rad, 0, 1)
        shade = np.sqrt(1 - nn * nn)
        twist = 0.5 + 0.5 * np.sin((YY + perp * 1.9) * (2 * np.pi / 11.0))
        lum = (0.50 + 0.50 * shade) * (0.74 + 0.26 * twist)
        col = THREAD * lum[..., None] + THREAD_HI * (shade ** 8 * twist * 0.45)[..., None]
        b3 = body[..., None]
        out = out * (1 - b3) + col * b3
        # gold sparkles shed by the thread as it passes
        age = tt - self.su * self.n / FPS
        live = (age >= 0) & (age < 0.55)
        if live.any():
            i = np.where(live)[0]
            x0 = self.xc(self.sy[i], self.su[i]) + self.sj[i]
            xs = x0 + self.svx[i] * age[i]
            ys = self.sy[i] + self.svy[i] * age[i]
            a = self.sb[i] * (1 - age[i] / 0.55) ** 1.4
            out = screen(out, draw_particles(xs, ys, self.sr[i], a))
        return out


class Leak(Dissolve):
    """Soft light leak: coloured light blooms across the cut."""

    STYLES = {
        # blobs: (start xy, end xy, sigma xy, colour, weight)   all in frame units
        "leak": ([((1.15, 0.15), (0.62, 0.42), (0.42, 0.30), (1.0, 0.60, 0.30), 1.0),
                  ((0.95, 0.85), (0.70, 0.62), (0.35, 0.25), (1.0, 0.84, 0.58), 0.5)], 0.55),
        "leak_rose": ([((-0.15, 0.25), (0.55, 0.48), (0.50, 0.34), (1.0, 0.55, 0.62), 1.0),
                       ((1.15, 0.75), (0.55, 0.42), (0.40, 0.30), (1.0, 0.82, 0.56), 0.6)], 0.72),
        "leak_sun": ([((0.80, -0.18), (0.45, 0.22), (0.62, 0.38), (1.0, 0.84, 0.50), 1.0),
                      ((0.20, 1.10), (0.40, 0.75), (0.40, 0.30), (1.0, 0.66, 0.36), 0.45)], 0.72),
    }

    def __init__(self, n, seed, style):
        super().__init__(n, seed)
        self.blobs, self.k = self.STYLES[style]
        h, w = 192, 108
        self.sy, self.sx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.sx /= w
        self.sy /= h

    def apply(self, A, B, u, tt):
        out = Dissolve.apply(self, A, B, u, tt)
        env = bump(u) ** 0.8 * self.k
        s = smooth(u)
        lay = np.zeros(self.sx.shape + (3,), np.float32)
        for (x0, y0), (x1, y1), (gx, gy), col, wgt in self.blobs:
            cx, cy = x0 + (x1 - x0) * s, y0 + (y1 - y0) * s
            g = np.exp(-(((self.sx - cx) / gx) ** 2 + ((self.sy - cy) * (H / W) / gy) ** 2) * 0.5 * 4)
            lay += g[..., None] * (np.array(col, np.float32) * wgt)
        lay = cv2.resize(lay, (W, H), interpolation=cv2.INTER_CUBIC)
        return screen(out, np.clip(lay * env, 0, 1))


class NavyDip(Dissolve):
    """Sunset falls into a starry night."""

    def __init__(self, n, seed):
        super().__init__(n, seed)
        r = np.random.default_rng(seed)
        m = 300
        self.x = r.uniform(0, W, m)
        self.y = r.uniform(0, H * 0.8, m)
        self.r = 0.6 + 2.4 * r.random(m) ** 4
        self.b = r.uniform(0.3, 1.0, m)
        self.ph = r.uniform(0, 2 * np.pi, m)
        self.fr = r.uniform(1.5, 5, m)

    def apply(self, A, B, u, tt):
        a = smooth((u - 0.12) / 0.76)
        out = cv2.addWeighted(A, 1 - a, B, a, 0)
        env = bump(u)
        k = 0.40 * env
        out = out * (1 - k) + NAVY * k
        al = env * self.b * (0.4 + 0.6 * np.sin(self.ph + 2 * np.pi * self.fr * tt) ** 2)
        return screen(out, draw_particles(self.x, self.y - 25 * tt, self.r, al, halo=0.7))


class MemoryFlash(Dissolve):
    """Wedding -> old age: the camera rushes forward into a champagne flash of memory."""

    def __init__(self, n, seed):
        super().__init__(n, seed)
        r = np.random.default_rng(seed)
        m = 380
        self.x = r.uniform(0, W, m)
        self.y = r.uniform(H * 0.15, H * 1.2, m)
        self.vy = r.uniform(-340, -120, m)
        self.vx = r.uniform(-25, 25, m)
        self.r = 0.8 + 4.2 * r.random(m) ** 3
        self.b = r.uniform(0.4, 1.0, m)
        self.ph = r.uniform(0, 2 * np.pi, m)

    def xforms(self, u):
        sa = 1 + 0.08 * smooth(u / 0.6)
        sb = 1.06 - 0.06 * smooth((u - 0.4) / 0.6)
        return zoom(sa, W / 2, H * 0.45), zoom(sb, W / 2, H * 0.45)

    def apply(self, A, B, u, tt):
        a = smooth((u - 0.33) / 0.34)
        out = cv2.addWeighted(A, 1 - a, B, a, 0)
        fl = math.exp(-((u - 0.5) / 0.17) ** 2)
        out = screen(out, CHAMPAGNE * (0.45 * fl))
        out = out * (1 - 0.30 * fl) + CHAMPAGNE * (0.30 * fl)
        env = bump(u)
        al = env * self.b * (0.5 + 0.5 * np.sin(self.ph + 14 * tt) ** 2)
        return screen(out, draw_particles(self.x + self.vx * tt, self.y + self.vy * tt, self.r, al))


class HeartMatch(Dissolve):
    """The old couple's thread heart becomes the knitted heart of the finale; sparkles trace it."""

    def __init__(self, n, seed, ca, cb, kx, ky):
        super().__init__(n, seed)
        self.ca, self.cb = ca, cb
        r = np.random.default_rng(seed)
        m = 260
        t = np.sort(r.uniform(0, 2 * np.pi, m))
        hx = 16 * np.sin(t) ** 3
        hy = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        self.x = cb[0] + kx * hx + r.normal(0, 7, m)
        self.y = cb[1] + ky * hy + r.normal(0, 7, m)
        nx, ny = self.x - cb[0], self.y - cb[1]
        nl = np.sqrt(nx ** 2 + ny ** 2) + 1e-3
        sp = r.uniform(10, 70, m)
        self.vx, self.vy = nx / nl * sp, ny / nl * sp - 20
        self.order = np.abs(((t + np.pi) % (2 * np.pi)) - np.pi) / np.pi  # 0 at the top cleft -> 1 at the tip
        self.r = 0.8 + 3.0 * r.random(m) ** 3
        self.b = r.uniform(0.5, 1.0, m)
        self.ph = r.uniform(0, 2 * np.pi, m)
        self.glow = np.exp(-(((XX - cb[0]) / 380) ** 2 + ((YY - cb[1] - 45) / 340) ** 2))[..., None]

    def xforms(self, u):
        return zoom(1 + 0.035 * smooth(u), *self.ca), None

    def apply(self, A, B, u, tt):
        out = Dissolve.apply(self, A, B, u, tt)
        env = bump(u)
        out = screen(out, self.glow * (np.array([1.0, 0.42, 0.32], np.float32) * (0.30 * env)))
        vis = np.clip((u * 1.5 - self.order) / 0.15, 0, 1)
        al = vis * self.b * (0.45 + 0.55 * np.sin(self.ph + 16 * tt) ** 2) * (0.4 + 0.6 * env)
        return screen(out, draw_particles(self.x + self.vx * tt, self.y + self.vy * tt, self.r, al))


# ---------------------------------------------------------------- text
class Text:
    def __init__(self, path, pad=40):
        im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        im = im[..., [2, 1, 0, 3]].astype(np.float32) / 255
        ys, xs = np.where(im[..., 3] > 0.003)
        self.y0, self.y1 = max(ys.min() - pad, 0), min(ys.max() + pad + 1, H)
        self.x0, self.x1 = max(xs.min() - pad, 0), min(xs.max() + pad + 1, W)
        c = im[self.y0:self.y1, self.x0:self.x1]
        self.a = c[..., 3:4].copy()
        self.pm = c[..., :3] * self.a
        self.gy, self.gx = np.mgrid[self.y0:self.y1, self.x0:self.x1].astype(np.float32)

    def draw(self, out, op, dy=0.0, blur=0.0, shimmer=None, reveal=None):
        if op <= 0.003:
            return
        pm, a = self.pm, self.a
        if shimmer is not None:
            s = np.exp(-(((self.gx + 0.55 * self.gy) - shimmer) / 55) ** 2)[..., None] * 0.6
            pm = pm + (a * CREAM - pm) * s
        if reveal is not None:
            r = np.clip((reveal - np.abs(self.gx - W / 2)) / 26 + 0.5, 0, 1)[..., None]
            pm, a = pm * r, a * r
        if blur > 0.25:
            pm = cv2.GaussianBlur(pm, (0, 0), blur)
            a = cv2.GaussianBlur(a, (0, 0), blur)[..., None]
        if abs(dy) > 0.01:
            M = np.float32([[1, 0, 0], [0, 1, dy]])
            pm = cv2.warpAffine(pm, M, (pm.shape[1], pm.shape[0]), flags=cv2.INTER_LINEAR)
            a = cv2.warpAffine(a, M, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR)[..., None]
        reg = out[self.y0:self.y1, self.x0:self.x1]
        reg *= (1 - a * op)
        reg += pm * op


# ---------------------------------------------------------------- timeline
def nb_frames(path):
    return int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                                        "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", path]))


class Reader:
    def __init__(self, path, first):
        vf = (f"trim=start_frame={first},setpts=PTS-STARTPTS," if first else "") + \
            "scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=rgb24"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-"],
                                  stdout=subprocess.PIPE, bufsize=W * H * 3)
        self.idx, self.last = first, None

    def get(self, k):
        while self.idx <= k:
            buf = self.p.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break
            self.last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            self.idx += 1
        return self.last

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()


KINDS = {"dissolve": Dissolve, "gold": GoldSweep, "thread": ThreadWipe, "navy": NavyDip, "memory": MemoryFlash}


class Film:
    def __init__(self, pieces, text):
        self.ids = [p[0] for p in edl.PIECES]
        self.path = {i: os.path.join(pieces, i + ".mp4") for i in self.ids}
        self.n = {i: nb_frames(self.path[i]) for i in self.ids}
        self.start, self.trans = {}, {}
        t = 0
        for k, pid in enumerate(self.ids):
            self.start[pid] = t
            if k + 1 < len(self.ids):
                nxt = self.ids[k + 1]
                kind, sec = edl.TRANSITIONS[(pid, nxt)]
                ov = round(sec * FPS)
                t += self.n[pid] - ov
                seed = 1000 + k
                if kind.startswith("leak"):
                    obj = Leak(ov, seed, kind)
                elif kind == "heart":
                    obj = HeartMatch(ov, seed, ca=HEART_A, cb=HEART_B, kx=HEART_K[0], ky=HEART_K[1])
                else:
                    obj = KINDS[kind](ov, seed)
                self.trans[(pid, nxt)] = (t, ov, obj)
        self.total = self.start[self.ids[-1]] + self.n[self.ids[-1]]
        self.end0 = self.start["p11"]
        T = lambda name: Text(os.path.join(text, name + ".png"))
        self.title, self.orn = T("title"), T("title_orn")
        self.ea, self.eb, self.ediv, self.ec = T("end_a"), T("end_b"), T("end_div"), T("end_c")
        self.dust_title = Dust(7, 70, 10)
        # soft navy scrim behind the title so it reads over a bright, busy background
        self.scrim_y = (140, 640)
        sy = YY[140:640] - 378
        self.scrim = np.exp(-(np.abs((XX[140:640] - W / 2) / 600) ** 2.4 + np.abs(sy / 160) ** 2.4))[..., None]
        self.dust_end = Dust(11, 110, 14)
        r = np.sqrt(((XX - W / 2) / (W / 2)) ** 2 + ((YY - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        v = np.clip((r - 0.42) / (1.0 - 0.42), 0, 1)
        self.vig = (0.24 * v * v * (3 - 2 * v))[..., None].astype(np.float32)
        rng = np.random.default_rng(5)
        self.noise = [rng.uniform(-0.6, 0.6, (H, W, 1)).astype(np.float32) for _ in range(6)]

    def active(self, f):
        return [i for i in self.ids if self.start[i] <= f < self.start[i] + self.n[i]]

    def piece_matrix(self, pid, k):
        if pid == "p01":
            return zoom(1 + 0.03 * smooth(k / (self.n[pid] - 1)), W / 2, H / 2)
        if pid == "p11":
            return zoom(END_ZOOM, W / 2, H)
        return None

    def frame(self, f, readers):
        act = self.active(f)
        tr = None
        if len(act) == 2:
            a, b = act
            s, ov, obj = self.trans[(a, b)]
            u, tt = (f - s + 0.5) / ov, (f - s) / FPS
            tr = (obj, u, tt)
            extra = dict(zip(act, obj.xforms(u)))
        else:
            extra = {}
        imgs = []
        for pid in act:
            k = f - self.start[pid]
            img = readers[pid].get(k)
            M = self.piece_matrix(pid, k)
            E = extra.get(pid)
            if E is not None:
                M = E if M is None else E @ M
            if M is not None:
                img = warp(img, M)
            imgs.append(img.astype(np.float32) * (1 / 255))
        out = imgs[0] if tr is None else tr[0].apply(imgs[0], imgs[1], tr[1], tr[2])
        out = self.finish(out, f)
        out *= 255
        out += self.noise[f % len(self.noise)]
        np.clip(out, 0, 255, out=out)
        return out.astype(np.uint8)

    def bloom(self, img, k):
        small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        lum = small.max(axis=2, keepdims=True)
        hl = small * np.clip((lum - 0.58) / 0.42, 0, 1) ** 2
        b = cv2.GaussianBlur(hl, (0, 0), 4) * 0.55 + cv2.GaussianBlur(hl, (0, 0), 14) * 0.45
        b = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
        return screen(img, b * k)

    def finish(self, out, f):
        t = f / FPS
        out = np.clip(out, 0, 1)
        out = self.bloom(out, 0.24)
        out = out * (1 - self.vig) + NAVY * (self.vig * 0.45)
        # ---- opening: gold dust + title
        if t < 5.6:
            k = 0.75 * (1 - ramp(t, 4.2, 5.6))
            out = screen(out, self.dust_title.layer(t, k))
            op = ramp(t, 0.35, 1.45) * (1 - ramp(t, 3.9, 4.8))
            if op > 0:
                k = 0.55 * op
                reg = out[140:640]
                reg *= (1 - self.scrim * k)
                reg += self.scrim * (NAVY * (k * 0.6))
                rise = 18 * (1 - smooth((t - 0.35) / 1.3)) - 10 * ramp(t, 3.9, 4.8)
                blur = 7 * (1 - smooth((t - 0.35) / 1.1)) + 3 * ramp(t, 3.9, 4.8)
                sh = None
                if 1.6 < t < 2.9:
                    p = (t - 1.6) / 1.3
                    sh = (self.title.x0 + 0.55 * self.title.y0 - 150) + p * (self.title.x1 - self.title.x0 + 330)
                self.title.draw(out, op, dy=rise, blur=blur, shimmer=sh)
                rev = 270 * smooth((t - 0.9) / 1.2)
                self.orn.draw(out, op * ramp(t, 0.9, 1.3), reveal=rev, blur=2 * ramp(t, 3.9, 4.8))
        # ---- finale text over the heart
        if f >= self.end0:
            tau = (f - self.end0) / FPS
            out = screen(out, self.dust_end.layer(tau, 0.55 * ramp(tau, 0.3, 1.8)))

            def show(layer, t0, dur=0.9, **kw):
                p = (tau - t0) / dur
                if p > 0:
                    layer.draw(out, smooth(p), dy=14 * (1 - smooth(p)), blur=5 * (1 - smooth(p)), **kw)

            sh = None
            if 3.6 < tau < 4.9:
                p = (tau - 3.6) / 1.3
                sh = (self.ea.x0 + 0.55 * self.ea.y0 - 150) + p * (self.ea.x1 - self.ea.x0 + 330)
            show(self.ea, 0.9, 1.0, shimmer=sh)
            show(self.eb, 1.8, 1.0)
            p = (tau - 2.5) / 0.9
            if p > 0:
                self.ediv.draw(out, smooth(p * 1.5), reveal=135 * smooth(p))
            show(self.ec, 2.8, 1.0)
            fade = ramp(f, self.total - 1 - 0.6 * FPS, self.total - 1)
            if fade > 0:
                out *= (1 - fade)
        return out


# heart geometry (measured on the frames; see measure step)
HEART_A = (554.0, 758.0)      # centre of the mittens' heart at the end of p10
HEART_B = (555.0, 743.0)      # origin of the parametric heart fitted to p11's heart (after END_ZOOM)
HEART_K = (19.5, 17.2)        # x/y scale of the parametric heart (16 sin^3 t ...) to fit p11's heart
END_ZOOM = 1.10               # bottom-anchored push on the end card, keeps the heart clear of the text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pieces")
    ap.add_argument("text")
    ap.add_argument("out")
    ap.add_argument("--range", nargs=2, type=int)
    ap.add_argument("--stills", type=str)
    a = ap.parse_args()
    film = Film(a.pieces, a.text)
    print(f"total frames {film.total} = {film.total / FPS:.2f}s; p11 starts {film.end0}", flush=True)

    if a.stills:
        os.makedirs(a.out, exist_ok=True)
        for f in [int(x) for x in a.stills.split(",")]:
            rd = {pid: Reader(film.path[pid], f - film.start[pid]) for pid in film.active(f)}
            img = film.frame(f, rd)
            cv2.imwrite(os.path.join(a.out, f"f{f:05d}.png"), img[..., ::-1])
            for r in rd.values():
                r.close()
        return

    f0, f1 = a.range if a.range else (0, film.total)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p",
         "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-level:v", "4.2",
         "-x264-params", "keyint=60:min-keyint=15", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-color_range", "tv", "-an", a.out], stdin=subprocess.PIPE)
    readers = {}
    t0 = time.time()
    for f in range(f0, f1):
        act = film.active(f)
        for pid in act:
            if pid not in readers:
                readers[pid] = Reader(film.path[pid], f - film.start[pid])
        for pid in [p for p in readers if p not in act]:
            readers.pop(pid).close()
        enc.stdin.write(film.frame(f, readers).tobytes())
        if (f - f0) % 60 == 0:
            el = time.time() - t0
            print(f"frame {f} ({f - f0 + 1}/{f1 - f0}) {el:.0f}s", flush=True)
    for r in readers.values():
        r.close()
    enc.stdin.close()
    enc.wait()
    print(f"done {f1 - f0} frames in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
