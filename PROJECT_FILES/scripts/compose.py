"""Original score for ALINA x CLAUDE. Usage: compose.py timeline.json out_dir
timeline.json: {"total": s, "bpm": 100,
                "sections": [["intro", t], ["analysis", t], ["editing", t], ["lipsync", t], ["comedy", t]],
                "stop": t_stop, "ending": t_end_start}
Writes music.wav (full mix) plus stems music_<section>.wav are not needed; one stereo bed."""
import sys, json, os
import numpy as np
import soundfile as sf
sys.path.insert(0, os.path.dirname(__file__))
from synth import *  # noqa

cfg = json.load(open(sys.argv[1]))
out_dir = sys.argv[2]
TOTAL = cfg['total']
BPM = cfg.get('bpm', 100)
BEAT = 60 / BPM
BAR = 4 * BEAT
N = int((TOTAL + 4) * SR)

# stems so we can balance / reverb separately
S = {k: np.zeros((N, 2), np.float32) for k in ('pad', 'keys', 'arp', 'bass', 'drums', 'fx')}

CH = {
    'F': ([53, 57, 60, 64], 41), 'Am': ([52, 55, 57, 60], 45), 'Dm': ([53, 57, 60, 62], 38),
    'Bb': ([53, 57, 58, 62], 46), 'C': ([52, 55, 60, 64], 48), 'Gm': ([53, 55, 58, 62], 43),
    'C7': ([52, 55, 58, 60], 48), 'Dm9': ([52, 53, 57, 60], 38), 'Fadd9': ([55, 57, 60, 65], 41),
}
PROG = {
    'intro': ['F', 'Am', 'Dm', 'Bb'],
    'analysis': ['F', 'Am', 'Dm', 'Bb'],
    'editing': ['Dm', 'Bb', 'F', 'C'],
    'lipsync': ['Dm', 'Bb', 'F', 'C'],
    'comedy': ['F', 'Dm', 'Gm', 'C7'],
    'ending': ['Bb', 'C', 'Am', 'Dm', 'Bb', 'C', 'F', 'F'],
}

secs = cfg['sections']
stop = cfg['stop']
end_start = cfg['ending']


def section_at(t):
    cur = secs[0][0]
    for name, st in secs:
        if t >= st - 0.6 * BAR:  # switch on the bar that is closest to the scene cut
            cur = name
    return cur


