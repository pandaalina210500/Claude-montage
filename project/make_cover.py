#!/usr/bin/env python3
"""Cover images (Reels / TikTok / Shorts) built from frames of the film itself.

python3 make_cover.py STILLS_DIR OUT_DIR
STILLS_DIR holds still_NNNN.png made by:  render_video.py STILLS_DIR --still 336 1200
Writes 1080x1920 JPG covers plus 1080x1440 previews of the Instagram profile-grid crop.
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "NotoSerifDisplay-Bold.ttf")
FONT_R = os.path.join(ROOT, "fonts", "NotoSerifDisplay-Regular.ttf")
W, H = 1080, 1920
GOLD_TOP, GOLD_BOT = np.array((252, 236, 186)), np.array((214, 152, 58))
IVORY = (250, 243, 233)


def tracked_width(font, text, track):
    return sum(font.getlength(c) for c in text) + track * (len(text) - 1)


def fit_font(path, text, max_w, track_em, start=220):
    size = start
    while size > 20:
        f = ImageFont.truetype(path, size)
        if tracked_width(f, text, track_em * size) <= max_w:
            return f, track_em * size
        size -= 2
    return f, track_em * size


def text_mask(text, font, track, cx, y):
    """white-on-black mask of tracked text, centred on cx, top of the caps at y."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    x = cx - tracked_width(font, text, track) / 2
    asc = font.getbbox("Н")[1]            # cap top offset inside the glyph box
    for c in text:
        d.text((x, y - asc), c, font=font, fill=255)
        x += font.getlength(c) + track
    return m


def gradient_fill(mask, y0, y1):
    t = np.clip((np.arange(H)[:, None] - y0) / max(1, (y1 - y0)), 0, 1)
    col = GOLD_TOP[None, None, :] * (1 - t[..., None]) + GOLD_BOT[None, None, :] * t[..., None]
    col = np.repeat(col, W, axis=1).astype(np.uint8)
    return Image.fromarray(col, "RGB"), mask


def put(base, mask, fill_rgb_img, shadow=0.85, glow=0.35, glow_col=(240, 190, 90)):
    m = np.asarray(mask, np.float32) / 255
    b = np.asarray(base, np.float32)
    sh = np.asarray(mask.filter(ImageFilter.GaussianBlur(9)), np.float32) / 255
    sh = np.roll(sh, (6, 3), (0, 1))
    b = b * (1 - shadow * sh[..., None])                                  # soft drop shadow
    gl = np.asarray(mask.filter(ImageFilter.GaussianBlur(22)), np.float32) / 255
    b = b + glow * gl[..., None] * np.array(glow_col)[None, None, :] * 0.6  # warm glow
    f = np.asarray(fill_rgb_img, np.float32)
    b = b * (1 - m[..., None]) + f * m[..., None]
    return Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))


def darken(img, y0, y1, amount, top=False):
    a = np.asarray(img, np.float32)
    y = np.arange(H)[:, None]
    t = np.clip((y - y0) / (y1 - y0), 0, 1) if not top else np.clip((y1 - y) / (y1 - y0), 0, 1)
    t = t * t * (3 - 2 * t)
    a = a * (1 - amount * t[..., None]) + np.array((6, 10, 26))[None, None, :] * amount * t[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def ornament(img, cx, y, half, col=(230, 190, 110)):
    d = ImageDraw.Draw(img)
    d.line([(cx - half, y), (cx - 28, y)], fill=col, width=3)
    d.line([(cx + 28, y), (cx + half, y)], fill=col, width=3)
    d.polygon([(cx, y - 11), (cx + 11, y), (cx, y + 11), (cx - 11, y)], fill=col)
    return img


def label(img, text, cy, size=44, track_em=0.32):
    f = ImageFont.truetype(FONT_R, size)
    tr = track_em * size
    m = text_mask(text, f, tr, W / 2, cy)
    fill = Image.new("RGB", (W, H), IVORY)
    return put(img, m, fill, shadow=0.7, glow=0.15), tracked_width(f, text, tr)


def title_block(img, y_top, line1="ЖЕТІ ҚАРАҚШЫНЫҢ", line2="ҚҰПИЯСЫ"):
    f1, t1 = fit_font(FONT, line1, 880, 0.06)
    f2, t2 = fit_font(FONT, line2, 800, 0.06, start=260)
    cap1 = f1.getbbox("Н")[3] - f1.getbbox("Н")[1]
    cap2 = f2.getbbox("Н")[3] - f2.getbbox("Н")[1]
    y2 = y_top + cap1 + int(0.42 * cap1)
    for text, f, tr, y, cap in ((line1, f1, t1, y_top, cap1), (line2, f2, t2, y2, cap2)):
        m = text_mask(text, f, tr, W / 2, y)
        fill, _ = gradient_fill(m, y, y + cap)
        img = put(img, m, fill)
    return img, y2 + cap2


def cover_ascension(still, out):
    img = Image.open(still).convert("RGB")
    img = darken(img, 1120, 1640, 0.85)                     # room for the title over the loot
    img = ornament(img, W // 2, 1222, 300)
    img, w = label(img, "ҚАЗАҚ АҢЫЗЫ", 1256)
    img, bottom = title_block(img, 1352)
    img.save(out)
    return out


def cover_riders(still, out):
    img = Image.open(still).convert("RGB")
    img = darken(img, 1150, 1640, 0.85)
    img = darken(img, 240, 560, 0.35, top=True)
    img, w = label(img, "ҚАЗАҚ АҢЫЗЫ", 330)
    img = ornament(img, W // 2, 404, 260)
    img, bottom = title_block(img, 1330)
    img.save(out)
    return out


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    outs = [cover_ascension(os.path.join(src, "still_1200.png"), os.path.join(dst, "cover_A_ascension_1080x1920.png")),
            cover_riders(os.path.join(src, "still_0336.png"), os.path.join(dst, "cover_B_riders_1080x1920.png"))]
    for o in outs:                                          # Instagram profile grid shows the centre 3:4
        Image.open(o).crop((0, 240, 1080, 1680)).convert("RGB").save(
            o.replace("_1080x1920.png", "_grid_preview_1080x1440.jpg"), quality=92)
        Image.open(o).convert("RGB").save(o.replace(".png", ".jpg"), quality=95)
        os.remove(o)                                        # keep the JPG (phones upload it directly)
    print("\n".join(o.replace(".png", ".jpg") for o in outs))
