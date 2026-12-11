"""Remove the AI-generated 'Disney' text from clip 12174a05 (UV sterilizer shot).

Stage A  frames 0..91  (t < 3.81 s): ffmpeg delogo with a tracked, piecewise-linear box
                                     (keyframes in logo_kf.py).
Stage B  frames 86..91             : skin-safe clean-up of dark, unsaturated residue next to
                                     the passing finger (skin pixels are never modified).
Stage C  frames 92..112            : harmonic (Laplace) inpainting of the tracked box. Dirichlet
                                     boundary on top/bottom/right, mirror boundary at the frame
                                     edge, so gradients and the sterilizer edge continue smoothly.
Frames 113..115 keep a ~6 px remnant at x<6; scene 4 is framed with >=12 px cropped from the
left edge, so it never reaches the output.
Output: lossless H.264 (yuv444p) intermediate.
"""
import os, subprocess, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from logo_kf import KF, lerp_expr

SRC = "/root/.claude/uploads/faa21ac7-a808-56e2-a474-25a278e86dab/12174a05-Q2ydf.mp4"
OUT = sys.argv[1]
W, H = 704, 1280

KF2 = [(92, 0, 834, 86, 877), (93, 0, 832, 82, 874), (96, 0, 825, 74, 870), (99, 0, 817, 62, 864),
       (102, 0, 818, 54, 860), (105, 0, 818, 42, 860), (108, 0, 818, 32, 860), (111, 0, 819, 20, 858),
       (112, 0, 819, 18, 858)]


def box2(n):
    for (a, *ba), (b, *bb) in zip(KF2, KF2[1:]):
        if a <= n <= b:
            r = (n - a) / (b - a)
            return [int(round(p + (q - p) * r)) for p, q in zip(ba, bb)]
    return None


def kv(t, i):
    for a_, b_ in zip(KF, KF[1:]):
        if a_[0] <= t <= b_[0]:
            r = (t - a_[0]) / (b_[0] - a_[0])
            return a_[i] + (b_[i] - a_[i]) * r
    return KF[-1][i]


def smooth_profile(prof):
    pp = np.pad(prof, ((2, 2), (0, 0)), mode="edge")
    return (pp[:-4] + pp[1:-3] + pp[2:-2] + pp[3:-1] + pp[4:]) / 5


x = lerp_expr(1); y = lerp_expr(2); x2 = lerp_expr(3); y2 = lerp_expr(4)
dl = f"delogo=x='{x}':y='{y}':w='({x2})-({x})':h='({y2})-({y})':enable='lt(t,3.81)'"
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-vf", dl, "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-qp", "0",
                        "-preset", "veryfast", "-pix_fmt", "yuv444p", OUT], stdin=subprocess.PIPE)
n = 0
while True:
    buf = dec.stdout.read(W * H * 3)
    if len(buf) < W * H * 3:
        break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)

    # ---- Stage B: skin-safe residue clean-up beside the finger
    if 86 <= n <= 91:
        t = n / 24.0
        x1, y1, xx2, yy2 = [int(round(kv(t, i))) for i in (1, 2, 3, 4)]
        x1 = max(x1 - 2, 6); y1 -= 3; yy2 += 3; xx2 += 12
        reg = f[y1:yy2, x1:xx2]
        prof = smooth_profile(np.median(f[y1:yy2, x1 - 6:x1 - 1], axis=1))
        est = np.repeat(prof[:, None, :], reg.shape[1], axis=1)
        lum = reg.mean(axis=2); elum = est.mean(axis=2); sat = reg.max(axis=2) - reg.min(axis=2)
        skin = (reg[..., 0] - reg[..., 2]) > 22
        dark = ((elum - lum) > 10) & (sat < 40) & ~skin
        m = dark.copy(); m[1:] |= dark[:-1]; m[:-1] |= dark[1:]; m[:, 1:] |= dark[:, :-1]; m[:, :-1] |= dark[:, 1:]
        m &= ~skin
        k = m.astype(np.float32)[..., None] * 0.9
        f[y1:yy2, x1:xx2] = reg * (1 - k) + est * k

    # ---- Stage C: harmonic inpainting where the logo touches the frame edge
    b = box2(n)
    if b:
        x1, y1, xx2, yy2 = b
        reg = f[y1:yy2, x1:xx2]
        P = f[y1 - 1:yy2 + 1, 0:xx2 + 1].copy()          # 1-px border ring; left side = frame edge
        inside = np.zeros(P.shape[:2], bool); inside[1:-1, 0:-1] = True
        aa = np.linspace(0, 1, P.shape[0])[:, None, None]
        P[inside] = (P[0:1] * (1 - aa) + P[-1:] * aa)[inside]
        for _ in range(900):
            left = np.concatenate([P[:, 1:2], P[:, :-1]], axis=1)   # mirror at x=0
            right = np.concatenate([P[:, 1:], P[:, -1:]], axis=1)
            up = np.concatenate([P[:1], P[:-1]], axis=0); dn = np.concatenate([P[1:], P[-1:]], axis=0)
            Q = (left + right + up + dn) / 4
            P[inside] = Q[inside]
        est = P[1:-1, 0:xx2]
        hh, ww = reg.shape[:2]
        yy = np.minimum(np.arange(hh), np.arange(hh)[::-1])[:, None]; xr = np.arange(ww)[::-1][None, :]
        k = np.minimum(1.0, np.minimum((yy + 1) / 2.0, (xr + 1) / 2.0)).astype(np.float32)[..., None]
        f[y1:yy2, x1:xx2] = reg * (1 - k) + est * k

    enc.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    n += 1
enc.stdin.close(); enc.wait(); dec.wait()
print("frames", n)
