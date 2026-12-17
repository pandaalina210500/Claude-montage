#!/usr/bin/env python3
"""Build subtitles (ASS), section-label PNGs and the title-card PNG from timeline.py."""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.getcwd())
import timeline as T

W, H = 1080, 1920
FD = "fontsdir"
os.makedirs("gfx", exist_ok=True)
words = json.load(open("vo/vosk_words.json"))


def vo_len(n):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          f"dl/vo/{n:02d}.mp3"], capture_output=True, text=True).stdout
    return float(out)


def speech_end(n):
    """Last time the line's level is above -40 dB relative to its peak."""
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", f"dl/vo/{n:02d}.mp3", "-ac", "1", "-ar", "16000",
                        "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(b, np.int16).astype(np.float32) / 32768
    h = 160
    r = np.sqrt(np.convolve(x ** 2, np.ones(h) / h, "same"))[::h]
    thr = r.max() * 10 ** (-40 / 20)
    idx = np.where(r > thr)[0]
    return (idx[-1] + 1) * h / 16000


def to_tl(n, t):
    """Map a time inside narration line n to the film timeline."""
    segs = [s for s in T.VO if s[0] == n]
    for (ln, a, b, st) in segs:
        bb = b if b is not None else 1e9
        if a - 1e-6 <= t < bb + 1e-6:
            return st + (t - a)
    # fall back to nearest segment
    ln, a, b, st = min(segs, key=lambda s: abs(t - s[1]))
    return st + (t - a)


def ass_time(t):
    t = max(0.0, t)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


CREAM = "&H00E8F4FB&"   # (251,244,232)
GOLD = "&H0070C6EE&"    # (238,198,112)


def ass_text(s):
    s = s.replace("{", "\x01").replace("}", "\x02")
    s = s.replace("\x01", "{\\1c" + GOLD + "}").replace("\x02", "{\\1c" + CREAM + "}")
    return s.replace("|", "\\N")


events = []
for n in range(1, 17):
    wl = words[f"{n:02d}"]
    chunks = T.CHUNKS[n]
    send = speech_end(n)
    for ci, (a, b, text) in enumerate(chunks):
        st = to_tl(n, wl[a]["start"]) - 0.10
        if ci + 1 < len(chunks):
            nxt = chunks[ci + 1][0]
            en = to_tl(n, wl[nxt]["start"]) - 0.10
            # if this chunk ends a split segment, close it shortly after its last word
            seg_end = to_tl(n, wl[b]["end"]) + 0.45
            en = min(en, seg_end) if (to_tl(n, wl[nxt]["start"]) - to_tl(n, wl[b]["end"])) > 1.0 else en
        else:
            en = to_tl(n, max(send, wl[b]["end"])) + 0.40
        events.append((st, en, text, n))

# never overlap; keep at least 0.9 s on screen
events.sort()
for i in range(len(events) - 1):
    st, en, tx, n = events[i]
    nst = events[i + 1][0]
    if en > nst - 0.04:
        en = nst - 0.04
    events[i] = (st, max(en, st + 0.9), tx, n)

hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,UK Montserrat SemiBold,50,{CREAM},&H000000FF&,&H5A0A0806&,&H8C000000&,0,0,0,0,100,100,0.6,0,1,2.6,2.2,2,120,150,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open("gfx/subs.ass", "w", encoding="utf-8") as f:
    f.write(hdr)
    for st, en, tx, n in events:
        f.write(f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Sub,,0,0,0,,{{\\fad(140,160)\\blur0.6}}{ass_text(tx)}\n")
json.dump([dict(start=round(a, 3), end=round(b, 3), text=c, line=d) for a, b, c, d in events],
          open("gfx/subs.json", "w"), ensure_ascii=False, indent=1)
print(len(events), "subtitle events")

# ------------------------------------------------------------------ section labels
f_lab = ImageFont.truetype(f"{FD}/UkMontserrat-Medium.ttf", 33)


def spaced_text(draw, xy, text, font, fill, spacing):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + spacing
    return x


def text_width(text, font, spacing):
    d = ImageDraw.Draw(Image.new("L", (10, 10)))
    return sum(d.textlength(c, font=font) for c in text) + spacing * (len(text) - 1)


def make_label(text, path, y=278):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sp = 9
    tw = text_width(text, f_lab, sp)
    x0 = (W - tw) / 2
    gold = (246, 214, 150, 255)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    spaced_text(d, (x0, y), text, f_lab, gold, sp)
    cy = y + 21
    gap, ln = 26, 70
    d.line([(x0 - gap - ln, cy), (x0 - gap, cy)], fill=(236, 200, 128, 210), width=2)
    d.line([(x0 + tw + gap, cy), (x0 + tw + gap + ln, cy)], fill=(236, 200, 128, 210), width=2)
    for cx in (x0 - gap - ln - 8, x0 + tw + gap + ln + 8):
        d.polygon([(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)], fill=(236, 200, 128, 230))
    # soft dark shadow for legibility
    a = np.array(layer)[..., 3]
    sh = Image.fromarray(a).filter(ImageFilter.GaussianBlur(7))
    sh_rgba = Image.new("RGBA", (W, H), (8, 10, 20, 0))
    sh_rgba.putalpha(sh.point(lambda v: int(v * 0.75)))
    band = Image.new("L", (W, H), 0)
    ImageDraw.Draw(band).rounded_rectangle([x0 - gap - ln - 40, y - 18, x0 + tw + gap + ln + 40, y + 60], 40, fill=255)
    band = band.filter(ImageFilter.GaussianBlur(26))
    band_rgba = Image.new("RGBA", (W, H), (10, 12, 24, 0))
    band_rgba.putalpha(band.point(lambda v: int(v * 0.42)))
    img = Image.alpha_composite(img, band_rgba)
    img = Image.alpha_composite(img, sh_rgba)
    img = Image.alpha_composite(img, layer)
    img.save(path)


for i, (text, a, b) in enumerate(T.LABELS):
    make_label(text, f"gfx/label_{i}.png")

# ------------------------------------------------------------------ title card
def gold_fill(mask, top, bottom):
    """Vertical gold gradient within the bbox of mask."""
    m = np.array(mask).astype(np.float32) / 255.0
    ys = np.where(m.max(1) > 0)[0]
    y0, y1 = ys[0], ys[-1]
    t = np.clip((np.arange(H) - y0) / max(1, (y1 - y0)), 0, 1)[:, None]
    # three-stop gradient with a bright band above the middle
    c_top = np.array(top, np.float32)
    c_mid = np.array((255, 236, 180), np.float32)
    c_bot = np.array(bottom, np.float32)
    k = np.where(t < 0.42, t / 0.42, (t - 0.42) / 0.58)
    col = np.where((t < 0.42)[..., None], c_top + (c_mid - c_top) * k[..., None], c_mid + (c_bot - c_mid) * k[..., None])
    col = np.broadcast_to(col, (H, W, 3))
    out = np.dstack([col, m * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def title_card(path):
    f_big = ImageFont.truetype(f"{FD}/UkCormorant-Bold.ttf", 150)
    f_sub = ImageFont.truetype(f"{FD}/UkMontserrat-Medium.ttf", 40)
    t1, t2 = "ҮКАША АТА", "АҢЫЗ БЕН АҚИҚАТ"
    sp1, sp2 = 10, 13
    y1, y2 = 210, 432
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    w1 = text_width(t1, f_big, sp1)
    spaced_text(d, ((W - w1) / 2, y1), t1, f_big, 255, sp1)
    big = gold_fill(mask, (214, 160, 72), (170, 108, 40))
    # ornament line + diamond
    orn = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(orn)
    cy = 402
    od.line([(300, cy), (515, cy)], fill=(232, 192, 116, 235), width=2)
    od.line([(565, cy), (780, cy)], fill=(232, 192, 116, 235), width=2)
    od.polygon([(540, cy - 10), (550, cy), (540, cy + 10), (530, cy)], fill=(244, 212, 140, 255))
    sub = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sub)
    w2 = text_width(t2, f_sub, sp2)
    spaced_text(sd, ((W - w2) / 2, y2), t2, f_sub, (246, 228, 190, 255), sp2)
    allm = np.maximum.reduce([np.array(mask), np.array(orn)[..., 3], np.array(sub)[..., 3]])
    # shadow + glow
    sh = Image.fromarray(allm).filter(ImageFilter.GaussianBlur(10))
    shadow = Image.new("RGBA", (W, H), (6, 8, 18, 0))
    shadow.putalpha(sh.point(lambda v: int(min(255, v * 0.95))))
    gl = Image.fromarray(np.array(mask)).filter(ImageFilter.GaussianBlur(22))
    glow = Image.new("RGBA", (W, H), (255, 200, 110, 0))
    glow.putalpha(gl.point(lambda v: int(v * 0.42)))
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for layer in (shadow, glow, big, orn, sub):
        card = Image.alpha_composite(card, layer)
    card.save(path)
    # separate darkening gradient for the sky behind the title
    g = np.zeros((H, W, 4), np.uint8)
    yy = np.arange(H)[:, None]
    a = np.clip(1 - (yy - 80) / 560, 0, 1) ** 1.4 * 150
    g[..., 0], g[..., 1], g[..., 2] = 10, 12, 26
    g[..., 3] = np.broadcast_to(a, (H, W)).astype(np.uint8)
    Image.fromarray(g, "RGBA").save("gfx/title_grad.png")


title_card("gfx/title.png")
print("gfx done")
