# -*- coding: utf-8 -*-
"""60-second cut of «Идеядан дайын видеоға дейін» — no new generations.

Reuses what the full edit already has: the Aruzhan voice-over (whole sentences,
cut inside the pauses between them and checked with Kazakh speech recognition),
the 16 AI clips, Alina's works, the graphics and grade of edit.py, the SFX and
a later part of the same music track (its own ending lands on the end card).

  python3 short.py cut              # voice fragments -> audio/vo_short/*.wav + timing
  python3 short.py render           # picture -> build/picture_short60.mp4
  python3 short.py finish           # subtitles, mix, FINAL + CLEAN -> final/short60/
  python3 short.py qc               # measurements -> build/measurements_short60.json
  python3 short.py stills 1.0,5.2   # preview frames -> build/stills_short60/
"""
import io
import json
import os
import re
import subprocess
import sys
from multiprocessing import Process

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402
import gfx  # noqa: E402
import edit  # noqa: E402
import finish  # noqa: E402
from edit import (W, H, FPS, ClipSeg, StillSeg, PortalSeg, GridSeg, HoloCardSeg, GlitchSeg, TimelineSeg,  # noqa: E402
                  EndCardSeg, Particles, CardOverlay, LightOverlay, SweepOverlay, WaveOverlay, TypingCard,
                  pill, text_card, np_rgba, start_image, CLIP, CLIPS)

ROOT = gfx.ROOT
AUDIO = os.path.join(ROOT, "audio")
BUILD = os.path.join(ROOT, "build")
VO_SRC = os.path.join(AUDIO, "vo")
VO_SHORT = os.path.join(AUDIO, "vo_short")
TIMING = os.path.join(AUDIO, "vo_short_timing.json")
TAG = "short60"
OUT = os.path.join(ROOT, "final", TAG)

# id, source line, in, out (s; every cut sits inside a pause), text as spoken
FRAGS = [
    ("A", "S03", 0.00, 2.75, "Ал мен мұндай видеоларды қалай жасаймын?"),
    ("B", "S03", 3.15, 5.65, "Барлығы қарапайым идеядан басталады."),
    ("C", "S04", 0.00, 4.20, "Сол идеяны жасанды интеллект көмегімен сценарийге айналдырамын."),
    ("D", "S05", 0.00, 1.48, "Кейіпкерлерімді жасаймын."),
    ("E", "S06", 0.00, 3.10, "Арнайы промпттар арқылы әр көріністі құрастырамын."),
    ("F", "S07", 0.00, 3.47, "Осылайша қарапайым сөздер біртіндеп бейнеге айналады."),
    ("G", "S08", 0.00, 5.45, "Ал содан кейін нағыз сиқыр басталады… Қозғалыссыз суреттер жанданады."),
    ("H", "S09", 0.00, 5.12, "Дауыс, музыка және дыбыстық эффектілер оқиғаға ерекше эмоция береді."),
    ("I", "S10", 0.00, 2.92, "Монтаж кезінде барлық кадрларды біріктіремін."),
    ("J", "S11", 0.00, 2.85, "Бірден бәрі мінсіз шыға ма? Әрине, жоқ."),
    ("K", "S12a", 0.00, None, "Міне, бұрын тек қиялымда болған әлем енді экранда."),
    ("L", "S12d", 0.00, None, "Жасанды интеллект дәуірінде сіз тек көрермен болып қалуға міндетті емессіз. "
                              "Сіз де өз әлеміңіздің авторы бола аласыз."),
    ("M", "S12e", 3.36, 7.99, "AI арқылы видео жасауды үйренгіңіз келсе, пікірге AI деп жазыңыз."),
]
TEXT = {f[0]: f[4] for f in FRAGS}
# key words inside a fragment (s from the fragment's start), found with Kazakh ASR
MARK = {"G_still": 3.25, "G_alive": 4.55, "J_answer": 2.0, "L_author": 4.78, "M_comment": 2.81}

