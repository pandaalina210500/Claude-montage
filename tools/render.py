"""Frame renderer for the RIZYQ SAUDA New Year video invitation.
usage: render.py v1|v2 out.mp4            -> full render (video only)
       render.py v1|v2 --frames t1,t2,..  -> preview stills (jpg) at given seconds
"""
import os, sys, json, math, subprocess
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from lib import *
import tl
from tl import T_B, T_C, T_D, T_CARD, T_FIN, T_CTA, FPS

cv2.setNumThreads(1)
W, H = 1080, 1920
A = ROOT + "/assets/"
VERSION = "v1"
P = tl.PROFILES["v1"]


def apply_version(v):
    global VERSION, P, T_D, T_CARD, T_FIN, T_CTA
    VERSION = v
    P = tl.configure(v)
    T_D, T_CARD, T_FIN, T_CTA = P["T_D"], P["T_CARD"], P["T_FIN"], P["T_CTA"]

G = {}  # lazily-initialised globals per process


def init():
    if G:
        return
    G["clips"] = {k: np.memmap(f"{ROOT}/raw/{k}.rgb", np.uint8, "r", shape=(121, H, W, 3)) for k in ("c1", "c2", "c3", "c4", "c5")}
    lay = json.load(open(A + P["LAYOUT"]))
    G["K"] = lay["K"]
    G["card_base"] = load_rgba(A + "card_base.png")
    els = []
    for e in lay["elements"]:
        e = dict(e)
        e["rgba"] = load_rgba(A + f"el_{e['key']}.png")
        els.append(e)
    G["els"] = els
    G["host_cy"] = [e for e in els if e["key"] == "host1"][0]["cy"]
    meta = json.load(open(A + "text_meta.json"))
    G["meta"] = meta
    subs = [s for s in meta["subs"] if (s["sentence"] - 1) not in P["DROP_SENT"]]
    G["subs"] = [load_rgba(A + s["file"]) for s in subs]
    G["cues"] = tl.subtitle_cues([s["lines"] for s in subs])
    fw = tl.final_words()
    G["fin_words"] = []
    for i, m in enumerate(meta["title"]):
        G["fin_words"].append(dict(rgba=load_rgba(A + m["file"]), x=m["x"], y=m["y"] + 130, t0=fw[i]["s"] - 0.05))
    G["year"] = load_rgba(A + "fin_year.png")
    G["badge"] = load_rgba(A + "badge_big.png")
    for k in ("l1", "l2", "l3"):
        G["cta_" + k] = load_rgba(A + f"cta_{k}.png")
    G["emoji"] = load_rgba(A + "cta_emoji.png")
    G["div"] = load_rgba(A + "el_div1.png")
    st = load_rgba(A + "sp_star.png")[:, :, 3]
    G["star"] = {s: cv2.resize(st, (s, s), interpolation=cv2.INTER_AREA) for s in (8, 12, 16, 22, 30, 40, 56, 72)}
    G["flakes"] = {s: load_rgba(A + f"sp_flake{s}.png")[:, :, 3] for s in (48, 96, 160)}
    rng = np.random.default_rng(11)
    # snow particles
    n = 230
    G["snow"] = dict(x=rng.uniform(0, W, n), y=rng.uniform(0, H, n), d=rng.uniform(0, 1, n) ** 1.3,
                     ph=rng.uniform(0, 6.28, n), om=rng.uniform(0.4, 1.3, n))
    n = 14
    G["bigflakes"] = dict(x=rng.uniform(0, W, n), y=rng.uniform(0, H, n), d=rng.uniform(0.3, 1, n), ph=rng.uniform(0, 6.28, n),
                          rot=rng.uniform(-0.6, 0.6, n), size=rng.choice([48, 96, 96, 160], n))
    n = 46
    G["amb"] = dict(x=rng.uniform(0, W, n), y=rng.uniform(0, H, n), f=rng.uniform(0.25, 0.9, n), ph=rng.uniform(0, 6.28, n),
                    s=rng.choice([8, 12, 16, 22, 30], n, p=[0.3, 0.3, 0.2, 0.12, 0.08]))
    # vignette & subtitle backdrop
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.47) / (H * 0.60)) ** 2)
    G["vig"] = (1 - 0.30 * np.clip(r - 0.55, 0, 1) ** 1.4)[:, :, None].astype(np.float32)
    band = np.exp(-((yy[:, 0] - 1545) / 150.0) ** 2) * 0.5
    G["subband"] = band.astype(np.float32)[:, None, None]
    tb = np.exp(-(((xx - 540) / 700.0) ** 2 + ((yy - 1415) / 270.0) ** 2))
    G["titleband"] = (tb * 0.74).astype(np.float32)[:, :, None]
    # dissolve noise in card space
    CH, CW = G["card_base"].shape[:2]
    nz = np.zeros((CH, CW), np.float32)
    for sc, amp in ((8, 0.5), (24, 0.3), (64, 0.2)):
        small = rng.uniform(0, 1, (CH // sc + 2, CW // sc + 2)).astype(np.float32)
        nz += cv2.resize(small, (CW, CH), interpolation=cv2.INTER_CUBIC)[:CH, :CW] * amp
    nz = (nz - nz.min()) / (nz.max() - nz.min())
    G["dissolve"] = 0.6 * nz + 0.4 * (np.arange(CH, dtype=np.float32)[:, None] / CH)
    # burst events: (t0, cx, cy, n, speed, spread, life, seed, size_scale)
    G["bursts"] = [
        (0.05, 540, 960, 70, 520, 60, 1.4, 1, 1.0),
        (T_B + 0.45, 560, 1000, 100, 700, 40, 1.5, 2, 1.0),
        (T_C - 0.05, 540, 900, 60, 700, 120, 1.2, 3, 1.0),
        (T_CARD + 0.35, 540, 300, 70, 420, 380, 1.4, 4, 0.9),
        (P["HOST_BURST"], 540, 0, 55, 380, 230, 1.5, 5, 0.9),       # cy resolved at runtime (POTUSIM)
        (T_FIN + 2.35, 540, 1515, 110, 750, 120, 1.8, 6, 1.1),
        (T_FIN + 2.90, 540, 255, 50, 380, 90, 1.4, 7, 0.9),
    ]
    G["cta_burst"] = (T_CTA + 1.25, 540, 1150, 70, 500, 160, 1.5, 8, 1.0)


# ------------------------------------------------------------------ helpers
def clip_frame(k, src):
    fi = min(max(src * FPS, 0.0), 120.0)
    i0 = int(math.floor(fi)); a = fi - i0
    f = G["clips"][k][i0].astype(np.float32)
    if a > 0.04 and i0 < 120:
        f = f * (1 - a) + G["clips"][k][i0 + 1].astype(np.float32) * a
    return f * (1 / 255.0)


def clip_frame_mb(k, src, span):
    """Frame with motion blur: average samples across `span` source seconds."""
    if span < 1.2 / FPS:
        return clip_frame(k, src)
    n = 4
    acc = None
    for i in range(n):
        f = clip_frame(k, src + span * (i / (n - 1) - 0.5))
        acc = f if acc is None else acc + f
    return acc / n


def c2_src(tau):
    """Speed ramp through the seal-break (source 0.40-1.20 s, where the AI clip briefly shows a doubled logo)."""
    if tau < 0.40:
        return tau, 1.0
    if tau < 0.70:
        u = (tau - 0.40) / 0.30
        return 0.40 + 0.80 * u, 0.80 / 0.30
    return 1.20 + (tau - 0.70), 1.0


def zoom(img, s, cx=W / 2, cy=H / 2):
    if abs(s - 1) < 1e-4:
        return img
    M = np.float32([[s, 0, cx - s * cx], [0, s, cy - s * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def zoom_blur(img, s, amount, cx=W / 2, cy=H / 2, n=5):
    if amount < 0.004:
        return zoom(img, s, cx, cy)
    acc = np.zeros_like(img)
    for i in range(n):
        acc += zoom(img, s * (1 + amount * (i / (n - 1) - 0.5)), cx, cy)
    return acc / n


def gblur(img, sigma):
    if sigma < 0.3:
        return img
    f = 4 if sigma > 6 else 2
    small = cv2.resize(img, (W // f, H // f), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigma / f)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)


def bloom(img, thr=0.70, amt=0.30):
    small = cv2.resize(img, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    hl = np.clip(small - thr, 0, None) / (1 - thr)
    hl = cv2.GaussianBlur(hl, (0, 0), 4) + 0.6 * cv2.GaussianBlur(hl, (0, 0), 12)
    big = cv2.resize(hl, (W, H), interpolation=cv2.INTER_LINEAR)
    return screen(img, big * amt * np.array([1.0, 0.86, 0.62], np.float32))


def glow_blob(cx, cy, R, color, amp):
    s = 8
    yy, xx = np.mgrid[0:H // s, 0:W // s].astype(np.float32)
    g = np.exp(-(((xx * s - cx) ** 2 + (yy * s - cy) ** 2) / (R * R)))
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    return g[:, :, None] * (np.array(color, np.float32) * amp)


def pulse(t, t0, a, b):
    """0 -> 1 at t0 (rise a seconds) -> 0 (fall b seconds)."""
    if t < t0 - a or t > t0 + b:
        return 0.0
    if t < t0:
        return ease((t - (t0 - a)) / a)
    return 1 - ease((t - t0) / b)


def add_star(canvas, x, y, size, a):
    sizes = sorted(G["star"].keys())
    s = min(sizes, key=lambda v: abs(v - size))
    sp = G["star"][s]
    x0, y0 = int(x - s / 2), int(y - s / 2)
    h, w = canvas.shape[:2]
    if x0 >= w or y0 >= h or x0 + s <= 0 or y0 + s <= 0 or a <= 0.003:
        return
    xa, ya = max(x0, 0), max(y0, 0)
    xb, yb = min(x0 + s, w), min(y0 + s, h)
    canvas[ya:yb, xa:xb] += sp[ya - y0:yb - y0, xa - x0:xb - x0] * a


# ------------------------------------------------------------------ particles
def snow_layer(t, density):
    if density <= 0.01:
        return None
    sn = G["snow"]
    layers = []
    hs = 2
    for lo, hi, sig in ((0.0, 0.45, 0.5), (0.45, 0.8, 1.0), (0.8, 1.01, 2.6)):
        c = np.zeros((H // hs, W // hs), np.float32)
        sel = np.where((sn["d"] >= lo) & (sn["d"] < hi))[0]
        k = int(len(sel) * min(density, 1.0))
        for i in sel[:k]:
            d = sn["d"][i]
            vy = 55 + 170 * d
            y = (sn["y"][i] + vy * t) % (H + 80) - 40
            x = (sn["x"][i] + 18 * t * (0.4 + d) + (10 + 34 * d) * math.sin(sn["om"][i] * t + sn["ph"][i])) % (W + 40) - 20
            r = (1.1 + 5.0 * d * d) / hs
            a = (0.30 + 0.55 * d) * (0.6 if d > 0.8 else 1.0)
            cv2.circle(c, (int(x / hs * 16), int(y / hs * 16)), max(int(r * 16), 8), float(a), -1, cv2.LINE_AA, 4)
        c = cv2.GaussianBlur(c, (0, 0), sig)
        layers.append(c)
    s = layers[0] + layers[1] + layers[2]
    return cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)


def bigflakes(canvas, t, density):
    if density <= 0.01:
        return
    bf = G["bigflakes"]
    n = int(len(bf["x"]) * min(density, 1))
    for i in range(n):
        d = bf["d"][i]
        size = int(bf["size"][i] * (0.45 + 0.55 * d))
        vy = 40 + 90 * d
        y = (bf["y"][i] + vy * t) % (H + 300) - 150
        x = (bf["x"][i] + 25 * math.sin(0.5 * t + bf["ph"][i])) % W
        ang = math.degrees(bf["rot"][i] * t + bf["ph"][i])
        base = G["flakes"][bf["size"][i]]
        sp = cv2.resize(base, (size, size), interpolation=cv2.INTER_AREA)
        M = cv2.getRotationMatrix2D((size / 2, size / 2), ang, 1.0)
        sp = cv2.warpAffine(sp, M, (size, size))
        if d > 0.75:
            sp = cv2.GaussianBlur(sp, (0, 0), 1.5 + 2.5 * (d - 0.75) * 4)
        a = 0.55 * (0.5 + 0.5 * d)
        x0, y0 = int(x - size / 2), int(y - size / 2)
        xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + size, W), min(y0 + size, H)
        if xb > xa and yb > ya:
            canvas[ya:yb, xa:xb] += sp[ya - y0:yb - y0, xa - x0:xb - x0] * a


def ambient_sparkles(canvas, t, density):
    if density <= 0.01:
        return
    am = G["amb"]
    n = int(len(am["x"]) * min(density, 1))
    for i in range(n):
        tw = max(0.0, math.sin(am["f"][i] * 6.28 * t + am["ph"][i])) ** 6
        if tw < 0.02:
            continue
        y = (am["y"][i] - 22 * t) % H
        x = am["x"][i] + 12 * math.sin(0.3 * t + am["ph"][i])
        add_star(canvas, x, y, am["s"][i], tw * 0.9)


def burst(canvas, t, ev, cy_override=None):
    t0, cx, cy, n, speed, spread, life, seed, sc = ev
    if cy_override is not None:
        cy = cy_override
    tau = t - t0
    if tau < 0 or tau > life:
        return
    rng = np.random.default_rng(seed)
    ang = rng.uniform(0, 2 * np.pi, n)
    v = rng.uniform(0.25, 1.0, n) * speed
    r0 = rng.uniform(0, spread, n)
    sz = rng.choice([8, 12, 16, 22, 30, 40], n, p=[0.2, 0.25, 0.25, 0.15, 0.1, 0.05]) * sc
    lf = rng.uniform(0.5, 1.0, n) * life
    tw = rng.uniform(4, 11, n)
    k = 2.2
    for i in range(n):
        if tau > lf[i]:
            continue
        dist = r0[i] + v[i] * (1 - math.exp(-k * tau)) / k
        x = cx + math.cos(ang[i]) * dist
        y = cy + math.sin(ang[i]) * dist * 0.85 - 60 * tau + 40 * tau * tau
        a = (1 - tau / lf[i]) ** 1.4 * (0.65 + 0.35 * math.sin(tw[i] * tau * 6.28))
        add_star(canvas, x, y, sz[i], a)


def light_leak(t):
    """Warm moving light leaks around transitions; returns additive rgb or None."""
    out = None
    for (t0, dur, x0, x1, y, R, amp, col) in (
            (T_B - 0.35, 0.9, -200, 1300, 700, 520, 0.55, (1.0, 0.62, 0.25)),
            (T_C - 0.4, 1.1, 1300, -200, 1100, 620, 0.65, (1.0, 0.72, 0.35)),
            (T_D - 0.2, 0.7, -200, 1300, 500, 480, 0.40, (1.0, 0.55, 0.22)),
            (T_FIN - 0.6, 1.4, 1300, -200, 800, 700, 0.70, (1.0, 0.70, 0.35))):
        u = (t - t0) / dur
        if 0 <= u <= 1:
            a = math.sin(math.pi * u) * amp
            g = glow_blob(x0 + (x1 - x0) * ease(u), y, R, col, a)
            out = g if out is None else out + g
    return out


# ------------------------------------------------------------------ card
def shimmer_layer(rgba, u):
    h, w = rgba.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    pos = -0.35 + 1.7 * u
    band = np.exp(-(((xx / w) - pos + 0.25 * (yy / h - 0.5)) / 0.07) ** 2)
    out = rgba.copy()
    a = rgba[:, :, 3]
    add = band * a * 0.75
    out[:, :, 0] = np.minimum(out[:, :, 0] + add * 1.0, a)
    out[:, :, 1] = np.minimum(out[:, :, 1] + add * 0.95, a)
    out[:, :, 2] = np.minimum(out[:, :, 2] + add * 0.80, a)
    return out


def card_canvas(t):
    c = G["card_base"].copy()
    K = G["K"]
    for e in G["els"]:
        t0 = tl.APPEAR[e["key"]]
        a = ease_out(ramp(t, t0, t0 + 0.55))
        if a <= 0:
            continue
        layer = e["rgba"]
        for ts in tl.SHIMMER.get(e["key"], []):
            u = ramp(t, ts, ts + 0.95)
            if 0 < u < 1:
                layer = shimmer_layer(layer, u)
        dy = (1 - a) * 16 * K
        sc = 1.0
        if e["key"] == "host1":
            sc = 1 + 0.10 * (1 - ease_out(ramp(t, t0, t0 + 0.7)))
        if sc != 1.0:
            h, w = layer.shape[:2]
            layer = cv2.resize(layer, (int(w * sc), int(h * sc)), interpolation=cv2.INTER_LINEAR)
            x = e["x"] - (layer.shape[1] - w) / 2
            y = e["y"] - (layer.shape[0] - h) / 2 + dy
        else:
            x, y = e["x"], e["y"] + dy
        paste_over_subpix(c, layer, x, y, a)
    # dissolve into golden particles before the finale
    u = ramp(t, T_FIN - 0.75, T_FIN - 0.05)
    if u > 0:
        thr = u * 1.12
        v = G["dissolve"]
        m = np.clip((v - thr) / 0.07, 0, 1)
        edge = np.exp(-((v - thr) / 0.035) ** 2) * c[:, :, 3]
        c *= m[:, :, None]
        glow = np.dstack([edge * 1.0, edge * 0.80, edge * 0.42, edge * 0.9])
        c = np.clip(c + glow, 0, 1)
        c[:, :, :3] = np.minimum(c[:, :, :3], c[:, :, 3:4])
    return c


def card_transform(t):
    """Returns 3x3 homography from card pixels to screen, plus global alpha."""
    K = G["K"]
    CH, CW = G["card_base"].shape[:2]
    wd, hd = CW / K, CH / K
    cx, cy = 540.0, 140 + hd / 2
    u = ease_out(ramp(t, T_CARD, T_CARD + 0.85), 3)
    alpha = ramp(t, T_CARD, T_CARD + 0.30)
    yoff = (1 - u) * P["ENTRY_YOFF"]
    s = 0.88 + 0.12 * u
    theta = math.radians((1 - u) * 22)
    # push-in toward the hosts block while POTUSIM SHOW is announced, then back
    p0, p1, p2, p3 = P["PUSH"]
    z = 1 + 0.075 * ease(ramp(t, p0, p1)) - 0.075 * ease(ramp(t, p2, p3))
    z2 = 1 + 0.05 * ease(ramp(t, *P["DRIFT"]))   # slow drift toward the camera while the music builds
    fy = 140 + hd - 25
    fx = 540.0
    pts_src = np.float32([[0, 0], [CW, 0], [CW, CH], [0, CH]])
    dst = []
    f = 2200.0
    for (px, py) in pts_src:
        x = (px / K - wd / 2) * s
        y = (py / K - hd / 2) * s
        yr = y * math.cos(theta)
        zr = -y * math.sin(theta)
        k = f / (f + zr)
        X, Y = cx + x * k, cy + yr * k + yoff
        # zoom about focus point
        X = fx + (X - fx) * z
        Y = fy + (Y - fy) * z
        X = 540 + (X - 540) * z2
        Y = cy + (Y - cy) * z2
        dst.append([X, Y])
    Hm = cv2.getPerspectiveTransform(pts_src, np.float32(dst))
    return Hm, alpha


def composite_card(frame, t):
    c = card_canvas(t)
    Hm, alpha = card_transform(t)
    warped = cv2.warpPerspective(c, Hm, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if alpha < 1:
        warped *= alpha
    a = warped[:, :, 3]
    small = cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    sh = cv2.GaussianBlur(small, (0, 0), 7)
    sh = cv2.resize(sh, (W, H), interpolation=cv2.INTER_LINEAR)
    sh = np.roll(sh, 28, 0) * 0.55
    frame = frame * (1 - sh[:, :, None])
    frame = warped[:, :, :3] + frame * (1 - a[:, :, None])
    G["card_alpha"] = a
    return frame


def card_particles(canvas, t):
    """Gold particles flying off the card while it dissolves."""
    t0, t1 = T_FIN - 0.75, T_FIN + 0.6
    if not (t0 <= t <= t1):
        return
    rng = np.random.default_rng(99)
    n = 320
    ts = rng.uniform(t0, T_FIN - 0.05, n)
    # spawn order follows dissolve: top first
    order = np.argsort(ts)
    ys = np.sort(rng.uniform(140, 1470, n))
    yy = np.empty(n); yy[order] = ys
    xs = rng.uniform(110, 970, n)
    vx = rng.normal(0, 90, n); vy = -rng.uniform(250, 650, n)
    sz = rng.choice([8, 12, 16, 22, 30], n, p=[0.3, 0.3, 0.2, 0.12, 0.08])
    life = rng.uniform(0.5, 1.0, n)
    for i in range(n):
        tau = t - ts[i]
        if tau < 0 or tau > life[i]:
            continue
        x = xs[i] + vx[i] * tau
        y = yy[i] + vy[i] * tau - 120 * tau * tau
        add_star(canvas, x, y, sz[i], (1 - tau / life[i]) ** 1.2)


# ------------------------------------------------------------------ scene backgrounds
def background(t):
    v2 = P["CTA"]
    if t < T_B:
        src = 0.25 + t * 1.17
        img = clip_frame("c1", src)
        s = 1.0 + 0.03 * (t / T_B)
        if t > T_B - 0.25:
            u = (t - (T_B - 0.25)) / 0.25
            img = zoom_blur(img, s + 0.10 * ease_in(u), 0.06 * u, 570, 1000)
        else:
            img = zoom(img, s)
    elif t < T_C:
        src, speed = c2_src(t - T_B)
        img = clip_frame_mb("c2", src, (speed - 1) / FPS * 1.5 if speed > 1 else 0)
        if t < T_B + 0.35:
            u = (t - T_B) / 0.35
            img = zoom_blur(img, 1.10 - 0.10 * ease_out(u), 0.05 * (1 - u), 570, 1000)
        else:
            img = zoom(img, 1.0 + 0.025 * ramp(t, T_B + 0.35, T_C))
    elif t < T_D:
        src = 1.2 + (t - T_C) * (3.8 / (T_D - T_C))
        img = clip_frame("c3", src)
        s = 1.0 + 0.05 * ramp(t, T_C, T_D)
        if t > T_D - 0.3:
            u = (t - (T_D - 0.3)) / 0.3
            img = zoom_blur(img, s + 0.22 * ease_in(u), 0.10 * u, 540, 900)
        else:
            img = zoom(img, s)
    elif t < T_FIN:
        if t < T_CARD:
            src = t - T_D
        else:
            src = (T_CARD - T_D) + (t - T_CARD) * 0.2
        img = clip_frame("c4", src)
        if t < T_D + 0.4:
            u = (t - T_D) / 0.4
            img = zoom_blur(img, 1.16 - 0.16 * ease_out(u), 0.07 * (1 - u), 540, 900)
        else:
            img = zoom(img, 1.0 + 0.04 * ramp(t, T_D + 0.4, T_FIN))
        b = ease(ramp(t, T_CARD, T_CARD + 0.9))
        if b > 0:
            img = gblur(img, 20 * b)
            img = img * (1 - 0.40 * b) + np.array([0.05, 0.07, 0.16], np.float32) * 0.40 * b
    else:
        if v2 and t > T_CTA:
            src = (T_CTA - T_FIN) * 0.86 + (t - T_CTA) * 0.25
        else:
            src = (t - T_FIN) * 0.86
        img = clip_frame("c5", min(src, 5.0))
        img = zoom(img, 1.0 + 0.035 * ramp(t, T_FIN, T_FIN + 6.5), 540, 800)
        if v2:
            b = ease(ramp(t, T_CTA, T_CTA + 0.8))
            if b > 0:
                img = gblur(img, 16 * b)
                img = img * (1 - 0.50 * b) + np.array([0.04, 0.06, 0.15], np.float32) * 0.50 * b
    return img


def snow_density(t):
    if t < T_C:
        return 1.0
    if t < T_D:
        return 0.7
    if t < T_CARD:
        return 0.25
    if t < T_FIN:
        return 0.45
    return 1.0


# ------------------------------------------------------------------ frame
def render_frame(fi):
    init()
    t = fi / FPS
    v2 = P["CTA"]
    img = background(t)
    img = img * G["vig"]
    img = bloom(img, 0.72, 0.28)
    # magical light: intro reveal, seal burst (also hides the logo morph in the source), transitions
    gold = np.array([1.0, 0.86, 0.6], np.float32)
    flash = 0.0
    intro = 1 - ease_out(ramp(t, 0.0, 0.9), 2)
    if intro > 0:
        img = screen(img, glow_blob(540, 880, 500 + 900 * intro, (1.0, 0.88, 0.62), 1.1 * intro))
    flash += 0.30 * intro
    flash += 0.22 * pulse(t, T_B, 0.18, 0.30)
    flash += 0.80 * pulse(t, T_C, 0.38, 0.50)
    flash += 0.25 * pulse(t, T_D, 0.12, 0.30)
    flash += 0.90 * pulse(t, T_FIN, 0.35, 0.65)
    seal = pulse(t, T_B + 0.56, 0.24, 0.45)
    if seal > 0:
        img = screen(img, glow_blob(560, 960, 300 + 260 * seal, (1.0, 0.93, 0.80), 1.35 * seal))
        img = screen(img, glow_blob(560, 1000, 120 + 80 * seal, (1.0, 1.0, 0.95), 1.2 * seal))
    lk = light_leak(t)
    if lk is not None:
        img = screen(img, lk)
    # snow behind the card
    dens = snow_density(t)
    sl = snow_layer(t, dens)
    if sl is not None:
        img = screen(img, sl[:, :, None] * np.array([0.95, 0.97, 1.0], np.float32))
    # card
    G["card_alpha"] = None
    if T_CARD <= t < T_FIN + 0.02:
        img = composite_card(img, t)
    if flash > 0:
        img = screen(img, gold * min(flash, 1.0))
    # sparkles (additive, gold)
    sp = np.zeros((H, W), np.float32)
    ambient_sparkles(sp, t, 0.6 if t < T_FIN else 1.0)
    for ev in G["bursts"]:
        cyo = None
        if ev[7] == 5:
            Hm, _ = card_transform(t)
            p = Hm @ np.array([G["card_base"].shape[1] / 2, G["host_cy"], 1.0])
            cyo = p[1] / p[2]
        burst(sp, t, ev, cyo)
    if v2:
        burst(sp, t, G["cta_burst"])
    card_particles(sp, t)
    flakes = np.zeros((H, W), np.float32)
    bigflakes(flakes, t, 1.0 if (t < T_C or t >= T_FIN) else 0.35)
    img = screen(img, np.clip(sp, 0, 1.5)[:, :, None] * np.array([1.0, 0.84, 0.52], np.float32))
    img = screen(img, np.clip(flakes, 0, 1)[:, :, None] * np.array([0.92, 0.95, 1.0], np.float32))
    # finale title
    if t >= T_FIN:
        img = finale(img, t)
    # subtitles
    vis = 0.0
    sub_layers = []
    for i, (a0, a1) in enumerate(G["cues"]):
        if a0 - 0.15 <= t <= a1 + 0.15:
            ai = ease(ramp(t, a0, a0 + 0.14)) * (1 - ease(ramp(t, a1, a1 + 0.14)))
            if ai > 0:
                sub_layers.append((i, ai, (1 - ease_out(ramp(t, a0, a0 + 0.25))) * 10))
                vis = max(vis, ai)
    if vis > 0:
        band = G["subband"] * vis * 0.9
        if G.get("card_alpha") is not None:
            band = band * (1 - G["card_alpha"][:, :, None])
        img = img * (1 - band) + np.array([0.03, 0.04, 0.10], np.float32) * band
        canvas = np.dstack([img, np.ones((H, W), np.float32)])
        for i, ai, dy in sub_layers:
            s = G["subs"][i]
            h, w = s.shape[:2]
            paste_over_subpix(canvas, s, (W - w) / 2, 1545 - h / 2 + dy, ai)
        img = canvas[:, :, :3]
    # end
    end = P["END"]
    fade = ease(ramp(t, end - 0.5, end - 1 / FPS))
    if fade > 0:
        img = img * (1 - 0.86 * fade)
    return to_u8(img)


def finale(img, t):
    v2 = P["CTA"]
    out_a = 1.0
    if v2:
        out_a = 1 - ease(ramp(t, T_CTA, T_CTA + 0.45))
    tb = ease(ramp(t, T_FIN + 0.15, T_FIN + 0.8)) * out_a
    if tb > 0:
        img = img * (1 - G["titleband"] * tb) + np.array([0.02, 0.03, 0.09], np.float32) * G["titleband"] * tb
    canvas = np.dstack([img, np.ones((H, W), np.float32)])
    for w in G["fin_words"]:
        a = ease_out(ramp(t, w["t0"], w["t0"] + 0.38)) * out_a
        if a <= 0:
            continue
        sc = 1.10 - 0.10 * ease_out(ramp(t, w["t0"], w["t0"] + 0.5))
        r = w["rgba"]
        h, ww = r.shape[:2]
        if sc != 1.0:
            r = cv2.resize(r, (int(ww * sc), int(h * sc)), interpolation=cv2.INTER_LINEAR)
        paste_over_subpix(canvas, r, w["x"] - (r.shape[1] - ww) / 2, w["y"] - (r.shape[0] - h) / 2 + (1 - a) * 12, a)
    # 2027
    ty = T_FIN + 2.30
    a = ease_out(ramp(t, ty, ty + 0.45)) * out_a
    if a > 0:
        u = ramp(t, ty, ty + 0.7)
        sc = 0.80 + 0.20 * (1 - (1 - u) ** 3) + 0.03 * math.sin(min(u, 1) * math.pi)
        r = G["year"]
        if 0 < ramp(t, ty + 0.5, ty + 1.4) < 1:
            r = shimmer_layer(r, ramp(t, ty + 0.5, ty + 1.4))
        r = cv2.resize(r, (int(r.shape[1] * sc * 0.84), int(r.shape[0] * sc * 0.84)), interpolation=cv2.INTER_LINEAR)
        paste_over_subpix(canvas, r, (W - r.shape[1]) / 2, 1515 - r.shape[0] / 2, a)
    # logo badge
    tlg = T_FIN + 2.85
    a = ease_out(ramp(t, tlg, tlg + 0.5)) * out_a
    if a > 0:
        sc = (0.70 + 0.07 * ease_out(ramp(t, tlg, tlg + 0.6)))
        b = G["badge"]
        b = cv2.resize(b, (int(b.shape[1] * sc), int(b.shape[0] * sc)), interpolation=cv2.INTER_AREA)
        paste_over_subpix(canvas, b, (W - b.shape[1]) / 2, 255 - b.shape[0] / 2, a)
    if v2 and t >= T_CTA + 0.3:
        canvas = cta(canvas, t)
    return canvas[:, :, :3]


def cta(canvas, t):
    c0 = T_CTA + 0.40
    z = 1 + 0.035 * ease(ramp(t, c0, P["END"]))
    def place(r, x, y, a):
        if z != 1:
            h, w = r.shape[:2]
            r2 = cv2.resize(r, (int(w * z), int(h * z)), interpolation=cv2.INTER_LINEAR)
            cxe, cye = x + w / 2, y + h / 2
            cxe, cye = 540 + (cxe - 540) * z, 1010 + (cye - 1010) * z
            paste_over_subpix(canvas, r2, cxe - r2.shape[1] / 2, cye - r2.shape[0] / 2, a)
        else:
            paste_over_subpix(canvas, r, x, y, a)
    items = (("cta_l1", c0, 875), ("cta_l2", c0 + 0.18, 970))
    for key, t0, yc in items:
        a = ease_out(ramp(t, t0, t0 + 0.5))
        if a <= 0:
            continue
        r = G[key]
        place( r, (W - r.shape[1]) / 2, yc - r.shape[0] / 2 + (1 - a) * 22, a)
    a = ease_out(ramp(t, c0 + 0.45, c0 + 1.0))
    if a > 0:
        d = G["div"]
        dw = max(int(d.shape[1] * (0.4 + 0.6 * a)), 2)
        dd = cv2.resize(d, (dw, d.shape[0]), interpolation=cv2.INTER_AREA)
        place( dd, (W - dw) / 2, 1058 - d.shape[0] / 2, a)
    t0 = c0 + 0.75
    a = ease_out(ramp(t, t0, t0 + 0.5))
    if a > 0:
        r = G["cta_l3"]
        u = ramp(t, t0 + 0.4, t0 + 1.3)
        if 0 < u < 1:
            r = shimmer_layer(r, u)
        e = G["emoji"]
        gap = 18
        total = r.shape[1] - 80 + gap + e.shape[1]
        x0 = (W - total) / 2
        yc = 1150
        place( r, x0 - 40, yc - r.shape[0] / 2 + (1 - a) * 22, a)
        bob = math.sin(max(t - t0, 0) * 3.2) * 7
        sc = 0.6 + 0.4 * ease_out(ramp(t, t0 + 0.15, t0 + 0.6), 4)
        es = cv2.resize(e, (max(int(e.shape[1] * sc), 2), max(int(e.shape[0] * sc), 2)), interpolation=cv2.INTER_AREA)
        place( es, x0 + r.shape[1] - 80 + gap + (e.shape[1] - es.shape[1]) / 2, yc - es.shape[0] / 2 + bob, a)
    return canvas


def main():
    apply_version(sys.argv[1])
    if len(sys.argv) > 3 and sys.argv[2] == "--frames":
        init()
        os.makedirs(ROOT + "/preview", exist_ok=True)
        for ts in sys.argv[3].split(","):
            fi = int(round(float(ts) * FPS))
            fr = render_frame(fi)
            cv2.imwrite(f"{ROOT}/preview/{VERSION}_{float(ts):06.2f}.jpg", cv2.cvtColor(fr, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return
    out = sys.argv[2]
    n = int(round(P["END"] * FPS))
    from multiprocessing import Pool
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", "-profile:v", "high", "-tune", "film", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    import time
    t0 = time.time()
    with Pool(4, initializer=_set_version, initargs=(VERSION,)) as pool:
        for i, fr in enumerate(pool.imap(render_frame, range(n), chunksize=2)):
            p.stdin.write(fr.tobytes())
            if i % 48 == 0:
                print(f"frame {i}/{n}  {time.time() - t0:.0f}s", flush=True)
    p.stdin.close(); p.wait()
    print("done", out, f"{time.time() - t0:.0f}s")


def _set_version(v):
    apply_version(v)


if __name__ == "__main__":
    main()
