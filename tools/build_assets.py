"""Builds all static graphic layers (card, badge, texts, subtitles, sprites) into assets/ as RGBA PNG + layout json."""
import json, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
from lib import *

OUT = ROOT + "/assets"
os.makedirs(OUT, exist_ok=True)
K = 1.25                     # card supersampling factor
CW_D, CH_D = 880, 1330       # card display size
CW, CH = int(CW_D * K), int(CH_D * K)
rng = np.random.default_rng(7)


def S(v):
    return int(round(v * K))


# ------------------------------------------------------------------ logo badge
def build_logo_patch():
    im = np.asarray(Image.open(ROOT + "/logo/logo_patch.png").convert("RGB"), np.float32)
    mask = np.asarray(Image.open(ROOT + "/logo/logo_mask.png").convert("L"), np.float32) / 255.0
    mask = cv2.GaussianBlur(mask, (0, 0), 1.2)
    bg = np.array([48., 44., 64.]); tgt = np.array([22., 34., 78.]); white = 238.
    slope = (white - tgt) / (white - bg); off = tgt - bg * slope
    mapped = np.clip(im * slope + off, 0, 255)
    out = mask[:, :, None] * im + (1 - mask[:, :, None]) * mapped
    # remove residual smudge in the top strip: blend toward local navy where outside logo
    return out / 255.0, mask


def build_badge(size, rim=True):
    """Navy plaque with gold rim and the original logo. Returns premult RGBA float."""
    ss = 2
    s = size * ss
    patch, pmask = build_logo_patch()
    rr = rounded_rect_mask(s, s, int(s * 0.12))
    # navy plaque with soft diagonal light
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) / s
    light = 0.82 + 0.30 * np.exp(-(((x - 0.35) ** 2 + (y - 0.28) ** 2) / 0.18))
    base = np.array([22, 34, 78], np.float32) / 255.0
    plate = base[None, None, :] * light[:, :, None]
    noise = cv2.GaussianBlur(rng.normal(0, 1, (s, s)).astype(np.float32), (0, 0), 0.9) * 0.018
    plate = np.clip(plate + noise[:, :, None], 0, 1)
    # logo patch
    ph, pw = patch.shape[:2]
    target_h = int(s * 0.80)
    sc = target_h / ph
    pr = cv2.resize(patch.astype(np.float32), (int(pw * sc), target_h), interpolation=cv2.INTER_LANCZOS4)
    pr = np.clip(pr, 0, 1)
    h2, w2 = pr.shape[:2]
    fe = np.ones((h2, w2), np.float32)
    f = int(min(h2, w2) * 0.07)
    ramp_ = np.clip(np.minimum.reduce([np.arange(w2)[None, :].repeat(h2, 0), np.arange(w2)[::-1][None, :].repeat(h2, 0),
                                       np.arange(h2)[:, None].repeat(w2, 1), np.arange(h2)[::-1][:, None].repeat(w2, 1)]) / f, 0, 1)
    fe = ramp_ ** 1.5
    ox, oy = (s - w2) // 2, int((s - h2) / 2 + s * 0.01)
    region = plate[oy:oy + h2, ox:ox + w2]
    plate[oy:oy + h2, ox:ox + w2] = region * (1 - fe[:, :, None]) + pr * fe[:, :, None]
    rgba = np.dstack([plate * rr[:, :, None], rr])
    if rim:
        def ring(inset, width):
            m1 = Image.new("L", (s, s), 0)
            d = ImageDraw.Draw(m1)
            d.rounded_rectangle((inset, inset, s - 1 - inset, s - 1 - inset), int(s * 0.12) - inset * 0.6, outline=255, width=width)
            return np.asarray(m1, np.float32) / 255.0
        gold = gradient_fill(s, s, GOLD_BRIGHT) / 255.0
        for inset, wdt, a in ((0, int(s * 0.03), 1.0), (int(s * 0.055), max(int(s * 0.008), 2), 0.9)):
            m = ring(inset, wdt) * a
            rgba = over(rgba, np.dstack([gold * m[:, :, None], m]))
    rgba = cv2.resize(rgba, (size, size), interpolation=cv2.INTER_AREA)
    return rgba


# ------------------------------------------------------------------ ornaments
def tapered_path(draw, pts, w0, w1, fill=255):
    n = len(pts)
    for i, (px, py) in enumerate(pts):
        t = i / max(n - 1, 1)
        r = w0 + (w1 - w0) * t
        draw.ellipse((px - r, py - r, px + r, py + r), fill=fill)


