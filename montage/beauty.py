"""Natural, identity-preserving beauty retouch and photo enhancement.

Nothing here is generative: no facial feature is invented, moved, enlarged or
reshaped. Every operation is a tone / colour / frequency adjustment confined
to masks built from MediaPipe Face Landmarker points (478 per face):

  * skin smoothing by frequency separation (blemish band reduced, pore
    texture kept -> no plastic skin)
  * under-eye darkness lift, harsh-shadow softening, per-face brightening
  * skin-tone cast correction (green / grey / yellow), face-neck matching
  * shine (specular) reduction, soft natural glow
  * eye clarity (sclera cleaned, iris contrast), lip colour, teeth whitening
  * photo-level: noise reduction, gentle upscale for small files, detail /
    clarity enhancement outside skin
Video retouch tracks faces across frames and smooths landmarks and per-face
statistics in time, so the effect does not flicker.
"""
import math
import os

import cv2
import numpy as np

MODEL = os.environ.get("FACE_MODEL",
                       "/tmp/claude-0/s/739895551839/scratchpad/models/face_landmarker.task")

FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378,
             400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21,
             54, 103, 67, 109]
EYE_L = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
EYE_R = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]
LID_L = [33, 7, 163, 144, 145, 153, 154, 155, 133]
LID_R = [263, 249, 390, 373, 374, 380, 381, 382, 362]
BROW_L = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
BROW_R = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
LIPS_OUT = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37,
            39, 40, 185]
LIPS_IN = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82,
           81, 80, 191]
CHEEKS = [50, 280, 205, 425]

PHOTO = dict(mid_keep=0.38, fine_keep=0.85, undereye=0.55, target=0.56, max_gain=1.5,
             shadow=0.35, tone=0.30, shine=0.30, glow=0.10, eye=0.8, iris=1.06, lips=1.08,
             teeth=0.35)
VIDEO = dict(mid_keep=0.50, fine_keep=0.90, undereye=0.45, target=0.54, max_gain=1.4,
             shadow=0.30, tone=0.25, shine=0.25, glow=0.08, eye=0.5, iris=1.04, lips=1.06,
             teeth=0.3)


# ------------------------------------------------------------------ detection
def landmarker(video=False, num_faces=10):
    import mediapipe  # noqa: F401
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    rm = vision.RunningMode.VIDEO if video else vision.RunningMode.IMAGE
    opt = vision.FaceLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=MODEL), running_mode=rm,
        num_faces=num_faces, min_face_detection_confidence=0.45,
        min_face_presence_confidence=0.45, min_tracking_confidence=0.45)
    return vision.FaceLandmarker.create_from_options(opt)


def _run(lm, img, ts=None):
    import mediapipe as mp
    im = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img))
    r = lm.detect(im) if ts is None else lm.detect_for_video(im, int(ts))
    return [np.array([[p.x, p.y] for p in f], np.float32) for f in r.face_landmarks]


def _place(norm, box):
    x0, y0, x1, y1 = box
    return norm * np.array([x1 - x0, y1 - y0], np.float32) + np.array([x0, y0], np.float32)


def _ok(pts, box, W, H):
    """Reject faces cut by an inner tile edge (their landmarks are unreliable)."""
    x0, y0, x1, y1 = box
    ov = pts[FACE_OVAL]
    m = 2.0
    if ov[:, 0].min() < x0 + m and x0 > 0:
        return False
    if ov[:, 1].min() < y0 + m and y0 > 0:
        return False
    if ov[:, 0].max() > x1 - m and x1 < W:
        return False
    if ov[:, 1].max() > y1 - m and y1 < H:
        return False
    return True


def face_size(pts):
    ov = pts[FACE_OVAL]
    return float(max(np.ptp(ov[:, 0]), np.ptp(ov[:, 1]) * 0.8))


def dedupe(faces):
    out = []
    for f in faces:
        c, s = f[FACE_OVAL].mean(0), face_size(f)
        if all(np.hypot(*(c - g[FACE_OVAL].mean(0))) > 0.45 * max(s, face_size(g)) for g in out):
            out.append(f)
    return out


