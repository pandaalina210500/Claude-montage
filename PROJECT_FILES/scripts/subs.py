"""Russian subtitles from timeline['subs'].  Usage: subs.py timeline.json out_dir
Writes subtitles_ru.ass (styled: white, soft dark shadow, orange accents) and subtitles_ru.srt"""
import sys, os, json, re

tl = json.load(open(sys.argv[1]))
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
subs = [dict(s) for s in tl['subs']]
subs.sort(key=lambda s: s['t0'])

# timing hygiene: no overlaps, close tiny gaps (avoid flicker), minimum on-screen time
for a, b in zip(subs[:-1], subs[1:]):
    if b['t0'] - a['t1'] < 0.25:
        a['t1'] = b['t0'] - 0.001
for s in subs:
    s['t1'] = max(s['t1'], s['t0'] + 0.7)
for a, b in zip(subs[:-1], subs[1:]):
    a['t1'] = min(a['t1'], b['t0'] - 0.001)
    # hold the last words a little longer when there is a pause after them
    if b['t0'] - a['t1'] > 0.6:
        a['t1'] = min(a['t1'] + 0.25, b['t0'] - 0.3)


def ts_ass(t):
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f'{h}:{m:02d}:{s:02d}.{cs:02d}'


def ts_srt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


ORANGE = '&H3D8AFF&'   # #FF8A3D in ASS BGR
WHITE = '&HFFFFFF&'

head = f"""[Script Info]
Title: ALINA × CLAUDE — Мой персональный AI-режиссёр (RU)
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter SemiBold,64,&H00FFFFFF,&H00FFFFFF,&H40140A06,&H80000000,0,0,0,0,100,100,0,0,1,2.4,2.0,2,90,90,400,204

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
lines = []
srt = []
for k, s in enumerate(subs, 1):
    txt = s['text']
    gap_before = s['t0'] - subs[k - 2]['t1'] if k > 1 else 9
    gap_after = subs[k]['t0'] - s['t1'] if k < len(subs) else 9
    fin = 90 if gap_before > 0.2 else 0
    fout = 70 if gap_after > 0.2 else 0
    ass_txt = re.sub(r'\{([^}]*)\}', lambda m: '{\\c' + ORANGE + '}' + m.group(1) + '{\\c' + WHITE + '}', txt)
    pop = '\\fscx97\\fscy97\\t(0,140,\\fscx100\\fscy100)' if fin else ''
    anim = '{\\blur1.2\\fad(%d,%d)%s}' % (fin, fout, pop)
    who = 'Alina' if s['who'] == 'A' else 'Claude'
    plain_ass = re.sub(r'[{}]', '', txt)
    halo = '{\\bord17\\blur16\\shad0\\1a&HFF&\\3c&H1A0E08&\\3a&H1C&\\fad(%d,%d)%s}' % (fin, fout, pop)
    lines.append(f"Dialogue: 0,{ts_ass(s['t0'])},{ts_ass(s['t1'])},Sub,{who},0,0,0,,{halo}{plain_ass}")
    lines.append(f"Dialogue: 1,{ts_ass(s['t0'])},{ts_ass(s['t1'])},Sub,{who},0,0,0,,{anim}{ass_txt}")
    plain = re.sub(r'[{}]', '', txt)
    srt.append(f"{k}\n{ts_srt(s['t0'])} --> {ts_srt(s['t1'])}\n{plain}\n")

open(os.path.join(out, 'subtitles_ru.ass'), 'w', encoding='utf-8').write(head + '\n'.join(lines) + '\n')
open(os.path.join(out, 'subtitles_ru.srt'), 'w', encoding='utf-8').write('\n'.join(srt))
print(len(subs), 'cues')
