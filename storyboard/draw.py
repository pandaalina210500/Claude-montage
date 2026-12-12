# -*- coding: utf-8 -*-
"""Schematic storyboard thumbnails (PIL). Sketch-level frames: framing, staging,
expression and camera notation — not final art. Supersampled 2x for anti-aliasing."""
import math
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from subtitles import chunks, wrap

SS = 2
W, H = 360 * SS, 640 * SS

INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
DJ_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

NAVY = (28, 43, 72)
CREAM = (246, 236, 222)
CREAM2 = (253, 223, 186)
GOLD = (242, 182, 90)
CARAMEL = (188, 102, 32)
ORANGE = (254, 132, 61)
ORANGE_D = (214, 96, 38)
ESPRESSO = (55, 32, 23)
SKIN = (248, 214, 188)
SKIN_SH = (222, 168, 140)
HAIR = (110, 60, 34)
HAIR_D = (78, 42, 25)
HAIR_L = (164, 98, 54)
SHIRT = (232, 214, 192)
LAV = (172, 165, 186)
BROWN_L = (186, 146, 110)
LIP = (204, 98, 102)
RED = (226, 64, 52)


def F(path, px):
    return ImageFont.truetype(path, int(px))


def lerp(a, b, t):
    t = min(1.0, max(0.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def bez(p0, p1, p2, n=12):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in [i / n for i in range(n + 1)]]


def new_layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def comp(base, lay):
    base.alpha_composite(lay)


def glow(base, xy, r, color, alpha=120, blur=40):
    lay = new_layer()
    d = ImageDraw.Draw(lay)
    x, y = xy
    d.ellipse([x - r, y - r, x + r, y + r], fill=color + (alpha,))
    comp(base, lay.filter(ImageFilter.GaussianBlur(blur * SS)))


# ----------------------------------------------------------------- backgrounds
ZOOM = {"ECU": .45, "CU": .6, "MCU": .76, "MS": .9, "OTS": .85, "INSERT": .7}
BLUR = {"ECU": 14, "CU": 10, "MCU": 6, "MS": 2, "OTS": 4, "INSERT": 8}
DESK = {"WS": .70, "2S": .80, "MS": .74}


def bg_studio(size, monitor=False, dark=False, stars_on=False):
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    top, bot = ((22, 30, 50), (12, 18, 32)) if dark else ((46, 64, 104), (24, 36, 62))
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp(top, bot, y / H))
    # window with dusk + city (upper left)
    wx0, wy0, wx1, wy1 = .05 * W, .07 * H, .56 * W, .37 * H
    for y in range(int(wy0), int(wy1)):
        t = max(0.0, (y - wy0) / (wy1 - wy0))
        c = lerp((34, 52, 110), (238, 160, 118), t ** 1.7)
        if dark:
            c = lerp(c, (10, 14, 26), .7)
        d.line([(wx0, y), (wx1, y)], fill=c)
    for i, (bx, bh) in enumerate([(.06, .08), (.13, .12), (.21, .06), (.28, .15), (.37, .09), (.45, .13)]):
        d.rectangle([bx * W, wy1 - bh * H * .55, (bx + .07) * W, wy1], fill=(30, 36, 60))
        for k in range(3):
            if (i + k) % 2:
                yy = wy1 - (bh * .45 - .02 * k) * H
                d.rectangle([(bx + .02) * W, yy, (bx + .035) * W, yy + 6 * SS], fill=(250, 210, 140))
    d.rectangle([wx0, wy0, wx1, wy1], outline=(18, 24, 40), width=7 * SS)
    d.line([((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], fill=(18, 24, 40), width=5 * SS)
    d.line([(wx0, (wy0 + wy1) / 2), (wx1, (wy0 + wy1) / 2)], fill=(18, 24, 40), width=5 * SS)
    # framed poster (upper right)
    d.rounded_rectangle([.66 * W, .08 * H, .93 * W, .2 * H], 6 * SS, fill=(236, 214, 186), outline=(150, 96, 52), width=4 * SS)
    d.ellipse([.74 * W, .11 * H, .85 * W, .17 * H], fill=ORANGE)
    # shelf with books + plant
    sy = .3 * H
    d.rectangle([.6 * W, sy, .98 * W, sy + 7 * SS], fill=(120, 74, 40))
    x = .62 * W
    for c, bw, bh in [(CARAMEL, 14, 52), (CREAM2, 10, 44), (NAVY, 16, 58), (ORANGE, 11, 40), (LAV, 13, 50)]:
        d.rectangle([x, sy - bh * SS, x + bw * SS, sy], fill=c)
        x += (bw + 3) * SS
    for (px, py, r) in [(.9, .265, 22), (.94, .25, 18), (.86, .25, 16), (.91, .235, 15)]:
        d.ellipse([px * W - r * SS, py * H - r * SS, px * W + r * SS, py * H + r * SS], fill=(84, 120, 84))
    d.rectangle([.87 * W, .27 * H, .95 * W, sy], fill=(226, 206, 180))
    # lamp + warm glow (right)
    if not dark:
        glow(img, (.82 * W, .4 * H), .4 * W, (255, 196, 110), 110, 45)
    d = ImageDraw.Draw(img)
    d.line([(.86 * W, .74 * H), (.86 * W, .46 * H), (.8 * W, .4 * H)], fill=(60, 50, 44), width=6 * SS)
    d.polygon([(.74 * W, .38 * H), (.86 * W, .38 * H), (.9 * W, .42 * H), (.7 * W, .42 * H)],
              fill=(250, 214, 140) if not dark else (90, 80, 70))
    if monitor:
        draw_monitor(img, (.05 * W, .1 * H, .95 * W, .44 * H), stars_on)
    dy = DESK.get(size, .76) * H
    d = ImageDraw.Draw(img)
    d.rectangle([0, dy, W, H], fill=(108, 64, 36))
    d.line([(0, dy), (W, dy)], fill=(176, 112, 62), width=5 * SS)
    z = ZOOM.get(size)
    if z:
        cw, ch = W * z, H * z
        cx, cy = W * .5, H * .38
        img = img.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))).resize((W, H), Image.LANCZOS)
    b = BLUR.get(size, 0)
    if b:
        img = img.filter(ImageFilter.GaussianBlur(b * SS))
    return img