def plausible(img, pts):
    """Reject detections on hands, stickers or emoji: a real face has skin-coloured
    cheeks and pupils clearly darker than them."""
    if len(pts) < 478:
        return True
    H, W = img.shape[:2]
    s = face_size(pts)

    def disc(c, r):
        m = np.zeros((H, W), np.uint8)
        cv2.circle(m, (int(round(c[0])), int(round(c[1]))), max(1, int(round(r))), 1, -1)
        return m.astype(bool)

    cheek = np.zeros((H, W), bool)
    for i in (50, 280, 205, 425):
        cheek |= disc(pts[i], 0.06 * s)
    pupil = disc(pts[468], 0.35 * np.linalg.norm(pts[468] - pts[469])) | \
        disc(pts[473], 0.35 * np.linalg.norm(pts[473] - pts[474]))
    if cheek.sum() < 6 or pupil.sum() < 2:
        return True
    ycc = cv2.cvtColor(img, cv2.COLOR_RGB2YCrCb).astype(np.float32) / 255
    yc = float(np.median(ycc[..., 0][cheek]))
    cr = float(np.median(ycc[..., 1][cheek]))
    cb = float(np.median(ycc[..., 2][cheek]))
    yp = float(np.median(ycc[..., 0][pupil]))
    skin = 0.505 <= cr <= 0.68 and 0.36 <= cb <= 0.515
    if not skin:
        return False
    if yp < 0.62 * yc:
        return True
    # closed / downcast eyes: no visible pupil, but the lash line is dark
    ew = float(np.linalg.norm(pts[33] - pts[133]))
    eh = float(np.linalg.norm(pts[159] - pts[145]))
    eyes = (poly((H, W), pts, EYE_L, 1.3) + poly((H, W), pts, EYE_R, 1.3)) > 0.5
    if eh / max(ew, 1e-3) < 0.2 and eyes.sum() > 4:
        return float(np.percentile(ycc[..., 0][eyes], 5)) < 0.33 * yc
    return False


def detect_photo(lm, img, scales=(None, 0.5, 0.34, 0.25)):
    """Multi-scale tiled detection so small faces in group photos are found."""
    H, W = img.shape[:2]
    found = []
    for s in scales:
        if s is None:
            boxes = [(0, 0, W, H)]
        else:
            t = max(160, int(min(W, H) * s))
            st = t // 2
            xs = list(range(0, max(1, W - t), st)) + [max(0, W - t)]
            ys = list(range(0, max(1, H - t), st)) + [max(0, H - t)]
            boxes = [(x, y, min(W, x + t), min(H, y + t)) for y in sorted(set(ys)) for x in sorted(set(xs))]
        for b in boxes:
            for n in _run(lm, img[b[1]:b[3], b[0]:b[2]]):
                p = _place(n, b)
                if _ok(p, b, W, H):
                    found.append(p)
    return [f for f in dedupe(found) if plausible(img, f)]


def detect_rotated(lm, img, scales=(None, 0.5)):
    """Faces of people lying down: detect on the frame turned 90 degrees both ways."""
    H, W = img.shape[:2]
    out = []
    for k in (1, -1):
        r = np.ascontiguousarray(np.rot90(img, k))
        for p in detect_photo(lm, r, scales):
            x, y = p[:, 0].copy(), p[:, 1].copy()
            if k == 1:      # rot90 CCW: old x = W-1-y', old y = x'
                q = np.stack([W - 1 - y, x], 1)
            else:           # rot90 CW:  old x = y',     old y = H-1-x'
                q = np.stack([y, H - 1 - x], 1)
            out.append(q.astype(np.float32))
    return out


