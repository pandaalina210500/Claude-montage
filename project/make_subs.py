#!/usr/bin/env python3
"""Builds subtitles.ass (styled, burnt into the film) and subtitles_kk.srt (plain).

Subtitle timing comes from word timestamps of the recorded narration
(data/narration_word_timings.json, Whisper large-v3), aligned character by
character to the exact Kazakh script, so every subtitle follows the voice.
"""
import difflib, json, os, re, unicodedata
from PIL import ImageFont
from timeline import *

FONT_DIR = os.path.join(ROOT, "fonts")
SUB_SIZE = 62
EM = 1000 / 1362                       # libass size -> em (Noto: winAscent+winDescent = 1362)
MAX_W = 800                            # px per line (frame 1080, mobile-safe margins)
IVORY, GOLD = "&H00E9F3FA&", "&H006CC8EE&"   # BGR: #FAF3E9 ivory, #EEC86C warm gold

sub_font = ImageFont.truetype(os.path.join(FONT_DIR, "NotoSerif-Regular.ttf"), int(SUB_SIZE * EM))

def text_w(s, font=sub_font, spacing=0.6):
    return font.getlength(s) + spacing * len(s)

def norm_map(s):
    keep, idx = [], []
    for i, ch in enumerate(s):
        if unicodedata.category(ch)[0] in "LN":
            keep.append(ch.lower()); idx.append(i)
    return "".join(keep), idx

