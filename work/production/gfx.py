# -*- coding: utf-8 -*-
"""Graphics helpers shared by covers and video overlays (PIL + numpy)."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance, ImageChops

W, H = 1080, 1920
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../work
SRC = os.path.join(ROOT, "src")
FONT_DIR = "/usr/share/fonts/opentype/inter"

CREAM = (255, 244, 226)
GOLD = (246, 196, 92)
GOLD_LIGHT = (255, 226, 150)
GOLD_DEEP = (214, 140, 40)
PURPLE = (150, 90, 255)
DEEP_PURPLE = (40, 18, 70)


def font(weight="Bold", size=60, display=True, italic=False):
    name = ("InterDisplay-" if display else "Inter-") + weight + ("Italic" if italic else "")
    if weight == "Regular" and italic:
        name = ("InterDisplay-" if display else "Inter-") + "Italic"
    return ImageFont.truetype(os.path.join(FONT_DIR, name + ".otf"), size)


def src(key_or_path):
    from plan import SOURCES, CROPS  # noqa
    if key_or_path in SOURCES:
        return Image.open(os.path.join(SRC, SOURCES[key_or_path]["file"])).convert("RGB")
    if key_or_path in CROPS:
        return Image.open(os.path.join(SRC, "crops", key_or_path + {"M01c": "_hands_closeup", "M10c": "_face_closeup"}[key_or_path] + ".png")).convert("RGB")
    return Image.open(key_or_path).convert("RGB")


def cover_fit(img, w=W, h=H, focus=(0.5, 0.5)):
    """Scale to cover w x h, crop around focus (fractions)."""
    iw, ih = img.size
    s = max(w / iw, h / ih)
    nw, nh = int(math.ceil(iw * s)), int(math.ceil(ih * s))
    img = img.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * focus[0])
    y = int((nh - h) * focus[1])
    return img.crop((x, y, x + w, y + h))


def contain_fit(img, w, h):
    iw, ih = img.size
    s = min(w / iw, h / ih)
    return img.resize((max(1, int(iw * s)), max(1, int(ih * s))), Image.LANCZOS)


def sharpen(img, amount=0.6):
    return img.filter(ImageFilter.UnsharpMask(radius=2, percent=int(amount * 100), threshold=2))


def grade(img, warm=0.06, contrast=1.06, sat=1.04, lift_purple=0.03):
    """Unified cinematic grade: warm highlights, purple-tinted shadows."""
    a = np.asarray(img).astype(np.float32) / 255.0
    lum = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[..., None]
    shadows = np.clip(1.0 - lum * 1.6, 0, 1)
    highlights = np.clip((lum - 0.45) * 1.8, 0, 1)
    a = a + shadows * np.array([0.35, 0.05, 0.75]) * lift_purple
    a = a + highlights * np.array([1.0, 0.55, 0.1]) * warm
    a = (a - 0.5) * contrast + 0.5
    out = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return ImageEnhance.Color(out).enhance(sat)


def vignette(img, strength=0.45, power=2.2):
    w, h = img.size
    y, x = np.ogrid[:h, :w]
    nx = (x - w / 2) / (w / 2)
    ny = (y - h / 2) / (h / 2)
    d = np.sqrt(nx ** 2 * 0.9 + ny ** 2 * 0.6)
    m = 1 - strength * np.clip(d, 0, 1.6) ** power / (1.6 ** power) * 1.6
    a = np.asarray(img).astype(np.float32) * np.clip(m, 0, 1)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def vertical_gradient(w, h, top_rgba, bottom_rgba, start=0.0, end=1.0):
    g = Image.new("RGBA", (w, h))
    arr = np.zeros((h, w, 4), np.float32)
    t = np.clip((np.linspace(0, 1, h) - start) / max(1e-6, end - start), 0, 1)
    t = t * t * (3 - 2 * t)
    for c in range(4):
        arr[..., c] = (top_rgba[c] * (1 - t) + bottom_rgba[c] * t)[:, None]
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def text_mask(text, fnt, tracking=0):
    """Return L mask of text with optional letter-spacing (tracking px)."""
    if tracking == 0:
        bb = fnt.getbbox(text)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        m = Image.new("L", (w + 4, h + 4), 0)
        ImageDraw.Draw(m).text((2 - bb[0], 2 - bb[1]), text, font=fnt, fill=255)
        return m
    widths = [fnt.getlength(ch) for ch in text]
    total = int(sum(widths) + tracking * (len(text) - 1)) + 8
    asc, desc = fnt.getmetrics()
    m = Image.new("L", (total, asc + desc + 8), 0)
    d = ImageDraw.Draw(m)
    x = 4
    for ch, cw in zip(text, widths):
        d.text((x, 4), ch, font=fnt, fill=255)
        x += cw + tracking
    bbox = m.getbbox()
    return m.crop(bbox) if bbox else m


def gold_fill(size, angle_vertical=True):
    w, h = size
    t = np.linspace(0, 1, h if angle_vertical else w)
    stops = [(0.0, GOLD_LIGHT), (0.45, GOLD), (0.75, GOLD_DEEP), (1.0, GOLD_LIGHT)]
    col = np.zeros((len(t), 3), np.float32)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        sel = (t >= t0) & (t <= t1)
        f = ((t[sel] - t0) / (t1 - t0))[:, None]
        col[sel] = np.array(c0) * (1 - f) + np.array(c1) * f
    if angle_vertical:
        arr = np.repeat(col[:, None, :], w, axis=1)
    else:
        arr = np.repeat(col[None, :, :], h, axis=0)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def paste_text(base, text, fnt, center=None, xy=None, fill=CREAM, gold=False, glow=None, glow_radius=18,
               shadow=(0, 0, 0, 170), shadow_offset=(0, 6), shadow_blur=10, tracking=0, glow_strength=1.0):
    """Draw text (with shadow/glow) on RGBA/RGB base. Returns (x, y, w, h)."""
    m = text_mask(text, fnt, tracking)
    w, h = m.size
    if center is not None:
        x, y = int(center[0] - w / 2), int(center[1] - h / 2)
    else:
        x, y = xy
    if base.mode != "RGBA":
        base_rgba = base.convert("RGBA")
    else:
        base_rgba = base
    pad = max(glow_radius * 3, shadow_blur * 3, 10)
    big = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    big.paste(m, (pad, pad))
    if shadow:
        sh = big.filter(ImageFilter.GaussianBlur(shadow_blur))
        layer = Image.new("RGBA", big.size, shadow[:3] + (0,))
        layer.putalpha(sh.point(lambda v: int(v * shadow[3] / 255)))
        base_rgba.alpha_composite(layer, (x - pad + shadow_offset[0], y - pad + shadow_offset[1]))
    if glow:
        gl = big.filter(ImageFilter.GaussianBlur(glow_radius))
        layer = Image.new("RGBA", big.size, glow[:3] + (0,))
        a = glow[3] if len(glow) > 3 else 200
        layer.putalpha(gl.point(lambda v: min(255, int(v * a / 255 * glow_strength))))
        base_rgba.alpha_composite(layer, (x - pad, y - pad))
    if gold:
        fill_img = gold_fill((w, h)).convert("RGBA")
    else:
        fill_img = Image.new("RGBA", (w, h), fill + (255,))
    fill_img.putalpha(m)
    base_rgba.alpha_composite(fill_img, (x, y))
    if base.mode != "RGBA":
        base.paste(base_rgba.convert(base.mode))
    return x, y, w, h


def rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return m


def glow_card(img, size, radius=28, border=(255, 214, 140), glow_color=(255, 190, 90), glow=26, border_w=4, fit="cover"):
    """Image inside a rounded card with a glowing border. Returns RGBA with padding = glow*2."""
    w, h = size
    content = cover_fit(img, w, h) if fit == "cover" else contain_fit(img, w, h)
    if content.size != (w, h):
        bg = cover_fit(img, w, h).filter(ImageFilter.GaussianBlur(18))
        bg = ImageEnhance.Brightness(bg).enhance(0.55)
        bg.paste(content, ((w - content.size[0]) // 2, (h - content.size[1]) // 2))
        content = bg
    pad = glow * 2
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ring = Image.new("L", out.size, 0)
    ImageDraw.Draw(ring).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), radius=radius, outline=255, width=border_w * 3)
    g = ring.filter(ImageFilter.GaussianBlur(glow))
    gl = Image.new("RGBA", out.size, glow_color + (0,))
    gl.putalpha(g.point(lambda v: min(255, v * 2)))
    out.alpha_composite(gl)
    c = content.convert("RGBA")
    c.putalpha(rounded_mask((w, h), radius))
    out.alpha_composite(c, (pad, pad))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), radius=radius, outline=border + (255,), width=border_w)
    return out


def portal(img, diameter, ring_color=(255, 205, 120), glow_color=(255, 170, 70), purple=True, glow=30, focus=(0.5, 0.45), seed=1):
    """Circular glowing portal with an image inside and sparkles. RGBA."""
    d = diameter
    pad = glow * 3
    size = d + pad * 2
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # outer glow
    ring = Image.new("L", (size, size), 0)
    ImageDraw.Draw(ring).ellipse((pad, pad, pad + d, pad + d), outline=255, width=14)
    if purple:
        pg = ring.filter(ImageFilter.GaussianBlur(glow * 1.6))
        pl = Image.new("RGBA", (size, size), (170, 90, 255, 0))
        pl.putalpha(pg.point(lambda v: min(255, int(v * 1.6))))
        out.alpha_composite(pl)
    gg = ring.filter(ImageFilter.GaussianBlur(glow * 0.6))
    gl = Image.new("RGBA", (size, size), glow_color + (0,))
    gl.putalpha(gg.point(lambda v: min(255, v * 3)))
    out.alpha_composite(gl)
    # content
    content = cover_fit(img, d, d, focus=focus).convert("RGBA")
    cm = Image.new("L", (d, d), 0)
    ImageDraw.Draw(cm).ellipse((0, 0, d - 1, d - 1), fill=255)
    # inner edge glow (light bleeding inwards)
    inner = Image.new("L", (d, d), 0)
    ImageDraw.Draw(inner).ellipse((0, 0, d - 1, d - 1), outline=255, width=max(6, d // 22))
    inner = inner.filter(ImageFilter.GaussianBlur(d / 18))
    content.putalpha(cm)
    out.alpha_composite(content, (pad, pad))
    il = Image.new("RGBA", (d, d), (255, 220, 160, 0))
    il.putalpha(ImageChops.multiply(inner, cm))
    out.alpha_composite(il, (pad, pad))
    # crisp ring
    dr = ImageDraw.Draw(out)
    dr.ellipse((pad, pad, pad + d, pad + d), outline=ring_color + (255,), width=5)
    dr.ellipse((pad + 7, pad + 7, pad + d - 7, pad + d - 7), outline=(255, 240, 210, 120), width=2)
    # sparkles along the ring
    rnd = random.Random(seed)
    for _ in range(int(d / 6)):
        ang = rnd.uniform(0, math.tau)
        r = d / 2 + rnd.gauss(0, d * 0.04)
        x = pad + d / 2 + math.cos(ang) * r
        y = pad + d / 2 + math.sin(ang) * r
        s = rnd.uniform(1.2, 4.2)
        a = int(rnd.uniform(120, 255))
        dr.ellipse((x - s, y - s, x + s, y + s), fill=(255, 235, 190, a))
    return out


def sparkle_layer(size, n=140, seed=7, color=(255, 220, 150), max_r=3.2, bokeh=12):
    w, h = size
    rnd = random.Random(seed)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.uniform(0.6, max_r)
        a = int(rnd.uniform(60, 230))
        d.ellipse((x - r, y - r, x + r, y + r), fill=color + (a,))
    glow = lay.filter(ImageFilter.GaussianBlur(3))
    glow.alpha_composite(lay)
    if bokeh:
        bk = Image.new("RGBA", size, (0, 0, 0, 0))
        bd = ImageDraw.Draw(bk)
        for _ in range(bokeh):
            x, y = rnd.uniform(0, w), rnd.uniform(0, h * 0.55)
            r = rnd.uniform(6, 16)
            a = int(rnd.uniform(18, 40))
            bd.ellipse((x - r, y - r, x + r, y + r), fill=color + (a,))
        glow.alpha_composite(bk.filter(ImageFilter.GaussianBlur(6)))
    return glow


def star(draw, cx, cy, r, color=(255, 240, 200, 255)):
    """4-point twinkle star."""
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.18
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    draw.polygon(pts, fill=color)