def detect_roi(lm, img, pts, S=320):
    """Re-detect one tracked face in an upright, face-centred crop (fast, any roll)."""
    c = pts[FACE_OVAL].mean(0)
    s = face_size(pts)
    v = pts[263] - pts[33]
    roll = math.degrees(math.atan2(float(v[1]), float(v[0])))
    M = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), roll, S / (2.3 * s))
    M[:, 2] += np.array([S / 2, S / 2]) - c
    crop = cv2.warpAffine(img, M, (S, S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    res = _run(lm, crop)
    if not res:
        return None
    Mi = cv2.invertAffineTransform(M)
    best, bd = None, 1e9
    for n in res:
        pc = n * S
        d = float(np.hypot(*(pc[FACE_OVAL].mean(0) - S / 2)))
        if d < bd:
            best, bd = pc, d
    if bd > 0.25 * S:
        return None
    q = (best @ Mi[:, :2].T + Mi[:, 2]).astype(np.float32)
    if not 0.6 < face_size(q) / max(s, 1) < 1.6:
        return None
    return q


# ------------------------------------------------------------------ helpers
def _box(x, r):
    return cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REFLECT)


def guided(I, p, r, eps):
    """Edge-preserving guided filter (He et al.), gray guide I, colour input p."""
    mI = _box(I, r)
    vI = _box(I * I, r) - mI * mI
    mp_ = _box(p, r)
    cov = _box(I[..., None] * p, r) - mI[..., None] * mp_
    a = cov / (vI[..., None] + eps)
    b = mp_ - a * mI[..., None]
    return _box(a, r) * I[..., None] + _box(b, r)


def gblur(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.3, float(s)))


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def poly(shape, pts, idx, scale=1.0):
    m = np.zeros(shape, np.float32)
    p = pts[idx]
    if scale != 1.0:
        c = p.mean(0)
        p = c + (p - c) * scale
    cv2.fillPoly(m, [np.round(p * 4).astype(np.int32)], 1.0, lineType=cv2.LINE_AA, shift=2)
    return m


def noise_sigma(gray_u8):
    M = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    g = gray_u8.astype(np.float32)
    r = cv2.filter2D(g, -1, M)
    h, w = g.shape
    return float(math.sqrt(math.pi / 2) * np.abs(r[1:-1, 1:-1]).sum() / (6 * (w - 2) * (h - 2)))


# ------------------------------------------------------------------ per-face
class FaceGeo:
    """Masks for one face, in the coordinates of a crop around it."""

    def __init__(self, pts, W, H):
        self.size = face_size(pts)
        ov = pts[FACE_OVAL]
        fw = self.size
        x0 = int(max(0, ov[:, 0].min() - 0.55 * fw))
        x1 = int(min(W, ov[:, 0].max() + 0.55 * fw))
        y0 = int(max(0, ov[:, 1].min() - 0.45 * fw))
        y1 = int(min(H, ov[:, 1].max() + 0.95 * fw))
        self.box = (x0, y0, x1, y1)
        p = pts - np.array([x0, y0], np.float32)
        self.p = p
        shp = (y1 - y0, x1 - x0)
        s = self.size
        self.oval = poly(shp, p, FACE_OVAL)
        feats = np.maximum.reduce([poly(shp, p, EYE_L, 1.35), poly(shp, p, EYE_R, 1.35),
                                   poly(shp, p, BROW_L, 1.25), poly(shp, p, BROW_R, 1.25),
                                   poly(shp, p, LIPS_OUT, 1.12)])
        self.feats = np.clip(gblur(feats, 0.012 * s) * 1.6, 0, 1)
        self.eyes = np.maximum(poly(shp, p, EYE_L), poly(shp, p, EYE_R))
        lips_o, lips_i = poly(shp, p, LIPS_OUT), poly(shp, p, LIPS_IN)
        self.lips = np.clip(gblur(lips_o - lips_i, 0.006 * s), 0, 1)
        self.mouth = gblur(poly(shp, p, LIPS_IN, 0.92), 0.004 * s)
        # under-eye bands below each lower lid
        ue = np.zeros(shp, np.float32)
        down = p[152] - p[10]
        down /= (np.linalg.norm(down) + 1e-6)
        for lid, a, b in ((LID_L, 33, 133), (LID_R, 263, 362)):
            ew = float(np.linalg.norm(p[a] - p[b]))
            lp = p[lid]
            top = lp + down * 0.10 * ew
            bot = lp + down * 0.48 * ew
            cv2.fillPoly(ue, [np.round(np.vstack([top, bot[::-1]]) * 4).astype(np.int32)], 1.0,
                         lineType=cv2.LINE_AA, shift=2)
        self.undereye = gblur(ue, 0.05 * s) * (1 - np.clip(gblur(self.eyes, 0.01 * s) * 2, 0, 1))
        # brightening region: face + neck, heavily feathered
        neck = np.zeros(shp, np.float32)
        fh = float(np.linalg.norm(p[152] - p[10]))
        c = p[152] + down * 0.42 * fh
        ang = math.degrees(math.atan2(down[1], down[0])) - 90
        cv2.ellipse(neck, (int(c[0]), int(c[1])), (int(0.30 * s), int(0.42 * fh)), ang, 0, 360, 1.0, -1)
        big = poly(shp, p, FACE_OVAL, 1.12)
        self.light_geo = np.maximum(np.clip(gblur(big, 0.10 * s) * 1.25, 0, 1),
                                    0.8 * gblur(neck, 0.10 * s))
        # iris circles
        self.iris = []
        if len(p) >= 478:
            for c_i, e_i in ((468, 469), (473, 474)):
                self.iris.append((p[c_i], float(np.linalg.norm(p[c_i] - p[e_i]))))
        self.cheek_pts = p[CHEEKS]


