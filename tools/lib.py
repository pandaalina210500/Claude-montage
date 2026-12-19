"""Shared graphics helpers for the RIZYQ SAUDA invitation render."""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/tmp/claude-0/s/390026207850/scratchpad"
FD = ROOT + "/fonts/"
FONTS = {
    "playfair": FD + "PlayfairDisplay[wght].ttf",
    "cormorant": FD + "CormorantGaramond[wght].ttf",
    "cormorant_i": FD + "CormorantGaramond-Italic[wght].ttf",
    "cormorant_sc": FD + "CormorantSC-Bold.ttf",
    "cinzel": FD + "Cinzel[wght].ttf",
    "montserrat": FD + "Montserrat[wght].ttf",
    "notoserif": FD + "NotoSerif[wdth,wght].ttf",
    "emoji": "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
}

NAVY = (20, 34, 74)
NAVY_DEEP = (14, 24, 56)
CREAM = (255, 246, 228)
GOLD_ON_CREAM = [(0.0, (146, 104, 38)), (0.33, (196, 152, 66)), (0.5, (226, 192, 112)), (0.66, (182, 136, 56)), (1.0, (126, 88, 30))]
GOLD_BRIGHT = [(0.0, (255, 240, 186)), (0.42, (246, 206, 116)), (0.55, (222, 168, 70)), (0.8, (246, 204, 120)), (1.0, (255, 232, 165))]
ORANGE = (243, 132, 33)


def font(name, size, wght=None):
    f = ImageFont.truetype(FONTS[name], size)
    if wght is not None:
        try:
            axes = f.get_variation_axes()
            vals = []
            for a in axes:
                nm = a.get("name", b"")
                nm = nm.decode() if isinstance(nm, bytes) else str(nm)
                if "eight" in nm or nm.lower().startswith("wght"):
                    vals.append(wght)
                else:
                    vals.append(a.get("default", 100))
            f.set_variation_by_axes(vals)
        except Exception:
            pass
    return f


def gradient_fill(h, w, stops):
    ys = np.linspace(0, 1, h)
    out = np.zeros((h, w, 3), np.float32)
    pos = [s[0] for s in stops]
    for c in range(3):
        col = np.interp(ys, pos, [s[1][c] for s in stops])
        out[:, :, c] = col[:, None]
    return out


def text_mask(text, fnt, tracking=0.0, pad=40, features=None):
    """Return L-mode mask (numpy float 0..1) and baseline offset; tracking in em."""
    asc, desc = fnt.getmetrics()
    if tracking == 0:
        w = int(fnt.getlength(text, features=features)) + 2 * pad
    else:
        w = int(sum(fnt.getlength(ch) for ch in text) + tracking * fnt.size * (len(text) - 1)) + 2 * pad
    h = asc + desc + 2 * pad
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    if tracking == 0:
        d.text((pad, pad), text, font=fnt, fill=255, features=features)
    else:
        x = pad
        for ch in text:
            d.text((x, pad), ch, font=fnt, fill=255)
            x += fnt.getlength(ch) + tracking * fnt.size
    m = np.asarray(im, np.float32) / 255.0
    return m


def crop_alpha(rgba, margin=4):
    a = rgba[:, :, 3]
    ys, xs = np.where(a > 0.003)
    if len(xs) == 0:
        return rgba, 0, 0
    y0, y1 = max(ys.min() - margin, 0), min(ys.max() + margin + 1, a.shape[0])
    x0, x1 = max(xs.min() - margin, 0), min(xs.max() + margin + 1, a.shape[1])
    return rgba[y0:y1, x0:x1].copy(), x0, y0


def styled_text(text, fnt, color=None, stops=None, tracking=0.0, emboss=False, shadow=None, glow=None, ink_box=False, features=None):
    """Render text to premultiplied RGBA float32. color: rgb tuple, or stops for gradient.
    shadow=(dx,dy,blur,alpha,rgb), glow=(blur,alpha,rgb). Returns (rgba, ink_x0, ink_y0, ink_w, ink_h) where ink box
    is the tight box of glyph ink inside the returned image (for layout)."""
    m = text_mask(text, fnt, tracking, features=features)
    h, w = m.shape
    ys, xs = np.where(m > 0.02)
    ink = (xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1)
    if stops is not None:
        g = np.zeros((h, w, 3), np.float32)
        y0, y1 = ink[1], ink[1] + ink[3]
        g[y0:y1] = gradient_fill(y1 - y0, w, stops)
        g[:y0] = g[y0]; g[y1:] = g[y1 - 1]
        rgb = g / 255.0
    else:
        rgb = np.ones((h, w, 3), np.float32) * (np.array(color, np.float32) / 255.0)
    out = np.zeros((h, w, 4), np.float32)
    layers = []
    if glow is not None:
        b, a, c = glow
        gm = cv2.GaussianBlur(m, (0, 0), b) * a
        layers.append((gm, np.array(c, np.float32) / 255.0))
    if shadow is not None:
        dx, dy, b, a, c = shadow
        sm = np.roll(np.roll(m, int(round(dy)), 0), int(round(dx)), 1)
        if b > 0:
            sm = cv2.GaussianBlur(sm, (0, 0), b)
        layers.append((sm * a, np.array(c, np.float32) / 255.0))
    if emboss:
        sm = cv2.GaussianBlur(np.roll(m, 2, 0), (0, 0), 0.8) * 0.33
        layers.append((sm, np.array((92, 62, 22), np.float32) / 255.0))
    for lm, lc in layers:
        out = over(out, np.dstack([lc[None, None, :] * lm[:, :, None], lm]))
    main = np.dstack([rgb * m[:, :, None], m])
    if emboss:
        hl = np.clip(m - np.roll(m, 1, 0), 0, 1) * 0.35
        main[:, :, :3] += hl[:, :, None] * (1 - main[:, :, :3]) * 0.8
    out = over(out, main)
    return out, ink


