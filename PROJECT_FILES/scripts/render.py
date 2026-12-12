"""Frame renderer for ALINA x CLAUDE.
usage: render.py timeline.json out.mp4 [--from T --to T] [--stills t1,t2,... --stills-dir D] [--fast]"""
import sys, os, json, math, subprocess, argparse
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 24
SW, SH = 704, 1248
S0 = max(W / SW, H / SH)
FONT_DIR = '/usr/share/fonts/opentype/inter'
F_DISPLAY_BOLD = os.path.join(FONT_DIR, 'InterDisplay-Bold.otf')
F_SEMI = os.path.join(FONT_DIR, 'Inter-SemiBold.otf')
F_MED = os.path.join(FONT_DIR, 'Inter-Medium.otf')

ap = argparse.ArgumentParser()
ap.add_argument('timeline'); ap.add_argument('out')
ap.add_argument('--from', dest='t0', type=float, default=0.0)
ap.add_argument('--to', dest='t1', type=float, default=None)
ap.add_argument('--stills', default=None); ap.add_argument('--stills-dir', default=None)
ap.add_argument('--fast', action='store_true')
args = ap.parse_args()
TL = json.load(open(args.timeline))
ITEMS = TL['items']
TOTAL = TL['total']

# ------------------------------------------------------------------ grading
CLIP_STATS = {}
TARGET = (41.0, 18.5, 16.0)