def draw_monitor(img, box, stars_on=False):
    x0, y0, x1, y1 = box
    glow(img, ((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) * .55, (120, 170, 255), 70, 40)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, 10 * SS, fill=(14, 18, 30), outline=(70, 80, 104), width=4 * SS)
    ix0, iy0, ix1, iy1 = x0 + 12 * SS, y0 + 12 * SS, x1 - 12 * SS, y1 - 12 * SS
    d.rectangle([ix0, iy0, ix1, iy1], fill=(22, 30, 52))
    # clip thumbnails
    n = 4
    tw = (ix1 - ix0 - 10 * SS * (n + 1)) / n
    th = (iy1 - iy0) * .42
    for i in range(n):
        tx = ix0 + 10 * SS + i * (tw + 10 * SS)
        ty = iy0 + 10 * SS
        c1, c2 = [((250, 190, 120), (120, 70, 90)), ((120, 160, 210), (40, 50, 90)),
                  ((240, 150, 90), (90, 40, 40)), ((200, 210, 170), (70, 90, 80))][i]
        for yy in range(int(th)):
            d.line([(tx, ty + yy), (tx + tw, ty + yy)], fill=lerp(c1, c2, yy / th))
        d.ellipse([tx + tw * .55, ty + th * .2, tx + tw * .75, ty + th * .45], fill=lerp(c1, (255, 255, 255), .5))
        d.polygon([(tx, ty + th), (tx + tw * .4, ty + th * .55), (tx + tw * .7, ty + th * .8), (tx + tw, ty + th * .6), (tx + tw, ty + th)],
                  fill=lerp(c2, (0, 0, 0), .3))
        if stars_on and i != 1:
            star(d, tx + tw - 14 * SS, ty + 14 * SS, 10 * SS, GOLD)
    # timeline
    ty = iy0 + th + 26 * SS
    tracks = [(ORANGE, [(0, .18), (.2, .42), (.45, .6), (.64, .9)]),
              (CARAMEL, [(.05, .3), (.34, .55), (.58, .8)]),
              (LAV, [(0, .25), (.3, .7), (.74, 1)])]
    tl = ix1 - ix0 - 20 * SS
    for k, (c, segs) in enumerate(tracks):
        yy = ty + k * 22 * SS
        for a, b in segs:
            d.rounded_rectangle([ix0 + 10 * SS + a * tl, yy, ix0 + 10 * SS + b * tl - 3 * SS, yy + 16 * SS], 3 * SS, fill=c)
    wy = ty + 3 * 22 * SS + 14 * SS
    for i in range(0, int(tl), 5 * SS):
        a = abs(math.sin(i * .021) * math.cos(i * .007)) * 14 * SS + 2 * SS
        d.line([(ix0 + 10 * SS + i, wy - a), (ix0 + 10 * SS + i, wy + a)], fill=(120, 200, 190), width=2 * SS)
    px = ix0 + 10 * SS + tl * .52
    d.line([(px, ty - 8 * SS), (px, wy + 16 * SS)], fill=GOLD, width=3 * SS)


def bg_panel():
    img = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(img)
    for x in range(0, W, 28 * SS):
        for y in range(0, H, 28 * SS):
            d.ellipse([x - 2 * SS, y - 2 * SS, x + 2 * SS, y + 2 * SS], fill=(226, 212, 194))
    glow(img, (W * .5, H * .5), W * .4, (255, 255, 255), 120, 60)
    return img


# ----------------------------------------------------------------- primitives
def star(d, x, y, r, color, points=5, inner=.45):
    pts = []
    for i in range(points * 2):
        a = -math.pi / 2 + i * math.pi / points
        rr = r if i % 2 == 0 else r * inner
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=color)


def sparkle(d, x, y, r, color):
    d.polygon([(x, y - r), (x + r * .22, y - r * .22), (x + r, y), (x + r * .22, y + r * .22),
               (x, y + r), (x - r * .22, y + r * .22), (x - r, y), (x - r * .22, y - r * .22)], fill=color)


def chip(d, x, y, text, size=17, fg=CREAM, bg=NAVY, outline=None, anchor="lt", pad=10, font=DJ_B):
    f = F(font, size * SS)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l + 2 * pad * SS, b - t + 1.3 * pad * SS
    if anchor == "mt":
        x -= w / 2
    elif anchor == "rt":
        x -= w
    d.rounded_rectangle([x, y, x + w, y + h], h / 2, fill=bg, outline=outline, width=3 * SS if outline else 0)
    d.text((x + pad * SS - l, y + .65 * pad * SS - t), text, font=f, fill=fg)
    return w, h


def arrow(d, p0, p1, color, width=5, head=14):
    d.line([p0, p1], fill=color, width=width * SS)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    hs = head * SS
    d.polygon([p1, (p1[0] - hs * math.cos(a - .45), p1[1] - hs * math.sin(a - .45)),
               (p1[0] - hs * math.cos(a + .45), p1[1] - hs * math.sin(a + .45))], fill=color)


# ----------------------------------------------------------------- Claude
CL_SIZE = {"ECU": (1.2, None, .44), "CU": (.86, None, .46), "MCU": (.66, .76, None), "MS": (.48, .74, None),
           "2S": (.36, .80, None), "WS": (.22, .70, None), "INSERT": (.5, .76, None), "OTS": (.5, .74, None),
           "SPLIT": (.4, None, .71)}
BLUSH = {"pill", "arc", "star", "chev", "o"}


