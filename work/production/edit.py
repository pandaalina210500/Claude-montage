# -*- coding: utf-8 -*-
"""ALINA AI CREATOR — montage engine.

Builds the whole video as a pure function frame(t) from plan.py:
  * timeline laid out on the real (or estimated) voice-over timing,
  * AI clips (work/clips/Cxx.mp4) or, for the animatic, the approved start
    stills with a camera move and an "АНИМАТИК" marker,
  * real portfolio works (portals, holo cards, montage), motivated transitions,
  * stage chips, prompt chips, script card, waveform, timeline graphic, end card,
  * unified grade, vignette, grain.
Writes build/timeline.json (for the audio mix + subtitles) and the picture
master (no audio, no subtitles).
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
from multiprocessing import Process

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402
import gfx  # noqa: E402
from gfx import W, H  # noqa: E402

FPS = 30
ROOT = gfx.ROOT
CLIPS = os.path.join(ROOT, "clips")
BUILD = os.path.join(ROOT, "build")
AUDIO = os.path.join(ROOT, "audio")
KEYS = os.path.join(ROOT, "src", "keyframes")
CLIP = {c["id"]: c for c in plan.CLIPS}
VO = plan.load_vo_lines(os.path.join(ROOT, "script", "vo_lines_kk.txt"))


# ----------------------------------------------------------------- helpers
def clamp01(p):
    return 0.0 if p < 0 else 1.0 if p > 1 else p


def ease(p):
    p = clamp01(p)
    return p * p * (3 - 2 * p)


def ease_out(p):
    p = clamp01(p)
    return 1 - (1 - p) ** 3


def ease_in(p):
    p = clamp01(p)
    return p ** 3


def np_rgb(img):
    return np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0


def np_rgba(img):
    return np.asarray(img.convert("RGBA"), dtype=np.float32) / 255.0


def blit(frame, rgba, x, y, alpha=1.0):
    h, w = rgba.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    sub = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = sub[..., 3:4] * alpha
    region = frame[y0:y1, x0:x1]
    region *= (1 - a)
    region += sub[..., :3] * a


def add_light(frame, rgb, x, y, k=1.0):
    h, w = rgb.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    frame[y0:y1, x0:x1] += rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k


def screen(frame, light):
    np.multiply(1 - frame, 1 - np.clip(light, 0, 1), out=light)
    frame[:] = 1 - light


def resize_np(arr, w, h):
    img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
    return np_rgb(img.resize((w, h), Image.BILINEAR))


def zoom_np(arr, z, cx=0.5, cy=0.5):
    """Zoom a full frame by z (>1 in, <1 out) around (cx, cy)."""
    img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
    vw, vh = W / z, H / z
    x0 = cx * W - vw * cx
    y0 = cy * H - vh * cy
    return np_rgb(img.transform((W, H), Image.EXTENT, (x0, y0, x0 + vw, y0 + vh), Image.BILINEAR))


def probe_fps(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=r_frame_rate", "-of", "csv=p=0", path],
                             capture_output=True, text=True).stdout.strip()
        n, d = out.split("/")
        return float(n) / float(d)
    except Exception:
        return float(FPS)


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def start_image(key):
    """Approved start frame of a clip (keyframe K1 falls back to M03 until generated)."""
    if key.startswith("K"):
        p = os.path.join(KEYS, key + ".png")
        if os.path.exists(p):
            return Image.open(p).convert("RGB"), False
        return gfx.src("M03"), True
    return gfx.src(key), False


def font(weight="SemiBold", size=40, display=True):
    return gfx.font(weight, size, display)


# ----------------------------------------------------------------- readers
class VideoReader:
    def __init__(self, path, offset=0.0):
        self.path, self.offset = path, offset
        self.proc, self.idx, self.cache = None, -1, {}
        # decode at the clip's native rate (AI clips come at 24 fps) and blend
        # neighbouring frames by time instead of duplicating frames to 30 fps
        self.fps = probe_fps(path)

    def _start(self, k):
        self.close()
        t0 = self.offset + k / self.fps
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},"
              "unsharp=5:5:0.45:3:3:0.0")
        cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{t0:.4f}", "-i", self.path, "-vf", vf,
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=W * H * 3 * 2)
        self.idx, self.cache = k - 1, {}

    def _frame(self, k):
        if self.proc is None or k < self.idx - 2 or k > self.idx + 90:
            self._start(k)
        while self.idx < k:
            buf = self.proc.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break
            self.idx += 1
            self.cache[self.idx] = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            self.cache.pop(self.idx - 4, None)
        if k in self.cache:
            return self.cache[k]
        return self.cache[max(self.cache)] if self.cache else np.zeros((H, W, 3), np.uint8)

    def get(self, ts):
        x = max(0.0, ts) * self.fps + 1e-6
        k = int(math.floor(x))
        fr = x - k
        a = self._frame(k).astype(np.float32)
        if fr > 0.08:
            b = self._frame(k + 1).astype(np.float32)
            a = a * (1 - fr) + b * fr
        return a / 255.0

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc = None


class StillMotion:
    """Ken-Burns style camera on a still (cover) or a contained card on a blurred fill."""

    def __init__(self, img, dur, z=(1.0, 1.08), c0=(0.5, 0.5), c1=(0.5, 0.5), contain=False, focus=(0.5, 0.5),
                 curve=ease, fill_dark=0.42):
        self.dur, self.z, self.c0, self.c1, self.contain, self.curve = max(dur, 1e-3), z, c0, c1, contain, curve
        if contain:
            bg = gfx.cover_fit(img, W // 4, H // 4).filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
            self.bg = ImageEnhance.Brightness(bg).enhance(fill_dark)
            self.fg = gfx.contain_fit(img, int(W * 0.94), int(H * 0.80))
            sh = Image.new("L", (self.fg.size[0] + 120, self.fg.size[1] + 120), 0)
            ImageDraw.Draw(sh).rounded_rectangle((60, 60, 60 + self.fg.size[0], 60 + self.fg.size[1]), 24, fill=200)
            self.shadow = sh.filter(ImageFilter.GaussianBlur(28))
            self.fgmask = gfx.rounded_mask(self.fg.size, 22)
        else:
            s = max(z) * 1.0
            self.S = s
            self.big = gfx.cover_fit(img, int(W * s), int(H * s), focus)

    def get(self, tl):
        p = self.curve(tl / self.dur)
        z = self.z[0] + (self.z[1] - self.z[0]) * p
        cx = self.c0[0] + (self.c1[0] - self.c0[0]) * p
        cy = self.c0[1] + (self.c1[1] - self.c0[1]) * p
        if self.contain:
            out = self.bg.copy()
            fw, fh = int(self.fg.size[0] * z / self.z[1] * 0.985), int(self.fg.size[1] * z / self.z[1] * 0.985)
            x = int(W / 2 - fw / 2 + (cx - 0.5) * 40)
            y = int(H * 0.47 - fh / 2 + (cy - 0.5) * 40)
            shadow = self.shadow.resize((fw + 120, fh + 120), Image.BILINEAR)
            out.paste(Image.new("RGB", shadow.size, (8, 4, 14)), (x - 60, y - 40), shadow)
            out.paste(self.fg.resize((fw, fh), Image.BILINEAR), (x, y), self.fgmask.resize((fw, fh), Image.BILINEAR))
            return np_rgb(out)
        bw, bh = self.big.size
        vw, vh = bw / z, bh / z
        x0 = (bw - vw) * cx
        y0 = (bh - vh) * cy
        return np_rgb(self.big.transform((W, H), Image.EXTENT, (x0, y0, x0 + vw, y0 + vh), Image.BILINEAR))


def camera_for(text):
    """Camera move used for the animatic stand-in, parsed from the clip's camera note."""
    t = text.lower()
    if "pull-back" in t:
        return dict(z=(1.12, 1.0))
    if "orbit right" in t or "dolly right" in t or "left → right" in t:
        return dict(z=(1.08, 1.1), c0=(0.25, 0.5), c1=(0.75, 0.5))
    if "tilt down" in t:
        return dict(z=(1.1, 1.12), c0=(0.5, 0.2), c1=(0.5, 0.8))
    if "reveal up" in t:
        return dict(z=(1.06, 1.1), c0=(0.5, 0.75), c1=(0.5, 0.35))
    if "toward hand" in t:
        return dict(z=(1.0, 1.12), c0=(0.5, 0.5), c1=(0.5, 0.62))
    return dict(z=(1.0, 1.1))


# ---------------------------------------------------------------- segments
class Seg:
    placeholder = False
    note = ""

    def __init__(self, name):
        self.name = name
        self.start = self.end = 0.0
        self.trans = ("cut", 0.0)  # transition INTO this segment
        self.opened = False

    @property
    def span(self):
        return self.end - self.start

    def open(self):
        pass

    def close(self):
        pass

    def get(self, tl):
        raise NotImplementedError