LEAD = 0.42          # voice starts after the first hit of the hook
GAP = {"A": 0.34, "G": 0.95, "J": 0.5, "K": 0.32, "L": 0.38}
DEFAULT_GAP = 0.28
END_HOLD = 2.7
BEAT0, BEAT = 100.65, 0.75   # beat grid of the music track (80 bpm), measured
MUSIC_END = 166.6            # where the score has faded to about -37 dB
MUSIC_GAIN_DB = -1.5         # this part of the score is ~2 dB louder than its average
DUCK_HOLD = 0.8              # music stays down through the short gaps between sentences


# ------------------------------------------------------- Instagram handle
IG_NAME = plan.HANDLE.lstrip("@")   # shown next to the Instagram glyph, without the @
IG_STOPS = [(0.0, (254, 218, 117)), (0.28, (250, 126, 30)), (0.52, (214, 41, 118)), (0.76, (150, 47, 191)),
            (1.0, (79, 91, 213))]


def insta_glyph(size):
    """The Instagram camera glyph (rounded square, lens, dot) in the brand gradient, drawn here at 4x."""
    S = size * 4
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    w = int(S * 0.093)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.29), outline=255, width=w)
    c, r = S / 2, S * 0.235
    d.ellipse((c - r, c - r, c + r, c + r), outline=255, width=w)
    rd, dx, dy = S * 0.062, S * 0.765, S * 0.235
    d.ellipse((dx - rd, dy - rd, dx + rd, dy + rd), fill=255)
    yy, xx = np.mgrid[0:S, 0:S] / S
    t = np.clip(np.sqrt((xx - 0.12) ** 2 + (yy - 1.04) ** 2) / 1.32, 0, 1)
    pos = [a for a, _ in IG_STOPS]
    rgb = np.stack([np.interp(t, pos, [c_[i] for _, c_ in IG_STOPS]) for i in range(3)], -1).astype(np.uint8)
    img = Image.fromarray(rgb).convert("RGBA")
    img.putalpha(m)
    return img.resize((size, size), Image.LANCZOS)


