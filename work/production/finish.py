# -*- coding: utf-8 -*-
"""Audio mix, Kazakh subtitles and final mux.

Reads build/timeline_<mode>.json (written by edit.py) and produces:
  subs/ALINA_SUBTITLES.ass / .srt / .txt
  audio/ALINA_VOICEOVER.wav     (voice placed on the film timeline)
  audio/FINAL_AUDIO_MIX.wav     (voice + music with ducking + SFX, -14 LUFS)
  final/ALINA_AI_CREATOR_CLEAN.mp4 and ALINA_AI_CREATOR_FINAL.mp4 (burned subtitles)
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np
from PIL import ImageFont
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402

ROOT = os.path.dirname(HERE)
AUDIO = os.path.join(ROOT, "audio")
SUBS = os.path.join(ROOT, "subs")
BUILD = os.path.join(ROOT, "build")
FINAL = os.path.join(ROOT, "final")
SR = 48000
VO_DIR = os.path.join(AUDIO, "vo")
VO = plan.load_vo_lines(os.path.join(ROOT, "script", "vo_lines_kk.txt"))

SUB_FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SUB_SIZE = 58
SUB_MAXW = 900
KEEP = {("кез", "келген"), ("жасанды", "интеллект"), ("жасанды", "интеллектке"), ("камера", "бұрышы,"),
        ("дайын", "видео"), ("өмір", "сүре"), ("өмір", "сүретін"), ("бір", "ғана"), ("тура", "келеді.")}
CREAM = "&H00E2F4FF&"
GOLD = "&H005CC4F6&"


# ------------------------------------------------------------- subtitles
def split_phrases(text, max_chars=60, min_chars=16):
    """Sentences -> subtitle chunks (≤2 lines each) by dynamic programming over word breaks:
    prefer breaks after punctuation, balanced lengths, no tiny orphans."""
    f = ImageFont.truetype(SUB_FONT, SUB_SIZE)
    sentences = [x for x in re.split(r"(?<=[.!?…])\s+", text.strip()) if x]
    out = []
    for sent in sentences:
        words = sent.split()
        n = len(words)
        best = [(0.0, -1)] + [(float("inf"), -1)] * n
        for j in range(1, n + 1):
            for i in range(max(0, j - 14), j):
                part = " ".join(words[i:j])
                if len(part) > max_chars or len(wrap(part, f)) > 2:
                    continue
                c = best[i][0] + 1000  # fewer chunks preferred
                if j < n:
                    c += 0 if part[-1] in ",—:;" else (25 if words[j - 1].lower() in ("және", "немесе") else 120)
                    if (words[j - 1].lower(), words[j].lower()) in KEEP:
                        c += 800
                if len(part) < min_chars and n > 1:
                    c += 600
                target = len(sent) / max(1, round(len(sent) / 46 + 0.25))
                c += abs(len(part) - target) * 2
                if c < best[j][0]:
                    best[j] = (c, i)
        cuts = []
        j = n
        while j > 0:
            i = best[j][1]
            cuts.append(" ".join(words[i:j]))
            j = i
        out += cuts[::-1]
    return out


def wrap(s, f=None):
    f = f or ImageFont.truetype(SUB_FONT, SUB_SIZE)
    words = s.split()
    if f.getlength(s) <= SUB_MAXW:
        return [s]
    best = None
    for i in range(1, len(words)):
        l1, l2 = " ".join(words[:i]), " ".join(words[i:])
        w1, w2 = f.getlength(l1), f.getlength(l2)
        if w1 <= SUB_MAXW and w2 <= SUB_MAXW:
            score = abs(w1 - w2) + (0 if l1[-1] in ",—" else 40) + (900 if (words[i - 1].lower(), words[i].lower()) in KEEP else 0)
            if best is None or score < best[0]:
                best = (score, [l1, l2])
    if best:
        return best[1]
    # 3+ lines needed
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= SUB_MAXW:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def chunk_times(key, start, dur, phrases, timing):
    """Assign times: proportional to characters, snapped to detected pauses."""
    text = VO[key]
    pauses = timing.get(key, {}).get("pauses", [])
    total = sum(len(p) for p in phrases)
    bounds = [0.0]
    acc = 0
    for p in phrases[:-1]:
        acc += len(p) + 1
        est = dur * acc / (total + len(phrases) - 1)
        if pauses:
            centers = [(a + b) / 2 for a, b in pauses]
            c = min(centers, key=lambda x: abs(x - est))
            if abs(c - est) < 0.8:
                a, b = pauses[centers.index(c)]
                est = (a + b) / 2
        bounds.append(est)
    bounds.append(dur)
    out = []
    for i, p in enumerate(phrases):
        s = start + bounds[i]
        e = start + bounds[i + 1]
        out.append((s, e, p))
    return out


def gold_markup(line):
    """ASS markup: gold for key words (stems from plan.GOLD_STEMS)."""
    toks = re.split(r"(\s+)", line)
    out = []
    i = 0
    while i < len(toks):
        tk = toks[i]
        low = tk.lower().strip("«»,.!?…—:;")
        nxt = toks[i + 2].lower() if i + 2 < len(toks) else ""
        hit = False
        if low == "жасанды" and nxt.startswith("интеллект"):
            out.append("{\\c" + GOLD + "}" + tk + toks[i + 1] + toks[i + 2] + "{\\c" + CREAM + "}")
            i += 3
            continue
        for st in plan.GOLD_STEMS:
            if " " in st:
                continue
            if (st == "ai" and low == "ai") or (st != "ai" and low.startswith(st)):
                hit = True
        out.append("{\\c" + GOLD + "}" + tk + "{\\c" + CREAM + "}" if hit else tk)
        i += 1
    return "".join(out)


def ass_time(t):
    t = max(0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def srt_time(t):
    t = max(0, t)
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build_subs(tl, timing, base="ALINA_SUBTITLES"):
    os.makedirs(SUBS, exist_ok=True)
    events = []
    for v in tl["vo"]:
        phrases = split_phrases(VO[v["key"]])
        events += chunk_times(v["key"], v["start"], v["dur"], phrases, timing)
    # small lead-in, minimum duration, no overlap
    ev = []
    for i, (s, e, txt) in enumerate(events):
        s2 = s - 0.08
        e2 = e + 0.12
        if i + 1 < len(events):
            e2 = min(e2, events[i + 1][0] - 0.1)
        if e2 - s2 < 0.9:
            e2 = s2 + 0.9
            if i + 1 < len(events):
                e2 = min(e2, events[i + 1][0] - 0.1)
        ev.append((s2, e2, txt))
    header = f"""[Script Info]