def draw_claude(img, cx, size, eyes, mouth, mug=False, seam_glow=False, arm_up=False, dy=0):
    hf, base, eyey = CL_SIZE[size]
    h = hf * W
    bw = bh = .9 * h
    if base is None:  # framed on the eyes
        top = (eyey + dy) * H - .42 * bh
    else:
        top = (base + dy) * H - h
    bot = top + bh
    lay = new_layer()
    d = ImageDraw.Draw(lay)
    x0, x1 = cx - bw / 2, cx + bw / 2
    # shadow + legs
    d.ellipse([cx - bw * .55, bot + .08 * h, cx + bw * .55, bot + .14 * h], fill=(0, 0, 0, 70))
    for s in (-1, 1):
        d.rounded_rectangle([cx + s * bw * .22 - bw * .09, bot - 4 * SS, cx + s * bw * .22 + bw * .09, bot + .1 * h],
                            bw * .04, fill=ORANGE_D)
    # arms
    for s in (-1, 1):
        ax = cx + s * bw * .5
        if arm_up and s == 1:
            d.ellipse([ax - bw * .02, top + bh * .08, ax + bw * .18, top + bh * .32], fill=ORANGE_D)
        else:
            d.ellipse([ax - bw * .1, top + bh * .52, ax + bw * .1, top + bh * .8], fill=ORANGE_D)
    # body
    r = bw * .2
    d.rounded_rectangle([x0, top, x1, bot], r, fill=ORANGE_D)
    d.rounded_rectangle([x0, top, x1 - bw * .05, bot - bh * .04], r, fill=ORANGE)
    d.rounded_rectangle([x0 + bw * .08, top + bh * .05, x0 + bw * .45, top + bh * .2], bw * .07, fill=(255, 160, 100))
    # glowing seam
    sc = (255, 214, 120) if seam_glow else (246, 180, 92)
    d.rounded_rectangle([x0 + bw * .04, top + bh * .04, x1 - bw * .09, bot - bh * .08], r * .8,
                        outline=sc, width=max(2, int(bw * (.018 if seam_glow else .009))))
    # headphones
    bwid = max(3, int(bw * .07))
    d.arc([cx - bw * .6, top - bh * .22, cx + bw * .6, top + bh * .62], 196, 344, fill=ESPRESSO, width=bwid)
    for s in (-1, 1):
        ex = x0 if s < 0 else x1 - bw * .05
        d.rounded_rectangle([ex - bw * .1, top + bh * .2, ex + bw * .1, top + bh * .56], bw * .08, fill=ESPRESSO)
        sparkle(d, ex, top + bh * .38, bw * .06, ORANGE)
    # face
    fx = cx - bw * .025
    ey = top + bh * .42
    ew, eh = bw * .09, bw * .21
    for s in (-1, 1):
        ex = fx + s * bw * .17
        k = eyes
        if k == "twitch" and s == 1:
            d.rounded_rectangle([ex - ew / 2, ey - eh * .12, ex + ew / 2, ey + eh * .12], ew * .3, fill=ESPRESSO)
            for j in range(3):
                d.line([(ex + ew * (1 + j * .5), ey - eh * .5), (ex + ew * (1.3 + j * .5), ey - eh * .3)], fill=ESPRESSO, width=max(2, int(ew * .15)))
        elif k in ("pill", "twitch"):
            d.rounded_rectangle([ex - ew / 2, ey - eh / 2, ex + ew / 2, ey + eh / 2], ew / 2, fill=ESPRESSO)
            d.ellipse([ex - ew * .25, ey - eh * .38, ex + ew * .05, ey - eh * .22], fill=(255, 255, 255))
        elif k == "o":
            d.ellipse([ex - ew * .8, ey - eh * .62, ex + ew * .8, ey + eh * .62], fill=ESPRESSO)
            d.ellipse([ex - ew * .45, ey - eh * .45, ex - ew * .05, ey - eh * .22], fill=(255, 255, 255))
        elif k == "arc":
            d.arc([ex - ew * 1.1, ey - eh * .35, ex + ew * 1.1, ey + eh * .55], 200, 340, fill=ESPRESSO, width=max(3, int(ew * .45)))
        elif k == "chev":
            sx = -s
            d.line([(ex - sx * ew * .9, ey - eh * .35), (ex + sx * ew * .6, ey), (ex - sx * ew * .9, ey + eh * .35)],
                   fill=ESPRESSO, width=max(3, int(ew * .42)), joint="curve")
        elif k == "star":
            star(d, ex, ey, eh * .55, ESPRESSO)
            star(d, ex, ey, eh * .22, GOLD)
        elif k == "flat":
            d.rounded_rectangle([ex - ew * 1.0, ey, ex + ew * 1.0, ey + ew * .45], ew * .2, fill=ESPRESSO)
        elif k == "scan":
            for j in range(3):
                yy = ey - eh * .3 + j * eh * .3
                d.rounded_rectangle([ex - ew * 1.1, yy, ex + ew * 1.1, yy + ew * .28], ew * .1, fill=(255, 220, 130))
        elif k == "boot":
            d.rounded_rectangle([ex - ew / 2, ey - eh * .08, ex + ew / 2, ey + eh * .08], ew * .2, fill=(255, 226, 150))
    if eyes == "glasses":
        cell = bw * .045
        gx0 = fx - bw * .34
        rows = ["XXXXXXXXXXXXXXX", " XXXX   XXXX  ", " XXXX   XXXX  ", "  XX     XX   "]
        for ri, row in enumerate(rows):
            for ci, ch in enumerate(row):
                if ch == "X":
                    d.rectangle([gx0 + ci * cell, ey - eh * .35 + ri * cell, gx0 + (ci + 1) * cell, ey - eh * .35 + (ri + 1) * cell], fill=(10, 10, 12))
        d.rectangle([gx0 + 2 * cell, ey - eh * .35 + cell, gx0 + 3 * cell, ey - eh * .35 + 2 * cell], fill=(255, 255, 255))
        d.rectangle([gx0 + 9 * cell, ey - eh * .35 + cell, gx0 + 10 * cell, ey - eh * .35 + 2 * cell], fill=(255, 255, 255))
    if eyes in BLUSH:
        for s in (-1, 1):
            bx = fx + s * bw * .29
            by = ey + eh * .62
            q = bw * .035
            d.rectangle([bx - q * 1.1, by, bx - q * .1, by + q], fill=(246, 108, 96))
            d.rectangle([bx + q * .1, by, bx + q * 1.1, by + q], fill=(246, 108, 96))
    my = top + bh * .68
    mw = bw * .14
    lw = max(3, int(bw * .02))
    if mouth == "smile":
        d.arc([fx - mw / 2, my - mw * .5, fx + mw / 2, my + mw * .3], 20, 160, fill=ESPRESSO, width=lw)
    elif mouth == "smirk":
        d.line(bez((fx - mw * .5, my), (fx + mw * .1, my + mw * .2), (fx + mw * .6, my - mw * .25)), fill=ESPRESSO, width=lw, joint="curve")
    elif mouth == "open":
        d.chord([fx - mw * .55, my - mw * .35, fx + mw * .55, my + mw * .55], 0, 180, fill=ESPRESSO)
        d.chord([fx - mw * .28, my + mw * .1, fx + mw * .28, my + mw * .5], 180, 360, fill=(236, 110, 100))
    elif mouth == "flat":
        d.line([(fx - mw * .4, my), (fx + mw * .4, my)], fill=ESPRESSO, width=lw)
    elif mouth == "o":
        d.ellipse([fx - mw * .22, my - mw * .2, fx + mw * .22, my + mw * .35], fill=ESPRESSO)
    if mug:
        mx, my2 = x1 + bw * .06, top + bh * .5
        mwid, mh = bw * .26, bw * .3
        d.arc([mx + mwid * .7, my2 + mh * .2, mx + mwid * 1.15, my2 + mh * .7], 270, 90, fill=(240, 240, 236), width=max(3, int(bw * .03)))
        d.rounded_rectangle([mx, my2, mx + mwid, my2 + mh], bw * .03, fill=(250, 248, 244))
        sparkle(d, mx + mwid * .5, my2 + mh * .5, mwid * .28, ORANGE)
        d.ellipse([mx - bw * .08, my2 + mh * .35, mx + bw * .08, my2 + mh * .75], fill=ORANGE_D)
    comp(img, lay)


# ----------------------------------------------------------------- Alina
AL_SIZE = {"ECU": (1.05, .44), "CU": (.66, .4), "MCU": (.48, .36), "MS": (.34, .34), "2S": (.27, .4),
           "WS": (.17, .5), "OTS": (.62, .74), "INSERT": (.42, .4), "SPLIT": (.42, .5)}
MOUTH_OF = {"smile": "smile", "laugh": "laugh", "wink": "smile", "frown": "pout", "focus": "small",
            "open": "open", "o": "o", "smirk": "smirk"}


