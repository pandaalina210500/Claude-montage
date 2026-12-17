"""
Cinematic pass over the stabilized take.
  * subtle slimming warp on the woman on the right (tracked pose, horizontal-only, face/feet untouched,
    other woman protected by her own segmentation mask)
  * slow eased push-in + 1.5x Lanczos upscale (720x1280 -> 1080x1920) in the same remap
  * car / bow emphasis: soft light sweeps, red-bow lift and halo (people excluded)
  * anamorphic flares + light leak, soft reveal at the start and fade at the end
Usage:
  render.py video OUT.mkv          -> lossless-ish intermediate for grading
  render.py qc OUTDIR f1,f2,...    -> before/after crops of the retouch for checking
"""
import sys, json, subprocess, math, os
import numpy as np, cv2

WK = os.path.dirname(os.path.abspath(__file__)) + "/../work/"
SRC = WK + "stab.mkv"
W, H = 720, 1280
OW, OH = 1080, 1920
FPS = 30000 / 1001
N = 942
T = N / FPS

# ---------------- parameters ----------------
K_EDGE = 0.075        # silhouette edge moves in by ~7.5 % at waist/abdomen
SIG_F = 1.0           # gaussian width relative to the local half-width
TAPER = (1.8, 2.3)    # field fades to exactly zero between these multiples of sigma
WT = [-0.25, -0.05, 0.25, 0.50, 0.65, 1.05, 1.40, 1.90, 2.35]   # body position (0 = shoulders, 1 = hips)
WV = [0.0,   0.0,   0.45, 0.90, 1.00, 1.00, 0.75, 0.30, 0.0 ]   # slimming weight along the body
DT = [-0.3, 0.3, 0.65, 1.0, 1.4, 1.9, 2.5]
DV = [0.40, 0.44, 0.45, 0.36, 0.35, 0.29, 0.27]                  # half-width / torso length (measured)
ZOOM = 0.055          # total push-in over the clip
CX, CY = 360.0, 660.0 # push-in centre (stab coords)
SWEEPS = []          # light sweeps across the car: removed at the client's request


def gsmooth(a, sigma):
    """Gaussian smoothing along axis 0 with reflected edges (no scipy here)."""
    if sigma <= 0:
        return a
    r = int(3 * sigma) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    pad = np.concatenate([a[r:0:-1], a, a[-2:-r - 2:-1]], axis=0)
    out = np.zeros_like(a, dtype=np.float64)
    for i, kv in enumerate(k):
        out += kv * pad[i:i + len(a)]
    return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------- tracking data ----------------
def load_pose(name):
    rec = json.load(open(WK + name + ".json"))
    pts, last = [], None
    for r in rec:
        if r["pts"] is not None:
            last = r["pts"]
        pts.append(last)
    for i in range(len(pts)):          # back-fill a missing first frame if any
        if pts[i] is None:
            pts[i] = next(p for p in pts if p is not None)
    masks = np.load(WK + name + "_masks.npy", mmap_mode="r")
    return rec, np.array(pts, np.float64), masks


R_rec, RA, R_masks = load_pose("right")
L_rec, LA, L_masks = load_pose("left")
S = gsmooth((RA[:, 11, :2] + RA[:, 12, :2]) / 2, 2.5)
HP = gsmooth((RA[:, 23, :2] + RA[:, 24, :2]) / 2, 2.5)
KN = gsmooth((RA[:, 25, :2] + RA[:, 26, :2]) / 2, 2.5)
LEN = gsmooth(HP[:, 1] - S[:, 1], 10)

PL = np.array(json.load(open(WK + "plate.json")), np.float64)   # f, cx, cy, scale, score
PL[:, 1:4] = gsmooth(PL[:, 1:4], 3)


def full_mask(rec, masks, f):
    """Place a crop-space segmentation mask into the 720x1280 frame (float 0..1)."""
    r = rec[f]; m = masks[f]; m = m.reshape(m.shape[0], m.shape[1])
    if m.max() == 0 and f > 0:           # missing detection: reuse previous frame
        return full_mask(rec, masks, f - 1)
    x0, y0 = r["x0"], r["y0"]; mh, mw = m.shape
    out = np.zeros((H, W), np.float32)
    ys0, ys1 = max(0, y0), min(H, y0 + mh); xs0, xs1 = max(0, x0), min(W, x0 + mw)
    out[ys0:ys1, xs0:xs1] = m[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0] / 255.0
    return out