Title: ALINA AI CREATOR — {plan.PROJECT_TITLE}
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KK,Inter SemiBold,{SUB_SIZE},&H00E2F4FF,&H00E2F4FF,&H48140A1E,&H70000000,0,0,0,0,100,100,0.5,0,1,3.0,2.6,2,90,110,455,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_lines, srt_lines, txt_lines = [], [], []
    for i, (s, e, txt) in enumerate(ev):
        lines = wrap(txt)
        body = "\\N".join(gold_markup(l) for l in lines)
        ass_lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},KK,,0,0,0,,"
                         "{\\blur1.6\\fad(90,80)\\fscx97\\fscy97\\t(0,140,\\fscx100\\fscy100)}" + body)
        srt_lines.append(f"{i + 1}\n{srt_time(s)} --> {srt_time(e)}\n" + "\n".join(lines) + "\n")
    for v in tl["vo"]:
        txt_lines.append(VO[v["key"]])
    open(os.path.join(SUBS, base + ".ass"), "w", encoding="utf-8").write(header + "\n".join(ass_lines) + "\n")
    open(os.path.join(SUBS, base + ".srt"), "w", encoding="utf-8").write("\n".join(srt_lines))
    open(os.path.join(SUBS, base + ".txt"), "w", encoding="utf-8").write(
        f"{plan.PROJECT_TITLE} — {plan.AUTHOR}\nДиктор мәтіні (қазақ тілі)\n\n" + "\n\n".join(txt_lines) + "\n")
    return ev