def _wavy(d, pts, r, color):
    for (x, y) in pts:
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _lock(d, x, y0, y1, w0, w1, amp, phase, color, n=16):
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        xc = x + amp * math.sin(t * 7 + phase)
        w = (w0 + (w1 - w0) * t) / 2
        left.append((xc - w, y))
        right.append((xc + w, y))
    d.polygon(left + right[::-1], fill=color)
    xe = (left[-1][0] + right[-1][0]) / 2
    d.ellipse([xe - w1 / 2, y1 - w1 / 2, xe + w1 / 2, y1 + w1 / 2], fill=color)


def _hand(d, x, y, s, fingers=0, angle=0):
    d.ellipse([x - s * .5, y - s * .6, x + s * .5, y + s * .6], fill=SKIN, outline=SKIN_SH, width=max(1, int(s * .05)))
    d.ellipse([x - s * .75, y - s * .05, x - s * .3, y + s * .35], fill=SKIN, outline=SKIN_SH, width=max(1, int(s * .05)))
    for i in range(fingers):
        fx = x - s * .3 + i * s * .3
        d.rounded_rectangle([fx - s * .12, y - s * 1.2, fx + s * .12, y - s * .4], s * .12, fill=SKIN, outline=SKIN_SH, width=max(1, int(s * .05)))


def _plaid(lay, box_mask, hh):
    pl = new_layer()
    d = ImageDraw.Draw(pl)
    d.rectangle([0, 0, W, H], fill=SHIRT + (255,))
    step = hh * .2
    x = 0
    while x < W:
        d.rectangle([x, 0, x + step * .28, H], fill=LAV + (255,))
        d.line([(x + step * .55, 0), (x + step * .55, H)], fill=BROWN_L + (255,), width=max(1, int(hh * .012)))
        x += step
    y = 0
    while y < H:
        d.rectangle([0, y, W, y + step * .24], fill=(196, 168, 150, 200))
        d.line([(0, y + step * .6), (W, y + step * .6)], fill=BROWN_L + (255,), width=max(1, int(hh * .012)))
        y += step
    lay.paste(pl, (0, 0), box_mask)