def bar_events(kind, b0, chord_name, bar_idx, nbars_in_sec):
    notes, root = CH[chord_name]
    # ---------- pads ----------
    if kind in ('intro', 'analysis', 'editing', 'lipsync', 'ending'):
        cut = {'intro': 1500, 'analysis': 1300, 'editing': 2200, 'lipsync': 1500, 'ending': 1800}[kind]
        amp = {'intro': 0.075, 'analysis': 0.05, 'editing': 0.05, 'lipsync': 0.05, 'ending': 0.08}[kind]
        place(S['pad'], pad(notes, BAR, cutoff=cut, amp=amp, attack=0.35, release=0.6), b0)
    if kind == 'comedy':
        place(S['pad'], pad([n + 12 for n in notes[:2]], BAR, cutoff=900, amp=0.025, attack=0.2, release=0.4), b0)

    # ---------- keys (FM e-piano) ----------
    if kind in ('intro', 'ending'):
        place(S['keys'], sum_chord(notes, 1.6 * BEAT, 0.07), b0)
        # gentle broken-chord melody
        pat = [0, 2, 3, 2] if bar_idx % 2 == 0 else [1, 3, 2, 0]
        for k, p in enumerate(pat):
            place(S['keys'], epiano(notes[p] + 12, BEAT * 0.9, 0.06, pan=-0.3 + 0.2 * k, bright=0.6), b0 + (k + 0.5) * BEAT)
    if kind == 'comedy':
        # staccato "pizzicato" bounce on the off-beats
        for k in range(8):
            if k % 2 == 1:
                n = notes[(k // 2) % len(notes)] + 12
                place(S['keys'], pluck(n, 0.09, 0.13, pan=0.35 if k % 4 == 1 else -0.35, bright=0.7), b0 + k * BEAT / 2)
        if bar_idx % 2 == 1:  # little playful fill
            for k, n in enumerate([notes[3] + 12, notes[2] + 12, notes[3] + 14]):
                place(S['keys'], pluck(n, 0.07, 0.10, pan=0.1, bright=0.9), b0 + 3 * BEAT + k * BEAT / 4)

    # ---------- arps ----------
    if kind in ('analysis', 'editing', 'lipsync'):
        seq = notes + [notes[1] + 12, notes[2] + 12, notes[3] + 12, notes[2] + 12]
        step = BEAT / 4 if kind != 'lipsync' else BEAT / 2
        steps = 16 if kind != 'lipsync' else 8
        a = {'analysis': 0.075, 'editing': 0.07, 'lipsync': 0.065}[kind]
        for k in range(steps):
            n = seq[k % len(seq)] + 12
            place(S['arp'], pluck(n, step * 0.8, a * (1.0 if k % 4 == 0 else 0.7), pan=0.45 * np.sin(k * 0.9), bright=0.35), b0 + k * step)
    if kind == 'ending' and bar_idx >= 2:
        for k in range(8):
            n = notes[[0, 1, 2, 3, 2, 1, 2, 3][k]] + 24
            place(S['arp'], epiano(n, BEAT * 0.45, 0.028, pan=0.4 * np.sin(k), bright=0.3), b0 + k * BEAT / 2)

    # ---------- bass ----------
    if kind == 'intro':
        place(S['bass'], bass(root, BAR * 0.95, 0.16, drive=1.1), b0)
    elif kind == 'analysis':
        for k in (0, 2.5):
            place(S['bass'], bass(root, BEAT * 1.4, 0.17), b0 + k * BEAT)
    elif kind in ('editing', 'lipsync'):
        for k in range(8):
            n = root + (12 if k in (3, 7) else 0)
            place(S['bass'], bass(n, BEAT * 0.42, 0.17 if k % 2 == 0 else 0.13), b0 + k * BEAT / 2)
    elif kind == 'comedy':
        for k, n in enumerate([root, root + 7, root, root + 7]):
            place(S['bass'], bass(n, BEAT * 0.35, 0.18, drive=2.0), b0 + k * BEAT)
    elif kind == 'ending':
        place(S['bass'], bass(root, BEAT * 1.8, 0.15, drive=1.1), b0)
        place(S['bass'], bass(root, BEAT * 1.5, 0.12, drive=1.1), b0 + 2.5 * BEAT)

    # ---------- drums ----------
    if kind == 'intro' and bar_idx >= 1:
        for k in range(8):
            place(S['drums'], shaker(0.022 if k % 2 else 0.012), b0 + k * BEAT / 2)
    if kind == 'analysis':
        for k in (0, 2):
            place(S['drums'], kick(0.32), b0 + k * BEAT)
        for k in range(8):
            place(S['drums'], hat(0.035 if k % 2 else 0.018), b0 + k * BEAT / 2)
    if kind in ('editing', 'lipsync'):
        kamp = 0.42 if kind == 'editing' else 0.30
        for k in range(4):
            place(S['drums'], kick(kamp), b0 + k * BEAT)
        for k in (1, 3):
            place(S['drums'], clap(0.16 if kind == 'editing' else 0.10), b0 + k * BEAT)
        for k in range(16 if kind == 'editing' else 8):
            st = BEAT / 4 if kind == 'editing' else BEAT / 2
            place(S['drums'], hat(0.03 if k % 2 else 0.016, pan=0.3), b0 + k * st)
        if kind == 'editing' and bar_idx % 4 == 3:
            place(S['drums'], hat(0.05, open_=True), b0 + 3.5 * BEAT)
    if kind == 'comedy':
        for k in (1, 3):
            place(S['drums'], snap(0.11, pan=0.25), b0 + k * BEAT)
        place(S['drums'], kick(0.22), b0)
        for k in range(8):
            place(S['drums'], shaker(0.02 if k % 2 else 0.01), b0 + k * BEAT / 2)
    if kind == 'ending' and bar_idx >= 2 and bar_idx < 7:
        place(S['drums'], kick(0.25), b0)
        place(S['drums'], kick(0.18), b0 + 2.5 * BEAT)
        for k in range(8):
            place(S['drums'], shaker(0.018 if k % 2 else 0.01), b0 + k * BEAT / 2)


def sum_chord(notes, dur, amp):
    out = None
    for k, n in enumerate(notes):
        x = epiano(n + 12, dur, amp, pan=-0.3 + 0.2 * k, bright=0.5)
        out = x if out is None else _add(out, x)
    return out


def _add(a, b):
    n = max(len(a), len(b))
    y = np.zeros((n, 2), np.float32)
    y[:len(a)] += a
    y[:len(b)] += b
    return y


# ---------- part 1: intro -> comedy, until the hard stop ----------
counters = {}
b = 0
while True:
    b0 = b * BAR
    if b0 >= stop:
        break
    kind = section_at(b0)
    counters[kind] = counters.get(kind, -1) + 1
    prog = PROG[kind]
    bar_events(kind, b0, prog[counters[kind] % len(prog)], counters[kind], None)
    b += 1

# hard stop: cut everything that starts after `stop` and fade the tails quickly
cut = int(stop * SR)
fade = int(0.04 * SR)
for k in S:
    S[k][cut:cut + fade] *= np.linspace(1, 0, fade)[:, None]
    S[k][cut + fade:] = 0

# ---------- part 2: ending ----------
prog = PROG['ending']
for i in range(len(prog)):
    b0 = end_start + i * BAR
    if b0 > TOTAL:
        break
    bar_events('ending', b0, prog[i], i, None)
# final ringing chord + shimmer
last = end_start + len(prog) * BAR
if last < TOTAL + 2:
    place(S['pad'], pad(CH['Fadd9'][0], 3.5, cutoff=1600, amp=0.08, attack=0.1, release=2.5), last)
    place(S['keys'], sum_chord(CH['Fadd9'][0], 3.0, 0.07), last)
    place(S['fx'], sfx_shimmer(1.2, 0.05, 84), last)

# ---------- mix ----------
pad_s = reverb(S['pad'], 2.4, 0.35)
keys_s = reverb(S['keys'], 1.8, 0.28)
arp_s = reverb(S['arp'], 1.4, 0.25)
drums_s = reverb(S['drums'], 0.8, 0.10)
bass_s = lp(S['bass'], 900, 2).astype(np.float32)

# subtle sidechain pump on pads during editing/lipsync
env = np.ones(N, np.float32)
for name, st in secs:
    if name in ('editing', 'lipsync'):
        nxt = [s for n_, s in secs if s > st]
        en = min(nxt) if nxt else stop
        t = st
        while t < en:
            i = int(t * SR)
            L = int(BEAT * SR)
            seg = 1 - 0.35 * np.exp(-np.arange(L) / SR * 9)
            env[i:i + L] = np.minimum(env[i:i + L], seg[:len(env[i:i + L])])
            t += BEAT
pad_s *= env[:, None]

pad_s = hp(pad_s, 140, 2).astype(np.float32)
keys_s = hp(keys_s, 120, 2).astype(np.float32)
mix = pad_s + 1.1 * keys_s + arp_s + 0.7 * drums_s + 0.45 * bass_s + S['fx']
# hard stop also on the reverb tails (comedic cut to silence)
ci, ce = int(stop * SR), int(end_start * SR)
mix[ci:ci + fade] *= np.linspace(1, 0, fade)[:, None]
mix[ci + fade:ce] = 0
mix = hp(mix, 30, 2).astype(np.float32)
mix = mix[:int((TOTAL + 0.0) * SR)]
pk = np.max(np.abs(mix))
mix = mix / pk * 0.7
sf.write(os.path.join(out_dir, 'music.wav'), mix, SR, subtype='PCM_24')
print('music written', len(mix) / SR, 'peak-normalized from', pk)