def over(dst, src):
    """Premultiplied alpha 'over'."""
    a = src[:, :, 3:4]
    return src + dst * (1 - a)


def paste_over(dst, src, x, y, alpha=1.0):
    """Composite premultiplied src onto premultiplied dst at integer x,y with global alpha (in place)."""
    H, W = dst.shape[:2]
    h, w = src.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return dst
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    if alpha < 1:
        s = s * alpha
    d = dst[y0:y1, x0:x1]
    d *= (1 - s[:, :, 3:4])
    d += s
    return dst


def paste_over_subpix(dst, src, x, y, alpha=1.0, scale=1.0):
    """Sub-pixel placement via warpAffine on a padded patch."""
    h, w = src.shape[:2]
    ix, iy = int(np.floor(x)), int(np.floor(y))
    fx, fy = x - ix, y - iy
    if scale == 1.0 and abs(fx) < 1e-3 and abs(fy) < 1e-3:
        return paste_over(dst, src, ix, iy, alpha)
    pw, ph = int(np.ceil(w * scale)) + 4, int(np.ceil(h * scale)) + 4
    M = np.float32([[scale, 0, fx + (w - w * scale) * 0], [0, scale, fy]])
    warped = cv2.warpAffine(src, M, (pw, ph), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return paste_over(dst, warped, ix, iy, alpha)


def rounded_rect_mask(w, h, r, ss=4):
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), r * ss, fill=255)
    im = im.resize((w, h), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ease_out(t, p=3):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** p


def ease_in(t, p=2):
    t = min(max(t, 0.0), 1.0)
    return t ** p


def ramp(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return min(max((t - a) / (b - a), 0.0), 1.0)


def sprite_star(size, rays=4, sharp=18.0, core=0.18):
    c = (size - 1) / 2
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    dx, dy = (x - c) / c, (y - c) / c
    r = np.sqrt(dx * dx + dy * dy) + 1e-6
    ang = np.arctan2(dy, dx)
    star = np.exp(-r * 3.2) * (np.abs(np.cos(ang * rays / 2)) ** sharp)
    glow = np.exp(-(r / core) ** 2) + 0.35 * np.exp(-(r / (core * 2.6)) ** 2)
    v = np.clip(star * 1.4 + glow, 0, 1) * np.clip(1 - r, 0, 1) ** 0.5
    return v.astype(np.float32)


def sprite_dot(size, hardness=2.0):
    c = (size - 1) / 2
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    r = np.sqrt((x - c) ** 2 + (y - c) ** 2) / c
    return np.clip(1 - r, 0, 1) ** hardness


def sprite_snowflake(size, ss=4, width=0.045):
    S = size * ss
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)
    c = S / 2
    L = S * 0.46
    lw = max(int(S * width), 1)
    for k in range(6):
        a = np.pi / 3 * k + np.pi / 2
        ex, ey = c + L * np.cos(a), c + L * np.sin(a)
        d.line((c, c, ex, ey), fill=255, width=lw)
        for frac, bl in ((0.45, 0.30), (0.7, 0.22), (0.88, 0.12)):
            px, py = c + L * frac * np.cos(a), c + L * frac * np.sin(a)
            for s in (-1, 1):
                b = a + s * np.pi / 4
                d.line((px, py, px + L * bl * np.cos(b), py + L * bl * np.sin(b)), fill=255, width=max(int(lw * 0.8), 1))
    r = S * 0.06
    d.ellipse((c - r, c - r, c + r, c + r), fill=255)
    im = im.resize((size, size), Image.LANCZOS)
    m = np.asarray(im, np.float32) / 255.0
    return m


def screen(base, add):
    return 1 - (1 - base) * (1 - np.clip(add, 0, 1))


def to_u8(img):
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)


def save_rgba(path, rgba):
    a = rgba[:, :, 3:4]
    rgb = np.where(a > 1e-4, rgba[:, :, :3] / np.maximum(a, 1e-4), 0)
    Image.fromarray(to_u8(np.dstack([rgb, a]))).save(path)


def load_rgba(path):
    im = np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255.0
    im[:, :, :3] *= im[:, :, 3:4]
    return im