def slim_field_raw(f, k_edge=K_EDGE, protect=True):
    """Horizontal displacement (stab coords). Positive u samples further out -> body narrows."""
    u = np.zeros((H, W), np.float32)
    if k_edge == 0:
        return u
    sx, sy = S[f]; hx, hy = HP[f]; kx, ky = KN[f]; L = LEN[f]
    ya, yb = int(max(0, sy - 0.4 * L)), int(min(H, sy + 2.6 * L))
    ys = np.arange(ya, yb, dtype=np.float64)
    tt = (ys - sy) / L
    w = gsmooth(np.interp(tt, WT, WV), 0.05 * L)
    sig = SIG_F * L * np.interp(tt, DT, DV)
    xc = gsmooth(np.interp(ys, [sy, hy, ky], [sx, hx, kx]), 0.1 * L)
    xa = int(max(0, xc.min() - TAPER[1] * sig.max() - 2)); xb = int(min(W, xc.max() + TAPER[1] * sig.max() + 2))
    xs = np.arange(xa, xb, dtype=np.float64)
    d = xs[None, :] - xc[:, None]
    r = np.abs(d) / sig[:, None]
    G = np.exp(-0.5 * r * r) * (1 - smoothstep(TAPER[0], TAPER[1], r))
    g0 = math.exp(-0.5 / SIG_F ** 2)
    u[ya:yb, xa:xb] = (k_edge / g0) * w[:, None] * d * G
    # never touch the other woman: zero the field on her (dilated, feathered) silhouette.
    # Pixels her mask shares with the right woman's own mask stay hers (segmentation spill).
    if protect:
        u *= protection(f)
    return u


def clean_left_pose():
    """Drop frames where the other woman's pose locked onto the bow (her hips sit ~126 px left of the plate),
    and fill them from the neighbouring good frames."""
    hip = (LA[:, 23, :2] + LA[:, 24, :2]) / 2
    dx = hip[:, 0] - PL[:, 1]
    med_y = np.array([np.median(hip[max(0, i - 15):i + 16, 1]) for i in range(len(hip))])
    good = (np.abs(dx - np.median(dx)) < 25) & (np.abs(hip[:, 1] - med_y) < 30)
    idx = np.arange(len(LA)); out = LA[:, :, :2].copy()
    for j in range(33):
        for c in range(2):
            out[:, j, c] = np.interp(idx, idx[good], LA[good, j, c])
    return gsmooth(out.reshape(len(LA), -1), 1.5).reshape(len(LA), 33, 2), good


LA_S, LEFT_GOOD = clean_left_pose()
LA_S = np.concatenate([LA_S, LA[:, :, 2:]], axis=2)


def left_body_mask(f):
    """The other woman's body drawn from her pose skeleton (segmentation alone spills onto the red bow)."""
    a = LA_S[f, :, :2]; P = lambda i: (int(round(a[i, 0])), int(round(a[i, 1])))
    m = np.zeros((H, W), np.uint8)
    sw = max(30.0, float(np.hypot(*(a[11] - a[12]))))
    torso = np.array([P(11), P(12), P(24), P(23)], np.int32)
    cv2.fillConvexPoly(m, cv2.convexHull(torso), 1)
    m = cv2.dilate(m, np.ones((29, 29), np.uint8))
    for i, j, th in [(11, 13, 30), (13, 15, 26), (12, 14, 30), (14, 16, 26), (23, 25, 40), (25, 27, 32),
                     (24, 26, 40), (26, 28, 32), (15, 17, 18), (15, 19, 18), (15, 21, 18), (16, 18, 18),
                     (16, 20, 18), (16, 22, 18), (27, 31, 22), (28, 32, 22), (11, 12, 30), (23, 24, 40)]:
        cv2.line(m, P(i), P(j), 1, th, cv2.LINE_AA)
    for i in (15, 16):
        cv2.circle(m, P(i), 22, 1, -1, cv2.LINE_AA)
    cv2.circle(m, P(0), int(0.6 * sw), 1, -1, cv2.LINE_AA)
    return m


