"""Render each shot of WINTER ROMANCE as a graded 1080x1920 / 30 fps ProRes clip.

One resampling step per frame: stabilisation correction + digital zoom + upscale
are composed into a single affine map (Lanczos). Stabilisation is rigid
(translation + rotation only) so faces and bodies are never warped.
"""
import json, subprocess, sys, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d

S = '/tmp/claude-0/s/852716883331/scratchpad'
SRC = {'A': f'{S}/src/A_persona.mp4', 'B': f'{S}/src/B_img0102.mp4'}
LUT = f'{S}/grade/winter_romance.cube'
W0, H0 = 720, 1280          # source (display orientation)
WO, HO = 1080, 1920         # output
FPS = 30

# id, timeline start/end, source, source-in (at timeline start), speed,
# zoom start/end, centre start/end (normalised source coords), stabilise,
# dissolve-in / dissolve-out lengths (timeline seconds, centred on the cut)
SHOTS = json.load(open(f'{S}/scripts/shots.json'))
import os as _os
FORCE_NOSTAB = _os.environ.get('NOSTAB') == '1'


def ffmpeg_frames(src, s0, s1, speed, scale=None, gray=False, denoise=False):
    """Yield output-rate frames covering source [s0,s1] slowed by `speed`."""
    pre = max(0.0, s0 - 2.0)
    vf = [f'trim=start={s0 - pre:.4f}:end={s1 - pre:.4f}', 'setpts=PTS-STARTPTS']
    if denoise:
        vf.append('hqdn3d=1.2:1.2:0:0')   # spatial only before warping (temporal would lag vs. tracking)
    vf += [f'setpts=PTS/{speed}', f'fps={FPS}:round=near']
    if scale:
        vf.append(f'scale={scale[0]}:{scale[1]}:flags=area')
    vf.append('scale=in_color_matrix=bt709:in_range=tv')
    pix = 'gray' if gray else 'rgb48le'
    w, h = scale if scale else (W0, H0)
    ch, bps = (1, 1) if gray else (3, 2)
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{pre:.4f}', '-i', SRC[src], '-an',
           '-vf', ','.join(vf), '-f', 'rawvideo', '-pix_fmt', pix, '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * ch * bps
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        a = np.frombuffer(buf, np.uint8 if gray else np.uint16)
        yield a.reshape(h, w) if gray else a.reshape(h, w, 3)
    p.wait()