def char_times(script, words):
    """time (start,end) for each character of the script, from aligned ASR words."""
    wt, tt = "", []
    for st, en, w in words:
        w = w.strip()
        for k, ch in enumerate(w):
            a = st + (en - st) * k / max(1, len(w))
            b = st + (en - st) * (k + 1) / max(1, len(w))
            wt += ch; tt.append((a, b))
    a_norm, a_idx = norm_map(script)
    b_norm, b_idx = norm_map(wt)
    times = [None] * len(script)
    sm = difflib.SequenceMatcher(None, a_norm, b_norm, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            times[a_idx[blk.a + k]] = tt[b_idx[blk.b + k]]
    # interpolate gaps
    known = [i for i, t in enumerate(times) if t is not None]
    for i in range(len(script)):
        if times[i] is None:
            prev = max([k for k in known if k < i], default=None)
            nxt = min([k for k in known if k > i], default=None)
            if prev is None: times[i] = times[nxt]
            elif nxt is None: times[i] = times[prev]
            else:
                f = (i - prev) / (nxt - prev)
                t0, t1 = times[prev][1], times[nxt][0]
                times[i] = (t0 + (t1 - t0) * f, t0 + (t1 - t0) * f)
    return times

NBSP = "\u00a0"

def protect(s):                        # never break a gold phrase across lines
    for g in GOLD_WORDS:
        s = s.replace(g, g.replace(" ", NBSP))
    return s

def wrap(text):
    text = protect(text)
    if text_w(text) <= MAX_W:
        return [text.replace(NBSP, " ")]
    words = text.split(" ")
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        m = max(text_w(a), text_w(b)) + 0.15 * max(0, text_w(a) - text_w(b))   # slight preference: top line shorter
        if best is None or m < best[0]:
            best = (m, [a, b])
    return [r.replace(NBSP, " ") for r in best[1]]

def fits(text):
    return all(text_w(protect(r)) <= MAX_W for r in wrap(text))

def split_phrase(a, b, script):
    """split script[a..b] into readable pieces (at commas) so each fits in two lines"""
    chunk = script[a:b + 1]
    if fits(chunk):
        return [(a, b)]
    commas = [m.start() for m in re.finditer(r",", chunk)]
    if not commas:
        return [(a, b)]
    mid = len(chunk) / 2
    c = min(commas, key=lambda k: abs(k - mid))
    a2 = a + c + 1
    while script[a2] == " ":
        a2 += 1
    return split_phrase(a, a + c, script) + split_phrase(a2, b, script)

def gold(s):
    for g in GOLD_WORDS:
        s = s.replace(g, "{\\1c" + GOLD + "}" + g + "{\\1c" + IVORY + "}")
    return s

def ts(t):
    t = max(0, t)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def srt_ts(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def build_events():
    asr = json.load(open(os.path.join(ROOT, "data", "narration_word_timings.json"), encoding="utf-8"))
    events = []
    for i, script in enumerate(NARRATION_TEXT):
        words = asr[NARRATION_FILES[i]]["words"]
        times = char_times(script, words)
        t0 = NARRATION_START[i]
        for m in re.finditer(r"[^.!?…]+(?:\.\.\.|[.!?…])?", script):
            chunk = m.group().strip()
            if not chunk:
                continue
            a0 = m.start() + (len(m.group()) - len(m.group().lstrip()))
            for a, b in split_phrase(a0, a0 + len(chunk) - 1, script):
                letters = [k for k in range(a, b + 1) if script[k].isalnum()]
                st = t0 + times[letters[0]][0] - 0.08
                en = t0 + times[letters[-1]][1] + 0.35
                events.append([st, en, script[a:b + 1]])
    for k in range(len(events) - 1):           # no overlaps; close small gaps to avoid flicker
        nxt = events[k + 1][0]
        if events[k][1] > nxt - 0.06 or nxt - events[k][1] < 0.45:
            events[k][1] = nxt - 0.06
    return events

HEADER = f"""[Script Info]
Title: The Secret of the Seven Robbers - Kazakh subtitles
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Noto Serif,{SUB_SIZE},&H00E9F3FA,&H000000FF,&H8C000000,&H78000000,0,0,0,0,100,100,0.6,0,1,2.6,1.6,2,100,100,470,1
Style: TitleSmall,Noto Serif Display,50,&H00DDEBF4,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,12,0,1,0,2,5,0,0,0,1
Style: TitleBig,Noto Serif Display,104,&H007BCBEF,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,5,0,1,0,2,5,0,0,0,1
Style: Tagline,Noto Serif Display,40,&H00DDEBF4,&H000000FF,&H90000000,&H96000000,0,0,0,0,100,100,1.5,0,1,1.4,1.5,5,0,0,0,1
Style: Glow,Noto Serif Display,104,&HFF000000,&H000000FF,&H7048A8DC,&HFF000000,0,0,0,0,100,100,5,0,1,8,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

def title_events():
    L = []
    a, b = TITLE_IN, TITLE_OUT
    y1, y2, yl, yt = 566, 688, 782, 836
    small, big = TITLE_OPEN_KK
    L.append(f"Dialogue: 0,{ts(a)},{ts(b)},Glow,,0,0,0,,{{\\pos(540,{y2})\\fs128\\fsp8\\fad(900,600)\\blur16\\fscx104\\fscy104\\t(0,5200,\\fscx100\\fscy100)}}{big}")
    L.append(f"Dialogue: 1,{ts(a)},{ts(b)},TitleBig,,0,0,0,,{{\\pos(540,{y2})\\fs128\\fsp8\\fad(900,600)\\blur9\\t(0,1100,\\blur0.7)\\fscx104\\fscy104\\t(0,5200,\\fscx100\\fscy100)}}{big}")
    L.append(f"Dialogue: 0,{ts(a)},{ts(b)},Glow,,0,0,0,,{{\\pos(540,{y1})\\fs60\\fsp10\\bord6\\blur12\\fad(800,600)\\t(0,5200,\\fsp15)}}{small}")
    L.append(f"Dialogue: 1,{ts(a)},{ts(b)},TitleSmall,,0,0,0,,{{\\pos(540,{y1})\\fs60\\fsp10\\fad(800,600)\\t(0,5200,\\fsp15)}}{small}")
    L.append(f"Dialogue: 1,{ts(a + 0.35)},{ts(b)},TitleSmall,,0,0,0,,{{\\an5\\pos(540,{yl})\\1c&H7BCBEF&\\bord0\\shad0\\blur0.8\\fad(300,600)\\fscx0\\t(0,1100,\\fscx100)\\p1}}m 0 0 l 400 0 l 400 2 l 0 2{{\\p0}}")
    L.append(f"Dialogue: 1,{ts(a + 0.8)},{ts(b)},Tagline,,0,0,0,,{{\\pos(540,{yt})\\fad(900,600)\\blur1.2}}{TITLE_TAGLINE_KK}")
    # closing title, right of the traveller, under the moon
    c0, c1 = CLOSING_IN, CLOSING_OUT
    l1, l2 = CLOSING_TITLE_KK
    x, ya, yb = 1006, 1236, 1318
    L.append(f"Dialogue: 0,{ts(c0)},{ts(c1)},Glow,,0,0,0,,{{\\an6\\pos({x},{yb})\\fs86\\fsp4\\blur16\\fad(900,750)}}{l2}")
    L.append(f"Dialogue: 1,{ts(c0)},{ts(c1)},TitleSmall,,0,0,0,,{{\\an6\\pos({x},{ya})\\fs44\\fsp8\\fad(900,750)}}{l1}")
    L.append(f"Dialogue: 1,{ts(c0)},{ts(c1)},TitleBig,,0,0,0,,{{\\an6\\pos({x},{yb})\\fs86\\fsp4\\fad(900,750)\\blur8\\t(0,1000,\\blur0.7)}}{l2}")
    L.append(f"Dialogue: 1,{ts(c0 + 0.3)},{ts(c1)},TitleSmall,,0,0,0,,{{\\an6\\pos({x},{yb + 62})\\1c&H7BCBEF&\\bord0\\shad0\\blur0.8\\fad(300,750)\\fscx0\\t(0,1000,\\fscx100)\\p1}}m 0 0 l 300 0 l 300 2 l 0 2{{\\p0}}")
    return L

def main():
    ev = build_events()
    lines = [HEADER] + title_events()
    srt = []
    for n, (st, en, text) in enumerate(ev, 1):
        rows = wrap(text)
        lines.append(f"Dialogue: 2,{ts(st)},{ts(en)},Sub,,0,0,0,,{{\\fad(160,200)\\blur2}}" + "\\N".join(gold(r) for r in rows))
        srt.append(f"{n}\n{srt_ts(st)} --> {srt_ts(en)}\n" + "\n".join(rows) + "\n")
    open(os.path.join(ROOT, "subtitles.ass"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    open(os.path.join(ROOT, "subtitles_kk.srt"), "w", encoding="utf-8").write("\n".join(srt))
    for st, en, text in ev:
        rows = wrap(text)
        print(f"{st:6.2f} {en:6.2f} {en-st:5.2f}s  {' | '.join(rows)}   [{', '.join(str(int(text_w(r))) for r in rows)} px]")

if __name__ == "__main__":
    main()