class ClipSeg(Seg):
    def __init__(self, cid, offset=0.0, until=None):
        super().__init__(cid)
        self.cid, self.offset, self.until = cid, offset, until
        self.path = os.path.join(CLIPS, cid + ".mp4")
        self.real = os.path.exists(self.path)
        self.natural = probe_duration(self.path) if self.real else float(CLIP[cid]["dur"])
        self.placeholder = not self.real
        self.note = f"{cid} · сцена {CLIP[cid]['scene'][1:]}"

    def open(self):
        end = min(self.natural, self.until) if self.until else self.natural
        avail = max(0.5, end - self.offset - 0.05)
        self.speed = max(0.68, min(1.0, avail / max(self.span, 1e-3)))
        if self.real:
            self.reader = VideoReader(self.path, self.offset)
        else:
            img, _ = start_image(CLIP[self.cid]["start"])
            cam = camera_for(CLIP[self.cid]["camera"])
            # stand-in camera covers the whole clip; this segment shows part of it
            self.still = StillMotion(img, self.natural, **cam)

    def get(self, tl):
        ts = tl * self.speed
        if self.real:
            return self.reader.get(ts)
        return self.still.get(self.offset + ts)

    def close(self):
        if self.real and hasattr(self, "reader"):
            self.reader.close()


class StillSeg(Seg):
    def __init__(self, key, contain=False, z=(1.0, 1.1), c0=(0.5, 0.5), c1=(0.5, 0.5), focus=(0.5, 0.5), img=None,
                 curve=ease):
        super().__init__(key)
        self.key, self.kw = key, dict(contain=contain, z=z, c0=c0, c1=c1, focus=focus, curve=curve)
        self.img = img

    def open(self):
        img = self.img if self.img is not None else gfx.src(self.key)
        self.m = StillMotion(img, self.span, **self.kw)

    def get(self, tl):
        return self.m.get(tl)


def blurred_bg(key, dark=0.5, blur=14, img=None):
    img = img if img is not None else gfx.src(key)
    bg = gfx.cover_fit(img, W // 3, H // 3).filter(ImageFilter.GaussianBlur(blur)).resize((int(W * 1.12), int(H * 1.12)),
                                                                                            Image.BILINEAR)
    return ImageEnhance.Brightness(bg).enhance(dark)


class BgMixin:
    def bg_frame(self, tl, drift=0.06):
        p = tl / max(self.span, 1e-3)
        z = 1.0 + drift * p
        bw, bh = self.bg.size
        vw, vh = bw / z / 1.0, bh / z / 1.0
        x0, y0 = (bw - vw) / 2, (bh - vh) / 2
        return np_rgb(self.bg.transform((W, H), Image.EXTENT, (x0, y0, x0 + vw, y0 + vh), Image.BILINEAR))