def analyze(crop, g):
    """Measure the face: skin luma, cheek chroma, under-eye luma."""
    ycc = cv2.cvtColor(crop, cv2.COLOR_RGB2YCrCb)
    Y, Cr, Cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]
    s = g.size
    cm = np.zeros(Y.shape, np.uint8)
    for c in g.cheek_pts:
        cv2.circle(cm, (int(c[0]), int(c[1])), max(2, int(0.07 * s)), 1, -1)
    cm = cm.astype(bool) & (g.oval > 0.5)
    if cm.sum() < 8:
        cm = g.oval > 0.5
    if cm.sum() < 8:
        return None
    cr0, cb0 = float(np.median(Cr[cm])), float(np.median(Cb[cm]))
    gate = np.exp(-((Cr - cr0) ** 2 + (Cb - cb0) ** 2) / (2 * 0.045 ** 2))
    yc = float(np.median(Y[cm]))
    gate *= smoothstep(Y, 0.25 * yc, 0.55 * yc)
    skin = g.oval * (1 - g.feats) * gate
    sk = skin > 0.5
    lf = float(np.median(Y[sk])) if sk.sum() > 20 else yc
    ue = g.undereye > 0.4
    lu = float(np.median(Y[ue])) if ue.sum() > 8 else yc
    return dict(lf=lf, yc=yc, cr=cr0, cb=cb0, lu=lu)


