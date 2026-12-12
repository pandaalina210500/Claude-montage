"""timeline.json -> human readable EDL. Usage: edl_readable.py timeline.json out.txt"""
import json, sys
t = json.load(open(sys.argv[1]))
up = {'clip01': 'd6b91d41-kwqHB.mp4', 'clip02': '408149ae-SlxSP.mp4', 'clip03': '5b9a2a03-wmFGL.mp4', 'clip04': '06899169-5EhGP.mp4',
      'clip05': 'c7fbc3f9-gODUV.mp4', 'clip06': '743eeceb-8Nr24.mp4', 'clip07': '84b695cc-TzpTv.mp4', 'clip08': '7c51ba3b-HAzFJ.mp4',
      'clip09': 'c74f106d-uL7XK.mp4'}


def f(x):
    m, s = divmod(x, 60); return f'{int(m):02d}:{s:06.3f}'


L = ['МОНТАЖНЫЙ ЛИСТ (EDL) — ALINA × CLAUDE — Мой персональный AI-режиссёр',
     f'1080×1920, {t["fps"]} fps, длительность {f(t["total"])}', '', 'Исходники: clip01..clip09 = загруженные файлы:']
L += [f'  {k} = {v}' for k, v in up.items()]
L += ['', '№   В фильме (вход → выход)      Тип     Источник / сегменты (вход–выход @скорость)   [переход]']
for k, it in enumerate(t['items']):
    if it['kind'] == 'clip':
        src = f"{it['src']} " + ', '.join(f'{a:.3f}–{b:.3f}@{sp:g}x' for a, b, sp in it['segs'])
    elif it['kind'] == 'freeze':
        src = f"{it['src']} стоп-кадр t={it['t']:.3f}"
    else:
        src = f"{it['src']} вставка-карточка интерфейса, " + ', '.join(f'{a:.2f}–{b:.2f}@{sp:g}x' for a, b, sp in it['fg_segs'])
    tr = it['trans'][0] + (f" {it['trans'][1]:.2f}s" if it['trans'][1] else '')
    ov = f" + {it['overlay']}" if it.get('overlay') else ''
    L.append(f"{k:2d}  {f(it['start'])} → {f(it['end'])}   {it['kind']:6s}  {src}{ov}   [{tr}]  ({it['id']})")
L += ['', 'ДИАЛОГ (звук): native = родная дорожка клипа, patch = вставка', '']
for d in sorted(t['dialog'], key=lambda d: d['t']):
    if d['kind'] == 'native':
        L.append(f"  {f(d['t'])}  native  {d['clip']} {d['a']:.3f}–{d['b']:.3f}")
    else:
        L.append(f"  {f(d['t'])}  patch   {d['name']} ({d['dur']:.3f} s, gain {d.get('gain', 0):+.1f} dB)")
L += ['', 'ЗВУКОВЫЕ ЭФФЕКТЫ', ''] + [f"  {f(s['t'])}  {s['name']}  {s['gain']} dB" for s in t['sfx']]
m = t['music']
L += ['', 'МУЗЫКА (оригинальная, синтезирована процедурно)', ''] + [f"  {f(b)}  секция {a}" for a, b in m['sections']]
L += [f"  {f(m['stop'])}  резкая остановка музыки («Подожди…»)", f"  {f(m['ending'])}  финальная тема"]
L += [f"  {f(a)}–{f(b)}  комедийный провал музыки {g} dB" for a, b, g in m['dips']]
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(L) + '\n')