def clip_stats(frames):
    st = []
    for f in frames[::max(len(frames) // 8, 1)]:
        lab = cv2.cvtColor(f.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        st.append([lab[..., 0].mean(), lab[..., 1].mean(), lab[..., 2].mean()])
    return np.mean(st, 0)


def grade(f, stats):
    lab = cv2.cvtColor(f.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L, a, b = cv2.split(lab)
    dL, da, db = [0.5 * (TARGET[i] - stats[i]) for i in range(3)]
    mid = np.sin(np.pi * np.clip(L / 100, 0, 1))
    L = L + dL * mid
    a = a + da * 0.6
    b = b + db * 0.6
    # look: navy shadows, warm golden highlights, gentle S-curve, -7% chroma
    sh = np.clip(1 - L / 38, 0, 1) ** 1.5
    hi = np.clip((L - 62) / 38, 0, 1) ** 1.2
    b = b - 5.0 * sh + 3.0 * hi
    a = a - 1.0 * sh + 0.8 * hi
    L = L - 2.4 * np.sin(2 * np.pi * np.clip(L / 100, 0, 1))
    a *= 0.93; b *= 0.93
    out = cv2.cvtColor(cv2.merge([np.clip(L, 0, 100), a, b]), cv2.COLOR_LAB2BGR)
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ clip cache
class Cache:
    def __init__(self, n=3):
        self.n, self.d, self.order = n, {}, []

    def get(self, clip):
        if clip in self.d:
            self.order.remove(clip); self.order.append(clip)
            return self.d[clip]
        path = os.path.join(ROOT, 'src', clip + '.mp4')
        cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=bgr24',
               '-f', 'rawvideo', '-']
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        fr = np.frombuffer(raw, np.uint8).reshape(-1, SH, SW, 3)
        stats = clip_stats(fr)
        CLIP_STATS[clip] = stats.tolist()
        graded = [grade(f, stats) for f in fr]
        self.d[clip] = graded; self.order.append(clip)
        if len(self.order) > self.n:
            old = self.order.pop(0); del self.d[old]
        sys.stderr.write(f'[cache] {clip} {len(graded)} frames L/a/b={stats.round(1)}\n')
        return graded


CACHE = Cache(3)


FLOW = {}
_DIS = None


def flow_interp(clip, i0, i1, w):
    """optical-flow based in-between frame (for slow motion)"""
    global _DIS
    fr = CACHE.get(clip)
    a, b = fr[i0], fr[i1]
    key = (clip, i0)
    if key not in FLOW:
        if _DIS is None:
            _DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        ga = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY); gb = cv2.cvtColor(b, cv2.COLOR_RGB2GRAY)
        fab = _DIS.calc(ga, gb, None); fba = _DIS.calc(gb, ga, None)
        if len(FLOW) > 64:
            FLOW.clear()
        FLOW[key] = (fab, fba)
    fab, fba = FLOW[key]
    h, w_ = a.shape[:2]
    gx, gy = np.meshgrid(np.arange(w_, dtype=np.float32), np.arange(h, dtype=np.float32))
    # backward warp: sample a at p - w*F(a->b), b at p - (1-w)*F(b->a)
    wa = cv2.remap(a, gx - w * fab[..., 0], gy - w * fab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wb = cv2.remap(b, gx - (1 - w) * fba[..., 0], gy - (1 - w) * fba[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(wa, 1 - w, wb, w, 0)


def src_frame(clip, t, slow=False):
    fr = CACHE.get(clip)
    f = t * FPS
    if not slow:
        # real-time playback: never blend neighbouring frames (ghosting on fast motion)
        i = int(round(f)); i = max(0, min(i, len(fr) - 1))
        return fr[i]
    i0 = int(math.floor(f + 1e-6)); w = f - i0
    i0 = max(0, min(i0, len(fr) - 1)); i1 = min(i0 + 1, len(fr) - 1)
    if w < 0.06 or i1 == i0:
        return fr[i0]
    if w > 0.94:
        return fr[i1]
    return flow_interp(clip, i0, i1, w)


# ------------------------------------------------------------------ helpers
def ease(kind, x):
    x = min(max(x, 0.0), 1.0)
    if kind == 'io':
        return x * x * (3 - 2 * x)
    if kind == 'out':
        return 1 - (1 - x) ** 3
    if kind == 'in':
        return x ** 3
    return x


def zoom_at(kfs, t):
    """kfs: list of (time, z, cx, cy, ease) -> (z, cx, cy)"""
    if t <= kfs[0][0]:
        return kfs[0][1:4]
    for k in range(1, len(kfs)):
        t1, z1, x1, y1, e = kfs[k]
        t0, z0, x0, y0, _ = kfs[k - 1]
        if t < t1:
            if e == 'step':
                return (z0, x0, y0)
            u = ease(e, (t - t0) / max(t1 - t0, 1e-6))
            return (z0 + (z1 - z0) * u, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)
    return kfs[-1][1:4]


def affine(z, cx, cy):
    s = S0 * z
    hw, hh = W / (2 * s), H / (2 * s)
    px = min(max(cx * SW, hw), SW - hw)
    py = min(max(cy * SH, hh), SH - hh)
    return np.array([[s, 0, W / 2 - s * px], [0, s, H / 2 - s * py]], np.float32)


def warp(img, M, fast=False):
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR if fast else cv2.INTER_LANCZOS4,
                          borderMode=cv2.BORDER_REFLECT)


def sharpen(img, amount=0.45, sigma=1.1):
    blur = cv2.GaussianBlur(img, (0, 0), sigma)
    return cv2.addWeighted(img, 1 + amount, blur, -amount, 0)


def seg_src_time(segs, lt, with_speed=False):
    acc = 0.0
    for a, b, sp in segs:
        d = (b - a) / sp
        if lt <= acc + d + 1e-9:
            r = a + (lt - acc) * sp
            return (r, sp) if with_speed else r
        acc += d
    r = segs[-1][1] - 1e-3
    return (r, 1.0) if with_speed else r


# ------------------------------------------------------------------ text / overlays
def text_layer(lines, width=W, height=H):
    """lines: list of dict(text, font, size, fill, y, tracking, glow) -> RGBA float32 [0,1] premultiplied-ish"""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    glow = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    shadow = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    for ln in lines:
        font = ImageFont.truetype(ln['font'], ln['size'])
        tr = ln.get('tracking', 0)
        widths = [font.getlength(ch) for ch in ln['text']]
        total = sum(widths) + tr * (len(widths) - 1)
        x = (width - total) / 2
        for d, layer, col in ((img, img, ln['fill']), (shadow, shadow, (5, 10, 25, 200)), (glow, glow, ln.get('glow', (255, 140, 60, 0)))):
            dr = ImageDraw.Draw(layer)
            xx = x
            for ch, w_ in zip(ln['text'], widths):
                dr.text((xx, ln['y']), ch, font=font, fill=col)
                xx += w_ + tr
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    out = Image.alpha_composite(Image.alpha_composite(shadow, glow), img)
    a = np.asarray(out).astype(np.float32) / 255
    return a


def blend_rgba(frame, rgba, alpha=1.0, dy=0, scale=1.0):
    if alpha <= 0.001:
        return frame
    lay = rgba
    if scale != 1.0 or dy != 0:
        M = np.array([[scale, 0, W / 2 * (1 - scale)], [0, scale, H / 2 * (1 - scale) + dy]], np.float32)
        lay = cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = lay[..., 3:4] * alpha
    rgb = lay[..., [2, 1, 0]]  # RGBA->BGR
    out = frame.astype(np.float32) / 255 * (1 - a) + rgb * a
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


CREAM = (255, 244, 226, 255)
ORANGE = (255, 154, 77, 255)
TITLE_L1 = text_layer([dict(text='ALINA × CLAUDE', font=F_DISPLAY_BOLD, size=104, fill=CREAM, y=255, tracking=7,
                            glow=(255, 130, 50, 120))])
TITLE_L2 = text_layer([dict(text='Мой персональный AI-режиссёр', font=F_SEMI, size=54, fill=ORANGE, y=400, tracking=1,
                            glow=(255, 120, 40, 70))])
END_L1 = text_layer([dict(text='ALINA × CLAUDE', font=F_DISPLAY_BOLD, size=110, fill=CREAM, y=760, tracking=8,
                          glow=(255, 130, 50, 140))])
END_L2 = text_layer([dict(text='Мой персональный AI-режиссёр', font=F_SEMI, size=56, fill=ORANGE, y=905, tracking=1,
                          glow=(255, 120, 40, 80))])

yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
TOP_GRAD = np.clip(1 - yy / 0.36, 0, 1) ** 1.6       # dark navy gradient behind the title
NAVY = np.array([46, 24, 12], np.float32)            # BGR of #0C182E
xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
ry = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
VIGNETTE = (1 - 0.17 * np.clip((xx ** 2 + ry ** 2) / 2, 0, 1) ** 1.3)[..., None].astype(np.float32)
LINE_Y = 382


def overlay_title(frame, lt, dur):
    a_in = ease('out', (lt - 0.25) / 0.7)
    a_out = 1 - ease('io', (lt - (dur - 1.05)) / 0.6)
    alpha = max(0.0, min(a_in, a_out))
    if alpha <= 0:
        return frame
    f = frame.astype(np.float32)
    g = TOP_GRAD * 0.62 * alpha
    f = f * (1 - g) + NAVY * g
    frame = np.clip(f, 0, 255).astype(np.uint8)
    frame = blend_rgba(frame, TITLE_L1, alpha, dy=0, scale=1.0 + 0.06 * (1 - a_in))
    a2 = min(ease('out', (lt - 0.85) / 0.6), a_out)
    frame = blend_rgba(frame, TITLE_L2, max(a2, 0), dy=18 * (1 - max(a2, 0)))
    # thin orange rule that wipes open
    wl = int(380 * ease('io', (lt - 0.6) / 0.7) * a_out)
    if wl > 2:
        cv2.line(frame, (W // 2 - wl // 2, LINE_Y), (W // 2 + wl // 2, LINE_Y), (60, 140, 255), 3, cv2.LINE_AA)
    return frame


def overlay_end(frame, lt, dur):
    k = ease('io', lt / 0.9)
    small = cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4 * k + 0.01), (W, H), interpolation=cv2.INTER_LINEAR)
    f = frame.astype(np.float32) * (1 - k) + blur.astype(np.float32) * k
    g = 0.50 * k
    f = f * (1 - g) + NAVY * g
    # final fade to black in the last 0.5 s
    fb = ease('io', (lt - (dur - 0.55)) / 0.55)
    frame = np.clip(f, 0, 255).astype(np.uint8)
    a1 = ease('out', (lt - 0.35) / 0.8)
    frame = blend_rgba(frame, END_L1, a1, scale=1.0 + 0.05 * (1 - a1))
    a2 = ease('out', (lt - 0.95) / 0.7)
    frame = blend_rgba(frame, END_L2, a2, dy=16 * (1 - a2))
    wl = int(420 * ease('io', (lt - 0.8) / 0.7))
    if wl > 2:
        cv2.line(frame, (W // 2 - wl // 2, 885), (W // 2 + wl // 2, 885), (60, 140, 255), 3, cv2.LINE_AA)
    if fb > 0:
        frame = (frame.astype(np.float32) * (1 - fb)).astype(np.uint8)
    return frame


# ------------------------------------------------------------------ cards
CARD_W = 940
CARD_CY = 800


def round_mask(w, h, r):
    m = np.zeros((h, w), np.uint8)
    cv2.rectangle(m, (r, 0), (w - r, h), 255, -1); cv2.rectangle(m, (0, r), (w, h - r), 255, -1)
    for cx, cy in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)):
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return m.astype(np.float32) / 255


CARD_CACHE = {}


def card_assets(it):
    if it['id'] in CARD_CACHE:
        return CARD_CACHE[it['id']]
    x, y, w, h = it['crop']
    cw = CARD_W; ch = int(round(h * cw / w))
    pad = 60
    mask = round_mask(cw, ch, 30)
    big = np.zeros((ch + 2 * pad, cw + 2 * pad), np.float32)
    big[pad:pad + ch, pad:pad + cw] = mask
    shadow = cv2.GaussianBlur(np.roll(big, 18, axis=0), (0, 0), 22) * 0.65
    ring = np.zeros_like(big)
    cv2.rectangle(ring, (pad, pad), (pad + cw - 1, pad + ch - 1), 1.0, 3, cv2.LINE_AA)
    ring = np.clip(ring * big + ring * 0.0, 0, 1)
    glow = cv2.GaussianBlur(ring, (0, 0), 12) * 1.6
    CARD_CACHE[it['id']] = dict(cw=cw, ch=ch, pad=pad, mask=mask, shadow=shadow, ring=ring, glow=glow)
    return CARD_CACHE[it['id']]


def render_card(it, lt, fast=False):
    A = card_assets(it)
    st, sp = seg_src_time(it['fg_segs'], lt, with_speed=True)
    sfr = src_frame(it['src'], st, slow=sp < 0.95)
    # background: blurred, darkened, navy-tinted plate of the same shot
    small = cv2.resize(sfr, (SW // 4, SH // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 6)
    bg = cv2.warpAffine(small, np.array([[S0 * 4 * 1.10, 0, W / 2 - S0 * 4 * 1.10 * SW / 8], [0, S0 * 4 * 1.10, H / 2 - S0 * 4 * 1.10 * SH / 8]], np.float32),
                        (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    bg = bg * 0.55 * 0.72 + NAVY * 0.28
    # foreground card
    x, y, w, h = it['crop']
    cw, ch, pad = A['cw'], A['ch'], A['pad']
    fg = cv2.resize(sfr[y:y + h, x:x + w], (cw, ch), interpolation=cv2.INTER_LANCZOS4)
    fg = sharpen(fg, 0.5, 1.2).astype(np.float32)
    # highlight box (lip-sync card)
    hl = it.get('highlight')
    if hl and lt >= hl['t0']:
        k = ease('out', (lt - hl['t0']) / 0.25)
        pop = 1.0 + 0.18 * max(0.0, 1 - abs(lt - hl['check_t']) / 0.18) if lt >= hl['check_t'] - 0.18 else 1.0
        hx, hy, hw, hh = hl['rect']
        sc = cw / w
        bx0, by0 = int((hx - 8) * sc), int((hy - 6) * sc); bx1, by1 = int((hx + hw + 8) * sc), int((hy + hh + 6) * sc)
        cxh, cyh = (bx0 + bx1) / 2, (by0 + by1) / 2
        hwb, hhb = (bx1 - bx0) / 2 * pop, (by1 - by0) / 2 * pop
        layer = np.zeros((ch, cw), np.float32)
        cv2.rectangle(layer, (int(cxh - hwb), int(cyh - hhb)), (int(cxh + hwb), int(cyh + hhb)), 1.0, 4, cv2.LINE_AA)
        g = cv2.GaussianBlur(layer, (0, 0), 9) * 2.2 + layer
        g = np.clip(g, 0, 1)[..., None] * k
        fg = fg * (1 - g) + np.array([60, 150, 255], np.float32) * g
        fill = np.zeros((ch, cw), np.float32)
        cv2.rectangle(fill, (int(cxh - hwb), int(cyh - hhb)), (int(cxh + hwb), int(cyh + hhb)), 1.0, -1)
        fg = fg + fill[..., None] * np.array([20, 50, 90], np.float32) * k
    canvas = np.zeros((ch + 2 * pad, cw + 2 * pad, 3), np.float32)
    canvas[pad:pad + ch, pad:pad + cw] = fg
    ring_col = np.array([61, 138, 255], np.float32)
    alpha = np.zeros((ch + 2 * pad, cw + 2 * pad), np.float32)
    alpha[pad:pad + ch, pad:pad + cw] = A['mask']
    # entrance animation + slow push
    k_in = ease('out', lt / 0.38)
    k_out = ease('io', (lt - (it['dur'] - 0.25)) / 0.25)
    sc = (0.90 + 0.10 * k_in) * (1 + 0.035 * lt / it['dur'])
    dy = 50 * (1 - k_in)
    vis = k_in * (1 - 0.0 * k_out)
    cx0, cy0 = (cw + 2 * pad) / 2, (ch + 2 * pad) / 2
    M = np.array([[sc, 0, W / 2 - sc * cx0], [0, sc, CARD_CY + dy - sc * cy0]], np.float32)
    flags = cv2.INTER_LINEAR
    ws = lambda img, bv=0: cv2.warpAffine(img, M, (W, H), flags=flags, borderValue=bv)
    shadow = ws(A['shadow'])[..., None] * vis
    glow = ws(A['glow'])[..., None] * vis * 0.7
    ring = ws(A['ring'])[..., None] * vis
    a = ws(alpha)[..., None] * vis
    fgw = ws(canvas)
    out = bg * (1 - shadow) + 0 * shadow
    out = out * (1 - glow * 0.5) + ring_col * glow * 0.5
    out = out * (1 - a) + fgw * a
    out = out * (1 - ring * 0.9) + ring_col * ring * 0.9
    return np.clip(out, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ item rendering
def item_transform(it, lt):
    if it['kind'] == 'clip':
        st = seg_src_time(it['segs'], lt)
        return st, zoom_at(it['zoom'], st)
    if it['kind'] == 'freeze':
        return it['t'], zoom_at(it['zoom'], lt)
    return None, None


def render_item(it, lt, extra_z=1.0, force_blur=False, fast=False):
    if it['kind'] == 'card':
        fr = render_card(it, lt, fast)
        if extra_z != 1.0:
            M = np.array([[extra_z, 0, W / 2 * (1 - extra_z)], [0, extra_z, H / 2 * (1 - extra_z)]], np.float32)
            fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return fr
    st, (z, cx, cy) = item_transform(it, lt)
    z *= extra_z
    slow = it['kind'] == 'clip' and seg_src_time(it['segs'], lt, with_speed=True)[1] < 0.95
    img = src_frame(it['src'], st, slow=slow)
    M = affine(z, cx, cy)
    # motion blur on fast zooms / pans
    dt = 1.0 / FPS
    st2, (z2, cx2, cy2) = item_transform(it, max(lt - dt, 0))
    M2 = affine(z2 * extra_z if not force_blur else z2 * extra_z * 0.985, cx2, cy2)
    dz = abs(M[0, 0] / M2[0, 0] - 1); dtr = np.abs(M[:, 2] - M2[:, 2]).max()
    if (dz > 0.012 or dtr > 6 or force_blur) and not fast:
        acc = np.zeros((H, W, 3), np.float32)
        n = 5
        for k in range(n):
            u = k / (n - 1) * 0.6
            Mi = M * (1 - u) + M2 * u
            acc += warp(img, Mi, fast=True).astype(np.float32)
        fr = (acc / n).astype(np.uint8)
    else:
        fr = warp(img, M, fast)
    amt = 0.35 + 0.25 * min(max((S0 * z - 1.5) / 0.6, 0), 1)
    return sharpen(fr, amt, 1.1) if not fast else fr


def frame_at(T, fast=False):
    active = [it for it in ITEMS if it['start'] - 1e-6 <= T < it['end'] - 1e-6]
    if not active:
        active = [ITEMS[-1]]
    if len(active) == 1:
        it = active[0]; lt = T - it['start']
        kind, d = it['trans']
        if kind == 'snap' and lt < 0.17:
            u = lt / 0.17
            fr = render_item(it, lt, extra_z=1 + 0.12 * (1 - ease('out', u)) ** 1, force_blur=True, fast=fast)
        else:
            fr = render_item(it, lt, fast=fast)
    else:
        a, b = sorted(active, key=lambda x: x['start'])[-2:]
        kind, d = b['trans']
        u = (T - b['start']) / max(d, 1e-6)
        if kind == 'zoom':
            fa = render_item(a, T - a['start'], extra_z=1 + 0.35 * u * u, force_blur=True, fast=fast)
            fb = render_item(b, T - b['start'], extra_z=1 + 0.35 * (1 - u) ** 2, force_blur=True, fast=fast)
            w = ease('io', (u - 0.3) / 0.4)
        else:
            fa = render_item(a, T - a['start'], fast=fast)
            fb = render_item(b, T - b['start'], fast=fast)
            w = ease('io', u)
        fr = cv2.addWeighted(fa, 1 - w, fb, w, 0)
    fr = (fr.astype(np.float32) * VIGNETTE).astype(np.uint8)
    # overlays
    for it in ITEMS:
        if it.get('overlay') and it['start'] <= T < it['end']:
            lt = T - it['start']
            if it['overlay'] == 'title':
                fr = overlay_title(fr, lt, it['dur'])
            elif it['overlay'] == 'endcard':
                fr = overlay_end(fr, lt, it['dur'])
    return fr


# ------------------------------------------------------------------ main
if args.stills:
    os.makedirs(args.stills_dir, exist_ok=True)
    for s in args.stills.split(','):
        T = float(s)
        cv2.imwrite(os.path.join(args.stills_dir, f'still_{T:07.2f}.jpg'), frame_at(T, args.fast), [cv2.IMWRITE_JPEG_QUALITY, 92])
    sys.exit(0)

t1 = args.t1 if args.t1 is not None else TOTAL
n0, n1 = int(round(args.t0 * FPS)), int(round(t1 * FPS))
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
                        '-c:v', 'libx264', '-preset', 'slow' if not args.fast else 'veryfast', '-crf', '12' if not args.fast else '20',
                        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
                        '-movflags', '+faststart', args.out], stdin=subprocess.PIPE)
for n in range(n0, n1):
    T = n / FPS
    fr = frame_at(T, args.fast)
    enc.stdin.write(fr.tobytes())
    if n % 120 == 0:
        sys.stderr.write(f'[render] {T:7.2f}s / {t1:.2f}\n')
enc.stdin.close(); enc.wait()
json.dump(CLIP_STATS, open(os.path.join(ROOT, 'render', 'clip_stats.json'), 'w'), indent=1)
sys.stderr.write('done\n')
