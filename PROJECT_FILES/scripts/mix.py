"""Final audio mix. Usage: mix.py timeline.json music.wav out_dir
Builds: dialog_raw.wav, dialog.wav (processed), music_ducked.wav, sfx.wav, mix_premaster.wav, mix.wav (-14 LUFS / -1 dBTP)
"""
import sys, os, json, subprocess
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tl = json.load(open(sys.argv[1]))
music_path = sys.argv[2]
OUT = sys.argv[3]
os.makedirs(OUT, exist_ok=True)
TOTAL = tl['total']
N = int(round(TOTAL * SR))


def db(x):
    return 10 ** (x / 20)


def fades(x, fi, fo):
    x = x.copy()
    n_i = max(1, int(fi * SR)); n_o = max(1, int(fo * SR))
    n_i = min(n_i, len(x)); n_o = min(n_o, len(x))
    x[:n_i] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n_i))
    x[-n_o:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n_o))
    return x


def place(buf, x, t):
    i = int(round(t * SR))
    if i < 0:
        x = x[-i:]; i = 0
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n]


def mono(x):
    return x if x.ndim == 1 else x.mean(1)


AUD = {}


def clip_audio(c):
    if c not in AUD:
        x, sr = sf.read(os.path.join(ROOT, 'audio', c + '_48k.wav'), dtype='float32')
        assert sr == SR
        AUD[c] = mono(x)
    return AUD[c]


# ------------------------------------------------------------- dialogue stem
dlg = np.zeros(N + SR, np.float32)
room, _ = sf.read(os.path.join(ROOT, 'patches/final/roomtone.wav'), dtype='float32'); room = mono(room)
for ev in tl['dialog']:
    if ev['kind'] == 'native':
        a = clip_audio(ev['clip'])
        x = a[int(round(ev['a'] * SR)):int(round(ev['b'] * SR))]
    else:
        x, sr = sf.read(os.path.join(ROOT, 'patches/final', ev['name'] + '.wav'), dtype='float32'); x = mono(x)
        assert sr == SR
        if ev.get('bed', True):
            # room tone bed under the clean patch so the noise floor does not drop out
            pad = 0.04
            n = len(x) + int(2 * pad * SR)
            reps = int(np.ceil(n / len(room))) + 1
            bed = np.tile(room, reps)[:n]
            place(dlg, fades(bed, 0.03, 0.03), ev['t'] - pad)
    x = fades(x, ev['fi'], ev['fo']) * db(ev.get('gain', 0.0))
    place(dlg, x, ev['t'])
dlg = dlg[:N]
sf.write(os.path.join(OUT, 'dialog_raw.wav'), dlg, SR, subtype='FLOAT')

# ------------------------------------------------------------- per-line loudness levelling
subs = tl['subs']
# merge consecutive cues of the same speaker into phrases
phr = []
for s in subs:
    if phr and phr[-1]['who'] == s['who'] and s['t0'] - phr[-1]['t1'] < 0.35:
        phr[-1]['t1'] = s['t1']
    else:
        phr.append(dict(t0=s['t0'], t1=s['t1'], who=s['who']))


def active_rms(x):
    """RMS over 20 ms frames that are within 25 dB of the phrase's loudest frames"""
    f = 960
    n = len(x) // f
    if n == 0:
        return -80
    e = (x[:n * f].reshape(n, f) ** 2).mean(1)
    el = 10 * np.log10(e + 1e-12)
    thr = np.percentile(el, 95) - 25
    sel = e[el > thr]
    return 10 * np.log10(sel.mean() + 1e-12)


for p in phr:
    p['lv'] = active_rms(dlg[int(p['t0'] * SR):int(p['t1'] * SR)])
TGT = float(np.median([p['lv'] for p in phr]))
print('levelling target', round(TGT, 1))
for p in phr:
    p['g'] = float(np.clip(TGT - p['lv'], -5, 5))
print('phrase levels (dBFS active RMS) and gain:')
for p in phr:
    print(f"  {p['t0']:7.2f}-{p['t1']:7.2f} {p['who']} lv {p['lv']:6.1f}  g {p['g']:+5.1f}")
# gain envelope: change only in the gaps between phrases
genv = np.zeros(N, np.float32)
bounds = [0.0]
for a, b in zip(phr[:-1], phr[1:]):
    bounds.append(0.5 * (a['t1'] + b['t0']))
bounds.append(TOTAL)
for k, p in enumerate(phr):
    genv[int(bounds[k] * SR):int(bounds[k + 1] * SR)] = p['g']
genv = uniform_filter1d(genv, int(0.06 * SR))
dlg_l = dlg * db(genv)
sf.write(os.path.join(OUT, 'dialog_level.wav'), dlg_l, SR, subtype='FLOAT')