def protection(f):
    lm = left_body_mask(f)
    rm = cv2.dilate((full_mask(R_rec, R_masks, f) > 0.5).astype(np.uint8), np.ones((5, 5), np.uint8))
    lm = (lm & (1 - rm)).astype(np.float32)
    lm = cv2.dilate(lm, np.ones((9, 9), np.uint8))
    lm = cv2.GaussianBlur(lm, (0, 0), 4)
    return 1 - np.clip(lm, 0, 1)


_FIELD_CACHE = {}
T_SIG, T_RAD = 2.5, 6


def slim_field(f, k_edge=K_EDGE):
    """Temporally smoothed field (gaussian over neighbouring frames) - removes any one-frame pops."""
    if k_edge != K_EDGE:
        return slim_field_raw(f, k_edge)
    acc = np.zeros((H, W), np.float32); wsum = 0.0
    for k in range(-T_RAD, T_RAD + 1):
        g = min(max(f + k, 0), N - 1)
        if g not in _FIELD_CACHE:
            _FIELD_CACHE[g] = slim_field_raw(g, protect=False)
        wk = math.exp(-0.5 * (k / T_SIG) ** 2)
        acc += wk * _FIELD_CACHE[g]; wsum += wk
    for key in [c for c in _FIELD_CACHE if c < f - T_RAD]:
        del _FIELD_CACHE[key]
    return (acc / wsum) * protection(f)


# ---------------- output-space helpers ----------------
XG, YG = np.meshgrid(np.arange(OW, dtype=np.float32), np.arange(OH, dtype=np.float32))
X0 = (XG + 0.5) / 1.5 - 0.5
Y0 = (YG + 0.5) / 1.5 - 0.5


def zoom_at(f):
    s = f / (N - 1)
    return 1.0 + ZOOM * (1 - math.cos(math.pi * s)) / 2


def to_out(x, y, z):
    """stab coords -> output coords."""
    return ((CX + (x - CX) * z) + 0.5) * 1.5 - 0.5, ((CY + (y - CY) * z) + 0.5) * 1.5 - 0.5


def screen(base, layer):
    return 1 - (1 - base) * (1 - layer)


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# anamorphic flare, rendered once and placed per frame
def flare_sprite():
    h, w = 260, 1500
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cy, cx = h / 2, w / 2
    dx, dy = xx - cx, yy - cy
    core = np.exp(-0.5 * (dy / 3.5) ** 2) * np.exp(-np.abs(dx) / 230.0)          # thin anamorphic line
    soft = np.exp(-0.5 * (dy / 16.0) ** 2) * np.exp(-np.abs(dx) / 150.0) * 0.45  # soft body of the streak
    halo = np.exp(-0.5 * (dx ** 2 + dy ** 2) / 34.0 ** 2)                        # glow at the source
    bloom = np.exp(-0.5 * (dx ** 2 + dy ** 2) / 95.0 ** 2) * 0.18
    spr = np.zeros((h, w, 3), np.float32)
    blue = np.array([1.0, 0.86, 0.68], np.float32)    # BGR: cool blue-white streak
    warm = np.array([0.86, 0.95, 1.0], np.float32)    # BGR: warm white core
    spr += (core * 0.9 + soft)[..., None] * blue + (halo * 0.85 + bloom)[..., None] * warm
    return spr


FLARE = flare_sprite()


def add_flare(img, x, y, amt):
    if amt <= 0:
        return img
    h, w = FLARE.shape[:2]
    x0, y0 = int(x - w / 2), int(y - h / 2)
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(OW, x0 + w), min(OH, y0 + h)
    if sx1 <= sx0 or sy1 <= sy0:
        return img
    roi = img[sy0:sy1, sx0:sx1]
    img[sy0:sy1, sx0:sx1] = screen(roi, np.clip(FLARE[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] * amt, 0, 1))
    # two faint ghosts mirrored through the frame centre
    for k, rad, a in [(0.55, 34, 0.05), (1.25, 58, 0.035)]:
        gx = int(OW / 2 + (OW / 2 - x) * k); gy = int(OH / 2 + (OH / 2 - y) * k)
        ga = np.zeros((OH, OW), np.float32)
        cv2.circle(ga, (gx, gy), rad, 1.0, -1, lineType=cv2.LINE_AA)
        ga = cv2.GaussianBlur(ga, (0, 0), rad * 0.35)
        img[:] = screen(img, ga[..., None] * np.array([1.0, 0.9, 0.75], np.float32) * a * amt)
    return img