def insta_badge(glyph=44, size=30, opacity=0.92):
    """Dark pill: Instagram glyph + the handle; used as the film's watermark."""
    f = gfx.font("SemiBold", size)
    tw = int(f.getlength(IG_NAME))
    pad_x, gap, h = 18, 14, glyph + 18
    w = pad_x + glyph + gap + tw + pad_x + 6
    lay = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((12, 12, 12 + w, 12 + h), h // 2, fill=(18, 9, 30, 168), outline=(255, 214, 150, 120), width=2)
    sh = lay.filter(ImageFilter.GaussianBlur(7))
    out = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    sh_a = sh.split()[3].point(lambda v: int(v * 0.45))
    out.paste((0, 0, 0, 255), (0, 0), sh_a)
    out.alpha_composite(lay)
    out.alpha_composite(insta_glyph(glyph), (12 + pad_x, 12 + (h - glyph) // 2))
    ImageDraw.Draw(out).text((12 + pad_x + glyph + gap, 12 + h / 2), IG_NAME, font=f, fill=gfx.CREAM + (255,), anchor="lm")
    a = np_rgba(out)
    a[..., 3] *= opacity
    return a


def insta_line(glyph=58, size=44):
    """Glyph + handle, centred on a transparent strip (end card)."""
    f = gfx.font("Medium", size)
    tw = int(f.getlength(IG_NAME))
    gap = 16
    lay = Image.new("RGBA", (W, glyph + 30), (0, 0, 0, 0))
    x = int(W / 2 - (glyph + gap + tw) / 2)
    lay.alpha_composite(insta_glyph(glyph), (x, 15))
    ImageDraw.Draw(lay).text((x + glyph + gap, 15 + glyph / 2), IG_NAME, font=f, fill=gfx.CREAM + (255,), anchor="lm")
    return np_rgba(lay)


BADGE_Y = 1492       # at the bottom, right under the subtitles (their 2nd line ends at ~1470)


# ------------------------------------------------------------------ voice
def silences(path, noise="-34dB", d=0.14):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return [[round(a, 3), round(b, 3)] for a, b in zip(st, en)]


def cut():
    os.makedirs(VO_SHORT, exist_ok=True)
    timing = {}
    for fid, key, t0, t1, _ in FRAGS:
        src = os.path.join(VO_SRC, key + ".wav")
        if t1 is None:
            t1 = edit.probe_duration(src)
        d = t1 - t0
        dst = os.path.join(VO_SHORT, fid + ".wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}",
                        "-af", f"afade=t=in:d=0.012,afade=t=out:st={max(0.0, d - 0.04):.3f}:d=0.04",
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", dst], check=True)
        timing[fid] = dict(dur=round(edit.probe_duration(dst), 3), pauses=silences(dst), src=key, t_in=t0, t_out=round(t1, 3))
        print(fid, key, timing[fid]["dur"], "s")
    json.dump(timing, open(TIMING, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    txt = os.path.join(ROOT, "script", "vo_short60_kk.txt")
    open(txt, "w", encoding="utf-8").write(
        "# 60-секундтық нұсқа: толық озвучкадан алынған сөйлемдер (id|бастапқы жол|мәтін)\n" +
        "".join(f"{f[0]}|{f[1]}|{f[4]}\n" for f in FRAGS))


def load_timing():
    return json.load(open(TIMING, encoding="utf-8"))


def layout(timing):
    t = LEAD
    scenes = []
    for fid, *_ in FRAGS:
        d = timing[fid]["dur"]
        scenes.append(dict(id=fid, lines=[(fid, t, d)], vo_start=t, vo_end=t + d))
        t += d + GAP.get(fid, DEFAULT_GAP)
    for i, s in enumerate(scenes):
        if i == 0:
            s["start"] = 0.0
        else:
            prev = scenes[i - 1]
            g = GAP.get(prev["id"], DEFAULT_GAP)
            # cut a little after the sentence ends, just before the next one starts
            s["start"] = prev["vo_end"] + (g - 0.13 if g > 0.5 else g * 0.55)
    for i, s in enumerate(scenes):
        s["end"] = scenes[i + 1]["start"] if i + 1 < len(scenes) else s["vo_end"] + END_HOLD
    return scenes


def music_offset(duration):
    """Start of the score so that its fade-out lands on the last frame, snapped to the beat grid."""
    want = MUSIC_END - duration
    return round(BEAT0 + round((want - BEAT0) / BEAT) * BEAT, 3)


# --------------------------------------------------------------- timeline
class ShortTimeline(edit.Timeline):
    vo_dir = VO_SHORT

    def __init__(self):
        self.mode = "final"
        self.timing, self.real_vo = load_timing(), True
        self.scenes = layout(self.timing)
        self.sc = {s["id"]: s for s in self.scenes}
        self.duration = self.scenes[-1]["end"]
        self.music_offset = music_offset(self.duration)
        self.segs, self.ovs, self.sfx = [], [], []
        self._vo_env_cache = {}
        self.build()
        self.nframes = int(round(self.duration * FPS))

    def title_card(self, t0, t1):
        lay = Image.new("RGBA", (W, 170), (0, 0, 0, 0))
        gfx.paste_text(lay, "Идеядан дайын", gfx.font("ExtraBold", 66), center=(W / 2, 50), fill=gfx.CREAM,
                       glow=(255, 160, 60, 170), glow_radius=16)
        gfx.paste_text(lay, "видеоға дейін", gfx.font("ExtraBold", 66), center=(W / 2, 122), gold=True,
                       glow=(255, 150, 50, 150), glow_radius=16)
        self.ovs.append(CardOverlay(t0, t1, np_rgba(lay), 0, 170, fade=0.3, slide=(0, -20)))

    def build(self):
        S = self.sc

        # A — hook: Alina's works on the beat, then Alina herself
        s = S["A"]
        hook = [("W10", BEAT, False, (1.0, 1.16), (0.5, 0.45)), ("W02", BEAT / 2, False, (1.14, 1.0), (0.5, 0.4)),
                ("W06", BEAT / 2, False, (1.0, 1.14), (0.5, 0.5)), ("W09", BEAT / 2, True, (1.0, 1.1), (0.5, 0.5)),
                ("W05", BEAT / 2, True, (1.1, 1.0), (0.5, 0.4))]
        items = [(StillSeg(k, contain=c, z=z, focus=f, curve=lambda p: p), d, "cut" if i == 0 else "hookflash")
                 for i, (k, d, c, z, f) in enumerate(hook)]
        items.append((ClipSeg("C01", 1.2), None, "light"))
        cuts = self.place(items, s["start"], s["end"])
        self.sfx_at(0.0, "soft_impact", -5)
        for c in cuts[1:5]:
            self.sfx_at(c - 0.04, "whoosh_fast", -11)
        self.sfx_at(cuts[5] - 0.25, "shimmer", -9)
        self.title_card(0.12, s["end"] - 0.05)
        self.works_chip(0.2, cuts[5] - 0.1)
        self.ovs.append(Particles(cuts[5], s["end"] + 0.3, n=60, mode="rise", region=(250, 700, 900, 1500), seed=11))

        # B — idea
        s = S["B"]
        self.place([(ClipSeg("C03", 1.0), None, "particles")], s["start"], s["end"])
        self.stage_chip(s, "ИДЕЯ")
        self.sfx_at(s["start"] - 0.25, "whoosh_low", -10)
        self.sfx_at(s["start"] + 0.5, "shimmer", -13)

        # C — script: the notebook becomes the typed script
        s = S["C"]
        cuts = self.place([(ClipSeg("C04", 0.8), 1.7, "page"), (ClipSeg("C05", 0.6), None, "dissolve")], s["start"], s["end"])
        self.stage_chip(s, "СЦЕНАРИЙ")
        self.sfx_at(s["start"] - 0.3, "page_turn", -8)
        self.sfx_at(cuts[1], "typing", -15)
        titles = [f"{i + 1}. {sc['title']}" for i, sc in enumerate(plan.SCENES[:5])]
        card, boxes = text_card(titles, width=660, title="СЦЕНАРИЙ")
        self.ovs.append(TypingCard(cuts[1] + 0.1, s["end"] - 0.1, card, boxes, W - card.shape[1] - 10, 370, per_line=0.42))

        # D — characters
        s = S["D"]
        self.place([(ClipSeg("C06", 2.0), 1.0, "whip"), (StillSeg("W08", z=(1.0, 1.12), focus=(0.5, 0.4)), None, "zoom")],
                   s["start"], s["end"])
        self.stage_chip(s, "КЕЙІПКЕР")
        self.works_chip(s["start"] + 1.05, s["end"] - 0.05)
        self.sfx_at(s["start"] - 0.2, "whoosh", -9)
        self.sfx_at(s["start"] + 0.85, "whoosh_fast", -11)

        # E — prompt: light, camera, emotion, background merge into one image
        s = S["E"]
        cuts = self.place([(ClipSeg("C07", 0.5), 1.4, "zoom"), (ClipSeg("C08", 1.4), None, "dissolve")], s["start"], s["end"])
        self.stage_chip(s, "ПРОМПТ")
        self.sfx_at(s["start"] - 0.2, "whoosh", -10)
        self.sfx_at(s["start"] + 0.2, "typing", -15)
        labels = ["ЖАРЫҚ", "КАМЕРА БҰРЫШЫ", "ЭМОЦИЯ", "ФОН"]
        pos = [(90, 520), (520, 640), (140, 800), (640, 900)]
        merge_t = s["end"] - 0.6
        for i, (lab, (x, y)) in enumerate(zip(labels, pos)):
            tc = cuts[1] + 0.05 + i * 0.28
            chip = pill(lab, 34, weight="Bold")
            self.ovs.append(CardOverlay(tc, s["end"] + 0.05, chip, x, y, fade=0.2, slide=(0, 30),
                                        fly_to=(W / 2 - chip.shape[1] / 2, 560), fly_at=merge_t))
            self.sfx_at(tc, "ui_blip", -11)
        self.ovs.append(LightOverlay(s["end"] - 0.25, s["end"] + 0.45, (W / 2, 600), 160, peak=0.9))
        self.sfx_at(s["end"] - 0.3, "shimmer", -9)

        # F — image generation
        s = S["F"]
        self.place([(ClipSeg("C09", 1.2), None, "flash"), (HoloCardSeg("M07", "W09", size=(980, 551)), 1.5, "zoom")],
                   s["start"], s["end"])
        self.stage_chip(s, "КАДР")
        self.works_chip(s["end"] - 1.4, s["end"] - 0.05)
        self.sfx_at(s["start"] - 0.15, "flash_hit", -9)
        self.sfx_at(s["end"] - 1.6, "whoosh_fast", -10)

        # G — the still frame comes alive exactly on «жанданады»
        s = S["G"]
        alive = s["vo_start"] + MARK["G_alive"]
        still_t = s["vo_start"] + MARK["G_still"]
        # «нағыз сиқыр» over the real frame sheet of her animation, «қозғалыссыз суреттер» over the still,
        # and the same still comes alive on «жанданады»
        cuts = self.place([(GridSeg("M04"), still_t - s["start"], "zoom"), (StillSeg("M04", z=(1.0, 1.06)), alive - still_t, "dissolve"),
                           (ClipSeg("C10"), None, "cut")], s["start"], s["end"])
        self.stage_chip(s, "АНИМАЦИЯ")
        self.works_chip(s["start"] + 0.3, still_t - 0.2)
        lab1 = pill("СУРЕТ", 40, weight="Bold")
        lab2 = pill("ВИДЕО", 40, weight="Bold")
        self.ovs.append(CardOverlay(still_t + 0.1, alive + 0.2, lab1, W / 2 - lab1.shape[1] / 2, 1240, fade=0.25))
        self.ovs.append(CardOverlay(alive + 0.2, s["end"] - 0.1, lab2, W / 2 - lab2.shape[1] / 2, 1240, fade=0.25))
        self.ovs.append(SweepOverlay(alive - 0.1, alive + 0.6))
        self.ovs.append(Particles(alive, s["end"], n=60, mode="burst", center=(620, 1180), seed=14))
        self.sfx_at(s["start"] - 1.2, "riser", -9)
        self.sfx_at(alive - 0.1, "shimmer", -9)
        self.sfx_at(alive, "soft_impact", -11)

        # H — voice & sound: her headphones, then a work whose mood the music carries
        s = S["H"]
        cuts = self.place([(ClipSeg("C11", 0.4), 3.2, "wave"), (StillSeg("W06", z=(1.0, 1.12), focus=(0.5, 0.45)), None, "dissolve")],
                          s["start"], s["end"])
        self.stage_chip(s, "ДЫБЫС")
        self.ovs.append(WaveOverlay(s["start"] + 0.4, cuts[1] + 0.2, self.env_at, y=1210))
        self.works_chip(cuts[1] + 0.25, s["end"] - 0.05)
        self.sfx_at(s["start"] - 0.3, "whoosh_low", -11)

        # I — editing
        s = S["I"]
        thumbs = []
        for cid in ["C01", "C02", "C03", "C05", "C06", "C09", "C10", "C11", "C12", "C14"]:
            img, _ = start_image(CLIP[cid]["start"])
            p = os.path.join(CLIPS, cid + ".mp4")
            if os.path.exists(p):
                fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "1.0", "-i", p, "-frames:v", "1", "-f", "image2pipe",
                                     "-vcodec", "png", "-"], capture_output=True).stdout
                img = Image.open(io.BytesIO(fr)).convert("RGB")
            thumbs.append(gfx.cover_fit(img, 560, 315, (0.5, 0.35)))
        vo_all = np.concatenate([self.vo_env(f[0]) for f in FRAGS])
        mus = np.clip(0.5 + 0.3 * np.sin(np.arange(3000) / 40.0) + np.random.default_rng(3).normal(0, 0.08, 3000), 0, 1)
        cuts = self.place([(ClipSeg("C12", 1.0), 1.3, "light"), (TimelineSeg("M09", thumbs, vo_all, mus), None, "dissolve")],
                          s["start"], s["end"])
        self.stage_chip(s, "МОНТАЖ")
        self.sfx_at(s["start"] + 0.5, "mouse_click", -10)
        self.sfx_at(cuts[1] - 0.1, "whoosh_fast", -11)
        self.sfx_at(cuts[1] + 0.9, "mouse_click", -12)

        # J — humour: is it perfect at once? (the broken generation is an illustration)
        s = S["J"]
        answer = s["vo_start"] + MARK["J_answer"]
        cuts = self.place([(ClipSeg("C13", 0.3, until=2.7), 0.8, "flash"), (GlitchSeg("M10c", "W02", 1.01), answer - s["start"] - 0.8, "cut"),
                           (ClipSeg("C13", 2.5), None, "flash")], s["start"], s["end"])
        self.sfx_at(cuts[1], "glitch", -9)
        self.sfx_at(cuts[2] - 0.1, "whoosh_fast", -12)

        # K — the finished works
        s = S["K"]
        works = [("W10", False), ("W03", True), ("W07", True), ("W04", True)]
        items = [(ClipSeg("C14", 0.8), 1.1, "light")]
        for j, (k, contain) in enumerate(works):
            items.append((StillSeg(k, contain=contain, z=(1.0, 1.08) if j % 2 == 0 else (1.08, 1.0), focus=(0.5, 0.4)),
                          None if j == len(works) - 1 else 0.62, "hookflash"))
        cuts = self.place(items, s["start"], s["end"])
        self.stage_chip(s, "ДАЙЫН ВИДЕО")
        self.works_chip(cuts[1] + 0.05, s["end"] - 0.05, "МЕНІҢ ЖҰМЫСТАРЫМ")
        for c in cuts[1:]:
            self.sfx_at(c - 0.05, "whoosh_fast", -12)
        self.sfx_at(s["start"] - 0.2, "film_reveal", -10)

        # L — you can be the author too
        s = S["L"]
        author = s["vo_start"] + MARK["L_author"]
        cuts = self.place([(ClipSeg("C02", 1.0), 2.4, "light"), (PortalSeg("M13", ["W02", "W10"]), author - s["start"] - 2.4, "dissolve"),
                           (ClipSeg("C16", 0.3), None, "portal")], s["start"], s["end"])
        self.sfx_at(cuts[1] + 0.1, "film_reveal", -10)
        self.sfx_at(cuts[2] - 0.45, "portal", -6)
        self.ovs.append(Particles(s["start"], cuts[2], n=60, mode="swirl", center=(W / 2, H * 0.4), seed=12, strength=0.8))
        self.ovs.append(Particles(cuts[2], s["end"] + 0.3, n=60, mode="rise", region=(200, 600, 1000, 1500), seed=22))

        # M — call to action and end card
        s = S["M"]
        comment = s["vo_start"] + MARK["M_comment"]
        endcard_t = s["vo_start"] + 1.45

        def endcard_bg():
            p = os.path.join(CLIPS, "C15.mp4")
            fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-sseof", "-0.2", "-i", p, "-frames:v", "1", "-f", "image2pipe",
                                 "-vcodec", "png", "-"], capture_output=True).stdout
            return Image.open(io.BytesIO(fr)).convert("RGB")

        self.place([(ClipSeg("C15", 1.2), endcard_t - s["start"], "light"), (EndCardSeg(endcard_bg), None, "light")],
                   s["start"], s["end"])
        self.end_titles(endcard_t, s["end"], comment)
        badge = insta_badge()
        self.ovs.append(CardOverlay(0.55, endcard_t + 0.3, badge, W / 2 - badge.shape[1] / 2, BADGE_Y, fade=0.4, slide=(0, 16)))
        self.sfx_at(endcard_t + 0.15, "final_impact", -9)
        self.sfx_at(comment, "shimmer", -12)

        self.finish_segments()

    def end_titles(self, t0, t1, t_cta):
        big = Image.new("RGBA", (W, 520), (0, 0, 0, 0))
        gfx.paste_text(big, "Қиялдан", gfx.font("Black", 104), center=(W / 2, 110), fill=gfx.CREAM, glow=(255, 170, 70, 200),
                       glow_radius=22)
        gfx.paste_text(big, "экранға дейін", gfx.font("ExtraBold", 84), center=(W / 2, 235), gold=True,
                       glow=(255, 150, 50, 150), glow_radius=18)
        self.ovs.append(CardOverlay(t0 + 0.15, t1 + 0.1, np_rgba(big), 0, 430, fade=0.6, slide=(0, 40)))
        nm = Image.new("RGBA", (W, 110), (0, 0, 0, 0))
        gfx.paste_text(nm, "ALINA AI CREATOR", gfx.font("Bold", 50), center=(W / 2, 55), gold=True, tracking=8,
                       glow=(255, 160, 60, 140), glow_radius=14)
        self.ovs.append(CardOverlay(t0 + 0.9, t1 + 0.1, np_rgba(nm), 0, 790, fade=0.5, slide=(0, 30)))
        self.ovs.append(CardOverlay(t0 + 1.1, t1 + 0.1, insta_line(), 0, 900, fade=0.5, slide=(0, 30)))
        cta = pill("Пікірге AI деп жазыңыз!", 52, weight="Bold", pad=(46, 24), fill=(190, 110, 30, 235))
        self.ovs.append(CardOverlay(t_cta - 0.1, t1 + 0.1, cta, W / 2 - cta.shape[1] / 2, 1060, fade=0.35, slide=(0, 30),
                                    pulse=True))
        self.ovs.append(Particles(t0, t1 + 0.1, n=110, mode="rise", region=(0, 300, W, 1500), seed=31))

    def export_json(self, path):
        super().export_json(path)
        data = json.load(open(path, encoding="utf-8"))
        data["music_offset"] = self.music_offset
        data["music_gain_db"] = MUSIC_GAIN_DB
        data["duck_hold"] = DUCK_HOLD
        data["vo_dir"] = os.path.relpath(VO_SHORT, ROOT)
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ----------------------------------------------------------------- render
def render_range(f0, f1, out_path, crf=12):
    tl = ShortTimeline()
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out_path]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(f0, f1):
        t = k / FPS
        enc.stdin.write((tl.frame(t) * 255 + 0.5).astype(np.uint8).tobytes())
        if k % 30 == 0:
            tl.close_finished(t)
    enc.stdin.close()
    enc.wait()


def render(jobs=4):
    tl = ShortTimeline()
    tl.export_json(os.path.join(BUILD, f"timeline_{TAG}.json"))
    print(f"duration {tl.duration:.2f}s  frames {tl.nframes}  music from {tl.music_offset:.2f}s")
    n = tl.nframes
    bounds = [n * i // jobs for i in range(jobs + 1)]
    parts = [os.path.join(BUILD, f"part_{TAG}_{i}.mp4") for i in range(jobs)]
    procs = [Process(target=render_range, args=(bounds[i], bounds[i + 1], parts[i])) for i in range(jobs)]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
    lst = os.path.join(BUILD, f"parts_{TAG}.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    out = os.path.join(BUILD, f"picture_{TAG}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], check=True)
    for p in parts:
        os.remove(p)
    print("picture ->", out)


def stills(times):
    tl = ShortTimeline()
    tl.export_json(os.path.join(BUILD, f"timeline_{TAG}.json"))
    outdir = os.path.join(BUILD, f"stills_{TAG}")
    os.makedirs(outdir, exist_ok=True)
    for t in times:
        fr = tl.frame(t)
        Image.fromarray((fr * 255).astype(np.uint8)).save(os.path.join(outdir, f"{t:06.2f}.jpg"), quality=88)
    print(f"duration {tl.duration:.2f}s  stills -> {outdir}")


# ---------------------------------------------------------------- finish
def finish_all():
    tl = json.load(open(os.path.join(BUILD, f"timeline_{TAG}.json"), encoding="utf-8"))
    timing = load_timing()
    finish.VO = TEXT
    finish.VO_DIR = VO_SHORT
    ev = finish.build_subs(tl, timing, base="ALINA_SUBTITLES_60s")
    print("subtitles:", len(ev), "events")
    total, vo, temp, have_vo = finish.mix(tl)
    assert have_vo and not temp
    raw = os.path.join(BUILD, f"mix_raw_{TAG}.wav")
    finish.save_wav(raw, np.clip(total, -4, 4), "pcm_f32le")
    os.makedirs(OUT, exist_ok=True)
    mix_path = os.path.join(OUT, "FINAL_AUDIO_MIX_60s.wav")
    js = finish.loudnorm(raw, mix_path)
    print("loudness in:", js["input_i"], "LUFS -> -14")
    pic = os.path.join(BUILD, f"picture_{TAG}.mp4")
    clean = os.path.join(OUT, "ALINA_AI_CREATOR_60s_CLEAN.mp4")
    final = os.path.join(OUT, "ALINA_AI_CREATOR_60s_FINAL.mp4")
    common = ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-shortest"]
    venc = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "18M", "-bufsize", "36M",
            "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p", "-g", "60",
            "-r", "30", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", pic, "-i", mix_path] + venc + common +
                   ["-map", "0:v", "-map", "1:a", clean], check=True)
    ass = os.path.join(finish.SUBS, "ALINA_SUBTITLES_60s.ass").replace(":", "\\:")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", pic, "-i", mix_path, "-vf",
                    f"ass='{ass}':fontsdir=/usr/share/fonts/opentype/inter"] + venc + common +
                   ["-map", "0:v", "-map", "1:a", final], check=True)
    print("clean ->", clean)
    print("final ->", final)


