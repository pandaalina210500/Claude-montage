"""Build matched dialogue patches (48 kHz mono WAV) + room tone.
Each patch is EQ-matched (long-term spectrum) and pitch-matched to the native voice
of the character, band-limited like the native 32 kHz AAC audio, loudness-matched."""
import os, subprocess, json, tempfile
import numpy as np, soundfile as sf, librosa
from scipy import signal

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
OUT = P('patches', 'final'); os.makedirs(OUT, exist_ok=True)


def load(path, sr=SR):
    return librosa.load(path, sr=sr, mono=True)[0].astype(np.float64)


def native(clip, s, e):
    y = load(P('audio', f'{clip}_48k.wav'))
    return y[int(s * SR):int(e * SR)]


def rubber(y, pitch_semi=0.0, tempo=1.0):
    if abs(pitch_semi) < 1e-3 and abs(tempo - 1) < 1e-3:
        return y
    d = tempfile.mkdtemp()
    a, b = os.path.join(d, 'a.wav'), os.path.join(d, 'b.wav')
    sf.write(a, y, SR, subtype='FLOAT')
    f = f"rubberband=pitch={2 ** (pitch_semi / 12):.5f}:tempo={tempo:.5f}:formant=preserved:pitchq=quality:window=standard"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-af', f, b], check=True)
    return load(b)


def voiced_mask(y, thr_db=-32):
    hop = 480
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0]
    db = 20 * np.log10(rms + 1e-9)
    m = db > (db.max() + thr_db)
    return np.repeat(m, hop)[:len(y)]


def ltas(y):
    m = voiced_mask(y)
    x = y[m] if m.sum() > SR * 0.2 else y
    f, p = signal.welch(x, SR, nperseg=4096)
    return f, p + 1e-14


def smooth_oct(f, g_db, frac=3):
    out = np.zeros_like(g_db)
    for i, fc in enumerate(f):
        if fc <= 0:
            out[i] = g_db[i]; continue
        lo, hi = fc * 2 ** (-0.5 / frac), fc * 2 ** (0.5 / frac)
        sel = (f >= lo) & (f <= hi)
        out[i] = g_db[sel].mean()
    return out


def eq_match(y, ref, max_db=9.0):
    f, pt = ltas(y)
    _, pr = ltas(ref)
    g = 10 * np.log10(pr / pt)
    g = smooth_oct(f, g, 3)
    band = (f >= 120) & (f <= 9000)
    g -= np.median(g[band])               # loudness handled separately
    g = np.clip(g, -max_db, max_db)
    g[f < 70] = -12
    g[f > 15500] = -30                    # native audio is 32 kHz AAC (band-limited)
    taps = signal.firwin2(2049, f / (SR / 2), 10 ** (g / 20))
    return signal.fftconvolve(y, taps, mode='same')


def f0_median(y):
    f0, _, _ = librosa.pyin(librosa.resample(y, orig_sr=SR, target_sr=16000), fmin=70, fmax=420, sr=16000,
                            frame_length=1024, hop_length=160)
    f = f0[~np.isnan(f0)]
    return float(np.median(f)) if len(f) else 0.0


def vrms(y):
    m = voiced_mask(y)
    x = y[m] if m.sum() > 100 else y
    return np.sqrt(np.mean(x ** 2)) + 1e-12


def fade(y, a=0.008, b=0.02):
    y = y.copy(); na, nb = int(a * SR), int(b * SR)
    if na: y[:na] *= np.linspace(0, 1, na)
    if nb: y[-nb:] *= np.linspace(1, 0, nb)
    return y


def save(name, y, meta):
    sf.write(os.path.join(OUT, name + '.wav'), y.astype(np.float32), SR, subtype='FLOAT')
    meta[name] = {'dur': len(y) / SR}