def find_light(gray_out, near=None):
    """Brightest ceiling light (output coords) in the upper part of the frame."""
    g = cv2.GaussianBlur(gray_out, (0, 0), 6)
    if near is None:
        sub = g[220:440, 720:980]; _, _, _, ml = cv2.minMaxLoc(sub); return ml[0] + 720, ml[1] + 220
    x, y = near; x0, y0 = int(max(0, x - 50)), int(max(0, y - 50))
    sub = g[y0:int(y + 50), x0:int(x + 50)]; _, _, _, ml = cv2.minMaxLoc(sub); return ml[0] + x0, ml[1] + y0


def car_mask_out(f, z):
    """Soft rounded-rectangle over the car front + bow, in output coords."""
    _, px, py, sc, _ = PL[f]
    cxs, cys = px - 32 * sc, py - 92 * sc
    ax, ay = 150 * sc, 150 * sc
    ox, oy = to_out(cxs, cys, z)
    axo, ayo = ax * z * 1.5, ay * z * 1.5
    nx = np.abs(XG - ox) / axo; ny = np.abs(YG - oy) / ayo
    rr = (nx ** 4 + ny ** 4) ** 0.25
    return (1 - smoothstep(0.85, 1.1, rr)).astype(np.float32), (ox, oy, axo, ayo)


def render_frame(f, frame, light_state, k_edge=K_EDGE, effects=True):
    t = f / FPS
    z = zoom_at(f)
    X1 = CX + (X0 - CX) / z
    Y1 = CY + (Y0 - CY) / z
    u = slim_field(f, k_edge)
    us = cv2.remap(u, X1, Y1, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    X2 = X1 + us
    out = cv2.remap(frame, X2, Y1, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    if not effects:
        return out
    img = out.astype(np.float32) / 255.0

    # people mask in output space (to keep sweeps / bow lift off skin and clothes)
    pm = np.maximum(full_mask(R_rec, R_masks, f), full_mask(L_rec, L_masks, f))
    pm = cv2.GaussianBlur(cv2.dilate((pm > 0.5).astype(np.float32), np.ones((7, 7), np.uint8)), (0, 0), 3)
    pm_o = cv2.remap(pm, X2, Y1, cv2.INTER_LINEAR, borderValue=0)
    cm, (ox, oy, axo, ayo) = car_mask_out(f, z)
    cm = cm * (1 - np.clip(pm_o, 0, 1))

    # --- red bow: gentle saturation / luminance lift + soft halo ---
    y0r, y1r = int(max(0, oy - 1.25 * ayo)), int(min(OH, oy + 1.25 * ayo))
    x0r, x1r = int(max(0, ox - 1.25 * axo)), int(min(OW, ox + 1.25 * axo))
    roi = out[y0r:y1r, x0r:x1r]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV).astype(np.float32)
    hh, ss, vv = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    red = (((hh <= 9) | (hh >= 170)) & (ss >= 105) & (vv >= 55)).astype(np.float32)
    red = cv2.GaussianBlur(red, (0, 0), 2.0) * cm[y0r:y1r, x0r:x1r]
    if light_state.get("bow") is not None and light_state["bow"].shape == red.shape:
        red = 0.55 * red + 0.45 * light_state["bow"]          # temporal steadiness
    light_state["bow"] = red
    hsv2 = hsv.copy()
    hsv2[..., 1] = np.clip(ss * 1.10, 0, 255)
    hsv2[..., 2] = np.clip(vv * 1.06, 0, 255)
    lifted = cv2.cvtColor(hsv2.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32) / 255.0
    sub = img[y0r:y1r, x0r:x1r]
    sub[:] = sub * (1 - red[..., None]) + lifted * red[..., None]
    halo = cv2.GaussianBlur(sub * red[..., None], (0, 0), 16)
    sub[:] = screen(sub, np.clip(halo * 0.22, 0, 1))

    # --- light sweeps across the car ---
    for st, du in SWEEPS:
        if st <= t <= st + du:
            p = ease_io((t - st) / du)
            ang = math.radians(-22)
            coord = (XG - ox) * math.cos(ang) + (YG - oy) * math.sin(ang)
            pos = -1.35 * axo + p * 2.7 * axo
            dist = coord - pos
            band = np.exp(-0.5 * (dist / 16.0) ** 2) * 0.55 + np.exp(-0.5 * (dist / 55.0) ** 2) * 0.22
            env = math.sin(math.pi * min(1, max(0, (t - st) / du)))
            lay = (band * cm * env)[..., None] * np.array([0.93, 0.97, 1.0], np.float32)
            img = screen(img, np.clip(lay, 0, 1))

    # --- anamorphic flares (intro, after the key handover, finale) ---
    gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    for (st, du, key) in [(0.0, 1.7, "fl_a"), (29.5, T - 29.5, "fl_c")]:
        if st <= t <= st + du:
            if key not in light_state:                      # pick the light once, then hold it
                light_state[key] = find_light(gray)
            lx, ly = light_state[key]
            env = math.sin(math.pi * min(1, max(0, (t - st) / du))) ** 0.8
            img = add_flare(img, lx + 40 * ((t - st) / du - 0.5), ly, 0.55 * env)
            light_state["dbg"] = (key, lx, ly, round(env, 2))

    # --- intro reveal (from dark, soft focus, warm light leak) ---
    if t < 1.1:
        leak_a = 0.32 * math.sin(math.pi * min(1.0, t / 1.1))
        d2 = ((XG + 0.25 * OW) ** 2 + (YG - 0.12 * OH) ** 2) / (0.75 * OW) ** 2
        leak = np.exp(-d2)[..., None] * np.array([0.35, 0.62, 1.0], np.float32)   # BGR amber
        img = screen(img, np.clip(leak * leak_a, 0, 1))
    if t < 0.5:
        sg = 5.0 * (1 - ease_io(t / 0.5))
        if sg > 0.3:
            img = cv2.GaussianBlur(img, (0, 0), sg)
    if t < 0.45:
        img = img * (0.15 + 0.85 * ease_io(t / 0.45))

    # --- outro: gentle fade to black over the last 0.55 s ---
    tail = T - t
    if tail < 0.55:
        img = img * ease_io(tail / 0.55)

    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)


