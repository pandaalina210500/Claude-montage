#!/usr/bin/env python3
"""Render one clip of the film to 1080x1920 / 30 fps with grade, camera motion and light FX.

usage: render_clip.py clips.json INDEX OUTDIR
"""
import json, sys, subprocess, os, math
import numpy as np
import cv2

W, H, FPS = 1080, 1920, 30
SW, SH = 704, 1248

cfg = json.load(open(sys.argv[1]))
spec = cfg['clips'][int(sys.argv[2])]
outdir = sys.argv[3]
os.makedirs(outdir, exist_ok=True)
name = spec['name']
dur = spec['dur']
N = int(round(dur * FPS))


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- source frames
def source_frames():
    if spec.get('still'):
        img = cv2.imread(spec['still'], cv2.IMREAD_COLOR)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        for _ in range(N):
            yield img
        return
    speed = spec.get('speed', 1.0)
    src_in = spec.get('src_in', 0.0)
    span = spec.get('src_span', dur * speed)
    vf = f"setpts=(PTS-STARTPTS)/{speed},minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{src_in:.3f}', '-t', f'{span + 0.2:.3f}', '-i', spec['src'],
           '-map', '0:v:0', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    fsz = SW * SH * 3
    last = None
    n_motion = int(round(span / speed * FPS))
    for i in range(N):
        if i < n_motion:
            buf = p.stdout.read(fsz)
            if len(buf) == fsz:
                last = np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
        yield last  # freeze on last frame when the source runs out
    p.stdout.close()
    p.wait()


# ---------------------------------------------------------------- grade
g = spec.get('grade', {})
EXPO = g.get('expo', 1.0)
SAT = g.get('sat', 0.95)
TEMP = g.get('temp', 0.0)      # + warmer
GAMMA = g.get('gamma', 1.0)
SH_STR = g.get('shadow', 1.0)
HI_STR = g.get('high', 1.0)
CONTRAST = g.get('contrast', 0.22)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
rx = (xx - W / 2) / (W / 2)
ry = (yy - H / 2) / (H / 2)
VIG = (1.0 - g.get('vignette', 0.22) * np.clip((rx ** 2 * 0.9 + ry ** 2 * 0.75) - 0.15, 0, None)).astype(np.float32)[..., None]
SHADOW_TINT = np.array([-0.030, -0.006, 0.050], np.float32)
HIGH_TINT = np.array([0.040, 0.014, -0.032], np.float32)
BLACK_LIFT = np.array([0.010, 0.016, 0.034], np.float32)
rng = np.random.default_rng(1234 + int(sys.argv[2]))


def grade(rgb):
    x = rgb.astype(np.float32) / 255.0
    x = x * EXPO
    if GAMMA != 1.0:
        x = np.power(np.clip(x, 0, None), 1.0 / GAMMA)
    if TEMP:
        x = x * np.array([1 + TEMP, 1 + TEMP * 0.35, 1 - TEMP], np.float32)
    L = (x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722)[..., None]
    x = L + (x - L) * SAT
    ws = np.clip((0.42 - L) / 0.42, 0, 1) ** 1.4 * SH_STR
    wh = np.clip((L - 0.50) / 0.50, 0, 1) ** 1.3 * HI_STR
    x = x + ws * SHADOW_TINT + wh * HIGH_TINT
    c = np.clip(x, 0, 1)
    s = c * c * (3 - 2 * c)
    x = x + (s - c) * CONTRAST
    x = BLACK_LIFT + x * (1 - BLACK_LIFT)
    x = x * VIG
    return x


def sharpen(x, amount=0.30, sigma=1.1):
    b = cv2.GaussianBlur(x, (0, 0), sigma)
    return x + (x - b) * amount


# ---------------------------------------------------------------- light FX
qy, qx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32) * 4.0