if __name__ == '__main__':
    for c in range(1, 10):
        o = P('audio', f'clip0{c}_48k.wav')
        if not os.path.exists(o):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('src', f'clip0{c}.mp4'), '-vn', '-ac', '1', '-ar', str(SR), '-c:a', 'pcm_f32le', o], check=True)

    A_ref = np.concatenate([native('clip01', 1.0, 5.0), native('clip02', 0.0, 3.4), native('clip06', 0.0, 5.3), native('clip09', 0.7, 3.0)])
    C_ref = np.concatenate([native('clip04', 3.5, 12.0), native('clip05', 4.7, 11.7), native('clip01', 5.1, 9.6)])
    meta = {}

    # 1) Alina VO (ElevenLabs v4) – title card
    y = load(P('patches', 'el_alina_intro.mp3'))
    tgt = f0_median(native('clip01', 1.0, 5.0)); cur = f0_median(y)
    y = rubber(y, 12 * np.log2(tgt / cur) * 0.8)
    y = eq_match(y, A_ref)
    y *= vrms(native('clip01', 1.0, 5.0)) / vrms(y)
    t = librosa.effects.trim(y, top_db=45)[1]; y = y[max(t[0] - 480, 0):t[1] + 2400]
    save('p_alina_vo', fade(y), meta); meta['p_alina_vo'].update(f0_from=cur, f0_to=tgt)

    # 2) Alina "чтобы монтаж" (Silero baya) – replaces garbled native 1.73-2.22 in clip01
    y = load(P('tts', 's_chtoby_baya.wav'))
    seg = y[int(0.90 * SR):int(1.80 * SR)]
    tgt = f0_median(native('clip01', 1.0, 3.4)); cur = f0_median(seg)
    seg = rubber(seg, 12 * np.log2(tgt / cur), tempo=1.25)
    seg = eq_match(seg, A_ref)
    seg *= vrms(native('clip01', 1.0, 3.4)) / vrms(seg)
    t = librosa.effects.trim(seg, top_db=40)[1]; seg = seg[t[0]:t[1]]
    save('p_alina_chtoby', fade(seg, 0.006, 0.012), meta); meta['p_alina_chtoby'].update(f0_from=cur, f0_to=tgt)

    # 3) Claude "Каждый переход должен иметь смысл." (ElevenLabs v4, Mason)
    y = load(P('patches', 'el_claude_perehod.mp3'))
    tgt = f0_median(native('clip04', 3.5, 12.0)); cur = f0_median(y)
    sh = float(np.clip(12 * np.log2(tgt / cur), -3, 3))
    y = rubber(y, sh)
    y = eq_match(y, C_ref)
    y *= vrms(native('clip04', 3.5, 12.0)) / vrms(y)
    t = librosa.effects.trim(y, top_db=45)[1]; y = y[max(t[0] - 480, 0):t[1] + 2400]
    save('p_claude_perehod', fade(y), meta); meta['p_claude_perehod'].update(f0_from=cur, f0_to=tgt, shift=sh)

    # 4) Claude "-нк" tail for native "лип-си|" (ElevenLabs "липсинк" 0.52-0.92 s)
    y = load(P('patches', 'el_claude_lipsync.mp3'))
    seg = y[int(0.515 * SR):int(0.92 * SR)]
    seg = eq_match(seg, C_ref, max_db=6)
    ref = native('clip05', 11.20, 12.04)
    seg *= (vrms(ref) / vrms(y[int(0.03 * SR):int(0.25 * SR)]))   # level as the voiced "ли" of the TTS word
    save('p_claude_nk', fade(seg, 0.004, 0.06), meta)

    # 5) Claude "-ром" tail for native "продюсе|" (Silero eugene, from the "р" onset)
    y = load(P('tts', 's_prodyuserom_eugene.wav'))
    whole = y[int(0.63 * SR):int(1.25 * SR)]
    cur = f0_median(whole); tgt = 118.0
    yy = rubber(y, 12 * np.log2(tgt / cur))
    seg = yy[int(1.005 * SR):int(1.22 * SR)]
    seg = eq_match(seg, C_ref, max_db=6)
    seg *= vrms(native('clip01', 9.40, 10.04)) / vrms(yy[int(0.63 * SR):int(0.86 * SR)])
    save('p_claude_rom', fade(seg, 0.004, 0.05), meta); meta['p_claude_rom'].update(f0_from=cur, f0_to=tgt)

    # 6) "быстрее" repair in clip06: stretch the vowel 13.74-13.86 to cover 13.74-14.02
    v = native('clip06', 13.735, 13.865)
    v2 = rubber(v, 0, tempo=(0.13 / 0.285))
    v2 = v2[:int(0.285 * SR)]
    save('p_claude_bystree_vowel', v2, meta)

    # room tone from native silences
    rt = np.concatenate([native('clip07', 0.05, 0.70), native('clip08', 0.05, 0.70), native('clip09', 0.05, 0.62)])
    save('roomtone', rt, meta)
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), indent=1)
    print(json.dumps(meta, indent=1))
