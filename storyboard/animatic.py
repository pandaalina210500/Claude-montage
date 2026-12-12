# -*- coding: utf-8 -*-
"""Animatic: storyboard frames cut to the recorded dialogue, one MP4 per episode
(720x1280, 24 fps). It checks rhythm and timing before animation:
  - every shot lasts exactly as long as its recorded line (+ the comedic room around it);
  - burned-in captions appear phrase by phrase, the word being spoken in gold;
  - the speaking character's mouth opens and closes on the visemes (lip-sync timing);
  - simple camera moves and transitions from the shot list (push-ins, crash zooms,
    whip pan, dissolve, fade to black).
Frames stay schematic; music and sound effects come in the sound-design step.

    python storyboard/animatic.py          # after voice/dialogue.py and voice/tracks.py
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from draw import CREAM, H, INTER_B, NAVY, SS, W, caption, chip, render_shot  # noqa: E402
from shots import EPISODES, FPS, timeline, voiced  # noqa: E402
from subtitles import cue_words  # noqa: E402

CLOSED = {"rest", "V_MBP", "V_FV"}


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def camera(s, u, local, rec):
    """(zoom, x-offset as a fraction of the width, blur) at fraction u of the shot."""
    c = s["cam"].lower()
    first = (rec["pre"] + rec["words"][0][1]) if rec else 0.0
    if "crash" in c:
        return (1 + .22 * ease((local - first) / .12), 0, 0)
    if "ступенчат" in c and rec:
        steps = sum(1 for w, t0, _ in rec["words"] if w.endswith((",", "…")) and local >= rec["pre"] + t0)
        return (1 + .035 * steps, 0, 0)
    if "whip" in c:
        k = ease(u * 6)
        return (1, .45 * (1 - k), 18 * (1 - k))
    if "облёт" in c:
        return (1.05, -.025 + .05 * ease(u), 0)
    if "speed ramp" in c:
        return (1 + .14 * ease((u - .25) * 2), 0, 0)
    if "сквозь экран" in c:
        return (1 + .16 * ease(u), 0, 0)
    if "кран назад" in c:
        return (1.12 - .12 * ease(u), 0, 0)
    if "наезд" in c or "dolly" in c:
        return (1 + (.05 if "лёгк" in c else .09) * u, 0, 0)
    return (1, 0, 0)


def move(img, zoom, dx, blur):
    if zoom == 1 and dx == 0 and blur == 0:
        return img
    cw, ch = W / zoom, H / zoom
    cx = W / 2 + dx * W
    cy = H * .45
    box = (cx - cw / 2, cy - ch * .45, cx + cw / 2, cy + ch * .55)
    out = img.transform((W, H), Image.EXTENT, box, Image.BICUBIC, fillcolor=NAVY)
    return out.filter(ImageFilter.BoxBlur(blur)) if blur else out


def mouth_at(rec, local):
    t = local - rec["pre"]
    if t < 0 or t > rec["audio"]:
        return "closed"
    v = "rest"
    for tv, name in rec["visemes"]:
        if tv > t:
            break
        v = name
    return "closed" if v in CLOSED else "open"


def label(img, s):
    d = ImageDraw.Draw(img)
    chip(d, 10 * SS, 10 * SS, f"АНИМАТИК · {s['id']}", 12, CREAM, NAVY + (170,), pad=6, font=INTER_B)


def build(ep):
    tl = timeline(ep)
    shots = []
    for s, t0, d in tl:
        s["_ep_tc"], s["_dur"] = t0, d
        shots.append(s)
    cues = cue_words(shots)
    frames = {}
    for s, _, d in tl:
        rec = voiced(s)
        if rec:
            frames[s["id"]] = {m: render_shot(s, d, captions=False, notes=False, full=True, mouth=m)
                               for m in ("closed", "open")}
        else:
            frames[s["id"]] = {"closed": render_shot(s, d, captions=False, notes=False, full=True)}
    total = int(round((tl[-1][1] + tl[-1][2]) * FPS))
    audio = os.path.join(ROOT, "voice", "tracks", f"part{ep['n']}_dialogue.flac")
    out = os.path.join(HERE, "animatic", f"part{ep['n']}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                           "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    cap_cache = {}

    def shot_frame(k, t):
        s, t0, d = tl[k]
        rec = voiced(s)
        local = t - t0
        img = frames[s["id"]][mouth_at(rec, local) if rec else "closed"]
        return move(img, *camera(s, local / d, local, rec))

    k = 0
    for f in range(total):
        t = f / FPS
        while k + 1 < len(tl) and t >= tl[k + 1][1]:
            k += 1
        s, t0, d = tl[k]
        img = shot_frame(k, t)
        left = t0 + d - t
        if "наплыв" in s["trans"] and k + 1 < len(tl) and left < .45:
            img = Image.blend(img, shot_frame(k + 1, t), 1 - left / .45)
        if "затемнение" in s["trans"] and left < .6:
            img = Image.blend(img, Image.new("RGB", (W, H), (8, 10, 18)), 1 - left / .6)
        img = img.convert("RGBA")
        cue = next((i for i, c in enumerate(cues) if c["a"] <= t < c["b"]), None)
        if cue is not None:
            c = cues[cue]
            hi = max([i for i, (_, w0, _) in enumerate(c["words"]) if w0 <= t] or [-1])
            key = (cue, hi)
            if key not in cap_cache:
                cap_cache.clear()
                layer = Image.new("RGBA", (W, H))
                owner = next(x for x, t0_, d_ in tl if t0_ <= c["a"] < t0_ + d_)
                caption(layer, (c["who"], ""), mid="сплит" in owner["cam"], rows=c["rows"], hi=hi)
                cap_cache[key] = layer
            img = Image.alpha_composite(img, cap_cache[key])
        label(img, s)
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"{out}: {total / FPS:.1f}s, {len(tl)} shots, {len(cues)} captions")


if __name__ == "__main__":
    for ep in EPISODES:
        build(ep)