# ------------------------------------------------------------------ audio
def load_wav(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def save_wav(path, x, bits="pcm_s24le"):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", bits, path],
                   input=x.astype(np.float32).tobytes(), check=True)


def db(x):
    return 10 ** (x / 20)


def place(buf, x, t, gain=1.0):
    o = int(round(t * SR))
    if o < 0:
        x = x[-o:]
        o = 0
    n = min(len(x), len(buf) - o)
    if n > 0:
        buf[o:o + n] += x[:n] * gain


def envelope(x, win=0.05):
    m = np.abs(x).mean(axis=1)
    k = int(win * SR)
    return np.convolve(m, np.ones(k) / k, mode="same")


def smooth_gain(target, attack=0.08, release=0.5):
    """One-pole smoothing at 1 kHz control rate."""
    step = SR // 1000
    ctl = target[::step]
    out = np.empty_like(ctl)
    g = ctl[0]
    a_att = np.exp(-1 / (attack * 1000))
    a_rel = np.exp(-1 / (release * 1000))
    for i, v in enumerate(ctl):
        a = a_att if v < g else a_rel
        g = a * g + (1 - a) * v
        out[i] = g
    return np.repeat(out, step)[:len(target)] if len(out) * step >= len(target) else \
        np.concatenate([np.repeat(out, step), np.full(len(target) - len(out) * step, out[-1])])


def fill_gaps(active, max_gap):
    """Keep the voice mask on through pauses shorter than max_gap s, so a fast cut does not pump the music."""
    if max_gap <= 0:
        return active
    step = SR // 1000
    a = active[::step] > 0.5
    idx = np.flatnonzero(a)
    if len(idx) > 1:
        gaps = np.diff(idx)
        for i in np.flatnonzero((gaps > 1) & (gaps <= int(max_gap * 1000))):
            a[idx[i]:idx[i + 1]] = True
    out = np.repeat(a.astype(np.float32), step)
    if len(out) < len(active):
        out = np.concatenate([out, np.full(len(active) - len(out), out[-1], np.float32)])
    return out[:len(active)]


def music_track(n):
    for name in ("MUSIC_TRACK.wav", "MUSIC_TRACK.mp3"):
        p = os.path.join(AUDIO, "music", name)
        if os.path.exists(p):
            return load_wav(p), False
    return load_wav(os.path.join(AUDIO, "sfx", "TEMP_animatic_pad.wav")), True


def mix(tl):
    n = int((tl["duration"] + 0.6) * SR)
    vo = np.zeros((n, 2), np.float32)
    have_vo = False
    for v in tl["vo"]:
        p = os.path.join(VO_DIR, v["key"] + ".wav")
        if os.path.exists(p):
            place(vo, load_wav(p), v["start"])
            have_vo = True
    mus, temp = music_track(n)
    if tl.get("music_offset") and not temp:
        # a shorter cut uses a later part of the score, chosen so the score's own ending lands on the end card
        mus = mus[int(round(tl["music_offset"] * SR)):]
    short = tl["duration"] - len(mus) / SR
    if not temp and 0 < short <= 6:
        # the score is only slightly shorter than the film: start it a touch later so that
        # its own ending lands on the last frame (a loop would restart the intro under the end card)
        lead = int((short + 0.1) * SR)
        mus = np.concatenate([np.zeros((lead, 2), np.float32), mus, np.zeros((max(0, n - lead - len(mus)), 2), np.float32)])
    if len(mus) < n:  # loop if the track is much shorter (temp pad)
        reps = int(np.ceil(n / len(mus))) + 1
        mus = np.concatenate([mus] * reps)
    mus = mus[:n].copy()
    # music shape: fade in, gentle swell into the finale, fade out at the end
    t = np.arange(n) / SR
    shape = np.clip(t / 0.4, 0, 1)
    shape *= np.clip((tl["duration"] + 0.5 - t) / 2.2, 0, 1)
    # ducking: -18 dB under the voice, +0 in gaps; effects also step back (-5 dB) under the voice
    g_fx = np.ones(n, np.float32)
    if have_vo:
        env = envelope(vo)
        active = fill_gaps((env > 0.004).astype(np.float32), tl.get("duck_hold", 0.0))
        tgt = 1.0 - active * (1 - db(-18))
        g = smooth_gain(tgt, 0.06, 0.45)
        g_fx = smooth_gain(1.0 - active * (1 - db(-5)), 0.03, 0.3)
    else:
        g = np.full(n, db(-6), np.float32)
    mus *= (shape * g)[:, None] * db((-4 if not temp else -8) + tl.get("music_gain_db", 0.0))
    sfx = np.zeros((n, 2), np.float32)
    cache = {}
    for e in tl["sfx"]:
        name = e["name"]
        if name not in cache:
            cache[name] = load_wav(os.path.join(AUDIO, "sfx", name + ".wav"))
        place(sfx, cache[name], e["t"], db(e["gain"] - 4))
    sfx *= g_fx[:, None]
    vo_gain = db(0)
    total = vo * vo_gain + mus + sfx
    return total, vo, temp, have_vo