def track(src, s0, s1, speed):
    """Cumulative rigid camera path (dx, dy, da) per output frame, source pixel units."""
    k = 2  # track at half resolution
    prev, pts_prev = None, None
    path = [(0.0, 0.0, 0.0)]
    for g in ffmpeg_frames(src, s0, s1, speed, scale=(W0 // k, H0 // k), gray=True):
        if prev is not None:
            p0 = cv2.goodFeaturesToTrack(prev, 400, 0.01, 8)
            dx = dy = da = 0.0
            if p0 is not None and len(p0) > 10:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, p0, None, winSize=(21, 21), maxLevel=3)
                good = st.ravel() == 1
                if good.sum() > 10:
                    m, inl = cv2.estimateAffinePartial2D(p0[good], p1[good], method=cv2.RANSAC,
                                                         ransacReprojThreshold=2.0)
                    if m is not None:
                        # express as rotation about the frame centre + translation
                        cc = np.array([W0 / k / 2, H0 / k / 2])
                        t = m[:, 2] + m[:, :2] @ cc - cc
                        dx, dy = t[0] * k, t[1] * k
                        da = float(np.arctan2(m[1, 0], m[0, 0]))
            x, y, a = path[-1]
            path.append((x + dx, y + dy, a + da))
        prev = g
    return np.array(path)


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def render(shot):
    sid = shot['id']
    src, speed = shot['src'], shot['speed']
    t0, t1 = shot['t0'], shot['t1']
    din, dout = shot.get('din', 0.0), shot.get('dout', 0.0)
    # timeline span incl. dissolve handles
    T0, T1 = t0 - din / 2, t1 + dout / 2
    s0 = shot['s_in'] - (din / 2) * speed
    s1 = shot['s_in'] + (T1 - t0) * speed + 3.0 / 60  # small tail margin
    nframes = int(round((T1 - T0) * FPS))
    z0, z1 = shot['zoom']
    c0, c1 = np.array(shot['center'][0]), np.array(shot['center'][1])

    if shot.get('stab') and not FORCE_NOSTAB:
        raw = track(src, s0, s1, speed)
        sig = shot.get('stab_sigma', 8)
        smooth = np.stack([gaussian_filter1d(raw[:, i], sig, mode='nearest') for i in range(3)], 1)
        corr = raw - smooth            # what to undo (shake)
    else:
        corr = None

    out = f'{S}/clips/{sid}.mov' if not FORCE_NOSTAB else f'{S}/clips_nostab/{sid}.mov'
    enc = subprocess.Popen([
        'ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb48le',
        '-s', f'{WO}x{HO}', '-r', str(FPS), '-i', '-',
        '-vf', f'lut3d=file={LUT}:interp=tetrahedral,cas=strength=0.22,'
               'scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le,hqdn3d=0:0:2.2:2.2',
        '-c:v', 'prores_ks', '-profile:v', '3', '-vendor', 'apl0',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        out], stdin=subprocess.PIPE)

    n = 0
    clampn = 0
    for f in ffmpeg_frames(src, s0, s1, speed, denoise=True):
        if n >= nframes:
            break
        u = n / max(1, nframes - 1)
        e = smoothstep(u) if shot.get('ease', True) else u
        z = z0 + (z1 - z0) * e
        c = (c0 + (c1 - c0) * e) * np.array([W0, H0])
        sc = (WO / W0) * z                      # output px per source px
        half = np.array([W0, H0]) / (2 * z)     # half visible window in source px
        # keep window inside the frame
        lo = half + (np.array([0.0, 8.0]) if corr is not None else 0.0)  # tiny top room for vertical stabilisation
        c = np.clip(c, lo, np.array([W0, H0]) - half)
        dx = dy = da = 0.0
        if corr is not None and n < len(corr):
            dx, dy, da = corr[n]
            # rotation-safe margin: limit shift so window + rotation stays in frame
            mx = (c[0] - half[0]) if dx < 0 else (W0 - c[0] - half[0])
            my = (c[1] - half[1]) if dy < 0 else (H0 - c[1] - half[1])
            rot_m = abs(np.sin(da)) * half[1] + 2
            lim_x, lim_y = max(0, mx - rot_m), max(0, my - abs(np.sin(da)) * half[0] - 2)
            if abs(dx) > lim_x or abs(dy) > lim_y:
                clampn += 1
            dx = float(np.clip(dx, -lim_x, lim_x))
            dy = float(np.clip(dy, -lim_y, lim_y))
            rl = shot.get('rot_lim', 0.02)
            da = float(np.clip(da, -rl, rl))
        # output (u,v) -> q = c + ((u,v) - O/2)/sc
        # stabilisation (measured about the FRAME centre cf): src = Rot(da)(q - cf) + cf + (dx,dy)
        ca, sa = np.cos(da), np.sin(da)
        Rot = np.array([[ca, -sa], [sa, ca]])
        cf = np.array([W0 / 2, H0 / 2])
        A = Rot / sc
        offs = Rot @ (c - cf) + cf + np.array([dx, dy]) - A @ np.array([WO / 2, HO / 2])
        M = np.hstack([A, offs[:, None]])
        g = cv2.warpAffine(f, M, (WO, HO), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
                           borderMode=cv2.BORDER_REFLECT)
        enc.stdin.write(g.tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    print(f'{sid}: {n}/{nframes} frames, src {s0:.3f}-{s1:.3f}s, stab={"yes" if corr is not None else "no"}'
          + (f', clamped {clampn}' if corr is not None else '')
          + (f', max shake {np.abs(corr[:, :2]).max():.1f}px' if corr is not None else ''), flush=True)
    if n < nframes:
        print(f'WARNING {sid}: short by {nframes - n} frames', flush=True)


if __name__ == '__main__':
    import os
    os.makedirs(f'{S}/clips', exist_ok=True)
    os.makedirs(f'{S}/clips_nostab', exist_ok=True)
    only = set(sys.argv[1:])
    for sh in SHOTS:
        if not only or sh['id'] in only:
            render(sh)
