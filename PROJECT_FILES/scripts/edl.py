"""ALINA x CLAUDE — edit decision list. Produces timeline.json used by render / mix / subs.
All source times are seconds in the original clips (24 fps). Zoom keyframes: (src_t, z, cx, cy, ease)
ease ∈ lin | io (ease in-out) | out (ease-out) | step (jump exactly at this time)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = json.load(open(os.path.join(ROOT, 'patches', 'final', 'meta.json')))
PD = {k: v['dur'] for k, v in META.items()}

items = []          # video items
dialog = []         # audio events (filled after timing)
subs = []           # subtitle cues
sfx = []            # sound effects
music = {}


def seg_dur(segs):
    return sum((b - a) / s for a, b, s in segs)


def add(item):
    items.append(item)
    return item


# ---------------------------------------------------------------- items
I0 = add(dict(id='I0_title', kind='freeze', src='clip01', t=0.958, dur=5.70,
              zoom=[(0.0, 1.22, .47, .43, 'lin'), (5.70, 1.0, .5, .5, 'io')],
              overlay='title', trans=('cut', 0)))

I1 = add(dict(id='I1_s1', kind='clip', src='clip01',
              segs=[(0.958, 1.73, 1.0), (1.73, 2.22, 0.73), (2.22, 9.95, 1.0), (9.95, 10.042, 0.16)],
              zoom=[(0.958, 1.0, .42, .45, 'lin'), (3.38, 1.06, .40, .44, 'lin'),
                    (3.40, 1.22, .36, .33, 'step'), (5.03, 1.27, .36, .33, 'lin'),
                    (5.042, 1.0, .55, .50, 'step'), (10.042, 1.12, .57, .47, 'lin')],
              trans=('cut', 0)))

I2 = add(dict(id='I2_s2a', kind='clip', src='clip02', segs=[(0.0, 10.042, 1.0)],
              zoom=[(0.0, 1.0, .42, .42, 'lin'), (3.85, 1.06, .40, .40, 'lin'),
                    (4.65, 1.04, .55, .48, 'io'), (10.042, 1.12, .55, .45, 'lin')],
              trans=('cut', 0)))

I3 = add(dict(id='I3_s2b', kind='clip', src='clip03', segs=[(0.0, 5.30, 1.0)],
              zoom=[(0.0, 1.0, .50, .42, 'lin'), (5.30, 1.12, .60, .36, 'io')],
              trans=('zoom', 0.30)))

I4 = add(dict(id='I4_s3', kind='clip', src='clip04', segs=[(0.0, 0.0417, 0.30), (0.0417, 12.042, 1.0)],
              zoom=[(0.0, 1.0, .42, .42, 'lin'), (3.44, 1.05, .40, .40, 'lin'),
                    (3.458, 1.0, .55, .48, 'step'), (7.07, 1.07, .55, .46, 'lin'),
                    (7.083, 1.05, .52, .55, 'step'), (10.90, 1.10, .52, .55, 'lin'),
                    (10.92, 1.20, .56, .60, 'step'), (12.042, 1.23, .56, .60, 'lin')],
              trans=('cut', 0)))

PEREHOD_AT = 0.55
I5 = add(dict(id='I5_card_timeline', kind='card', src='clip04', dur=PEREHOD_AT + PD['p_claude_perehod'] + 0.45,
              crop=(105, 55, 595, 450), fg_segs=[(7.15, 8.95, 1.25), (8.95, 10.30, 0.60)],
              highlight=None, trans=('zoom', 0.30)))

I6 = add(dict(id='I6_s4', kind='clip', src='clip05', segs=[(0.20, 12.042, 1.0)],
              zoom=[(0.20, 1.0, .42, .42, 'lin'), (2.80, 1.05, .40, .40, 'lin'),
                    (3.70, 1.02, .55, .52, 'io'), (12.042, 1.12, .58, .52, 'lin')],
              trans=('cut', 0)))

I7 = add(dict(id='I7_card_lipsync', kind='card', src='clip05', dur=1.55,
              crop=(100, 85, 590, 470), fg_segs=[(6.0, 7.55, 1.0)],
              highlight=dict(rect=(395, 255, 175, 55), t0=0.30, check_t=0.55), trans=('snap', 0)))

I8 = add(dict(id='I8_s5', kind='clip', src='clip06', segs=[(0.0, 15.042, 1.0)],
              zoom=[(0.0, 1.0, .42, .42, 'lin'), (5.28, 1.07, .40, .40, 'lin'),
                    (5.292, 1.0, .50, .52, 'step'), (6.55, 1.02, .50, .52, 'lin'),
                    (6.75, 1.22, .50, .50, 'out'), (7.99, 1.25, .50, .50, 'lin'),
                    (8.0, 1.0, .42, .42, 'step'), (9.95, 1.05, .40, .40, 'lin'),
                    (9.958, 1.0, .50, .50, 'step'), (13.18, 1.05, .50, .50, 'lin'),
                    (13.27, 1.11, .50, .50, 'out'), (13.54, 1.11, .50, .50, 'lin'),
                    (13.63, 1.18, .50, .50, 'out'), (14.10, 1.18, .50, .50, 'lin'),
                    (14.19, 1.27, .50, .50, 'out'), (14.44, 1.28, .50, .50, 'lin'),
                    (14.62, 1.0, .50, .50, 'io'), (15.042, 1.0, .50, .50, 'lin')],
              trans=('cut', 0)))

I9 = add(dict(id='I9_s6', kind='clip', src='clip07', segs=[(0.45, 15.0, 1.0)],
              zoom=[(0.45, 1.0, .45, .45, 'lin'), (3.80, 1.05, .43, .43, 'lin'),
                    (3.82, 1.32, .64, .56, 'step'), (4.92, 1.36, .64, .56, 'lin'),
                    (4.95, 1.05, .43, .43, 'step'), (5.38, 1.06, .43, .43, 'lin'),
                    (5.40, 1.22, .33, .33, 'step'), (6.45, 1.25, .33, .33, 'lin'),
                    (7.60, 1.0, .50, .50, 'io'), (15.0, 1.08, .50, .50, 'lin')],
              trans=('cut', 0)))

I10 = add(dict(id='I10_s7', kind='clip', src='clip08', segs=[(0.55, 14.30, 1.0)],
               zoom=[(0.55, 1.0, .45, .45, 'lin'), (3.45, 1.05, .43, .43, 'lin'),
                     (3.50, 1.28, .62, .46, 'step'), (6.05, 1.31, .62, .46, 'lin'),
                     (6.10, 1.22, .32, .33, 'step'), (9.20, 1.26, .32, .33, 'lin'),
                     (10.08, 1.0, .50, .50, 'io'), (14.30, 1.16, .50, .55, 'lin')],
               trans=('cut', 0)))

I11 = add(dict(id='I11_s8', kind='clip', src='clip09', segs=[(0.55, 13.90, 1.0), (13.90, 15.042, 0.6)],
               zoom=[(0.55, 1.0, .45, .42, 'lin'), (2.98, 1.05, .43, .40, 'lin'),
                     (3.0, 1.12, .62, .38, 'step'), (7.12, 1.17, .62, .38, 'lin'),
                     (7.15, 1.24, .32, .32, 'step'), (8.28, 1.27, .32, .32, 'lin'),
                     (8.30, 1.30, .62, .36, 'step'), (8.93, 1.32, .62, .36, 'lin'),
                     (8.95, 1.12, .60, .40, 'step'), (12.45, 1.18, .60, .40, 'lin'),
                     (13.20, 1.0, .50, .50, 'io'), (15.042, 1.0, .50, .50, 'lin')],
               trans=('xfade', 0.60)))

I12 = add(dict(id='I12_end', kind='freeze', src='clip09', t=15.0, dur=3.6,
               zoom=[(0.0, 1.0, .5, .5, 'lin'), (3.6, 1.06, .5, .5, 'io')],
               overlay='endcard', trans=('cut', 0)))

# ---------------------------------------------------------------- timing
t = 0.0
for it in items:
    d = it['dur'] if it['kind'] in ('freeze', 'card') else seg_dur(it['segs'])
    it['dur'] = d
    ov = it['trans'][1]
    it['start'] = t - ov
    it['end'] = it['start'] + d
    t = it['end']
TOTAL = t


def tl(it, s):
    """source time -> absolute timeline time for clip items"""
    acc = it['start']
    for a, b, sp in it['segs']:
        if s <= b + 1e-9:
            return acc + (max(s, a) - a) / sp
        acc += (b - a) / sp
    return acc


def nat(it, a, b, fi=0.008, fo=0.02, at=None, gain=0.0):
    dialog.append(dict(kind='native', clip=it['src'], a=a, b=b, t=tl(it, a) if at is None else at, fi=fi, fo=fo, gain=gain))


def patch(name, at, gain=0.0, fi=0.004, fo=0.02, bed=True):
    dialog.append(dict(kind='patch', name=name, t=at, dur=PD[name], gain=gain, fi=fi, fo=fo, bed=bed))


def sub(t0, t1, text, who):
    subs.append(dict(t0=round(t0, 3), t1=round(t1, 3), text=text, who=who))


def S(it, a, b, text, who):
    sub(tl(it, a), tl(it, b), text, who)


def fx(name, at, gain_db=0.0):
    sfx.append(dict(name=name, t=round(at, 3), gain=gain_db))


# ---------------------------------------------------------------- dialogue + subtitles
# I0 title VO (ElevenLabs Alina patch over the freeze frame)
VO = I0['start'] + 0.85
patch('p_alina_vo', VO)
sub(VO + 0.00, VO + 2.16, 'Клод, я хочу научиться создавать', 'A')
sub(VO + 2.20, VO + 4.40, 'действительно {качественные} видео.', 'A')

# I1 scene 1
nat(I1, 1.00, 1.728, fi=0.015, fo=0.010)
patch('p_alina_chtoby', tl(I1, 1.73) + 0.004, fi=0.006, fo=0.012)
nat(I1, 2.205, 9.998, fi=0.012, fo=0.006, at=tl(I1, 2.22) - 0.015)   # clip01 audio ends at 10.016 on the 'р' onset
ROM_AT = tl(I1, 2.22) - 0.015 + (9.992 - 2.205)
patch('p_claude_rom', ROM_AT, gain=9.0, fi=0.006, fo=0.05)
S(I1, 1.00, 3.39, 'Но мне важно, чтобы монтаж выглядел {профессионально},', 'A')
S(I1, 3.42, 5.01, 'а не как обычная нарезка кадров.', 'A')
S(I1, 5.07, 6.42, 'Тогда давай сделаем {по-другому}.', 'C')
S(I1, 6.45, 8.37, 'Я буду твоим персональным {AI-режиссёром},', 'C')
sub(tl(I1, 8.40), ROM_AT + PD['p_claude_rom'], '{монтажёром} и {креативным продюсером}.', 'C')

# I2 scene 2a
nat(I2, 0.0, 10.02, fi=0.004, fo=0.025)
# the video model swallowed '-шь' in 'начинаешь': Alina's own 'ш' in the 100 ms pause before 'когда'
patch('p_alina_sh', tl(I2, 1.080), gain=-2.0, fi=0.012, fo=0.02, bed=False)
S(I2, 0.00, 1.17, 'С чего ты начинаешь,', 'A')
S(I2, 1.17, 3.39, 'когда я отправляю тебе исходные видео?', 'A')
S(I2, 3.45, 5.43, 'Сначала я {анализирую} каждый кадр:', 'C')
S(I2, 5.43, 7.65, 'композицию, освещение, движение камеры,', 'C')
S(I2, 7.68, 10.02, 'эмоции, качество изображения и {смысл сцены}.', 'C')

# I3 scene 2b (cut before the off-script sentence at 5.34)
nat(I3, 0.50, 5.12, fi=0.01, fo=0.02)
S(I3, 0.54, 2.76, 'Затем я {определяю лучшие моменты}', 'C')
S(I3, 2.79, 5.10, 'и выстраиваю последовательность кадров.', 'C')

# I4 scene 3
# the clip starts on the last 25 ms of Alina's 'А': restore it with her own native 'а' (clip05), first frame held
A_NAT = tl(I4, 0.0417) - 0.0417
patch('p_alina_a', A_NAT + 0.012 - PD['p_alina_a'], fi=0.006, fo=0.012, bed=False)
nat(I4, 0.0, 12.02, at=A_NAT, fi=0.012, fo=0.03)
S(I4, 0.0, 2.01, 'А как ты понимаешь, где нужно сделать склейку,', 'A')
S(I4, 2.01, 3.45, '{ускорение} или {замедление}?', 'A')
S(I4, 3.48, 5.13, 'Я работаю с {ритмом истории},', 'C')
S(I4, 5.19, 6.78, 'подбирая монтаж под музыку,', 'C')
S(I4, 6.81, 8.88, 'использую {match cut}, {speed ramping},', 'C')
S(I4, 8.88, 10.71, '{smooth transitions}, {cinematic cuts}', 'C')
S(I4, 10.74, 12.00, 'и {динамические переходы}.', 'C')

# I5 card: missing sentence (ElevenLabs Claude patch, off-screen voice over interface insert)
P5 = I5['start'] + PEREHOD_AT
patch('p_claude_perehod', P5)
sub(P5, P5 + PD['p_claude_perehod'] - 0.05, 'Каждый переход должен иметь {смысл}.', 'C')

# I6 scene 4 (+ "-нк" tail over the lip-sync card)
nat(I6, 0.20, 12.035, fi=0.01, fo=0.006)
NK_AT = tl(I6, 12.0) - 0.004   # clip05 audio track ends at 12.000 s, mid-'и'
patch('p_claude_nk', NK_AT, gain=13.0, fi=0.004, fo=0.06)
S(I6, 0.30, 2.04, 'А если персонажи должны разговаривать?', 'A')
S(I6, 2.07, 3.42, 'Я хочу, чтобы они не просто стояли', 'A')
S(I6, 3.42, 4.38, 'с {неподвижными губами}.', 'A')
S(I6, 4.71, 6.18, 'Конечно! Для этого нужно', 'C')
S(I6, 6.18, 8.49, 'синхронизировать артикуляцию персонажей с озвучкой.', 'C')
S(I6, 8.64, 9.78, 'Я подготовлю реплики,', 'C')
S(I6, 9.81, 11.10, 'разделю диалог по персонажам', 'C')
sub(tl(I6, 11.13), NK_AT + PD['p_claude_nk'] + 0.15, 'и организую {lip-sync}.', 'C')

# I8 scene 5 ("быстрее" vowel repair 13.735-14.02)
nat(I8, 0.0, 13.735, fi=0.004, fo=0.006)
# same for 'думаешь' (heard 'думай'): Claude's own 'ш' (from 'шедевр') in the 60 ms gap before 'будто'
patch('p_claude_sh', tl(I8, 11.768), gain=0.0, fi=0.012, fo=0.02, bed=False)
patch('p_claude_bystree_vowel', tl(I8, 13.735) - 0.003, fi=0.006, fo=0.008)
nat(I8, 14.015, 15.04, fi=0.008, fo=0.15)
S(I8, 0.00, 2.01, 'Клод, я хочу, чтобы видео выглядело {дорого},', 'A')
S(I8, 2.01, 3.99, 'кинематографично, эмоционально, динамично…', 'A')
S(I8, 4.08, 5.31, 'Но чтобы ты сделал всё {быстро}!', 'A')
S(I8, 5.37, 5.76, 'Понял.', 'C')
S(I8, 5.79, 6.87, 'Осталось только найти кнопку', 'C')
S(I8, 6.87, 7.98, '{«Сделать шедевр за пять минут»}.', 'C')
S(I8, 8.07, 9.84, 'А она у тебя разве не предусмотрена?', 'A')
S(I8, 9.99, 11.19, 'Алина, иногда мне кажется,', 'C')
S(I8, 11.19, 12.42, 'что ты думаешь, будто я работаю', 'C')
S(I8, 12.42, 13.18, 'на трёх скоростях:', 'C')
S(I8, 13.20, 14.49, 'быстро, быстрее и {магия}.', 'C')

# I9 scene 6
nat(I9, 0.45, 14.96, fi=0.01, fo=0.12)
S(I9, 0.78, 2.46, 'Клод, мне что-то {не нравится}.', 'A')
S(I9, 2.49, 3.39, 'Давай переделаем.', 'A')
S(I9, 3.87, 4.80, 'Что именно?', 'C')
S(I9, 5.43, 6.30, 'Пока не знаю.', 'A')
S(I9, 6.33, 7.26, 'Просто {чувствую}.', 'A')
S(I9, 8.55, 9.36, 'Прекрасно.', 'C')
S(I9, 9.48, 11.97, 'Работаем с самым сложным техническим заданием —', 'C')
S(I9, 12.00, 13.17, '{женской интуицией}.', 'C')

# I10 scene 7
nat(I10, 0.55, 14.28, fi=0.01, fo=0.2)
S(I10, 0.78, 2.43, 'Вот теперь {идеально}!', 'A')
S(I10, 3.57, 4.53, 'Наконец-то!', 'C')
S(I10, 4.65, 5.91, 'Можем {экспортировать}?', 'C')
S(I10, 6.24, 6.84, '{Подожди}.', 'A')
S(I10, 7.17, 9.06, 'А если ещё {немножко улучшить}?', 'A')
S(I10, 10.41, 11.91, 'Я так и знал…', 'C')

# I11 scene 8
nat(I11, 0.55, 13.95, fi=0.01, fo=0.25)
S(I11, 0.72, 2.97, 'Клод, без тебя я бы {не справилась}!', 'A')
S(I11, 3.03, 3.75, 'Я знаю.', 'C')
S(I11, 3.87, 5.19, 'Поэтому предлагаю официально', 'C')
S(I11, 5.19, 7.05, 'назначить меня твоим {главным монтажёром}.', 'C')
S(I11, 7.20, 8.13, '{Без зарплаты?}', 'A')
S(I11, 9.00, 10.17, 'Я начинаю понимать,', 'C')
S(I11, 10.17, 11.40, 'почему ты выбрала именно', 'C')
S(I11, 11.40, 12.45, '{искусственный интеллект}.', 'C')

# ---------------------------------------------------------------- music + sfx
music = dict(total=round(TOTAL, 3), bpm=100,
             sections=[['intro', 0.0], ['analysis', I2['start']], ['editing', I4['start']],
                       ['lipsync', I6['start']], ['comedy', I8['start']]],
             stop=round(tl(I10, 6.10), 3), ending=round(I11['start'], 3),
             dips=[[tl(I9, 7.30), tl(I9, 8.50), -9.0]])

fx('impact', I0['start'] + 0.02, -3)
fx('shimmer', I0['start'] + 0.30, -6)
fx('whoosh_soft', I1['end'] - 0.30, -8)
fx('keyboard', tl(I2, 4.95), -16)
fx('whoosh_long', I3['start'] - 0.30, -6)
fx('click', tl(I3, 0.95), -12)
fx('whoosh_rev', I4['start'] - 0.55, -8)
fx('whoosh_soft', I5['start'] - 0.15, -7)
fx('click', I5['start'] + 0.28, -10)
fx('whoosh_rev', I6['start'] - 0.55, -9)
fx('click2', I7['start'] - 0.01, -8)
fx('pop', I7['start'] + I7['highlight']['check_t'], -6)
fx('pop_low', I8['start'] - 0.06, -8)
fx('whoosh_soft', tl(I8, 6.50) - 0.10, -10)
fx('pop', tl(I8, 6.74), -9)
fx('click', tl(I8, 13.20), -14)
fx('click', tl(I8, 13.56), -13)
fx('shimmer', tl(I8, 14.12), -6)
fx('whoosh_soft', I9['start'] - 0.25, -10)
fx('ticktock', tl(I9, 7.40), -9)
fx('notify', I10['start'] + 0.02, -6)
fx('scratch', tl(I10, 5.93), -4)
fx('riser', I11['start'] - 0.9, -12)
fx('shimmer', I12['start'] + 0.25, -5)

out = dict(total=TOTAL, fps=24, items=items, dialog=dialog, subs=subs, sfx=sfx, music=music)
json.dump(out, open(os.path.join(ROOT, 'timeline.json'), 'w'), ensure_ascii=False, indent=1)
print(f'TOTAL {TOTAL:.2f}s')
for it in items:
    print(f"{it['id']:18s} {it['start']:7.2f} -> {it['end']:7.2f} ({it['dur']:.2f})")
print('music', music)