def bezier(p0, p1, p2, p3, n=200):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)


def spiral(c, r0, turns, k, a0, n=300, direction=1):
    th = np.linspace(0, turns * 2 * np.pi, n)
    r = r0 * np.exp(-k * th)
    return np.stack([c[0] + r * np.cos(a0 + direction * th), c[1] + r * np.sin(a0 + direction * th)], 1)


def corner_flourish(size):
    ss = 4
    Sz = size * ss
    im = Image.new("L", (Sz, Sz), 0)
    d = ImageDraw.Draw(im)
    U = Sz
    lw = U * 0.016
    # central spiral curl
    c = np.array([0.24, 0.24]) * U
    sp = spiral(c, 0.11 * U, 1.35, 0.30, np.pi * 0.25, direction=1)
    tapered_path(d, sp, lw * 1.25, lw * 0.35)
    # tendril to the right
    p0 = sp[0]
    br = bezier(p0, p0 + np.array([0.10, -0.12]) * U, np.array([0.55, 0.06]) * U, np.array([0.92, 0.075]) * U)
    tapered_path(d, br, lw * 1.25, lw * 0.18)
    # tendril downward (mirror across diagonal)
    bd = br[:, ::-1]
    tapered_path(d, bd, lw * 1.25, lw * 0.18)
    sp2 = sp[:, ::-1]
    tapered_path(d, sp2, lw * 1.0, lw * 0.3)
    # small inner leaves
    for (a, b) in (((0.36, 0.20), (0.50, 0.15)), ((0.20, 0.36), (0.15, 0.50))):
        pa, pb = np.array(a) * U, np.array(b) * U
        mid = (pa + pb) / 2 + np.array([0.02, 0.02]) * U
        lf = bezier(pa, mid + np.array([0.03, -0.04]) * U, mid + np.array([0.04, 0.0]) * U, pb, 80)
        tapered_path(d, lf, lw * 0.9, lw * 0.2)
    # dots
    for (px, py, r) in ((0.97, 0.075, 0.012), (0.075, 0.97, 0.012), (0.09, 0.09, 0.022), (0.40, 0.40, 0.014)):
        d.ellipse(((px - r) * U, (py - r) * U, (px + r) * U, (py + r) * U), fill=255)
    im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def gold_layer_from_mask(m, stops=GOLD_ON_CREAM, emboss=True):
    h, w = m.shape
    g = gradient_fill(h, w, stops) / 255.0
    layer = np.dstack([g * m[:, :, None], m])
    if emboss:
        sh = cv2.GaussianBlur(np.roll(m, 2, 0), (0, 0), 1.0) * 0.30
        out = np.dstack([np.array([0.36, 0.24, 0.09])[None, None, :] * sh[:, :, None], sh])
        layer = over(out, layer)
    return layer