def apply(crop, g, st, P, strength=1.0):
    """Retouch one face crop (float32 RGB 0..1) with (smoothed) stats st."""
    s = g.size
    crop = crop.astype(np.float32)
    ycc = cv2.cvtColor(crop, cv2.COLOR_RGB2YCrCb)
    Y, Cr, Cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]
    gate = np.exp(-((Cr - st["cr"]) ** 2 + (Cb - st["cb"]) ** 2) / (2 * 0.05 ** 2))
    gate *= smoothstep(Y, 0.25 * st["yc"], 0.55 * st["yc"])
    gate_soft = np.exp(-((Cr - st["cr"]) ** 2 + (Cb - st["cb"]) ** 2) / (2 * 0.09 ** 2))
    skin = gblur(g.oval * (1 - g.feats) * gate, 0.006 * s) * strength
    out = crop

    # 1) skin smoothing: frequency separation with an edge-aware base
    if s >= 36:
        s1 = max(0.7, 0.0045 * s)
        r2 = max(2, int(round(0.03 * s)))
        lo = gblur(out, s1)
        base = guided(cv2.cvtColor(lo, cv2.COLOR_RGB2GRAY), lo, r2, 0.0025)
        mid, fine = lo - base, out - lo
        midY = cv2.cvtColor(np.clip(mid + 0.5, 0, 1), cv2.COLOR_RGB2GRAY) - 0.5
        keep = np.where(midY < -0.01, P["mid_keep"] * 0.6, P["mid_keep"]).astype(np.float32)[..., None]
        smooth = base + mid * keep + fine * np.float32(P["fine_keep"])
        out = (out + (smooth - out) * skin[..., None]).astype(np.float32)

    ycc = cv2.cvtColor(np.clip(out, 0, 1).astype(np.float32), cv2.COLOR_RGB2YCrCb)
    Y, Cr, Cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]

    # 2) under-eye darkness
    if st["lu"] < st["lf"]:
        ue = g.undereye * gate_soft * strength
        Y = Y + P["undereye"] * ue * np.clip(st["lf"] - Y, 0, 0.18)
        Cr = Cr + 0.4 * ue * (st["cr"] - Cr)
        Cb = Cb + 0.4 * ue * (st["cb"] - Cb)

    # 3) per-face brightening + shadow softening (face & neck matched)
    light = gblur(g.light_geo * (0.55 + 0.45 * gate_soft), 0.03 * s) * strength
    lf = max(st["lf"], 0.05)
    gain = min(P["max_gain"], (P["target"] / lf) ** 0.75) if lf < P["target"] else 1.03
    Yb = Y * gain / (1 + (gain - 1) * Y)
    base = gblur(Yb, 0.05 * s)
    Yb = Yb + P["shadow"] * np.clip(lf * gain ** 0.5 - base, 0, 0.3)
    ratio = np.where(Y > 1e-3, Yb / np.maximum(Y, 1e-3), 1.0)
    ratio = 1 + (np.clip(ratio, 0.8, 1.9) - 1) * light
    Cr = 0.5 + (Cr - 0.5) * (1 + (ratio - 1) * 0.35)
    Cb = 0.5 + (Cb - 0.5) * (1 + (ratio - 1) * 0.35)
    Y = Y * ratio

    # 4) skin tone: pull cheek chroma part-way to a natural skin locus
    tcr, tcb = 0.585, 0.440
    dcr = float(np.clip(P["tone"] * (tcr - st["cr"]), -0.025, 0.025))
    dcb = float(np.clip(P["tone"] * (tcb - st["cb"]), -0.025, 0.025))
    Cr = Cr + dcr * light
    Cb = Cb + dcb * light

    # 5) shine reduction + natural glow
    chroma = np.hypot(Cr - 0.5, Cb - 0.5)
    spec = smoothstep(Y, 0.78, 0.95) * (1 - smoothstep(chroma, 0.02, 0.08)) * skin
    Y = Y - P["shine"] * spec * np.clip(Y - 0.78, 0, None)
    glow = gblur(np.clip(Y - 0.5, 0, None), 0.05 * s) * P["glow"] * skin
    Y = Y + glow

    # 6) eyes: clean sclera, iris contrast (no reshaping)
    if s >= 36:
        eye = gblur(g.eyes, 0.004 * s) * strength
        scl = eye * smoothstep(Y, 0.35, 0.55) * (1 - smoothstep(chroma, 0.04, 0.10))
        Cr = Cr + 0.35 * scl * (0.5 - Cr)
        Cb = Cb + 0.35 * scl * (0.5 - Cb)
        Y = Y + 0.03 * scl
        for c, r in g.iris:
            if r < 1.5:
                continue
            m = np.zeros(Y.shape, np.float32)
            cv2.circle(m, (int(round(c[0])), int(round(c[1]))), int(round(r * 1.05)), 1.0, -1)
            m = gblur(m, max(0.6, r * 0.15)) * eye
            mu = float((Y * m).sum() / (m.sum() + 1e-6))
            Y = Y + (P["iris"] - 1) * m * (Y - mu)
            Cr = 0.5 + (Cr - 0.5) * (1 + 0.1 * m)
            Cb = 0.5 + (Cb - 0.5) * (1 + 0.1 * m)

    # 7) lips colour, teeth whitening
    lips = g.lips * strength
    Cr = 0.5 + (Cr - 0.5) * (1 + (P["lips"] - 1) * lips)
    Cb = 0.5 + (Cb - 0.5) * (1 + (P["lips"] - 1) * lips)
    teeth = g.mouth * smoothstep(Y, 0.30, 0.50) * strength
    Cb = Cb + P["teeth"] * teeth * (0.5 - Cb)
    Cr = Cr + P["teeth"] * 0.5 * teeth * (0.5 - Cr)
    Y = Y + 0.015 * teeth

    # 8) eye clarity: luminance-only, amplitude-limited (no dark rims, no colour fringes)
    if s >= 36:
        eye = gblur(g.eyes, 0.01 * s) * strength * P["eye"]
        Y = Y + eye * np.clip(Y - gblur(Y, max(0.6, 0.004 * s)), -0.03, 0.03)
    out = cv2.cvtColor(np.stack([np.clip(Y, 0, 1), np.clip(Cr, 0, 1), np.clip(Cb, 0, 1)], -1)
                       .astype(np.float32), cv2.COLOR_YCrCb2RGB)
    return np.clip(out, 0, 1).astype(np.float32), skin.astype(np.float32)