def glow_layer(cx, cy, radius, color, strength):
    d2 = ((qx - cx) ** 2 + (qy - cy) ** 2) / (radius ** 2)
    a = cv2.resize(np.exp(-d2).astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * strength
    return a * np.array(color, np.float32)


class Dust:
    def __init__(self, n, region, seed, color=(1.0, 0.86, 0.6)):
        r = np.random.default_rng(seed)
        x0, y0, x1, y1 = region
        self.x = r.uniform(x0, x1, n)
        self.y = r.uniform(y0, y1, n)
        self.vx = r.normal(0.15, 0.25, n)
        self.vy = r.normal(-0.25, 0.2, n)
        self.size = r.uniform(1.2, 3.6, n)
        self.phase = r.uniform(0, 6.28, n)
        self.bright = r.uniform(0.25, 0.9, n)
        self.color = np.array(color, np.float32)
        self.region = region

    def layer(self, t):
        lay = np.zeros((H // 2, W // 2), np.float32)
        x0, y0, x1, y1 = self.region
        px = x0 + (self.x - x0 + self.vx * t * FPS) % (x1 - x0)
        py = y0 + (self.y - y0 + self.vy * t * FPS) % (y1 - y0)
        tw = 0.55 + 0.45 * np.sin(self.phase + t * 1.7)
        for i in range(len(px)):
            cv2.circle(lay, (int(px[i] * 2), int(py[i] * 2)), max(int(self.size[i] * 2), 1), float(self.bright[i] * tw[i]), -1,
                       lineType=cv2.LINE_AA, shift=2)
        lay = cv2.GaussianBlur(lay, (0, 0), 0.9)
        lay = cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)
        return lay[..., None] * self.color


fx = spec.get('fx', {})
dust = None
if 'dust' in fx:
    d = fx['dust']
    dust = Dust(d.get('n', 70), d.get('region', [0, 0, W, H]), d.get('seed', 7))

# parallax foreground mask (in source pixel coords) for stills
fg_mask = None
if 'parallax' in spec:
    pm = spec['parallax']
    m = np.zeros((SH, SW), np.float32)
    pts = np.array(pm['poly'], np.int32)
    cv2.fillPoly(m, [pts], 1.0)
    fg_mask = cv2.GaussianBlur(m, (0, 0), pm.get('feather', 18))

# ---------------------------------------------------------------- camera
cam = spec.get('cam', {})
z0, z1 = cam.get('z', [1.0, 1.05])
c0 = cam.get('c0', [0.5, 0.5])
c1 = cam.get('c1', c0)
BASE = max(W / SW, H / SH)


def affine(t_norm, extra_zoom=1.0):
    e = ease(t_norm) if cam.get('ease', True) else t_norm
    z = lerp(z0, z1, e) * extra_zoom
    S = BASE * z
    cx = lerp(c0[0], c1[0], e) * SW
    cy = lerp(c0[1], c1[1], e) * SH
    hw, hh = W / 2 / S, H / 2 / S
    cx = min(max(cx, hw), SW - hw)
    cy = min(max(cy, hh), SH - hh)
    return np.float32([[S, 0, W / 2 - S * cx], [0, S, H / 2 - S * cy]]), S, cx, cy


# ---------------------------------------------------------------- render
out_path = os.path.join(outdir, f'{name}.mp4')
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                        '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '12',
                        '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                        '-colorspace', 'bt709', out_path], stdin=subprocess.PIPE)
grain = g.get('grain', 0.010)
for i, frame in enumerate(source_frames()):
    t = i / FPS
    tn = i / max(N - 1, 1)
    M, S, cx, cy = affine(tn)
    src = frame
    out = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if fg_mask is not None:
        pz = spec['parallax'].get('fg_extra', 0.03) * ease(tn)
        M2, _, _, _ = affine(tn, 1.0 + pz)
        fg = cv2.warpAffine(src, M2, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        mk = cv2.warpAffine(fg_mask, M2, (W, H), flags=cv2.INTER_LINEAR)[..., None]
        out = (fg.astype(np.float32) * mk + out.astype(np.float32) * (1 - mk)).astype(np.uint8)
    x = grade(out)
    x = sharpen(x, g.get('sharpen', 0.30))
    # light effects (positions given in source coords, transformed with the camera)
    if 'sun' in fx:
        sfx = fx['sun']
        sx = M[0, 0] * sfx['x'] + M[0, 2]
        sy = M[1, 1] * sfx['y'] + M[1, 2]
        pulse = 1.0 + 0.12 * math.sin(t * 0.9)
        x = x + glow_layer(sx, sy, sfx.get('r', 260) * S / BASE, (1.0, 0.78, 0.45), sfx.get('s', 0.16) * pulse)
        x = x + glow_layer(sx, sy, sfx.get('r', 260) * 0.35 * S / BASE, (1.0, 0.9, 0.7), sfx.get('s', 0.16) * 0.8 * pulse)
    if 'bloom' in fx:
        b = fx['bloom']
        a = max(0.0, 1 - abs(t - b['t']) / b['w'])
        if a > 0:
            bx = M[0, 0] * b['x'] + M[0, 2]
            by = M[1, 1] * b['y'] + M[1, 2]
            x = x + glow_layer(bx, by, b.get('r', 520), (1.0, 0.85, 0.55), b.get('s', 0.35) * ease(a))
    if dust is not None:
        x = x + dust.layer(t) * fx['dust'].get('s', 0.55)
    if grain:
        n = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
        n = cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        x = x + n * grain
    fin = np.clip(x * 255.0 + 0.5, 0, 255).astype(np.uint8)
    enc.stdin.write(fin.tobytes())
enc.stdin.close()
enc.wait()
print(name, N, 'frames ->', out_path)