def divider(width, height=18, star=True):
    ss = 4
    W, H = width * ss, height * ss
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    cy = H / 2
    # tapered lines
    for side in (-1, 1):
        pts = np.stack([np.linspace(W / 2 + side * H * 0.75, W / 2 + side * W * 0.5, 200), np.full(200, cy)], 1)
        tapered_path(d, pts, H * 0.06, H * 0.01)
    # diamond
    r = H * 0.42
    d.polygon([(W / 2, cy - r), (W / 2 + r * 0.75, cy), (W / 2, cy + r), (W / 2 - r * 0.75, cy)], fill=255)
    for side in (-1, 1):
        rr = H * 0.09
        x = W / 2 + side * H * 0.62
        d.ellipse((x - rr, cy - rr, x + rr, cy + rr), fill=255)
    im = im.resize((width, height), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


# ------------------------------------------------------------------ card
def build_card_base(badge):
    W, H = CW, CH
    shape = rounded_rect_mask(W, H, S(26))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = (x / W - 0.5), (y / H - 0.45)
    r = np.sqrt(nx ** 2 * 1.6 + ny ** 2)
    c_center = np.array([251, 246, 234], np.float32); c_edge = np.array([238, 225, 199], np.float32)
    t = np.clip(r / 0.75, 0, 1)[:, :, None] ** 1.6
    paper = (c_center * (1 - t) + c_edge * t) / 255.0
    grain = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.7) * 0.012
    fib = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 6) * 0.02
    paper = np.clip(paper + (grain + fib)[:, :, None], 0, 1)
    card = np.dstack([paper * shape[:, :, None], shape])

    # borders
    def outline(inset, width, rad):
        m = Image.new("L", (W * 2, H * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((inset * 2, inset * 2, W * 2 - 1 - inset * 2, H * 2 - 1 - inset * 2), rad * 2, outline=255, width=max(int(width * 2), 1))
        return np.asarray(m.resize((W, H), Image.LANCZOS), np.float32) / 255.0
    m_out = outline(S(18), S(3.2), S(20))
    m_in = outline(S(30), S(1.3), S(12))
    card = over(card, gold_layer_from_mask(m_out, emboss=True))
    card = over(card, gold_layer_from_mask(m_in * 0.95, emboss=False))

    # corner flourishes
    big = corner_flourish(S(150))
    small = corner_flourish(S(62))
    ins = S(36)
    for (fl, fx, fy, flipx, flipy) in ((small, ins, ins, False, False), (small, W - ins - small.shape[1], ins, True, False),
                                       (big, ins, H - ins - big.shape[0], False, True), (big, W - ins - big.shape[1], H - ins - big.shape[0], True, True)):
        m = fl
        if flipx: m = m[:, ::-1]
        if flipy: m = m[::-1, :]
        layer = gold_layer_from_mask(np.ascontiguousarray(m), emboss=True)
        paste_over(card, layer, fx, fy)

    # navy satin ribbon (sash) behind the badge
    ry0, ry1 = S(88), S(196)
    rh = ry1 - ry0
    prof = np.linspace(0, 1, rh)
    sheen = 0.70 + 0.42 * np.exp(-((prof - 0.36) / 0.16) ** 2) + 0.10 * np.exp(-((prof - 0.8) / 0.08) ** 2)
    navy = np.array([24, 36, 82], np.float32) / 255.0
    band = navy[None, None, :] * sheen[:, None, None] * np.ones((rh, W, 1), np.float32)
    weave = cv2.GaussianBlur(rng.normal(0, 1, (rh, W)).astype(np.float32), (0, 0), sigmaX=8, sigmaY=0.6) * 0.015
    band = np.clip(band + weave[:, :, None], 0, 1)
    bmask = shape[ry0:ry1, :]
    # soft shadow under ribbon
    shadow = np.zeros((H, W), np.float32)
    shadow[ry0 + S(4):ry1 + S(6), :] = 1
    shadow = cv2.GaussianBlur(shadow, (0, 0), S(5)) * 0.28 * shape
    card = over(card, np.dstack([np.zeros((H, W, 3), np.float32), shadow]))
    rib = np.zeros((H, W, 4), np.float32)
    rib[ry0:ry1, :, :3] = band * bmask[:, :, None]
    rib[ry0:ry1, :, 3] = bmask
    card = over(card, rib)
    # gold piping
    for yy in (ry0 + S(5), ry1 - S(7)):
        pm = np.zeros((H, W), np.float32)
        pm[yy:yy + max(S(2.2), 2), :] = 1
        pm *= shape
        card = over(card, gold_layer_from_mask(pm, GOLD_BRIGHT, emboss=False))
    # badge
    bs = badge.shape[0]
    bx, by = (W - bs) // 2, S(142) - bs // 2
    sh = np.zeros((H, W), np.float32)
    sh[by + S(6):by + bs + S(8), bx + S(4):bx + bs - S(4)] = 1
    sh = cv2.GaussianBlur(sh, (0, 0), S(9)) * 0.45
    card = over(card, np.dstack([np.zeros((H, W, 3), np.float32), sh]))
    paste_over(card, badge, bx, by)
    return card


def build_card_elements():
    navy = NAVY
    navy2 = (36, 46, 82)
    els = []

    def T(key, text, fname, size, wght, color=None, stops=None, tracking=0.0, group=0, gap=20, shimmer=False, emboss=False, features=None):
        f = font(fname, S(size), wght)
        rgba, ink = styled_text(text, f, color=color, stops=stops, tracking=tracking, emboss=emboss or stops is not None, features=features)
        els.append(dict(key=key, rgba=rgba, ink=ink, group=group, gap=S(gap), shimmer=shimmer))

    def D(key, width, height, group, gap, stops=GOLD_ON_CREAM):
        m = divider(S(width), S(height))
        rgba = gold_layer_from_mask(m, stops, emboss=False)
        pad = 4
        rgba = np.pad(rgba, ((pad, pad), (pad, pad), (0, 0)))
        els.append(dict(key=key, rgba=rgba, ink=(pad, pad, m.shape[1], m.shape[0]), group=group, gap=S(gap), shimmer=False))

    T("hdr1", "ЖАҢА ЖЫЛДЫҚ", "playfair", 36, 600, stops=GOLD_ON_CREAM, tracking=0.20, group=1, gap=0, shimmer=True)
    T("hdr2", "САЛТАНАТТЫ КЕШ", "playfair", 64, 700, color=navy, group=1, gap=16)
    D("div1", 300, 16, 1, 20)
    T("greet", "Құрметті серіктестеріміз!", "cormorant_i", 50, 650, color=navy, group=2, gap=24)
    T("inv1", "Сіздерді жаңа жылдық мерекелік кешіміздің", "cormorant", 38, 600, color=navy2, group=2, gap=14)
    T("inv2", "қадірлі қонағы болуға шақырамыз!", "cormorant", 38, 600, color=navy2, group=2, gap=8)
    # date: composite with gold pipe and rules
    f = font("playfair", S(62), 700)
    a, inka = styled_text("02.01.2027", f, color=navy, features=["lnum"])
    p, inkp = styled_text("|", font("playfair", S(62), 500), stops=GOLD_ON_CREAM, emboss=True)
    b, inkb = styled_text("19:00", f, color=navy, features=["lnum"])
    gap_ = S(22)
    wtot = inka[2] + inkp[2] + inkb[2] + 2 * gap_
    htot = max(inka[1] + inka[3], inkb[1] + inkb[3]) + S(60)
    rule_w = S(470)
    Wd = max(wtot, rule_w) + 20
    Hd = max(a.shape[0], b.shape[0]) + S(60)
    canvas = np.zeros((Hd, Wd, 4), np.float32)
    x = (Wd - wtot) // 2
    top = S(30)
    base_y = top - inka[1]
    paste_over(canvas, a, x - inka[0], base_y)
    x += inka[2] + gap_
    paste_over(canvas, p, x - inkp[0], base_y + (inka[1] - inkp[1]) + (inka[3] - inkp[3]) // 2)
    x += inkp[2] + gap_
    paste_over(canvas, b, x - inkb[0], base_y + (inka[1] - inkb[1]) + (inka[3] - inkb[3]))
    # rules
    for yy in (top - S(20), top + inka[3] + S(18)):
        m = divider(rule_w, S(12))
        r = gold_layer_from_mask(m, GOLD_ON_CREAM, emboss=False)
        paste_over(canvas, r, (Wd - rule_w) // 2, yy - S(6))
    rgba, cx, cy = crop_alpha(canvas, 2)
    els.append(dict(key="date", rgba=rgba, ink=(0, 0, rgba.shape[1], rgba.shape[0]), group=3, gap=S(30), shimmer=False))
    T("venue1", "ORDA мейрамханасы", "playfair", 40, 600, color=navy, group=4, gap=26)
    T("venue2", "Астана даңғылы, 76", "cormorant", 40, 650, color=navy2, group=4, gap=10, features=["lnum"])
    D("div2", 150, 14, 5, 26)
    T("host0", "Кештің жүргізушілері:", "cormorant_i", 38, 600, color=navy2, group=5, gap=20)
    T("host1", "POTUSIM SHOW", "cinzel", 56, 800, stops=GOLD_ON_CREAM, tracking=0.06, group=5, gap=12, shimmer=True)
    T("host2", "@potusim_show", "montserrat", 28, 600, color=navy, tracking=0.06, group=5, gap=12)
    D("div3", 150, 14, 6, 26)
    T("dress0", "DRESS CODE", "cinzel", 38, 800, color=navy, tracking=0.24, group=6, gap=20)
    T("dress1", "Ашық әрі жарқын реңктегі", "cormorant", 40, 650, color=navy2, group=6, gap=14)
    T("dress2", "мерекелік киімдер", "cormorant", 40, 650, color=navy2, group=6, gap=6)
    T("close1", "Көтеріңкі жаңа жылдық", "cormorant_i", 44, 700, stops=GOLD_ON_CREAM, group=7, gap=30, shimmer=True)
    T("close2", "көңіл күймен келіңіздер!", "cormorant_i", 44, 700, stops=GOLD_ON_CREAM, group=7, gap=6, shimmer=True)

    # vertical layout
    y_start, y_end = S(274), CH - S(118)
    total_ink = sum(e["ink"][3] for e in els)
    total_gap = sum(e["gap"] for e in els)
    avail = y_end - y_start
    scale = (avail - total_ink) / total_gap
    print(f"layout: ink={total_ink} gaps={total_gap} avail={avail} gap scale={scale:.2f}")
    y = y_start
    for i, e in enumerate(els):
        if i > 0:
            y += int(e["gap"] * scale)
        ix, iy, iw, ih = e["ink"]
        e["x"] = (CW - iw) // 2 - ix
        e["y"] = y - iy
        e["cy"] = y + ih / 2
        y += ih
    print("last ink bottom", y, "card h", CH)
    return els


# ------------------------------------------------------------------ finale / CTA / subtitles
def finale_assets():
    out = {}
    gold = GOLD_BRIGHT
    sh = (0, 5, 10, 0.75, (20, 10, 0))
    gl = (14, 0.55, (255, 200, 90))
    f1 = font("playfair", 104, 800)
    words1 = ["ЖАҢА", "ЖЫЛДЫ"]
    words2 = ["БЕРЕКЕМЕН", "БІРГЕ", "БАСТАЙЫҚ!"]
    l2 = " ".join(words2)
    size2 = 64
    while font("playfair", size2, 800).getlength(l2) > 960:
        size2 -= 1
    f2 = font("playfair", size2, 800)
    print("finale line2 size", size2)
    lines = []
    for words, f, yc in ((words1, f1, 1135), (words2, f2, 1245)):
        full = " ".join(words)
        total = f.getlength(full)
        x = (1080 - total) / 2
        items = []
        for w in words:
            rgba, ink = styled_text(w, f, stops=gold, shadow=sh, glow=gl)
            pad = 40  # text_mask pad
            items.append(dict(word=w, rgba=rgba, x=x - pad, y=yc - (f.getmetrics()[0] * 0.62) - pad))
            x += f.getlength(w + " ")
        lines.append(items)
    out["title"] = lines
    f3 = font("playfair", 250, 800)
    rgba, ink = styled_text("2027", f3, stops=gold, shadow=(0, 8, 16, 0.7, (20, 10, 0)), glow=(26, 0.6, (255, 196, 80)))
    out["year"] = dict(rgba=rgba, ink=ink)
    return out


def cta_assets():
    out = {}
    cream = (255, 247, 232)
    sh = (0, 4, 10, 0.8, (5, 8, 25))
    f1 = font("cormorant_i", 74, 650)
    l1, ink1 = styled_text("Сізге де осындай ерекше", f1, color=cream, shadow=sh)
    l2, ink2 = styled_text("шақырту керек пе?", f1, color=cream, shadow=sh)
    f2 = font("playfair", 70, 800)
    l3, ink3 = styled_text("Direct-ке жазыңыз", f2, stops=GOLD_BRIGHT, shadow=sh, glow=(14, 0.5, (255, 200, 90)))
    ef = ImageFont.truetype(FONTS["emoji"], 109)
    eim = Image.new("RGBA", (150, 150), (0, 0, 0, 0))
    ImageDraw.Draw(eim).text((10, 10), "💌", font=ef, embedded_color=True)
    e = np.asarray(eim, np.float32) / 255.0
    e[:, :, :3] *= e[:, :, 3:4]
    e, _, _ = crop_alpha(e, 2)
    e = cv2.resize(e, (int(e.shape[1] * 0.78), int(e.shape[0] * 0.78)), interpolation=cv2.INTER_AREA)
    out.update(l1=(l1, ink1), l2=(l2, ink2), l3=(l3, ink3), emoji=e)
    return out


SUB_CUES = [
    # (sentence, [lines], highlight words)
    (1, ["Құрметті серіктестеріміз!"]),
    (2, ["Ризық Сауда компаниясы", "сіздерді жаңа жылдық"]),
    (2, ["салтанатты кешке шақырады!"]),
    (3, ["Екінші қаңтар күні,", "кешкі сағат жетіде,"]),
    (3, ["Астана даңғылы, жетпіс алты", "мекенжайындағы"]),
    (3, ["Орда мейрамханасында", "кездесеміз!"]),
    (4, ["Мерекелік кешімізді", "Потусим Шоу командасы"]),
    (4, ["толық жүргізеді!"]),
    (5, ["Ашық әрі жарқын реңктегі", "мерекелік киім таңдап,"]),
    (5, ["көтеріңкі жаңа жылдық", "көңіл күймен келіңіздер!"]),
]
HILITE = {"Ризық", "Сауда", "Екінші", "қаңтар", "жетіде,", "Орда", "Потусим", "Шоу", "жетпіс", "алты"}


def subtitle_image(lines):
    f = font("montserrat", 46, 600)
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * 1.12)
    pad = 30
    widths = [f.getlength(l) for l in lines]
    W = int(max(widths)) + pad * 2
    H = lh * len(lines) + pad * 2
    col = Image.new("RGB", (W, H), (0, 0, 0))
    m = Image.new("L", (W, H), 0)
    dc, dm = ImageDraw.Draw(col), ImageDraw.Draw(m)
    for i, l in enumerate(lines):
        x = (W - widths[i]) / 2
        yv = pad + i * lh
        for wd in l.split(" "):
            c = (246, 214, 140) if wd in HILITE else (255, 247, 232)
            dc.text((x, yv), wd, font=f, fill=c)
            dm.text((x, yv), wd, font=f, fill=255)
            x += f.getlength(wd + " ")
    mm = np.asarray(m, np.float32) / 255.0
    cc = np.asarray(col, np.float32) / 255.0
    sh = cv2.GaussianBlur(np.roll(mm, 3, 0), (0, 0), 5) * 0.85
    sh2 = cv2.GaussianBlur(mm, (0, 0), 1.4) * 0.6
    out = np.dstack([np.zeros_like(cc), np.clip(sh + sh2, 0, 1)])
    out = over(out, np.dstack([cc * mm[:, :, None], mm]))
    return out


def main():
    badge = build_badge(S(212))
    save_rgba(OUT + "/badge_card.png", badge)
    badge_big = build_badge(300)
    save_rgba(OUT + "/badge_big.png", badge_big)
    card = build_card_base(badge)
    save_rgba(OUT + "/card_base.png", card)
    els = build_card_elements()
    layout = []
    full = card.copy()
    for e in els:
        save_rgba(OUT + f"/el_{e['key']}.png", e["rgba"])
        layout.append(dict(key=e["key"], x=int(e["x"]), y=int(e["y"]), cy=float(e["cy"]), group=e["group"], shimmer=e["shimmer"]))
        paste_over(full, e["rgba"], e["x"], e["y"])
    json.dump(dict(K=K, CW=CW, CH=CH, CW_D=CW_D, CH_D=CH_D, elements=layout), open(OUT + "/card_layout.json", "w"), indent=1)
    save_rgba(OUT + "/card_full_preview.png", full)
    fin = finale_assets()
    meta = {"title": []}
    for li, items in enumerate(fin["title"]):
        for wi, it in enumerate(items):
            save_rgba(OUT + f"/fin_w{li}{wi}.png", it["rgba"])
            meta["title"].append(dict(file=f"fin_w{li}{wi}.png", word=it["word"], x=float(it["x"]), y=float(it["y"])))
    save_rgba(OUT + "/fin_year.png", fin["year"]["rgba"])
    meta["year_ink"] = [int(v) for v in fin["year"]["ink"]]
    cta = cta_assets()
    for k in ("l1", "l2", "l3"):
        save_rgba(OUT + f"/cta_{k}.png", cta[k][0])
        meta[f"cta_{k}_ink"] = [int(v) for v in cta[k][1]]
    save_rgba(OUT + "/cta_emoji.png", cta["emoji"])
    subs = []
    for i, (sid, lines) in enumerate(SUB_CUES):
        im = subtitle_image(lines)
        save_rgba(OUT + f"/sub_{i:02d}.png", im)
        subs.append(dict(file=f"sub_{i:02d}.png", sentence=sid, lines=lines))
    meta["subs"] = subs
    json.dump(meta, open(OUT + "/text_meta.json", "w"), ensure_ascii=False, indent=1)
    # sprites
    save_rgba(OUT + "/sp_star.png", np.dstack([np.ones((96, 96, 3), np.float32) * sprite_star(96)[:, :, None], sprite_star(96)]))
    for sz in (48, 96, 160):
        m = sprite_snowflake(sz)
        save_rgba(OUT + f"/sp_flake{sz}.png", np.dstack([np.ones((sz, sz, 3), np.float32) * m[:, :, None], m]))
    print("done")


if __name__ == "__main__":
    main()