def retouch_faces(img, faces, P, strengths=None, stats=None):
    """img float32 RGB, modified copy returned plus a total skin mask."""
    H, W = img.shape[:2]
    out = img.copy()
    skin_all = np.zeros((H, W), np.float32)
    used = []
    for k, pts in enumerate(faces):
        if face_size(pts) < 22:
            used.append(None)
            continue
        g = FaceGeo(pts, W, H)
        x0, y0, x1, y1 = g.box
        crop = out[y0:y1, x0:x1]
        st = stats[k] if stats is not None and stats[k] is not None else analyze(crop, g)
        used.append(st)
        if st is None:
            continue
        r, skin = apply(crop, g, st, P, 1.0 if strengths is None else strengths[k])
        out[y0:y1, x0:x1] = r
        skin_all[y0:y1, x0:x1] = np.maximum(skin_all[y0:y1, x0:x1], skin)
    return out, skin_all, used


# ------------------------------------------------------------------ photos
def detail(out, skin, up=1.0, clarity=0.30, sharp=None):
    """Luminance-only clarity + sharpening outside skin; amplitude-limited so
    high-contrast edges (hair against a bright wall) get no halos."""
    if sharp is None:
        sharp = 0.6 if up > 1 else 0.4
    non = 1 - np.clip(gblur(skin, 3) * 1.5, 0, 1)
    ycc = cv2.cvtColor(out.astype(np.float32), cv2.COLOR_RGB2YCrCb)
    Y = ycc[..., 0]
    Ls = max(out.shape[:2])
    d1 = np.clip(Y - gblur(Y, 0.003 * Ls), -0.03, 0.03)
    d2 = np.clip(Y - gblur(Y, 0.9), -0.035, 0.035)
    ycc[..., 0] = np.clip(Y + non * (clarity * d1 + sharp * d2), 0, 1)
    return cv2.cvtColor(ycc, cv2.COLOR_YCrCb2RGB)


def enhance_photo(img_u8, lm, max_side=2700, log=None):
    """Full photo pipeline: denoise -> (upscale) -> per-face retouch -> detail."""
    h, w = img_u8.shape[:2]
    L = max(h, w)
    if L > max_side:
        f = max_side / L
        img_u8 = cv2.resize(img_u8, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA)
    sig = noise_sigma(cv2.cvtColor(img_u8, cv2.COLOR_RGB2GRAY))
    hh = float(np.clip(sig * 0.9, 1.5, 6.0))
    img_u8 = cv2.fastNlMeansDenoisingColored(img_u8, None, hh, hh, 7, 21)
    up = 1.0
    if max(img_u8.shape[:2]) < 1700:
        up = 1.5
        img_u8 = cv2.resize(img_u8, None, fx=up, fy=up, interpolation=cv2.INTER_LANCZOS4)
    faces = detect_photo(lm, img_u8)
    img = img_u8.astype(np.float32) / 255
    out, skin, _ = retouch_faces(img, faces, PHOTO)
    out = detail(out, skin, up)
    if log is not None:
        log.update(noise=round(sig, 2), denoise_h=round(hh, 2), upscale=up, faces=len(faces),
                   size=list(out.shape[1::-1]))
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), faces