def portal_ring(d, glow=34):
    pad = glow * 3
    size = d + pad * 2
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ring = Image.new("L", (size, size), 0)
    ImageDraw.Draw(ring).ellipse((pad, pad, pad + d, pad + d), outline=255, width=16)
    pg = ring.filter(ImageFilter.GaussianBlur(glow * 1.7))
    pl = Image.new("RGBA", (size, size), (170, 90, 255, 0))
    pl.putalpha(pg.point(lambda v: min(255, int(v * 1.7))))
    out.alpha_composite(pl)
    gg = ring.filter(ImageFilter.GaussianBlur(glow * 0.55))
    gl = Image.new("RGBA", (size, size), (255, 172, 70, 0))
    gl.putalpha(gg.point(lambda v: min(255, v * 3)))
    out.alpha_composite(gl)
    dr = ImageDraw.Draw(out)
    dr.ellipse((pad, pad, pad + d, pad + d), outline=(255, 214, 140, 255), width=6)
    dr.ellipse((pad + 9, pad + 9, pad + d - 9, pad + d - 9), outline=(255, 240, 210, 110), width=2)
    inner = Image.new("L", (size, size), 0)
    ImageDraw.Draw(inner).ellipse((pad, pad, pad + d, pad + d), outline=255, width=max(8, d // 18))
    inner = inner.filter(ImageFilter.GaussianBlur(d / 16))
    cm = Image.new("L", (size, size), 0)
    ImageDraw.Draw(cm).ellipse((pad, pad, pad + d, pad + d), fill=255)
    from PIL import ImageChops
    il = Image.new("RGBA", (size, size), (255, 222, 165, 0))
    il.putalpha(ImageChops.multiply(inner, cm).point(lambda v: int(v * 0.8)))
    out.alpha_composite(il)
    return np_rgba(out), pad


class PortalSeg(Seg, BgMixin):
    """Works inside a glowing portal floating in Alina's studio (blurred)."""

    def __init__(self, bg_key, works, d=860, cy=0.43):
        super().__init__("portal:" + "+".join(works))
        self.bg_key, self.works, self.d, self.cy = bg_key, works, d, cy

    def open(self):
        self.bg = blurred_bg(self.bg_key, 0.42)
        self.ring, self.pad = portal_ring(self.d)
        yy, xx = np.mgrid[0:self.d, 0:self.d]
        r = np.sqrt((xx - self.d / 2) ** 2 + (yy - self.d / 2) ** 2)
        self.mask = np.clip((self.d / 2 - r) / 2.0, 0, 1)[..., None].astype(np.float32)
        self.contents = [gfx.cover_fit(gfx.src(k), int(self.d * 1.18), int(self.d * 1.18), (0.5, 0.42)) for k in self.works]

    def get(self, tl):
        f = self.bg_frame(tl)
        n = len(self.works)
        seg_len = self.span / n
        i = min(n - 1, int(tl / seg_len))
        lt = tl - i * seg_len
        z = 1.0 + 0.16 * (lt / seg_len)
        big = self.contents[i]
        bw = big.size[0]
        vw = bw / (1.0 + (1.18 - 1.0) * 0) / (z * 1.0)
        vw = min(bw, self.d * 1.18 / z)
        x0 = (bw - vw) / 2
        c = np_rgb(big.transform((self.d, self.d), Image.EXTENT, (x0, x0, x0 + vw, x0 + vw), Image.BILINEAR))
        # switch flare between works
        if i > 0 and lt < 0.35:
            c = c + (1 - lt / 0.35) * 0.8
        if i < n - 1 and seg_len - lt < 0.2:
            c = c + (1 - (seg_len - lt) / 0.2) * 0.8
        x = W // 2 - self.d // 2
        y = int(H * self.cy - self.d / 2)
        rgba = np.concatenate([np.clip(c, 0, 1), self.mask], axis=2)
        appear = ease_out(tl / 0.45)
        blit(f, rgba, x, y, appear)
        blit(f, self.ring, x - self.pad, y - self.pad, appear)
        return f


class HoloCardSeg(Seg, BgMixin):
    def __init__(self, bg_key, work_key, size=(980, 560), cy=0.42, fit="contain"):
        super().__init__("holo:" + work_key)
        self.bg_key, self.work_key, self.size, self.cy, self.fit = bg_key, work_key, size, cy, fit

    def open(self):
        self.bg = blurred_bg(self.bg_key, 0.45)
        card = gfx.glow_card(gfx.src(self.work_key), self.size, radius=26, fit=self.fit, glow=30)
        self.card = np_rgba(card)

    def get(self, tl):
        f = self.bg_frame(tl)
        p = ease_out(tl / 0.5)
        h, w = self.card.shape[:2]
        drift = math.sin(tl * 1.3) * 6
        blit(f, self.card, W / 2 - w / 2, H * self.cy - h / 2 + (1 - p) * 60 + drift, p)
        return f


class GridSeg(Seg, BgMixin):
    """The real 0–8 s frame sheet of Alina's animation, with a moving playhead."""

    def __init__(self, bg_key="M04"):
        super().__init__("grid:W01")
        self.bg_key = bg_key

    def open(self):
        self.bg = blurred_bg(self.bg_key, 0.38)
        sheet = gfx.src("W01")
        cw = 500
        ch = int(sheet.size[1] * cw / sheet.size[0])
        self.s = cw / sheet.size[0]
        card = gfx.glow_card(sheet, (cw, ch), radius=22, fit="cover", glow=26)
        self.card = np_rgba(card)
        self.pad = 52
        self.cells = [(c, r) for r in (25, 475, 925) for c in (0, 240, 480)]

    def get(self, tl):
        f = self.bg_frame(tl)
        h, w = self.card.shape[:2]
        x0, y0 = W / 2 - w / 2, 330
        p = ease_out(tl / 0.45)
        blit(f, self.card, x0, y0 + (1 - p) * 50, p)
        k = min(8, int(max(0, tl - 0.35) * 9 / max(0.5, self.span - 0.6)))
        cx, cy = self.cells[k]
        X = int(x0 + self.pad + cx * self.s)
        Y = int(y0 + self.pad + cy * self.s + (1 - p) * 50)
        cw, ch = int(237 * self.s), int(420 * self.s)
        lay = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((20, 20, 20 + cw, 20 + ch), 10, outline=(255, 214, 120, 255), width=6)
        g = lay.filter(ImageFilter.GaussianBlur(9))
        g.alpha_composite(lay)
        blit(f, np_rgba(g), X - 20, Y - 20, p)
        return f


class GlitchSeg(Seg, BgMixin):
    """Illustration (not a screen recording): a funny broken generation -> fixed result."""

    def __init__(self, bg_key="M10c", work="W02", fix_at=0.5):
        super().__init__("glitch")
        self.bg_key, self.work, self.fix_at = bg_key, work, fix_at

    def open(self):
        self.bg = blurred_bg(self.bg_key, 0.36)
        cw, ch = 820, 1000
        img = gfx.cover_fit(gfx.src(self.work), cw, ch, (0.5, 0.4))
        a = np_rgb(img)
        # funny AI fail: mirrored "two-headed" composition + colour shift
        half = a.shape[1] // 2
        broken = a.copy()
        broken[:, half:] = a[:, :half][:, ::-1]
        self.good = a
        self.broken = broken
        self.cw, self.ch = cw, ch
        self.frame_card = np_rgba(gfx.glow_card(Image.new("RGB", (cw, ch), (0, 0, 0)), (cw, ch), radius=24, glow=26))
        self.mask = np.asarray(gfx.rounded_mask((cw, ch), 24), np.float32)[..., None] / 255.0

    def icon(self, kind, size=120):
        lay = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        c = (120, 220, 140) if kind == "ok" else (255, 196, 92)
        d.ellipse((20, 20, 20 + size, 20 + size), fill=(20, 12, 30, 200), outline=c + (255,), width=6)
        if kind == "ok":
            d.line((20 + size * 0.28, 20 + size * 0.52, 20 + size * 0.45, 20 + size * 0.68, 20 + size * 0.74, 20 + size * 0.34),
                   fill=c + (255,), width=12, joint="curve")
        else:  # retry arrow
            d.arc((20 + size * 0.25, 20 + size * 0.25, 20 + size * 0.75, 20 + size * 0.75), 30, 320, fill=c + (255,), width=10)
            d.polygon([(20 + size * 0.70, 20 + size * 0.22), (20 + size * 0.80, 20 + size * 0.45), (20 + size * 0.56, 20 + size * 0.40)],
                      fill=c + (255,))
        g = lay.filter(ImageFilter.GaussianBlur(6))
        g.alpha_composite(lay)
        return np_rgba(g)

    def get(self, tl):
        f = self.bg_frame(tl)
        p_fix = tl / max(self.span, 1e-3)
        cw, ch = self.cw, self.ch
        if p_fix < self.fix_at:
            src = self.broken.copy()
            k = int(tl * FPS)
            rng = np.random.default_rng(k)
            # row wobble + rgb split + block shifts
            off = (np.sin(np.arange(ch) / 23.0 + tl * 9) * 10).astype(int)
            idx = (np.arange(cw)[None, :] + off[:, None]) % cw
            src = np.take_along_axis(src, idx[..., None].repeat(3, 2), axis=1)
            sh = int(6 + 6 * math.sin(tl * 13))
            src[..., 0] = np.roll(src[..., 0], sh, axis=1)
            src[..., 2] = np.roll(src[..., 2], -sh, axis=1)
            for _ in range(5):
                y = int(rng.integers(0, ch - 40))
                hgt = int(rng.integers(8, 40))
                src[y:y + hgt] = np.roll(src[y:y + hgt], int(rng.integers(-80, 80)), axis=1)
            src = np.clip(src * np.array([1.05, 0.95, 1.1], np.float32), 0, 1)
        else:
            q = (tl - self.fix_at * self.span) / 0.35
            src = self.good + max(0.0, 1 - q) * 0.9
        x, y = W // 2 - cw // 2, int(H * 0.40 - ch / 2)
        appear = ease_out(tl / 0.35)
        blit(f, self.frame_card, x - 52, y - 52, appear)
        blit(f, np.concatenate([np.clip(src, 0, 1), self.mask], 2), x, y, appear)
        ic = self.icon("retry" if p_fix < self.fix_at else "ok")
        blit(f, ic, x + cw - 110, y + ch - 110, appear)
        return f


TRK = 430


class TimelineSeg(Seg, BgMixin):
    """Motion graphic of the edit (built from THIS project's own clips and audio, not a screen recording)."""

    def __init__(self, bg_key, thumbs, vo_env, mus_env):
        super().__init__("timeline")
        self.bg_key, self.thumbs, self.vo_env, self.mus_env = bg_key, thumbs, vo_env, mus_env

    def open(self):
        self.bg = blurred_bg(self.bg_key, 0.36)
        pw, ph = 980, 790
        self.pw, self.ph = pw, ph
        panel = Image.new("RGBA", (pw + 80, ph + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(panel)
        d.rounded_rectangle((40, 40, 40 + pw, 40 + ph), 30, fill=(16, 9, 28, 215), outline=(255, 205, 120, 200), width=3)
        g = panel.filter(ImageFilter.GaussianBlur(16))
        glow = Image.new("RGBA", panel.size, (255, 170, 70, 0))
        glow.putalpha(g.split()[3].point(lambda v: int(v * 0.5)))
        glow.alpha_composite(panel)
        f_lab = font("SemiBold", 22)
        for i, lab in enumerate(["БЕЙНЕ", "ДАУЫС", "МУЗЫКА"]):
            d2 = ImageDraw.Draw(glow)
            d2.text((70, 40 + TRK + [28, 130, 230][i]), lab, font=f_lab, fill=(255, 226, 170, 230))
        self.panel = np_rgba(glow)
        # long track strip
        tw = 3200
        self.tw = tw
        strip = Image.new("RGBA", (tw, 300), (0, 0, 0, 0))
        sd = ImageDraw.Draw(strip)
        x = 0
        i = 0
        while x < tw:
            th = self.thumbs[i % len(self.thumbs)].resize((140, 84), Image.BILINEAR)
            m = gfx.rounded_mask((140, 84), 8)
            strip.paste(th, (x, 0), m)
            sd.rounded_rectangle((x, 0, x + 139, 83), 8, outline=(255, 214, 140, 255), width=2)
            x += 146
            i += 1

        def wave(env, y0, col):
            n = len(env)
            for xx in range(0, tw, 3):
                v = env[int(xx / tw * (n - 1))]
                hh = 4 + v * 70
                sd.line((xx, y0 + 40 - hh / 2, xx, y0 + 40 + hh / 2), fill=col, width=2)

        wave(self.vo_env, 105, (255, 226, 160, 255))
        wave(self.mus_env, 205, (190, 140, 255, 255))
        self.strip = np_rgba(strip)
        self.frames = [np_rgb(t.resize((560, 315), Image.BILINEAR)) for t in self.thumbs]

    def get(self, tl):
        f = self.bg_frame(tl)
        p = ease_out(tl / 0.5)
        x0, y0 = W / 2 - self.panel.shape[1] / 2, H * 0.40 - self.panel.shape[0] / 2 + (1 - p) * 50
        blit(f, self.panel, x0, y0, p)
        # preview monitor
        k = int(tl * 2.2) % len(self.frames)
        mon = self.frames[k]
        mx, my = int(W / 2 - 280), int(y0 + 40 + 60)
        blit(f, np.concatenate([mon, np.ones(mon.shape[:2] + (1,), np.float32)], 2), mx, my, p)
        # scrolling tracks
        scroll = int(tl * 260)
        vis = 770
        sx = scroll % (self.tw - vis)
        sub = self.strip[:, sx:sx + vis]
        tx, ty = int(W / 2 - 380), int(y0 + 40 + TRK)
        blit(f, sub, tx + 50, ty - 0, p)
        # playhead
        ph_x = int(tx + 50 + vis * 0.45)
        f[int(ty - 20):int(ty + 300), ph_x - 2:ph_x + 2] = np.array([1.0, 0.82, 0.45], np.float32) * p + \
            f[int(ty - 20):int(ty + 300), ph_x - 2:ph_x + 2] * (1 - p)
        return f


class EndCardSeg(Seg, BgMixin):
    def __init__(self, bg_img_fn):
        super().__init__("endcard")
        self.bg_img_fn = bg_img_fn

    def open(self):
        self.bg = blurred_bg(None, 0.52, 5, img=self.bg_img_fn())

    def get(self, tl):
        return self.bg_frame(tl, drift=0.05)


# ------------------------------------------------------------- transitions
TRANS_DUR = dict(cut=0.0, dissolve=0.5, flash=0.36, portal=0.95, whip=0.36, zoom=0.5, light=0.55,
                 page=0.6, particles=0.6, wave=0.6, hookflash=0.16)
_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)


def light_leak(p, warm=True):
    lw, lh = W // 8, H // 8
    yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    cx = (0.15 + 0.7 * p) * lw
    cy = (0.35 + 0.2 * math.sin(p * 3)) * lh
    r = np.sqrt((xx - cx) ** 2 * 0.6 + (yy - cy) ** 2) / lw
    g = np.exp(-r ** 2 * 3.0)[..., None]
    col = np.array([1.0, 0.62, 0.25] if warm else [0.62, 0.35, 1.0], np.float32)
    col2 = np.array([0.7, 0.3, 1.0], np.float32)
    leak = g * col + np.exp(-((xx - lw * (1 - p)) ** 2 + (yy - lh * 0.75) ** 2) / (lw * lw * 0.12))[..., None] * col2 * 0.6
    return resize_np(np.clip(leak, 0, 1), W, H)


def transition(kind, A, B, p):
    """A, B: float frames; p in [0,1]."""
    e = ease(p)
    if kind in ("dissolve", "particles"):
        out = A * (1 - e) + B * e
        if kind == "particles":
            out += np.exp(-((_XX - W / 2) ** 2 + (_YY - H * 0.55) ** 2) / (2 * (260 + 600 * e) ** 2))[..., None] * \
                np.array([1.0, 0.75, 0.4], np.float32) * math.sin(math.pi * p) * 0.55
        return out
    if kind in ("flash", "hookflash"):
        w = math.sin(math.pi * p) ** 2
        base = A if p < 0.5 else B
        k = 0.6 if kind == "flash" else 0.5
        return base * (1 - w * k) + np.array([1.0, 0.93, 0.82], np.float32) * w * k
    if kind == "light":
        out = A * (1 - e) + B * e
        leak = light_leak(p)
        screen(out, leak * math.sin(math.pi * p) * 1.1)
        return out
    if kind == "zoom":
        a = zoom_np(A, 1 + 0.35 * ease_in(p))
        b = zoom_np(B, 1.18 - 0.18 * ease_out(p))
        return a * (1 - e) + b * e
    if kind == "whip":
        out = np.zeros_like(A)
        shift = int(W * e)
        for j in range(5):
            s = shift + int((j - 2) * 30 * math.sin(math.pi * p))
            s = max(0, min(W, s))
            fr = np.empty_like(A)
            fr[:, :W - s] = A[:, s:]
            fr[:, W - s:] = B[:, :s]
            out += fr
        return out / 5
    if kind == "portal":
        a = zoom_np(A, 1 + 0.6 * ease_in(p), 0.80, 0.18)
        r = ease_in(p) * 1900
        dist = np.sqrt((_XX - W * 0.80) ** 2 + (_YY - H * 0.18) ** 2)
        m = np.clip((r - dist) / 18.0, 0, 1)[..., None]
        b = zoom_np(B, 1.25 - 0.25 * ease_out(p))
        out = a * (1 - m) + b * m
        ring = np.exp(-((dist - r) / 26.0) ** 2)[..., None]
        out += ring * np.array([1.0, 0.78, 0.42], np.float32) * 1.2 * (1 - p * 0.5)
        out += np.exp(-((dist - r) / 90.0) ** 2)[..., None] * np.array([0.6, 0.3, 1.0], np.float32) * 0.5 * (1 - p)
        return out
    if kind == "page":
        edge = H * (1.08 - 1.16 * e)
        m = np.clip((_YY - edge) / 60.0, 0, 1)[..., None]
        out = A * (1 - m) + B * m
        line = np.exp(-((_YY - edge) / 14.0) ** 2)[..., None]
        out += line * np.array([1.0, 0.85, 0.55], np.float32) * 0.9
        return out
    if kind == "wave":
        amp = math.sin(math.pi * p) * 38
        off = (np.sin(np.arange(H) / 37.0 + p * 10) * amp).astype(int)
        idx = (np.arange(W)[None, :] + off[:, None]) % W
        a = np.take_along_axis(A, idx[..., None].repeat(3, 2), axis=1)
        b = np.take_along_axis(B, idx[..., None].repeat(3, 2), axis=1)
        return a * (1 - e) + b * e
    return B


# ---------------------------------------------------------------- overlays
class Overlay:
    def __init__(self, start, end):
        self.start, self.end = start, end

    def apply(self, f, t):
        raise NotImplementedError


def _sprite(r):
    yy, xx = np.mgrid[-2 * r:2 * r + 1, -2 * r:2 * r + 1].astype(np.float32)
    d2 = (xx ** 2 + yy ** 2) / (r * r)
    core = np.exp(-d2 * 2.5)
    halo = np.exp(-d2 * 0.45) * 0.35
    return (core + halo)[..., None]


_SPRITES = {r: _sprite(r) for r in (3, 5, 8, 12, 18)}


class Particles(Overlay):
    """Analytic golden particles (deterministic in t). mode: rise | swirl | dust | burst"""

    def __init__(self, start, end, n=90, mode="rise", region=(0, 0, W, H), center=(W / 2, H * 0.55), seed=1,
                 strength=1.0, color=(1.0, 0.8, 0.45)):
        super().__init__(start, end)
        rng = np.random.default_rng(seed)
        self.n, self.mode, self.region, self.center, self.strength = n, mode, region, center, strength
        self.p0 = rng.uniform(0, 1, (n, 2))
        self.v = rng.uniform(0.6, 1.4, n)
        self.ph = rng.uniform(0, math.tau, n)
        self.size = rng.choice([3, 3, 5, 5, 8, 12, 18], n, p=[0.25, 0.2, 0.2, 0.15, 0.1, 0.06, 0.04])
        self.col = np.array(color, np.float32)
        self.purple = rng.random(n) < 0.18

    def apply(self, f, t):
        lt = t - self.start
        fade = min(1.0, lt / 0.6, (self.end - t) / 0.6)
        x0, y0, x1, y1 = self.region
        for i in range(self.n):
            px, py = self.p0[i]
            if self.mode == "rise":
                x = x0 + px * (x1 - x0) + math.sin(lt * 0.8 + self.ph[i]) * 30
                y = y1 - ((py * (y1 - y0) + lt * 90 * self.v[i]) % (y1 - y0))
            elif self.mode == "swirl":
                ang = self.ph[i] + lt * 0.6 * self.v[i]
                rad = 120 + px * 420 + math.sin(lt + self.ph[i]) * 20
                x = self.center[0] + math.cos(ang) * rad
                y = self.center[1] + math.sin(ang) * rad * 0.75
            elif self.mode == "burst":
                ang = self.ph[i]
                rad = 30 + lt * 520 * self.v[i] * (0.5 + px)
                x = self.center[0] + math.cos(ang) * rad
                y = self.center[1] + math.sin(ang) * rad - lt * lt * 60
            else:  # dust
                x = x0 + (px * (x1 - x0) + lt * 12 * self.v[i]) % (x1 - x0)
                y = y0 + (py * (y1 - y0) - lt * 18 * self.v[i]) % (y1 - y0)
            tw = 0.55 + 0.45 * math.sin(lt * 3.0 * self.v[i] + self.ph[i])
            s = int(self.size[i])
            sp = _SPRITES[s]
            col = np.array([0.75, 0.5, 1.0], np.float32) if self.purple[i] else self.col
            k = 0.55 * tw * fade * self.strength * (0.6 if s >= 12 else 1.0)
            add_light(f, sp * col, x - 2 * s, y - 2 * s, k)


class CardOverlay(Overlay):
    """Pre-rendered RGBA card with fade + slide (+ optional exit fly)."""

    def __init__(self, start, end, rgba, x, y, fade=0.35, slide=(0, 40), fly_to=None, fly_at=None, pulse=False):
        super().__init__(start, end)
        self.rgba, self.x, self.y, self.fade, self.slide = rgba, x, y, fade, slide
        self.fly_to, self.fly_at, self.pulse = fly_to, fly_at, pulse

    def apply(self, f, t):
        lt = t - self.start
        p_in = ease_out(lt / self.fade)
        p_out = ease(min(1.0, (self.end - t) / self.fade))
        a = min(p_in, p_out)
        x = self.x + self.slide[0] * (1 - p_in)
        y = self.y + self.slide[1] * (1 - p_in)
        if self.fly_to is not None and t >= self.fly_at:
            q = ease_in((t - self.fly_at) / max(1e-3, self.end - self.fly_at))
            x = x + (self.fly_to[0] - x) * q
            y = y + (self.fly_to[1] - y) * q
            a = a * (1 - q * 0.9)
        if self.pulse:
            a *= 0.85 + 0.15 * math.sin(lt * 5)
        blit(f, self.rgba, x, y, a)


class LightOverlay(Overlay):
    """A soft local glow (e.g. the moment a still frame comes alive)."""

    def __init__(self, start, end, center, radius, color=(1.0, 0.8, 0.5), peak=0.5):
        super().__init__(start, end)
        self.center, self.radius, self.color, self.peak = center, radius, np.array(color, np.float32), peak

    def apply(self, f, t):
        p = (t - self.start) / (self.end - self.start)
        k = math.sin(math.pi * clamp01(p)) * self.peak
        r = self.radius
        x0, y0 = int(self.center[0] - 2 * r), int(self.center[1] - 2 * r)
        yy, xx = np.mgrid[0:4 * r, 0:4 * r].astype(np.float32)
        g = np.exp(-((xx - 2 * r) ** 2 + (yy - 2 * r) ** 2) / (2 * r * r))[..., None] * self.color
        add_light(f, g, x0, y0, k)


class SweepOverlay(Overlay):
    """Diagonal light sweep across the frame."""

    def apply(self, f, t):
        p = (t - self.start) / (self.end - self.start)
        pos = -400 + (W + H) * ease(p)
        d = (_XX + _YY * 0.45 - pos)
        band = np.exp(-(d / 110.0) ** 2)[..., None] * np.array([1.0, 0.86, 0.6], np.float32) * 0.55
        f += band


class WaveOverlay(Overlay):
    def __init__(self, start, end, env_fn, y=1180):
        super().__init__(start, end)
        self.env_fn, self.y = env_fn, y

    def apply(self, f, t):
        lt = t - self.start
        a = min(1.0, lt / 0.5, (self.end - t) / 0.5)
        lay = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        amp = self.env_fn(t)
        for layer, (col, wdt, k) in enumerate([((170, 110, 255, 110), 22, 0.8), ((255, 190, 100, 150), 12, 1.0),
                                               ((255, 244, 215, 255), 4, 1.0)]):
            pts = []
            for x in range(60, W - 60, 6):
                xn = (x - 60) / (W - 120)
                win = math.sin(math.pi * xn) ** 1.5
                y = 130 + win * (0.15 + amp) * 150 * k * (math.sin(x / 23.0 + lt * 7 + layer) * 0.6 + math.sin(x / 9.0 - lt * 11) * 0.4)
                pts.append((x, y))
            d.line(pts, fill=col, width=wdt, joint="curve")
        blit(f, np_rgba(lay), 0, self.y - 130, a)


# ------------------------------------------------------------- graphics kit
def pill(text, size=38, weight="SemiBold", num=None, pad=(34, 16), fill=(22, 12, 38, 190)):
    f = font(weight, size)
    tm = gfx.text_mask(text, f, tracking=4)
    numw = 0
    if num:
        fn = font("Bold", size)
        nm = gfx.text_mask(num, fn, tracking=2)
        numw = nm.size[0] + 22
    w = tm.size[0] + numw + pad[0] * 2
    h = max(tm.size[1], 10) + pad[1] * 2 + 6
    lay = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), h // 2, fill=fill, outline=(255, 205, 120, 235), width=3)
    g = lay.filter(ImageFilter.GaussianBlur(10))
    glow = Image.new("RGBA", lay.size, (255, 170, 70, 0))
    glow.putalpha(g.split()[3].point(lambda v: int(v * 0.55)))
    glow.alpha_composite(lay)
    x = 20 + pad[0]
    if num:
        gold = gfx.gold_fill(nm.size).convert("RGBA")
        gold.putalpha(nm)
        glow.alpha_composite(gold, (x, 20 + (h - nm.size[1]) // 2))
        x += numw
    t = Image.new("RGBA", tm.size, gfx.CREAM + (255,))
    t.putalpha(tm)
    glow.alpha_composite(t, (x, 20 + (h - tm.size[1]) // 2))
    return np_rgba(glow)


def stage_dots(active):
    n = len(plan.STAGES)
    w = 26 * (n - 1) + 40
    lay = Image.new("RGBA", (w + 20, 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(n):
        cx, cy = 20 + i * 26, 25
        if i < active:
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(246, 196, 92, 255))
        elif i == active:
            d.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=(255, 226, 150, 255))
        else:
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=(255, 244, 226, 140), width=2)
    g = lay.filter(ImageFilter.GaussianBlur(4))
    g.alpha_composite(lay)
    return np_rgba(g)


def text_card(lines, width=620, title=None):
    """Glass card with lines of text (Kazakh), returns (rgba_full, line_boxes) for typing reveal."""
    ft = font("Bold", 30)
    fl = font("Medium", 31, display=False)
    lh = 52
    h = 40 + (60 if title else 0) + lh * len(lines) + 30
    lay = Image.new("RGBA", (width + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((30, 30, 30 + width, 30 + h), 26, fill=(250, 244, 232, 232), outline=(255, 205, 120, 255), width=3)
    g = lay.filter(ImageFilter.GaussianBlur(14))
    glow = Image.new("RGBA", lay.size, (255, 170, 70, 0))
    glow.putalpha(g.split()[3].point(lambda v: int(v * 0.6)))
    glow.alpha_composite(lay)
    d = ImageDraw.Draw(glow)
    y = 30 + 30
    if title:
        d.text((30 + 34, y), title, font=ft, fill=(190, 110, 30, 255))
        y += 60
    boxes = []
    for ln in lines:
        d.text((30 + 34, y), ln, font=fl, fill=(55, 35, 30, 255))
        boxes.append((y, y + lh))
        y += lh
    return np_rgba(glow), boxes


class TypingCard(Overlay):
    def __init__(self, start, end, rgba, boxes, x, y, per_line=0.55):
        super().__init__(start, end)
        self.rgba, self.boxes, self.x, self.y, self.per_line = rgba, boxes, x, y, per_line

    def apply(self, f, t):
        lt = t - self.start
        a = min(ease_out(lt / 0.4), ease(min(1.0, (self.end - t) / 0.4)))
        card = self.rgba.copy()
        n_vis = lt / self.per_line - 0.4
        for i, (y0, y1) in enumerate(self.boxes):
            if i > n_vis:
                vis = 0.0
            else:
                vis = clamp01(n_vis - i)
            if vis < 1:
                w = card.shape[1]
                cut = int(64 + (w - 128) * vis)
                region = card[y0:y1, cut:w - 30]
                region[..., :3] = np.array([250, 244, 232], np.float32) / 255
        blit(f, card, self.x, self.y + (1 - ease_out(lt / 0.4)) * 40, a)


# ----------------------------------------------------------------- timing
def estimate_dur(text):
    sentences = len(re.findall(r"[.!?…]", text))
    return len(text) / 15.5 + 0.3 * max(0, sentences - 1) + 0.45 * text.count("…")


def load_timing(mode):
    path = os.path.join(AUDIO, "vo_timing.json")
    if mode != "animatic" and os.path.exists(path):
        return json.load(open(path, encoding="utf-8")), True
    if os.path.exists(path) and mode == "animatic":
        return json.load(open(path, encoding="utf-8")), True
    return {k: dict(dur=estimate_dur(v), pauses=[]) for k, v in VO.items()}, False


def phrase_starts(key, timing, phrases):
    """Start offsets (s) of each phrase inside a VO line: char-proportional, snapped to detected pauses."""
    text = VO[key]
    dur = timing[key]["dur"]
    pauses = timing[key].get("pauses", [])
    out = []
    pos = 0
    for ph in phrases:
        i = text.find(ph, pos)
        if i < 0:
            i = pos
        est = dur * i / len(text)
        if pauses and i > 0:
            centers = [(a + b) / 2 for a, b in pauses]
            best = min(centers, key=lambda c: abs(c - est))
            if abs(best - est) < 0.9:
                est = pauses[centers.index(best)][1]
        out.append(est)
        pos = i + len(ph)
    return out


SCENE_GAP = {"S01": 1.0, "S07": 0.9, "S11": 0.85}
DEFAULT_GAP = 0.6
LINE_GAP = 0.5
HOOK_LEAD = 1.3
END_HOLD = 3.4


def layout(timing):
    t = HOOK_LEAD
    scenes = []
    for sc in plan.SCENES:
        lines = []
        for i, k in enumerate(sc["vo"]):
            if i:
                t += LINE_GAP
            lines.append((k, t, timing[k]["dur"]))
            t += timing[k]["dur"]
        scenes.append(dict(id=sc["id"], lines=lines, vo_start=lines[0][1], vo_end=t, src=sc))
        t += SCENE_GAP.get(sc["id"], DEFAULT_GAP)
    for i, s in enumerate(scenes):
        s["start"] = 0.0 if i == 0 else scenes[i - 1]["vo_end"] + min(0.35, SCENE_GAP.get(scenes[i - 1]["id"], DEFAULT_GAP) * 0.5)
    for i, s in enumerate(scenes):
        s["end"] = scenes[i + 1]["start"] if i + 1 < len(scenes) else s["vo_end"] + END_HOLD
    return scenes


# --------------------------------------------------------------- timeline
class Timeline:
    vo_dir = os.path.join(AUDIO, "vo")

    def __init__(self, mode="animatic"):
        self.mode = mode
        self.timing, self.real_vo = load_timing(mode)
        self.scenes = layout(self.timing)
        self.sc = {s["id"]: s for s in self.scenes}
        self.duration = self.scenes[-1]["end"]
        self.segs, self.ovs, self.sfx = [], [], []
        self._vo_env_cache = {}
        self.build()
        self.nframes = int(round(self.duration * FPS))

    # --- helpers
    def place(self, items, t0, t1):
        """items: list of (seg, dur|None, trans_kind). One None = flexible. Returns cut times."""
        fixed = sum(d for _, d, _ in items if d is not None)
        flex = max(0.6, (t1 - t0) - fixed)
        t = t0
        cuts = []
        for seg, d, kind in items:
            d = flex if d is None else d
            seg._b0, seg._b1 = t, t + d
            seg.trans = (kind, TRANS_DUR.get(kind, 0.0))
            self.segs.append(seg)
            cuts.append(t)
            t += d
        return cuts

    def sfx_at(self, t, name, gain=0.0):
        self.sfx.append((round(t, 3), name, gain))

    def vo_env(self, key):
        """Amplitude envelope (100 Hz) of a VO line: real audio if available, else synthetic."""
        if key in self._vo_env_cache:
            return self._vo_env_cache[key]
        p = os.path.join(self.vo_dir, key + ".wav")
        if os.path.exists(p):
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", "4800", "-f", "f32le", "-"],
                                 capture_output=True).stdout
            a = np.abs(np.frombuffer(raw, np.float32))
            n = len(a) // 48
            env = a[:n * 48].reshape(n, 48).mean(1)
            env = np.convolve(env, np.ones(5) / 5, mode="same")
            env = env / (env.max() + 1e-6)
        else:
            n = int(self.timing[key]["dur"] * 100)
            rng = np.random.default_rng(len(key))
            env = np.clip(0.55 + 0.35 * np.sin(np.arange(n) / 7.0) + rng.normal(0, 0.15, n), 0, 1)
            env = np.convolve(env, np.ones(7) / 7, mode="same")
        self._vo_env_cache[key] = env
        return env

    def env_at(self, t):
        for s in self.scenes:
            for k, st, d in s["lines"]:
                if st <= t < st + d:
                    env = self.vo_env(k)
                    i = int((t - st) * 100)
                    return float(env[min(i, len(env) - 1)])
        return 0.06

    def stage_chip(self, s, stage, t0=None, t1=None):
        idx = plan.STAGES.index(stage)
        t0 = s["start"] + 0.35 if t0 is None else t0
        t1 = s["end"] - 0.15 if t1 is None else t1
        chip = pill(stage, 36, num=f"{idx + 1:02d}")
        self.ovs.append(CardOverlay(t0, t1, chip, W / 2 - chip.shape[1] / 2, 196, slide=(0, -24)))
        dots = stage_dots(idx)
        self.ovs.append(CardOverlay(t0 + 0.1, t1, dots, W / 2 - dots.shape[1] / 2, 292, slide=(0, -10)))
        self.sfx_at(t0, "ui_blip", -10)

    def works_chip(self, t0, t1, text="МЕНІҢ ЖҰМЫСЫМ"):
        chip = pill(text, 28, weight="SemiBold", pad=(26, 12), fill=(20, 10, 34, 170))
        self.ovs.append(CardOverlay(t0, t1, chip, 54, 360, slide=(-30, 0), fade=0.25))

    # --- the edit
    def build(self):
        S = self.sc
        tm = self.timing

        # S01 — hook: real works, then Alina
        s = S["S01"]
        # W08 carries in-picture captions, so it flashes before the first spoken line / subtitle
        hook = [("W10", 0.62, (1.0, 1.14), (0.5, 0.45)), ("W08", 0.5, (1.0, 1.12), (0.5, 0.35)),
                ("W02", 0.5, (1.12, 1.0), (0.5, 0.4)), ("W06", 0.5, (1.0, 1.12), (0.5, 0.5)),
                ("W09", 0.52, (1.0, 1.1), (0.5, 0.5))]
        items = []
        for i, (k, d, z, foc) in enumerate(hook):
            seg = StillSeg(k, contain=(k == "W09"), z=z, focus=foc, curve=lambda p: p)
            items.append((seg, d, "cut" if i == 0 else "hookflash"))
        items.append((ClipSeg("C01"), None, "light"))
        cuts = self.place(items, s["start"], s["end"])
        for c in cuts[1:5]:
            self.sfx_at(c - 0.05, "whoosh_fast", -9)
        self.sfx_at(0.0, "soft_impact", -6)
        self.sfx_at(cuts[5] - 0.2, "shimmer", -8)
        self.ovs.append(Particles(cuts[5], s["end"] + 0.3, n=70, mode="rise", region=(250, 700, 900, 1500), seed=11))

        # S02 — world of possibilities: C02 -> portal with works
        s = S["S02"]
        self.place([(ClipSeg("C02"), None, "portal"),
                    (PortalSeg("M13", ["W06", "W02"]), 3.4, "dissolve")], s["start"], s["end"])
        self.sfx_at(s["start"] - 0.45, "portal", -5)
        self.sfx_at(s["end"] - 3.4, "film_reveal", -9)
        self.ovs.append(Particles(s["end"] - 3.4, s["end"], n=80, mode="swirl", center=(W / 2, H * 0.43), seed=12))
        self.ovs.append(Particles(s["start"], s["end"] - 3.2, n=50, mode="swirl", center=(W * 0.5, H * 0.35), seed=13,
                                  strength=0.7))

        # S03 — idea
        s = S["S03"]
        self.place([(ClipSeg("C03"), None, "particles"), (ClipSeg("C04"), 4.9, "dissolve")], s["start"], s["end"])
        self.stage_chip(s, "ИДЕЯ")
        self.sfx_at(s["start"] - 0.3, "whoosh_low", -10)
        self.sfx_at(s["start"] + 0.8, "shimmer", -14)

        # S04 — script
        s = S["S04"]
        self.place([(ClipSeg("C05"), None, "page")], s["start"], s["end"])
        self.stage_chip(s, "СЦЕНАРИЙ")
        self.sfx_at(s["start"] - 0.3, "page_turn", -8)
        self.sfx_at(s["start"] + 0.5, "typing", -16)
        titles = [f"{i + 1}. {sc['title']}" for i, sc in enumerate(plan.SCENES[:6])]
        card, boxes = text_card(titles, width=660, title="СЦЕНАРИЙ")
        self.ovs.append(TypingCard(s["start"] + 1.1, s["end"] - 0.2, card, boxes, W - card.shape[1] - 10, 370, per_line=0.75))

        # S05 — characters
        s = S["S05"]
        w08 = StillSeg("W08", z=(1.0, 1.1), focus=(0.5, 0.4))
        self.place([(ClipSeg("C06"), None, "whip"), (w08, 2.7, "zoom")], s["start"], s["end"])
        self.stage_chip(s, "КЕЙІПКЕР")
        self.works_chip(s["end"] - 2.5, s["end"] - 0.15)
        self.sfx_at(s["start"] - 0.2, "whoosh", -9)
        self.sfx_at(s["end"] - 2.9, "whoosh_fast", -10)

        # S06 — prompt
        s = S["S06"]
        k = "S06"
        line_start = s["lines"][0][1]
        ph = phrase_starts(k, tm, ["Арнайы", "Промпт —", "Жарық", "камера бұрышы", "эмоция", "фон", "әрбір деталь"])
        t_chips = [line_start + x for x in ph[2:6]]
        split = t_chips[0] - 0.35
        self.place([(ClipSeg("C07"), split - s["start"], "zoom"), (ClipSeg("C08"), None, "dissolve")], s["start"], s["end"])
        self.stage_chip(s, "ПРОМПТ")
        self.sfx_at(s["start"] - 0.2, "whoosh", -10)
        self.sfx_at(s["start"] + 0.3, "typing", -15)
        labels = ["ЖАРЫҚ", "КАМЕРА БҰРЫШЫ", "ЭМОЦИЯ", "ФОН"]
        pos = [(90, 520), (520, 640), (140, 800), (640, 900)]
        merge_t = line_start + ph[6] + 0.2
        for lab, (x, y), tc in zip(labels, pos, t_chips):
            chip = pill(lab, 34, weight="Bold")
            self.ovs.append(CardOverlay(tc, merge_t + 0.9, chip, x, y, fade=0.25, slide=(0, 30),
                                        fly_to=(W / 2 - chip.shape[1] / 2, 560), fly_at=merge_t))
            self.sfx_at(tc, "ui_blip", -11)
        self.ovs.append(LightOverlay(merge_t + 0.6, merge_t + 1.4, (W / 2, 600), 160, peak=0.9))
        self.sfx_at(merge_t + 0.55, "shimmer", -9)

        # S07 — image generation
        s = S["S07"]
        self.place([(ClipSeg("C09"), None, "flash"), (HoloCardSeg("M07", "W09", size=(980, 551)), 2.5, "zoom")],
                   s["start"], s["end"])
        self.stage_chip(s, "КАДР")
        self.works_chip(s["end"] - 2.3, s["end"] - 0.15)
        self.sfx_at(s["start"] - 0.15, "flash_hit", -9)
        self.sfx_at(s["start"] + 0.9, "film_reveal", -11)
        self.sfx_at(s["end"] - 2.7, "whoosh_fast", -10)

        # S08 — image to video (still -> alive), then real frames of Alina's animation
        s = S["S08"]
        still = StillSeg("M04", z=(1.0, 1.0))
        cuts = self.place([(still, 1.9, "zoom"), (ClipSeg("C10"), None, "cut"), (GridSeg("M04"), 2.9, "dissolve")],
                          s["start"], s["end"])
        self.stage_chip(s, "АНИМАЦИЯ")
        lab1 = pill("СУРЕТ", 40, weight="Bold")
        lab2 = pill("ВИДЕО", 40, weight="Bold")
        self.ovs.append(CardOverlay(s["start"] + 0.3, cuts[1] + 0.25, lab1, W / 2 - lab1.shape[1] / 2, 1240, fade=0.25))
        self.ovs.append(CardOverlay(cuts[1] + 0.25, cuts[1] + 2.6, lab2, W / 2 - lab2.shape[1] / 2, 1240, fade=0.25))
        self.ovs.append(SweepOverlay(cuts[1] - 0.1, cuts[1] + 0.6))
        self.ovs.append(Particles(cuts[1], cuts[2], n=60, mode="burst", center=(620, 1180), seed=14))
        self.works_chip(cuts[2] + 0.2, s["end"] - 0.15)
        self.sfx_at(s["start"] - 1.6, "riser", -9)
        self.sfx_at(cuts[1] - 0.1, "shimmer", -9)
        self.sfx_at(cuts[1], "soft_impact", -12)

        # S09 — voice & sound
        s = S["S09"]
        self.place([(ClipSeg("C11"), None, "wave")], s["start"], s["end"])
        self.stage_chip(s, "ДЫБЫС")
        self.ovs.append(WaveOverlay(s["start"] + 0.6, s["end"] - 0.1, self.env_at, y=1210))
        self.sfx_at(s["start"] - 0.3, "whoosh_low", -11)

        # S10 — editing
        s = S["S10"]
        thumbs = []
        for cid in ["C01", "C02", "C03", "C05", "C06", "C09", "C10", "C11", "C12", "C14"]:
            img, _ = start_image(CLIP[cid]["start"])
            p = os.path.join(CLIPS, cid + ".mp4")
            if os.path.exists(p):
                fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "1.0", "-i", p, "-frames:v", "1", "-f", "image2pipe",
                                     "-vcodec", "png", "-"], capture_output=True).stdout
                import io
                img = Image.open(io.BytesIO(fr)).convert("RGB")
            thumbs.append(gfx.cover_fit(img, 560, 315, (0.5, 0.35)))
        vo_all = np.concatenate([self.vo_env(k) for k in VO])
        mus = np.clip(0.5 + 0.3 * np.sin(np.arange(3000) / 40.0) + np.random.default_rng(3).normal(0, 0.08, 3000), 0, 1)
        self.place([(ClipSeg("C12"), None, "light"), (TimelineSeg("M09", thumbs, vo_all, mus), 3.0, "dissolve")],
                   s["start"], s["end"])
        self.stage_chip(s, "МОНТАЖ")
        self.sfx_at(s["start"] + 0.8, "mouse_click", -10)
        self.sfx_at(s["start"] + 2.4, "mouse_click", -12)
        self.sfx_at(s["end"] - 3.1, "whoosh_fast", -11)
        self.sfx_at(s["end"] - 2.2, "mouse_click", -12)

        # S11 — real process (humour); the glitch is an illustration
        s = S["S11"]
        # she sees the odd result (surprise) -> the illustrative glitch ->
        # back on her reaction (laugh) -> she fixes it and types again
        a = ClipSeg("C13", 0.0, until=2.7)
        b = ClipSeg("C13", 2.5)
        cuts = self.place([(a, 3.4, "dissolve"), (GlitchSeg("M10c", "W02", 0.5), 3.4, "cut"), (b, None, "flash")],
                          s["start"], s["end"])
        self.sfx_at(cuts[1], "glitch", -9)
        self.sfx_at(cuts[1] + 1.7, "success", -10)
        self.sfx_at(cuts[2] - 0.1, "whoosh_fast", -12)

        # S12 — final reveal
        s = S["S12"]
        L = {k: (st, d) for k, st, d in s["lines"]}
        c_st = L["S12c"][0]
        d_st = L["S12d"][0]
        e_st = L["S12e"][0]
        ph_c = phrase_starts("S12c", tm, ["Сіз өз", "Жарнама", "Мультфильм", "Тіпті"])
        ph_e = phrase_starts("S12e", tm, ["Ал сіздің", "AI арқылы", "пікірге AI", "Келесі"])
        g_t = [c_st + x - 0.15 for x in ph_c] + [d_st - 0.25]
        groups = [["W10", "W02"], ["W03", "W05", "W07"], ["W08", "GRID"], ["W04"]]
        items = [(ClipSeg("C14"), g_t[0] - s["start"], "dissolve")]
        for gi, grp in enumerate(groups):
            glen = g_t[gi + 1] - g_t[gi]
            for j, k in enumerate(grp):
                d = glen / len(grp)
                if k == "GRID":
                    seg = GridSeg("M08")
                else:
                    poster = k in ("W03", "W04", "W05", "W07")
                    seg = StillSeg(k, contain=poster, z=(1.0, 1.1) if j % 2 == 0 else (1.1, 1.0), focus=(0.5, 0.4))
                items.append((seg, d, "light" if j == 0 else "dissolve"))
        endcard_t = e_st + ph_e[1] - 0.2
        items.append((ClipSeg("C16"), e_st - 0.1 - d_st + 0.25, "light"))
        items.append((ClipSeg("C15"), endcard_t - (e_st - 0.1), "dissolve"))

        def endcard_bg():
            p = os.path.join(CLIPS, "C15.mp4")
            if os.path.exists(p):
                import io
                fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-sseof", "-0.2", "-i", p, "-frames:v", "1", "-f", "image2pipe",
                                     "-vcodec", "png", "-"], capture_output=True).stdout
                return Image.open(io.BytesIO(fr)).convert("RGB")
            return gfx.src("M06")

        items.append((EndCardSeg(endcard_bg), None, "light"))
        cuts = self.place(items, s["start"], s["end"])
        self.stage_chip(s, "ДАЙЫН ВИДЕО", s["start"] + 0.35, L["S12b"][0] - 0.2)
        # S12b: the whole path lights up, step by step (recap of the stages)
        b_st, b_d = L["S12b"]
        n = len(plan.STAGES)
        for i, stg in enumerate(plan.STAGES):
            chip = pill(stg, 30, weight="Bold" if i == n - 1 else "SemiBold", num=f"{i + 1:02d}", pad=(26, 10),
                        fill=(190, 110, 30, 225) if i == n - 1 else (22, 12, 38, 190))
            t_on = b_st - 0.2 + i * (b_d * 0.8) / n
            self.ovs.append(CardOverlay(t_on, g_t[0] + 0.05, chip, W - chip.shape[1] - 30, 300 + i * 96, fade=0.3,
                                        slide=(40, 0)))
            self.sfx_at(t_on, "ui_blip", -16 if i < n - 1 else -9)
        self.works_chip(g_t[0] + 0.1, d_st - 0.4, "МЕНІҢ ЖҰМЫСТАРЫМ")
        for gt in g_t[:4]:
            self.sfx_at(gt - 0.1, "whoosh_fast", -12)
        self.sfx_at(d_st - 0.5, "film_reveal", -10)
        self.ovs.append(Particles(d_st - 0.25, e_st, n=70, mode="swirl", center=(W / 2, H * 0.45), seed=21, strength=0.8))
        self.ovs.append(Particles(e_st - 0.1, endcard_t, n=60, mode="rise", region=(200, 600, 1000, 1500), seed=22))
        self.end_titles(endcard_t, s["end"], e_st + ph_e[2])
        self.sfx_at(endcard_t + 0.15, "final_impact", -9)
        self.sfx_at(e_st + ph_e[2], "shimmer", -12)

        self.finish_segments()

    def finish_segments(self):
        # extend segments around each cut for the transitions
        for i, seg in enumerate(self.segs):
            d_in = seg.trans[1]
            d_out = self.segs[i + 1].trans[1] if i + 1 < len(self.segs) else 0.0
            seg.start = max(0.0, seg._b0 - d_in / 2)
            seg.end = min(self.duration + 0.05, seg._b1 + d_out / 2)
        # gentle golden dust over the whole film
        self.ovs.insert(0, Particles(0, self.duration, n=26, mode="dust", seed=99, strength=0.45))

    def end_titles(self, t0, t1, t_cta):
        big = Image.new("RGBA", (W, 520), (0, 0, 0, 0))
        f1 = gfx.font("Black", 104)
        gfx.paste_text(big, "Қиялдан", f1, center=(W / 2, 110), fill=gfx.CREAM, glow=(255, 170, 70, 200), glow_radius=22)
        gfx.paste_text(big, "экранға дейін", gfx.font("ExtraBold", 84), center=(W / 2, 235), gold=True,
                       glow=(255, 150, 50, 150), glow_radius=18)
        self.ovs.append(CardOverlay(t0 + 0.15, t1 + 0.1, np_rgba(big), 0, 430, fade=0.6, slide=(0, 40)))
        nm = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
        gfx.paste_text(nm, "ALINA AI CREATOR", gfx.font("Bold", 50), center=(W / 2, 60), gold=True, tracking=8,
                       glow=(255, 160, 60, 140), glow_radius=14)
        gfx.paste_text(nm, plan.HANDLE, gfx.font("Medium", 40), center=(W / 2, 140), fill=gfx.CREAM)
        self.ovs.append(CardOverlay(t0 + 0.9, t1 + 0.1, np_rgba(nm), 0, 790, fade=0.5, slide=(0, 30)))
        cta = pill("Пікірге AI деп жазыңыз!", 52, weight="Bold", pad=(46, 24), fill=(190, 110, 30, 235))
        self.ovs.append(CardOverlay(t_cta - 0.1, t1 + 0.1, cta, W / 2 - cta.shape[1] / 2, 1050, fade=0.35, slide=(0, 30),
                                    pulse=True))
        self.ovs.append(Particles(t0, t1 + 0.1, n=110, mode="rise", region=(0, 300, W, 1500), seed=31))

    # --- render
    def base(self, t):
        act = [s for s in self.segs if s.start <= t < s.end]
        if not act:
            act = [self.segs[-1]]
        for s in act:
            if not s.opened:
                s.open()
                s.opened = True
        if len(act) == 1:
            return act[0].get(t - act[0].start), act[0]
        A, B = act[0], act[-1]
        kind, d = B.trans
        p = (t - B.start) / max(d, 1e-3)
        fa = A.get(t - A.start)
        fb = B.get(t - B.start)
        return transition(kind, fa, fb, p), (B if p >= 0.5 else A)

    def frame(self, t):
        f, seg = self.base(t)
        f = grade_np(f)
        for ov in self.ovs:
            if ov.start <= t < ov.end:
                ov.apply(f, t)
        if self.mode == "animatic" and seg is not None and seg.placeholder:
            draw_marker(f, seg.note)
        f = finish_np(f, t)
        return f

    def close_finished(self, t):
        for s in self.segs:
            if s.opened and s.end < t - 0.1:
                s.close()
                s.opened = False

    def export_json(self, path):
        data = dict(duration=self.duration, fps=FPS, real_vo=self.real_vo,
                    vo=[dict(key=k, start=round(st, 3), dur=round(d, 3)) for s in self.scenes for k, st, d in s["lines"]],
                    sfx=[dict(t=t, name=n, gain=g) for t, n, g in sorted(self.sfx)],
                    scenes=[dict(id=s["id"], start=round(s["start"], 3), end=round(s["end"], 3)) for s in self.scenes],
                    segments=[seg_info(s) for s in self.segs])
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def seg_info(s):
    d = dict(name=s.name, start=round(s.start, 3), end=round(s.end, 3), trans=s.trans[0],
             trans_dur=round(float(s.trans[1]), 3), placeholder=s.placeholder)
    if isinstance(s, ClipSeg):
        end = min(s.natural, s.until) if s.until else s.natural
        avail = max(0.5, end - s.offset - 0.05)
        d.update(kind="clip", source=f"clips/{s.cid}.mp4", src_in=round(s.offset, 3),
                 speed=round(max(0.68, min(1.0, avail / max(s.span, 1e-3))), 4))
    elif isinstance(s, StillSeg):
        d.update(kind="still", source=s.key)
    else:
        d.update(kind="graphics")
    return d


# ------------------------------------------------------------- finishing
def grade_np(a):
    lum = (a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722)[..., None]
    sh = np.clip(1.0 - lum * 1.7, 0, 1)
    hi = np.clip((lum - 0.5) * 1.8, 0, 1)
    a = a + sh * np.array([0.010, 0.0, 0.022], np.float32) + hi * np.array([0.03, 0.014, -0.004], np.float32)
    a = (a - 0.5) * 1.04 + 0.5
    return a


_VIG = None
_GRAIN = None


def finish_np(a, t):
    global _VIG, _GRAIN
    if _VIG is None:
        nx = (_XX - W / 2) / (W / 2)
        ny = (_YY - H / 2) / (H / 2)
        d = np.sqrt(nx ** 2 * 0.85 + ny ** 2 * 0.55)
        _VIG = (1 - 0.30 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
        rng = np.random.default_rng(7)
        _GRAIN = rng.normal(0, 1, (H + 64, W + 64)).astype(np.float32)
    a *= _VIG
    k = int(t * FPS)
    ox, oy = (k * 37) % 64, (k * 53) % 64
    a += _GRAIN[oy:oy + H, ox:ox + W, None] * 0.010
    return np.clip(a, 0, 1)


def draw_marker(f, note):
    key = "_mk_" + note
    if key not in _MARK:
        lay = Image.new("RGBA", (W, 70), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        txt = f"АНИМАТИК · здесь будет AI-анимация {note}"
        fnt = gfx.font("SemiBold", 24, display=False)
        w = d.textlength(txt, font=fnt)
        d.rounded_rectangle((30, 12, 30 + w + 36, 58), 22, fill=(180, 30, 60, 170))
        d.text((48, 20), txt, font=fnt, fill=(255, 255, 255, 235))
        _MARK[key] = np_rgba(lay)
    blit(f, _MARK[key], 0, 110, 1.0)


_MARK = {}


# ------------------------------------------------------------------ driver
def render_range(mode, f0, f1, out_path, crf=12):
    tl = Timeline(mode)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out_path]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(f0, f1):
        t = k / FPS
        fr = tl.frame(t)
        enc.stdin.write((fr * 255 + 0.5).astype(np.uint8).tobytes())
        if k % 30 == 0:
            tl.close_finished(t)
    enc.stdin.close()
    enc.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="animatic", choices=["animatic", "final"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--stills", default=None, help="comma separated times -> PNG previews")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--range", default=None, help="t0:t1 seconds (preview part)")
    args = ap.parse_args()
    os.makedirs(BUILD, exist_ok=True)
    tl = Timeline(args.mode)
    tl.export_json(os.path.join(BUILD, f"timeline_{args.mode}.json"))
    print(f"duration {tl.duration:.2f}s  frames {tl.nframes}  real_vo={tl.real_vo}")
    if args.mode == "final":
        ph = [s.name for s in tl.segs if s.placeholder]
        if ph:
            print("WARNING placeholders:", ph)
    if args.stills:
        outdir = os.path.join(BUILD, "stills")
        os.makedirs(outdir, exist_ok=True)
        for ts in args.stills.split(","):
            t = float(ts)
            fr = tl.frame(t)
            Image.fromarray((fr * 255).astype(np.uint8)).save(os.path.join(outdir, f"{args.mode}_{t:07.2f}.jpg"), quality=88)
        print("stills ->", outdir)
        return
    f0, f1 = 0, tl.nframes
    if args.range:
        a, b = args.range.split(":")
        f0, f1 = int(float(a) * FPS), min(tl.nframes, int(float(b) * FPS))
    out = args.out or os.path.join(BUILD, f"picture_{args.mode}.mp4")
    n = f1 - f0
    jobs = max(1, args.jobs)
    bounds = [f0 + n * i // jobs for i in range(jobs + 1)]
    parts = [os.path.join(BUILD, f"part_{args.mode}_{i}.mp4") for i in range(jobs)]
    procs = [Process(target=render_range, args=(args.mode, bounds[i], bounds[i + 1], parts[i])) for i in range(jobs)]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
    lst = os.path.join(BUILD, f"parts_{args.mode}.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], check=True)
    for p in parts:
        os.remove(p)
    print("picture ->", out)


if __name__ == "__main__":
    main()