# ------------------------------------------------------------- dialogue chain (ffmpeg)
chain = ('highpass=f=75:poles=2,'
         'afftdn=nr=5:nf=-52:tn=1,'
         'equalizer=f=250:t=q:w=1.0:g=-1.5,'
         'equalizer=f=3200:t=q:w=1.2:g=1.5,'
         'deesser=i=0.35:m=0.5:f=0.5,'
         'acompressor=threshold=-24dB:ratio=2.2:attack=6:release=120:knee=4:makeup=1.5,'
         'alimiter=limit=0.89:attack=2:release=40:level=false')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(OUT, 'dialog_level.wav'), '-af', chain,
                '-ar', str(SR), '-c:a', 'pcm_f32le', os.path.join(OUT, 'dialog.wav')], check=True)
dp, _ = sf.read(os.path.join(OUT, 'dialog.wav'), dtype='float32'); dp = mono(dp)[:N]
if len(dp) < N:
    dp = np.pad(dp, (0, N - len(dp)))

# ------------------------------------------------------------- music: level, ducking, dips, ending
mus, sr = sf.read(music_path, dtype='float32')
assert sr == SR
if mus.ndim == 1:
    mus = np.stack([mus, mus], 1)
mus = mus[:N]
if len(mus) < N:
    mus = np.pad(mus, ((0, N - len(mus)), (0, 0)))
MUS_BASE = -6.5      # music bed level relative to its peak-normalised render
DUCK = -8.5          # extra attenuation while someone speaks
speech = np.zeros(N, np.float32)
for p in phr:
    speech[max(0, int((p['t0'] - 0.10) * SR)):int((p['t1'] + 0.12) * SR)] = 1.0
# asymmetric smoothing: quick attack (~80 ms), slow release (~450 ms)
dk = np.zeros(N, np.float32)
hop = 240
env = speech[::hop]
out = np.zeros_like(env)
a_att = np.exp(-hop / (0.08 * SR)); a_rel = np.exp(-hop / (0.45 * SR))
v = 0.0
for i, s in enumerate(env):
    a = a_att if s > v else a_rel
    v = a * v + (1 - a) * s
    out[i] = v
# look-ahead: shift envelope earlier by 60 ms so the duck lands before the first syllable
sh = int(0.06 * SR / hop)
out = np.concatenate([out[sh:], np.full(sh, out[-1])])
dk = np.interp(np.arange(N), np.arange(len(out)) * hop, out).astype(np.float32)
mgain_db = MUS_BASE + DUCK * dk
# the playful comedy cue is composed sparser/quieter: lift it a little
secs = dict(tl['music']['sections'])
cm = np.zeros(N, np.float32)
cm[int(secs['comedy'] * SR):int(tl['music']['stop'] * SR)] = 1.0
mgain_db += 3.0 * uniform_filter1d(cm, int(0.5 * SR))
for t0, t1, g in tl['music'].get('dips', []):
    d = np.zeros(N, np.float32)
    d[int(t0 * SR):int(t1 * SR)] = 1.0
    d = uniform_filter1d(d, int(0.15 * SR))
    mgain_db += g * d
# gentle intro swell and end fade with the picture
fi = np.clip(np.arange(N) / (0.25 * SR), 0, 1)
fo = np.clip((TOTAL - np.arange(N) / SR) / 1.2, 0, 1)
mg = db(mgain_db) * fi * fo
musd = mus * mg[:, None]
sf.write(os.path.join(OUT, 'music_ducked.wav'), musd, SR, subtype='FLOAT')

# ------------------------------------------------------------- sfx
fx = np.zeros((N + 4 * SR, 2), np.float32)
for c in tl['sfx']:
    x, sr = sf.read(os.path.join(ROOT, 'sfx', c['name'] + '.wav'), dtype='float32')
    assert sr == SR
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    i = int(round(c['t'] * SR))
    n = min(len(x), len(fx) - i)
    fx[i:i + n] += x[:n] * db(c['gain'])
fx = fx[:N]
fx *= fo[:, None]
sf.write(os.path.join(OUT, 'sfx.wav'), fx, SR, subtype='FLOAT')

# ------------------------------------------------------------- sum + master
mix = musd + fx + dp[:, None] * np.array([1.0, 1.0], np.float32)
# final fade with the fade-to-black (last 0.55 s of picture)
mix *= np.clip((TOTAL - np.arange(N) / SR) / 0.55, 0, 1)[:, None] ** 0.7
sf.write(os.path.join(OUT, 'mix_premaster.wav'), mix, SR, subtype='FLOAT')

# two-pass loudnorm to -14 LUFS / -1 dBTP
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', os.path.join(OUT, 'mix_premaster.wav'), '-af',
                    'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True)
js = r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1]
m = json.loads(js)
print('pass1:', {k: m[k] for k in ('input_i', 'input_tp', 'input_lra', 'input_thresh')})
ln = ('loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:'
      'measured_thresh={input_thresh}:offset={target_offset}:linear=true:print_format=summary').format(**m)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(OUT, 'mix_premaster.wav'), '-af', ln + ',aresample=48000',
                '-c:a', 'pcm_s24le', os.path.join(OUT, 'mix.wav')], check=True)
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', os.path.join(OUT, 'mix.wav'), '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                   capture_output=True, text=True)
print(r.stderr[r.stderr.rindex('Summary'):])