# ------------------------------------------------------------------ video
class Track:
    def __init__(self, pts):
        self.pts = pts.copy()
        self.st = None
        self.strength = 0.0
        self.miss = 0
        self.seen = 0


class VideoRetoucher:
    """Per-frame retouch with face tracking and temporal smoothing.

    Faces are discovered every `every` frames (multi-scale tiles + 90-degree
    rotations for people lying down) and followed in between by re-detecting
    each one in an upright crop around its last position. Landmarks and
    per-face statistics are smoothed over time so nothing flickers."""

    def __init__(self, W, H, P=VIDEO, every=6):
        self.W, self.H, self.P, self.every = W, H, P, every
        self.lm = landmarker(video=False, num_faces=6)
        self.lm1 = landmarker(video=False, num_faces=1)
        self.tracks = []
        self.frames = 0

    def discover(self, img_u8):
        found = detect_photo(self.lm, img_u8, (None, 0.5, 0.34)) + \
            [p for p in detect_rotated(self.lm, img_u8, (None, 0.5, 0.34)) if plausible(img_u8, p)]
        return dedupe(found)

    def process(self, img_u8, ts=None):
        for tr in self.tracks:
            d = detect_roi(self.lm1, img_u8, tr.pts)
            if d is None:
                # brief detector drop-outs: hold the last landmarks and strength
                tr.miss += 1
                if tr.miss > 3:
                    tr.strength = max(0.0, tr.strength - 0.15)
                continue
            s = face_size(tr.pts)
            motion = float(np.hypot(*(d[FACE_OVAL].mean(0) - tr.pts[FACE_OVAL].mean(0)))) / max(s, 1)
            a = float(np.clip(0.45 + motion * 6, 0.45, 0.95))
            tr.pts = tr.pts * (1 - a) + d * a
            tr.miss = 0
            tr.seen += 1
            tr.strength = min(1.0, tr.strength + 0.15)
        if self.frames % self.every == 0:
            for d in self.discover(img_u8):
                c, sz = d[FACE_OVAL].mean(0), face_size(d)
                if all(np.hypot(*(c - t.pts[FACE_OVAL].mean(0))) > 0.45 * max(sz, face_size(t.pts))
                       for t in self.tracks):
                    self.tracks.append(Track(d))
                    self.tracks[-1].strength = 0.15 if self.frames else 1.0
        self.frames += 1
        keep = []
        for t in sorted(self.tracks, key=lambda t: -t.seen):
            if t.strength <= 0 and t.miss > 0:
                continue
            c, sz = t.pts[FACE_OVAL].mean(0), face_size(t.pts)
            if all(np.hypot(*(c - k.pts[FACE_OVAL].mean(0))) > 0.45 * max(sz, face_size(k.pts)) for k in keep):
                keep.append(t)
        self.tracks = keep
        if not self.tracks:
            return img_u8
        img = img_u8.astype(np.float32) / 255
        faces = [t.pts for t in self.tracks]
        stats = []
        for t in self.tracks:
            if face_size(t.pts) < 22:
                stats.append(None)
                continue
            g = FaceGeo(t.pts, self.W, self.H)
            x0, y0, x1, y1 = g.box
            new = analyze(img[y0:y1, x0:x1], g)
            if new is not None:
                if t.st is None:
                    t.st = new
                else:
                    t.st = {k: t.st[k] * 0.85 + new[k] * 0.15 for k in new}
            stats.append(t.st)
        out, _, _ = retouch_faces(img, faces, self.P, [t.strength for t in self.tracks], stats)
        return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)

    def close(self):
        self.lm.close()
        self.lm1.close()