def draw_alina(img, cx, size, expr, pose, speaking=False, dy=0):
    hh, cyf = AL_SIZE[size]
    hh *= W
    cy = (cyf + dy) * H
    if pose == "back":
        return draw_alina_back(img, cx, cy, hh)
    lay = new_layer()
    d = ImageDraw.Draw(lay)
    fw = .78 * hh
    # back hair mass + long hair
    d.ellipse([cx - .62 * hh, cy - .64 * hh, cx + .62 * hh, cy + .55 * hh], fill=HAIR_D)
    for s in (-1, 1):
        _wavy(d, [(cx + s * (.52 * hh + .05 * hh * math.sin(i * 1.9)), cy + .1 * hh + i * .2 * hh) for i in range(9)], .2 * hh, HAIR_D)
    # torso
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([cx - .98 * hh, cy + .64 * hh, cx + .98 * hh, cy + 4.2 * hh], .4 * hh, fill=255)
    d.rectangle([cx - .14 * hh, cy + .3 * hh, cx + .14 * hh, cy + .8 * hh], fill=SKIN_SH)
    _plaid(lay, mask, hh)
    d = ImageDraw.Draw(lay)
    d.polygon([(cx - .25 * hh, cy + .66 * hh), (cx + .25 * hh, cy + .66 * hh), (cx + .3 * hh, cy + 4.2 * hh), (cx - .3 * hh, cy + 4.2 * hh)], fill=(252, 250, 246))
    d.polygon([(cx - .16 * hh, cy + .66 * hh), (cx + .16 * hh, cy + .66 * hh), (cx, cy + 1.0 * hh)], fill=SKIN)
    for s in (-1, 1):
        d.line([(cx + s * .25 * hh, cy + .66 * hh), (cx + s * .3 * hh, cy + 4.2 * hh)], fill=(150, 120, 100), width=max(1, int(hh * .02)))
    for i in range(3):
        by = cy + (1.25 + i * .55) * hh
        d.ellipse([cx - .36 * hh, by - .05 * hh, cx - .26 * hh, by + .05 * hh], fill=(150, 96, 56))
    d.arc([cx - .16 * hh, cy + .5 * hh, cx + .16 * hh, cy + 1.02 * hh], 30, 150, fill=(200, 200, 210), width=max(1, int(hh * .012)))
    d.ellipse([cx - .035 * hh, cy + .98 * hh, cx + .035 * hh, cy + 1.05 * hh], fill=(214, 214, 222))
    # front locks over shoulders: tapered wavy strands
    for s in (-1, 1):
        for (off, w0, ph, col) in [(.52, .2, 2.2, HAIR_D), (.41, .3, 0.0, HAIR)]:
            _lock(d, cx + s * off * hh, cy + .15 * hh, cy + (1.55 + .1 * ph) * hh, w0 * hh, .07 * hh, .05 * hh, ph + (s > 0), col)
        for k in range(2):
            x = cx + s * (.38 + .08 * k) * hh
            d.line([(x + .04 * hh * math.sin(t * 4 + k), cy + (.3 + t) * hh) for t in [i / 12 for i in range(13)]],
                   fill=HAIR_L, width=max(1, int(hh * .018)), joint="curve")
    # face
    d.ellipse([cx - fw / 2, cy - .5 * hh, cx + fw / 2, cy + .5 * hh], fill=SKIN)
    bl = new_layer()
    bd = ImageDraw.Draw(bl)
    for s in (-1, 1):
        bd.ellipse([cx + s * .24 * hh - .09 * hh, cy + .12 * hh, cx + s * .24 * hh + .09 * hh, cy + .26 * hh], fill=(240, 130, 120, 90))
    lay.alpha_composite(bl.filter(ImageFilter.GaussianBlur(max(1, hh * .03))))
    d = ImageDraw.Draw(lay)
    # bangs / hair cap with side part
    cap = [(cx + .48 * hh * math.cos(math.radians(a)), cy - .08 * hh + .56 * hh * math.sin(math.radians(a))) for a in range(180, 361, 8)]
    cap += bez((cx + .47 * hh, cy + .05 * hh), (cx + .3 * hh, cy - .42 * hh), (cx - .1 * hh, cy - .4 * hh))
    cap += bez((cx - .1 * hh, cy - .4 * hh), (cx - .38 * hh, cy - .25 * hh), (cx - .47 * hh, cy + .1 * hh))
    d.polygon(cap, fill=HAIR)
    for s in (-1, 1):
        d.line(bez((cx + s * .46 * hh, cy - .15 * hh), (cx + s * .46 * hh, cy + .2 * hh), (cx + s * .36 * hh, cy + .5 * hh)), fill=HAIR, width=max(2, int(hh * .1)), joint="curve")
    d.line(bez((cx - .02 * hh, cy - .5 * hh), (cx + .2 * hh, cy - .4 * hh), (cx + .36 * hh, cy - .12 * hh)), fill=HAIR_L, width=max(1, int(hh * .025)))
    # brows
    by0 = cy - .14 * hh
    braise = {"open": -.05, "o": -.07, "laugh": -.02, "frown": .02, "focus": .015}.get(expr, 0) * hh
    for s in (-1, 1):
        inner = .07 * hh
        tilt = {"frown": .045, "focus": .02}.get(expr, 0) * hh
        r1 = braise - (.06 * hh if (expr == "smirk" and s == 1) else 0)
        p_in = (cx + s * inner, by0 + r1 + tilt)
        p_mid = (cx + s * .2 * hh, by0 + r1 - .05 * hh)
        p_out = (cx + s * .31 * hh, by0 + r1 + .01 * hh)
        d.line(bez(p_in, p_mid, p_out, 8), fill=(70, 38, 24), width=max(2, int(hh * .045)), joint="curve")
    # eyes
    ey = cy + .03 * hh
    for s in (-1, 1):
        ex = cx + s * .19 * hh
        closed = expr == "laugh" or (expr == "wink" and s == 1)
        ew, eh = .2 * hh, .13 * hh
        if expr in ("open", "o"):
            ew, eh = ew * 1.06, eh * 1.25
        lw = max(2, int(hh * .022))
        if closed:
            d.arc([ex - ew / 2, ey - eh * .4, ex + ew / 2, ey + eh * .9], 200, 340, fill=(30, 20, 16), width=lw)
            continue
        em = Image.new("L", (W, H), 0)
        ImageDraw.Draw(em).ellipse([ex - ew / 2, ey - eh / 2, ex + ew / 2, ey + eh / 2], fill=255)
        el = new_layer()
        ed = ImageDraw.Draw(el)
        ed.rectangle([ex - ew, ey - eh, ex + ew, ey + eh], fill=(252, 250, 246))
        look = .025 * hh if expr == "smirk" else 0
        ir = .062 * hh
        ed.ellipse([ex + look - ir, ey - ir * .9, ex + look + ir, ey + ir * 1.1], fill=(112, 64, 32))
        ed.ellipse([ex + look - ir * .5, ey - ir * .4, ex + look + ir * .5, ey + ir * .6], fill=(32, 20, 14))
        ed.ellipse([ex + look - ir * .55, ey - ir * .75, ex + look - ir * .15, ey - ir * .35], fill=(255, 255, 255))
        if expr in ("frown", "focus", "smirk"):
            k = {"frown": .42, "focus": .3, "smirk": .38}[expr]
            ed.rectangle([ex - ew, ey - eh, ex + ew, ey - eh / 2 + k * eh], fill=SKIN)
        if expr in ("smile", "wink"):
            ed.ellipse([ex - ew * .6, ey + eh * .22, ex + ew * .6, ey + eh * 1.3], fill=SKIN)
        lay.paste(el, (0, 0), em)
        d = ImageDraw.Draw(lay)
        lidy = ey - eh / 2 + ({"frown": .42, "focus": .3, "smirk": .38}.get(expr, 0)) * eh
        d.arc([ex - ew / 2, lidy, ex + ew / 2, lidy + eh], 190, 350, fill=(24, 16, 12), width=lw)
        ox = ex + s * ew / 2
        d.line([(ox - s * ew * .05, lidy + eh * .45), (ox + s * ew * .22, lidy + eh * .15)], fill=(24, 16, 12), width=lw)
    # nose
    d.arc([cx - .04 * hh, cy + .1 * hh, cx + .05 * hh, cy + .22 * hh], 20, 160, fill=SKIN_SH, width=max(1, int(hh * .018)))
    # beauty marks (image-left above lip; image-right by the nose)
    mr = max(1, hh * .009)
    for (mx, my) in [(cx - .115 * hh, cy + .262 * hh), (cx - .09 * hh, cy + .248 * hh), (cx + .12 * hh, cy + .15 * hh)]:
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(92, 52, 40))
    # mouth
    m = MOUTH_OF.get(expr, "smile")
    if speaking and m in ("smile", "pout", "small", "smirk"):
        m = "talk"
    my = cy + .32 * hh
    mw = .17 * hh
    lw = max(2, int(hh * .024))
    if m == "smile":
        d.arc([cx - mw / 2, my - .07 * hh, cx + mw / 2, my + .04 * hh], 20, 160, fill=LIP, width=lw)
    elif m in ("open", "laugh", "talk"):
        k = {"open": .09, "laugh": .12, "talk": .055}[m]
        d.chord([cx - mw / 2, my - .045 * hh, cx + mw / 2, my + k * hh], 0, 180, fill=(110, 38, 44), outline=LIP, width=lw)
        d.rectangle([cx - mw * .32, my - .005 * hh, cx + mw * .32, my + .018 * hh], fill=(250, 250, 248))
    elif m == "o":
        d.ellipse([cx - .045 * hh, my - .035 * hh, cx + .045 * hh, my + .075 * hh], fill=(110, 38, 44), outline=LIP, width=lw)
    elif m == "pout":
        d.line(bez((cx - mw * .35, my + .02 * hh), (cx, my - .015 * hh), (cx + mw * .35, my + .02 * hh)), fill=LIP, width=lw)
    elif m == "small":
        d.line([(cx - mw * .3, my + .01 * hh), (cx + mw * .3, my + .01 * hh)], fill=LIP, width=lw)
    elif m == "smirk":
        d.line(bez((cx - mw * .45, my + .02 * hh), (cx + mw * .05, my + .04 * hh), (cx + mw * .5, my - .03 * hh)), fill=LIP, width=lw)
    # poses
    hs = .3 * hh
    if pose == "talk":
        d.line([(cx + .9 * hh, cy + 2.4 * hh), (cx + .85 * hh, cy + 1.05 * hh)], fill=SKIN, width=int(.17 * hh))
        _hand(d, cx + .85 * hh, cy + .95 * hh, hs)
    elif pose == "count":
        d.line([(cx + .85 * hh, cy + 2.4 * hh), (cx + .78 * hh, cy + 1.0 * hh)], fill=SKIN, width=int(.17 * hh))
        _hand(d, cx + .78 * hh, cy + .92 * hh, hs, fingers=3)
    elif pose == "chin":
        d.line([(cx + .45 * hh, cy + 2.4 * hh), (cx + .1 * hh, cy + .66 * hh)], fill=SKIN, width=int(.17 * hh))
        d.ellipse([cx - .16 * hh, cy + .46 * hh, cx + .2 * hh, cy + .66 * hh], fill=SKIN, outline=SKIN_SH, width=max(1, int(hh * .015)))
    elif pose == "cheeks":
        for s in (-1, 1):
            d.line([(cx + s * .7 * hh, cy + 2.4 * hh), (cx + s * .42 * hh, cy + .4 * hh)], fill=SKIN, width=int(.17 * hh))
            d.ellipse([cx + s * .38 * hh - .1 * hh, cy - .02 * hh, cx + s * .38 * hh + .1 * hh, cy + .34 * hh], fill=SKIN, outline=SKIN_SH, width=max(1, int(hh * .015)))
    if pose == "chair":
        lay = lay.rotate(-9, center=(cx, cy + 1.5 * hh), resample=Image.BICUBIC)
        d = ImageDraw.Draw(lay)
        for k in range(3):
            r = (1.2 + .18 * k) * hh
            d.arc([cx - r, cy + 1.2 * hh - r, cx + r, cy + 1.2 * hh + r], 200 + k * 4, 235 + k * 4, fill=(255, 255, 255, 170), width=max(2, int(hh * .03)))
            d.arc([cx - r, cy + 1.2 * hh - r, cx + r, cy + 1.2 * hh + r], 305 - k * 4, 340 - k * 4, fill=(255, 255, 255, 170), width=max(2, int(hh * .03)))
    comp(img, lay)
    return hh, cy