def qc():
    """Objective checks of the 60 s files -> build/measurements_short60.json."""
    import measure
    finish.VO_DIR = VO_SHORT
    m = {}
    for name in ("ALINA_AI_CREATOR_60s_FINAL.mp4", "ALINA_AI_CREATOR_60s_CLEAN.mp4"):
        m[name] = measure.probe(os.path.join(OUT, name))
    m["mix"] = measure.ebur(os.path.join(OUT, "FINAL_AUDIO_MIX_60s.wav"))
    m["final_audio"] = measure.ebur(os.path.join(OUT, "ALINA_AI_CREATOR_60s_FINAL.mp4"))
    m["video_checks_clean"] = measure.video_checks(os.path.join(OUT, "ALINA_AI_CREATOR_60s_CLEAN.mp4"))
    m["balance"] = measure.balance(f"timeline_{TAG}.json")
    m["subtitles"] = measure.subs("ALINA_SUBTITLES_60s.srt")
    json.dump(m, open(os.path.join(BUILD, f"measurements_{TAG}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("cut", "all"):
        cut()
    if cmd in ("render", "all"):
        render()
    if cmd in ("finish", "all"):
        finish_all()
    if cmd in ("qc", "all"):
        qc()
    if cmd == "stills":
        stills([float(x) for x in sys.argv[2].split(",")])