def frames():
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-vf", "hqdn3d=1.5:1.2:3:2.5",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    f = 0
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        yield f, np.frombuffer(b, np.uint8).reshape(H, W, 3)
        f += 1


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "qc":
        outdir = sys.argv[2]; picks = [int(v) for v in sys.argv[3].split(",")]
        for f, fr in frames():
            if f in picks:
                st = {}
                a = render_frame(f, fr, st, k_edge=0, effects=False)
                b = render_frame(f, fr, st, effects=False)
                cx, cy = to_out(S[f][0], (S[f][1] + HP[f][1]) / 2, zoom_at(f))
                x0 = int(max(0, cx - 260)); y0 = int(max(0, cy - 420))
                ca, cb = a[y0:y0 + 900, x0:x0 + 520], b[y0:y0 + 900, x0:x0 + 520]
                diff = cv2.applyColorMap(np.clip(np.abs(ca.astype(int) - cb.astype(int)).sum(2) * 3, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
                cv2.putText(ca, f"before {f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
                cv2.putText(cb, "after", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
                cv2.imwrite(f"{outdir}/qc_{f:03d}.jpg", np.hstack([ca, cb, diff]))
                # where the warp moved anything: max displacement on the other woman / face
                u = slim_field(f)
                lm = full_mask(L_rec, L_masks, f) > 0.5
                print(f, "max|u| px:", round(float(np.abs(u).max()), 2), " on other woman:", round(float(np.abs(u[lm]).max()) if lm.any() else 0.0, 3))
            if f >= max(picks):
                break
    else:
        out = sys.argv[2]
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                "-s", f"{OW}x{OH}", "-r", "30000/1001", "-i", "-",
                                "-c:v", "libx264", "-preset", "medium", "-crf", "8", "-pix_fmt", "yuv444p", out],
                               stdin=subprocess.PIPE)
        st = {}
        for f, fr in frames():
            enc.stdin.write(render_frame(f, fr, st).tobytes())
            if f % 100 == 0:
                print("frame", f, flush=True)
        enc.stdin.close(); enc.wait()
        print("done")