def draw_alina_back(img, cx, cy, hh):
    lay = new_layer()
    d = ImageDraw.Draw(lay)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([cx - 1.05 * hh, cy + .55 * hh, cx + 1.05 * hh, cy + 4 * hh], .45 * hh, fill=255)
    _plaid(lay, mask, hh)
    d = ImageDraw.Draw(lay)
    d.ellipse([cx - .6 * hh, cy - .62 * hh, cx + .6 * hh, cy + .6 * hh], fill=HAIR)
    d.rounded_rectangle([cx - .6 * hh, cy, cx + .6 * hh, cy + 1.9 * hh], .5 * hh, fill=HAIR)
    _wavy(d, [(cx + s * .55 * hh, cy + .4 * hh + i * .25 * hh) for s in (-1, 1) for i in range(6)], .14 * hh, HAIR)
    for i in range(6):
        x = cx - .4 * hh + i * .16 * hh
        d.line(bez((x, cy - .3 * hh), (x + .06 * hh, cy + .5 * hh), (x - .02 * hh, cy + 1.6 * hh)), fill=HAIR_L, width=max(1, int(hh * .02)))
    d.rounded_rectangle([cx - .14 * hh, cy - .02 * hh, cx + .14 * hh, cy + .1 * hh], .03 * hh, fill=(232, 182, 80), outline=(170, 120, 40), width=max(1, int(hh * .012)))
    comp(img, lay)


# ----------------------------------------------------------------- overlays
def cam_notation(img, cam, act):
    d = ImageDraw.Draw(img)
    c = cam.lower()
    col = GOLD
    if "crash" in c:
        col = RED
    if any(k in c for k in ("наезд", "zoom", "dolly")):
        k = .17
        ix0, iy0, ix1, iy1 = W * k, H * k, W * (1 - k), H * (1 - k)
        for x in range(int(ix0), int(ix1), 24 * SS):
            d.line([(x, iy0), (x + 12 * SS, iy0)], fill=col, width=3 * SS)
            d.line([(x, iy1), (x + 12 * SS, iy1)], fill=col, width=3 * SS)
        for y in range(int(iy0), int(iy1), 24 * SS):
            d.line([(ix0, y), (ix0, y + 12 * SS)], fill=col, width=3 * SS)
            d.line([(ix1, y), (ix1, y + 12 * SS)], fill=col, width=3 * SS)
        for (ox, oy, tx, ty) in [(.03, .05, ix0, iy0), (.97, .05, ix1, iy0), (.03, .95, ix0, iy1), (.97, .95, ix1, iy1)]:
            arrow(d, (W * ox, H * oy), (tx, ty), col, 5 if "crash" in c else 3, 16)
    if "кран назад" in c:
        k = .25
        for (tx, ty, ox, oy) in [(.03, .05, k, k), (.97, .05, 1 - k, k), (.03, .95, k, 1 - k), (.97, .95, 1 - k, 1 - k)]:
            arrow(d, (W * ox, H * oy), (W * tx, H * ty), col, 3, 16)
    if "облёт" in c:
        d.arc([W * .1, H * .7, W * .9, H * .86], 20, 160, fill=col, width=4 * SS)
        arrow(d, (W * .18, H * .82), (W * .12, H * .79), col, 4, 18)
    if "whip" in c:
        for i in range(7):
            y = H * (.25 + i * .08)
            d.line([(W * .08, y), (W * .92, y)], fill=(255, 255, 255, 140), width=2 * SS)
        arrow(d, (W * .3, H * .5), (W * .75, H * .5), col, 6, 24)
    if "speed ramp" in c:
        for i, (t, lab) in enumerate([(.17, "0.3×"), (.5, "3×"), (.83, "0.3×")]):
            chip(d, W * t, H * .74, lab, 15, NAVY, GOLD, anchor="mt")
        arrow(d, (W * .3, H * .76), (W * .4, H * .76), GOLD, 3, 12)
        arrow(d, (W * .6, H * .76), (W * .7, H * .76), GOLD, 3, 12)
    if "нижний" in c:
        chip(d, W * .5, H * .76, "↑ нижний ракурс", 14, CREAM, (0, 0, 0, 150), anchor="mt")
    if "2.39" in act:  # vertical frame collapses into a widescreen band
        band = W / 2.39 * 1.35
        d.rectangle([0, 0, W, H * .5 - band / 2], fill=(0, 0, 0))
        d.rectangle([0, H * .5 + band / 2, W, H], fill=(0, 0, 0))


def badge(img, sid, size, dur):
    d = ImageDraw.Draw(img)
    chip(d, 10 * SS, 10 * SS, f"{sid} · {size}", 15, CREAM, NAVY + (230,), pad=8, font=INTER_B)
    chip(d, W - 10 * SS, 10 * SS, f"{dur:.1f} с", 15, NAVY, CREAM + (235,), anchor="rt", pad=8, font=INTER_B)


