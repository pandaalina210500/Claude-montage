"""Assemble the 12 graded shots into the WINTER ROMANCE master (ProRes 422 HQ, 10-bit).

Cuts / dissolves via ffmpeg (concat + xfade), then per-frame finishing in float32:
soft highlight glow (pro-mist style), very light vignette, fade in / fade out.
"""
import json, subprocess, sys, numpy as np, cv2

S = '/tmp/claude-0/s/852716883331/scratchpad'
SH = json.load(open(f'{S}/scripts/shots.json'))
W, H, FPS = 1080, 1920, 30
LW = np.array([0.2126, 0.7152, 0.0722], np.float32)

GLOW_OPACITY = 0.14
FADE_IN = (0.0, 0.40)
FADE_OUT = (26.80, 28.00)


def nframes(path):
    return int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
                               '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', path],
                              capture_output=True, text=True).stdout.strip())


def build_graph():
    ids = [s['id'] for s in SH]
    n = {i: nframes(f'{S}/clips/{i}.mov') for i in ids}
    # runs separated by dissolves
    runs, cur = [], [SH[0]]
    for prev, s in zip(SH, SH[1:]):
        if s.get('din', 0) > 0:
            runs.append(cur); cur = [s]
        else:
            cur.append(s)
    runs.append(cur)
    inputs, parts = [], []
    for k, s in enumerate(SH):
        inputs += ['-i', f'{S}/clips/{s["id"]}.mov']
    idx = {s['id']: k for k, s in enumerate(SH)}
    labels, lengths = [], []
    for r, run in enumerate(runs):
        if len(run) == 1:
            parts.append(f'[{idx[run[0]["id"]]}:v]setpts=PTS-STARTPTS,settb=1/{FPS},fps={FPS}[r{r}]')
        else:
            ins = ''.join(f'[{idx[s["id"]]}:v]' for s in run)
            parts.append(f'{ins}concat=n={len(run)}:v=1:a=0,settb=1/{FPS},fps={FPS}[r{r}]')
        labels.append(f'r{r}')
        lengths.append(sum(n[s['id']] for s in run))
    acc_label, acc_len = labels[0], lengths[0]
    for r in range(1, len(runs)):
        d = int(round(runs[r][0]['din'] * FPS))
        off = (acc_len - d) / FPS
        out = f'x{r}'
        parts.append(f'[{acc_label}][{labels[r]}]xfade=transition=fade:duration={d / FPS:.6f}:offset={off:.6f}[{out}]')
        acc_label, acc_len = out, acc_len + lengths[r] - d
    parts.append(f'[{acc_label}]scale=in_color_matrix=bt709:in_range=tv,format=rgb48le[o]')
    return inputs, ';'.join(parts), acc_len


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = (x - W / 2) / (W / 2), (y - H / 2) / (H / 2)
    r = np.sqrt(nx ** 2 + 0.85 * ny ** 2)
    v = 1 - 0.12 * np.clip((r - 0.55) / 0.80, 0, 1) ** 1.6
    return v[..., None]


def finish(f, t, vig):
    x = f.astype(np.float32) / 65535.0
    lum = x @ LW
    m = smooth((lum - 0.70) / 0.25)[..., None]
    hl = cv2.resize(x * m, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hl = cv2.GaussianBlur(hl, (0, 0), 7.0)
    hl = cv2.resize(hl, (W, H), interpolation=cv2.INTER_LINEAR)
    x = 1 - (1 - x) * (1 - GLOW_OPACITY * hl)          # screen blend, low opacity
    x = x * vig
    a = 1.0
    if t < FADE_IN[1]:
        a *= smooth((t - FADE_IN[0]) / (FADE_IN[1] - FADE_IN[0]) + 1e-3)
    if t > FADE_OUT[0]:
        a *= 1 - smooth((t - FADE_OUT[0]) / (FADE_OUT[1] - FADE_OUT[0]))
    x = x * a
    return (np.clip(x, 0, 1) * 65535 + 0.5).astype(np.uint16)


def main(out_path, test_times=None):
    inputs, graph, total = build_graph()
    print('timeline frames:', total, '=', total / FPS, 's', flush=True)
    dec = subprocess.Popen(['ffmpeg', '-v', 'error'] + inputs +
                           ['-filter_complex', graph, '-map', '[o]', '-f', 'rawvideo', '-'],
                           stdout=subprocess.PIPE)
    vig = vignette()
    if test_times is None:
        enc = subprocess.Popen([
            'ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{W}x{H}',
            '-r', str(FPS), '-i', '-',
            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le',
            '-c:v', 'prores_ks', '-profile:v', '3', '-vendor', 'apl0',
            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out_path],
            stdin=subprocess.PIPE)
    want = {int(round(t * FPS)) for t in (test_times or [])}
    n, fsz = 0, W * H * 3 * 2
    while True:
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz:
            break
        f = np.frombuffer(buf, np.uint16).reshape(H, W, 3)
        if test_times is None:
            enc.stdin.write(finish(f, n / FPS, vig).tobytes())
        elif n in want:
            g = finish(f, n / FPS, vig)
            cv2.imwrite(f'{S}/fx/test_{n:04d}_fx.png', cv2.cvtColor((g >> 8).astype(np.uint8), cv2.COLOR_RGB2BGR))
            cv2.imwrite(f'{S}/fx/test_{n:04d}_raw.png', cv2.cvtColor((f >> 8).astype(np.uint8), cv2.COLOR_RGB2BGR))
        n += 1
    dec.wait()
    if test_times is None:
        enc.stdin.close(); enc.wait()
    print('frames written:', n, flush=True)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        main(None, [float(a) for a in sys.argv[2:]])
    else:
        main(f'{S}/master/WINTER_ROMANCE_master.mov')
