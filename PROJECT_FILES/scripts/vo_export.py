"""Cut per-line voice files from the processed dialogue stem.  Usage: vo_export.py timeline.json dialog.wav out_dir"""
import sys, os, json, subprocess
import numpy as np, soundfile as sf
tl = json.load(open(sys.argv[1])); src = sys.argv[2]; out = sys.argv[3]
os.makedirs(out, exist_ok=True)
x, sr = sf.read(src, dtype='float32')
if x.ndim > 1: x = x.mean(1)
# one uniform gain for the whole stem: -16 LUFS integrated (keeps the relative balance of the film)
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', src, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
I = float(r.stderr[r.stderr.rindex('I:'):].split()[1])
g = 10 ** ((-16 - I) / 20)
x = x * g
print('stem integrated', I, 'LUFS -> gain', round(20 * np.log10(g), 2), 'dB')
# script lines = consecutive cues of one speaker (the script strictly alternates A/C)
lines = []
for s in tl['subs']:
    if lines and lines[-1]['who'] == s['who']:
        lines[-1]['t1'] = s['t1']; lines[-1]['text'] += ' ' + s['text']
    else:
        lines.append(dict(who=s['who'], t0=s['t0'], t1=s['t1'], text=s['text']))
assert len(lines) == 24, len(lines)
scene = [1, 1, 2, 2, 3, 3, 4, 4] + [5] * 4 + [6] * 4 + [7] * 4 + [8] * 4
cnt = {}
manifest = []
for k, (L, sc) in enumerate(zip(lines, scene)):
    prev_end = lines[k - 1]['t1'] if k else 0
    next_start = lines[k + 1]['t0'] if k + 1 < len(lines) else tl['total']
    a = max(L['t0'] - 0.15, (prev_end + L['t0']) / 2)
    b = min(L['t1'] + 0.35, (L['t1'] + next_start) / 2)
    seg = x[int(a * sr):int(b * sr)].copy()
    n = int(0.01 * sr); seg[:n] *= np.linspace(0, 1, n); seg[-n:] *= np.linspace(1, 0, n)
    who = 'alina' if L['who'] == 'A' else 'claude'
    key = (who, sc); cnt[key] = cnt.get(key, 0) + 1
    multi = sc >= 5
    name = f'{who}_scene_{sc:02d}' + (f'_{cnt[key]}' if multi else '') + '.wav'
    sf.write(os.path.join(out, name), seg, sr, subtype='PCM_24')
    plain = L['text'].replace('{', '').replace('}', '')
    manifest.append(f'{name}\t{a:7.2f}-{b:7.2f}s\t{plain}')
    print(name, round(b - a, 2), plain[:60])
open(os.path.join(out, 'LINES.txt'), 'w', encoding='utf-8').write(
    'файл\tпозиция в фильме\tтекст\n' + '\n'.join(manifest) + '\n')