# ----------------------------------------------------------------- graphics
def gfx_overlay(img, shot):
    g = shot.get("gfx")
    if not g:
        return
    d = ImageDraw.Draw(img)
    sid = shot["id"]
    if sid == "0.2":
        d.text((W * .5, H * .16), "Alina × Claude ♡", font=F(DJ_B, 30 * SS), fill=GOLD, anchor="mm", stroke_width=2 * SS, stroke_fill=NAVY)
        chip(d, W * .5, H * .2, "Часть 1 из 2", 15, NAVY, CREAM, anchor="mt", pad=8)
    elif sid == "4.9":
        d.rectangle([0, H * .1, W, H * .33], fill=(10, 14, 26, 215))
        d.text((W * .5, H * .16), "ЧАСТЬ 2 →", font=F(DJ_B, 34 * SS), fill=GOLD, anchor="mm")
        d.text((W * .5, H * .225), "«Пока не знаю. Просто чувствую»", font=F(INTER_B, 14 * SS), fill=CREAM, anchor="mm")
        d.text((W * .5, H * .28), "продолжение в профиле", font=F(INTER_B, 12 * SS), fill=(200, 190, 176), anchor="mm")
    elif sid == "8.8":
        d.rectangle([0, H * .12, W, H * .26], fill=(10, 14, 26, 200))
        d.text((W * .5, H * .165), "ALINA × CLAUDE", font=F(DJ_B, 28 * SS), fill=GOLD, anchor="mm")
        d.text((W * .5, H * .22), "Моя AI-креативная команда", font=F(INTER_B, 15 * SS), fill=CREAM, anchor="mm")
    elif "ШЕДЕВР" in g:
        bx, by = W * .5, H * .19
        glow(img, (bx, by), W * .22, (255, 90, 80), 90, 25)
        d = ImageDraw.Draw(img)
        d.ellipse([bx - W * .2, by - W * .08, bx + W * .2, by + W * .14], fill=(150, 30, 30))
        d.ellipse([bx - W * .18, by - W * .12, bx + W * .18, by + W * .08], fill=RED)
        chip(d, bx, by + W * .17, "ШЕДЕВР ЗА 5 МИНУТ", 15, CREAM, NAVY, anchor="mt")
    elif sid == "5.5":
        px0, py0 = W * .17, H * .11
        d.rounded_rectangle([px0, py0, W * .83, H * .27], 8 * SS, fill=(255, 254, 250), outline=(210, 200, 186), width=2 * SS)
        d.text((W * .5, py0 + H * .04), "ТЗ: женская интуиция", font=F(INTER_B, 17 * SS), fill=NAVY, anchor="mm")
        for i in range(5):
            y = py0 + H * (.075 + i * .025)
            d.line([(px0 + W * .06, y), (W * .77, y)], fill=(236, 230, 220), width=3 * SS)
        sparkle(d, W * .5, py0 + H * .11, W * .05, GOLD)
    elif sid == "7.4":
        chip(d, W * .5, H * .28, "ЭКСПОРТ ▸", 24, NAVY, GOLD, anchor="mt", pad=16)
    elif sid == "8.4":
        bx, by = W * .5, H * .23
        star(d, bx, by, W * .19, GOLD, points=12, inner=.82)
        d.ellipse([bx - W * .14, by - W * .14, bx + W * .14, by + W * .14], fill=CREAM)
        d.text((bx, by - H * .015), "ГЛАВНЫЙ", font=F(INTER_B, 15 * SS), fill=NAVY, anchor="mm")
        d.text((bx, by + H * .02), "МОНТАЖЁР", font=F(INTER_B, 15 * SS), fill=NAVY, anchor="mm")
    elif "AI-РЕЖИССЁР" in g:
        for i, t in enumerate(g.split(" · ")):
            chip(d, W * (.42 + (i - 1) * .1), H * (.12 + i * .08), t, 18, NAVY, GOLD, anchor="mt", pad=11)
    elif sid in ("4.3", "4.4", "4.5", "5.1"):
        chip(d, W * .05, H * .115, g, 17, GOLD, (10, 14, 26, 210), outline=GOLD, pad=9)
    elif sid == "4.6":
        chip(d, W * .5, H * .27, g, 18, GOLD, (10, 14, 26, 230), outline=GOLD, anchor="mt", pad=10)
    elif "1×" in g:
        for i, lab in enumerate(["1×", "2×", "✦"]):
            gx, gy, r = W * (.2 + i * .3), H * .22, W * .12
            d.ellipse([gx - r, gy - r, gx + r, gy + r], fill=NAVY)
            d.arc([gx - r * .85, gy - r * .85, gx + r * .85, gy + r * .85], 150, 390, fill=GOLD, width=5 * SS)
            ang = math.radians(150 + [50, 150, 240][i])
            d.line([(gx, gy), (gx + r * .7 * math.cos(ang), gy + r * .7 * math.sin(ang))], fill=CREAM if i < 2 else GOLD, width=5 * SS)
            d.text((gx, gy + r * 1.45), lab, font=F(DJ_B, 24 * SS), fill=NAVY, anchor="mm")
        for (sx, sy, sr) in [(.78, .14, 16), (.9, .2, 10), (.66, .17, 11), (.9, .36, 13), (.18, .44, 10)]:
            sparkle(d, W * sx, H * sy, sr * SS, GOLD)
    elif "А · О" in g:
        for i, t in enumerate(g.split(" · ")):
            x = W * (.08 + i * .215)
            d.rounded_rectangle([x, H * .11, x + W * .18, H * .25], 8 * SS, fill=(255, 254, 250), outline=NAVY, width=3 * SS)
            d.text((x + W * .09, H * .15), t, font=F(INTER_B, 28 * SS), fill=NAVY, anchor="mm")
            mx, my = x + W * .09, H * .21
            if t == "А":
                d.chord([mx - 14 * SS, my - 7 * SS, mx + 14 * SS, my + 16 * SS], 0, 180, fill=ESPRESSO)
            elif t == "О":
                d.ellipse([mx - 10 * SS, my - 10 * SS, mx + 10 * SS, my + 12 * SS], fill=ESPRESSO)
            elif t == "У":
                d.ellipse([mx - 6 * SS, my - 6 * SS, mx + 6 * SS, my + 8 * SS], fill=ESPRESSO)
            else:
                d.line([(mx - 13 * SS, my), (mx + 13 * SS, my)], fill=ESPRESSO, width=4 * SS)
    elif "✓" in g:
        items = [s.strip() for s in g.split("✓") if s.strip()]
        for i, t in enumerate(items):
            col, row = i % 2, i // 2
            chip(d, W * (.08 + col * .46), H * (.12 + row * .062), "✓ " + t, 17, NAVY, CREAM2 if i < 6 else GOLD, outline=CARAMEL, pad=9)
    else:
        chip(d, W * .5, H * .12, g, 16, NAVY, GOLD, anchor="mt")