def loudnorm(inp, out, target=-14.0):
    p1 = subprocess.run(["ffmpeg", "-hide_banner", "-i", inp, "-af",
                         f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    js = json.loads(p1[p1.rfind("{"):p1.rfind("}") + 1])
    af = (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
          f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", inp, "-af", af, "-ar", str(SR), "-c:a", "pcm_s24le", out],
                   check=True)
    return js


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="animatic")
    ap.add_argument("--picture", default=None)
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()
    tl = json.load(open(os.path.join(BUILD, f"timeline_{args.mode}.json"), encoding="utf-8"))
    tpath = os.path.join(AUDIO, "vo_timing.json")
    timing = json.load(open(tpath, encoding="utf-8")) if os.path.exists(tpath) else {}
    ev = build_subs(tl, timing)
    print("subtitles:", len(ev), "events")
    total, vo, temp, have_vo = mix(tl)
    raw = os.path.join(BUILD, f"mix_raw_{args.mode}.wav")
    save_wav(raw, np.clip(total, -4, 4), "pcm_f32le")
    outdir = args.outdir or (FINAL if args.mode == "final" else BUILD)
    os.makedirs(outdir, exist_ok=True)
    mix_path = os.path.join(AUDIO if args.mode == "final" else BUILD,
                            "FINAL_AUDIO_MIX.wav" if args.mode == "final" else "mix_animatic.wav")
    js = loudnorm(raw, mix_path)
    print("loudness in:", js["input_i"], "LUFS -> -14")
    if have_vo and args.mode == "final":
        save_wav(os.path.join(AUDIO, "ALINA_VOICEOVER.wav"), vo)
    pic = args.picture or os.path.join(BUILD, f"picture_{args.mode}.mp4")
    base = "ALINA_AI_CREATOR" if args.mode == "final" else "ANIMATIC"
    clean = os.path.join(outdir, f"{base}_CLEAN.mp4")
    final = os.path.join(outdir, f"{base}_FINAL.mp4")
    common = ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-shortest"]
    # high quality, but capped so the file stays practical to upload (Reels/TikTok re-encode anyway)
    venc = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "18M", "-bufsize", "36M",
            "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p", "-g", "60",
            "-r", "30", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if args.mode != "final":  # quick preview: subtitles burned, lighter encode
        venc[venc.index("slow")] = "fast"
        venc[venc.index("17")] = "21"
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", pic, "-i", mix_path] + venc + common +
                       ["-map", "0:v", "-map", "1:a", clean], check=True)
    ass = os.path.join(SUBS, "ALINA_SUBTITLES.ass").replace(":", "\\:")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", pic, "-i", mix_path, "-vf",
                    f"ass='{ass}':fontsdir=/usr/share/fonts/opentype/inter"] + venc + common +
                   ["-map", "0:v", "-map", "1:a", final], check=True)
    print("clean ->", clean)
    print("final ->", final)


if __name__ == "__main__":
    main()