def hud_insert(img, g):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = W * .1, H * .14, W * .9, H * .78
    for y in range(int(y0), int(y1)):
        d.line([(x0, y), (x1, y)], fill=lerp((250, 196, 130), (140, 80, 100), (y - y0) / (y1 - y0)))
    d.ellipse([W * .56, H * .25, W * .76, H * .36], fill=(255, 236, 190))
    d.polygon([(x0, y1), (x0, H * .6), (W * .4, H * .52), (W * .65, H * .62), (x1, H * .55), (x1, y1)], fill=(90, 50, 60))
    d.ellipse([W * .3, H * .44, W * .38, H * .485], fill=(40, 24, 30))
    d.rounded_rectangle([W * .29, H * .485, W * .39, H * .6], 6 * SS, fill=(40, 24, 30))
    for k in (1, 2):
        d.line([(x0 + (x1 - x0) * k / 3, y0), (x0 + (x1 - x0) * k / 3, y1)], fill=(255, 255, 255, 140), width=2 * SS)
        d.line([(x0, y0 + (y1 - y0) * k / 3), (x1, y0 + (y1 - y0) * k / 3)], fill=(255, 255, 255, 140), width=2 * SS)
    for (cx, cy, sx, sy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
        d.line([(cx, cy), (cx + sx * 30 * SS, cy)], fill=GOLD, width=5 * SS)
        d.line([(cx, cy), (cx, cy + sy * 30 * SS)], fill=GOLD, width=5 * SS)
    d.rectangle([W * .25, H * .42, W * .43, H * .62], outline=(120, 230, 160), width=3 * SS)
    arrow(d, (W * .45, H * .7), (W * .78, H * .66), CREAM, 4, 16)
    words = g.split(" · ")
    pos = [(.14, .165), (.56, .2), (.4, .72), (.45, .44), (.55, .52), (.6, .6)]
    for t, (px, py) in zip(words, pos):
        chip(d, W * px, H * py, t, 13, NAVY, GOLD, pad=7)


def split_screen(img, shot):
    d = ImageDraw.Draw(img)
    d.line([(0, H / 2), (W, H / 2)], fill=GOLD, width=5 * SS)
    for i, (c, y) in enumerate([(CARAMEL, H * .41), (ORANGE, H * .585)]):
        x0 = W * .1
        d.rounded_rectangle([x0 - 8 * SS, y - 15 * SS, W * .9 + 8 * SS, y + 15 * SS], 10 * SS, fill=(255, 255, 255, 225))
        for k in range(0, int(W * .8), 5 * SS):
            a = abs(math.sin(k * .03 + i) * math.sin(k * .011)) * 12 * SS + 2 * SS
            d.line([(x0 + k, y - a), (x0 + k, y + a)], fill=c, width=3 * SS)


CAP_BOTTOM = .78   # caption block ends above the bottom ~20% interface zone
SPK = {"A": CARAMEL, "C": ORANGE}


def caption(img, line, mid=False, rows=None, hi=0):
    """A phrase of the line as a burned-in caption (default: the first one); word number
    `hi` (the one being spoken) is gold."""
    who, text = line
    rows = rows or wrap(chunks(text)[0])
    f = F(INTER_B, 17 * SS)
    d = ImageDraw.Draw(img)
    lh = 25 * SS
    widths = [d.textlength(r, font=f) for r in rows]
    bw = max(widths) + 26 * SS
    bh = lh * len(rows) + 14 * SS
    y1 = H * .5 + bh / 2 if mid else H * CAP_BOTTOM
    y0 = y1 - bh
    x0 = W / 2 - bw / 2
    d.rounded_rectangle([x0, y0, x0 + bw, y1], 10 * SS, fill=(14, 20, 36, 215))
    d.rounded_rectangle([x0, y0, x0 + 5 * SS, y1], 3 * SS, fill=SPK[who])
    k = 0
    for i, (r, w) in enumerate(zip(rows, widths)):
        x = W / 2 - w / 2
        y = y0 + 7 * SS + i * lh
        for word in r.split(" "):
            d.text((x, y), word, font=f, fill=GOLD if k == hi else (250, 244, 234))
            x += d.textlength(word + " ", font=f)
            k += 1


# vertical re-staging: single subjects centred; two-shots = Alina in depth left, Claude foreground right


def render_shot(shot, dur, captions=True, notes=True, full=False, mouth=None):
    """Storyboard frame. Animatic use: captions/notes off, full = keep the 2x supersampled
    size, mouth = "open"/"closed" for the speaking character (lip-sync preview)."""
    size = shot["size"]
    bg = shot["bg"]
    act = shot["action"]
    subj = shot["subj"]
    sid = shot["id"]
    split = "сплит" in shot["cam"]
    if bg == "gfx":
        img = bg_panel()
        if not subj:
            img = bg_studio("INSERT", dark=True)
            hud_insert(img, shot["gfx"])
    else:
        img = bg_studio(size, monitor=(bg == "monitor"), dark=(sid == "0.1"),
                        stars_on=("звёзд" in act))
    speaker = shot["line"][0] if shot.get("line") else None
    csize = "SPLIT" if split else ("MCU" if size == "OTS" else ("CU" if size == "INSERT" and bg != "gfx" else size))
    if size == "INSERT" and bg == "gfx" and subj:
        csize = "MS" if sid == "3.7" else "CU"
    if sid == "4.6":
        csize = "MS"
    dy = 0
    if sid in ("5.5", "6.3"):
        dy = .04
    if sid == "3.7":
        dy = 0
    two = len(subj) > 1 and not split
    xs = {}
    for (who, x, a, b) in subj:
        if split:
            xs[who] = .5
        elif two:
            xs[who] = .36 if who == "A" else .72
        elif b == "back":
            xs[who] = .3
        else:
            xs[who] = .5
    for (who, x, a, b) in subj:
        if who == "A":
            ady = -.3 if split else dy
            talk = (speaker == "A") if (mouth is None or speaker != "A") else (mouth == "open")
            draw_alina(img, xs[who] * W, "OTS" if b == "back" else csize, a, b, speaking=talk, dy=ady)
            if split:  # keep Alina in the top half
                img.paste(bg_panel().crop((0, H // 2, W, H)), (0, H // 2))
    if size in ("WS", "2S") and not split and bg != "gfx":
        d = ImageDraw.Draw(img)
        dyk = DESK[size] * H
        d.rectangle([0, dyk, W, H], fill=(108, 64, 36))
        d.line([(0, dyk), (W, dyk)], fill=(176, 112, 62), width=5 * SS)
        for (who, x, a, b) in subj:
            if who == "A" and b == "laptop":
                lx, hh = xs[who] * W, AL_SIZE[size][0] * W
                lw, lh = hh * 1.9, hh * 1.15
                d.polygon([(lx - lw / 2, dyk), (lx + lw / 2, dyk), (lx + lw * .46, dyk - lh), (lx - lw * .46, dyk - lh)], fill=(196, 202, 212))
                sparkle(d, lx, dyk - lh * .5, lh * .12, (250, 250, 250))
    for (who, x, a, b) in subj:
        if who == "C":
            mug = any(k in act for k in ("кружк", "кофе", "глот"))
            if mouth and speaker == "C":
                b = ("open" if b in ("smile", "smirk", "flat", "pill", "o") else b) if mouth == "open" else \
                    ("smile" if b in ("open", "o") else b)
            draw_claude(img, xs[who] * W, csize, a, b, mug=mug, seam_glow=(a in ("boot", "scan") or "шов" in act),
                        arm_up=("варежк" in act or "дириж" in act or "Достаёт" in act), dy=(-.1 if sid == "4.6" else dy))
    if notes:
        cam_notation(img, shot["cam"], act)
    if split:
        split_screen(img, shot)
    elif subj or bg != "gfx":
        gfx_overlay(img, shot)
    if shot.get("line") and captions:
        caption(img, shot["line"], mid=split)
    if notes:
        badge(img, sid, size, dur)
    img = img.convert("RGB")
    return img if full else img.resize((W // SS, H // SS), Image.LANCZOS)
