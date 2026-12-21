#!/usr/bin/env python3
"""Measure a reference video so its analysis rests on facts, not guesses.

Given a URL (TikTok / Reels / YouTube, via yt-dlp) or a local video file, it writes:

  <out>/access.json          whether the source could be opened, and why not
  <out>/analysis.json        duration, format, every detected shot with timestamps,
                             pacing metrics, audio facts (pauses, onsets, cut-to-beat
                             sync, loudness) and a transcript when a local model is available
  <out>/shots.md             the same shot list as a readable table
  <out>/contact_shots_NN.jpg start / middle / end frame of every shot, labelled
  <out>/contact_timeline.jpg evenly spaced frames across the whole video, labelled
  <out>/frames/              the individual frames (look at these to describe shots)

Everything here is MEASURED. Camera moves, expressions, captions and style are for
the analyst to read off the frames afterwards and label as observed.

Free and local only: ffmpeg, Pillow, numpy, optional yt-dlp and faster-whisper.

Exit codes: 0 done, 2 source not accessible (nothing was analysed), 1 other error.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

EXIT_INACCESSIBLE = 2


# --------------------------------------------------------------------------- helpers

def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def fmt_ts(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m)}:{s:05.2f}"


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def fail_access(out: Path, source: str, reason: str, detail: str = "") -> None:
    write_json(out / "access.json", {
        "source": source, "accessible": False, "reason": reason, "detail": detail[-2000:],
    })
    print(f"NOT ACCESSIBLE: {reason}", file=sys.stderr)
    if detail:
        print(detail[-1500:], file=sys.stderr)
    print("Nothing was analysed. Ask for the video file or screenshots instead.", file=sys.stderr)
    sys.exit(EXIT_INACCESSIBLE)


# --------------------------------------------------------------------------- acquire

def acquire(source: str, out: Path) -> tuple[Path, dict]:
    """Return (video path, source info). Exits with code 2 when it cannot be opened."""
    if re.match(r"^https?://", source, re.I):
        if not shutil.which("yt-dlp"):
            fail_access(out, source, "yt-dlp is not installed (pip install yt-dlp)")
        r = run([
            "yt-dlp", "--no-playlist", "--no-progress", "--write-info-json",
            "-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
            "--merge-output-format", "mp4",
            "-o", str(out / "source.%(ext)s"), source,
        ])
        if r.returncode != 0:
            err = (r.stderr or "") + (r.stdout or "")
            if re.search(r"403|Forbidden|Tunnel connection failed|ProxyError|network settings", err):
                reason = "the network of this environment does not allow the video host"
            elif re.search(r"login|log in|private|cookies|sign in", err, re.I):
                reason = "the video needs a login or is private"
            elif re.search(r"unavailable|removed|not exist|404", err, re.I):
                reason = "the video is unavailable or was removed"
            else:
                reason = "yt-dlp could not download the video"
            fail_access(out, source, reason, err)
        videos = [p for p in out.glob("source.*") if p.suffix not in (".json", ".part")]
        if not videos:
            fail_access(out, source, "download finished but no video file was written")
        info = {}
        info_files = list(out.glob("source*.info.json"))
        if info_files:
            raw = json.loads(info_files[0].read_text(encoding="utf-8"))
            info = {k: raw.get(k) for k in (
                "title", "uploader", "channel", "upload_date", "description",
                "tags", "duration", "view_count", "like_count", "webpage_url", "extractor")}
            info_files[0].unlink()
        return videos[0], {"type": "url", "url": source, **info}

    path = Path(source).expanduser()
    if not path.is_file():
        fail_access(out, source, f"file not found: {path}")
    return path.resolve(), {"type": "file", "path": str(path.resolve())}


# --------------------------------------------------------------------------- probe

def probe(video: Path, out: Path, source: str) -> dict:
    r = run(["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", str(video)])
    if r.returncode != 0:
        fail_access(out, source, "ffprobe cannot read the file (corrupt or not a video)", r.stderr)
    data = json.loads(r.stdout)
    vstreams = [s for s in data["streams"] if s.get("codec_type") == "video"
                and not s.get("disposition", {}).get("attached_pic")]
    if not vstreams:
        fail_access(out, source, "the file has no video stream")
    v = vstreams[0]
    astreams = [s for s in data["streams"] if s.get("codec_type") == "audio"]

    w, h = int(v["width"]), int(v["height"])
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(float(sd["rotation"]))
    rotation = rotation or int(v.get("tags", {}).get("rotate", 0) or 0)
    if abs(rotation) % 180 == 90:
        w, h = h, w

    num, _, den = v.get("avg_frame_rate", "0/1").partition("/")
    fps = float(num) / float(den) if float(den or 0) else 0.0
    duration = float(data["format"].get("duration") or v.get("duration") or 0)

    g = math.gcd(w, h) or 1
    ratio = w / h if h else 0
    named = min(
        [("9:16", 9 / 16), ("3:4", 3 / 4), ("4:5", 4 / 5), ("1:1", 1.0),
         ("4:3", 4 / 3), ("16:9", 16 / 9), ("21:9", 21 / 9)],
        key=lambda x: abs(x[1] - ratio))
    return {
        "duration_s": round(duration, 3),
        "width": w, "height": h,
        "aspect_ratio": f"{w // g}:{h // g}",
        "aspect_ratio_nearest_standard": named[0],
        "orientation": "vertical" if h > w else "horizontal" if w > h else "square",
        "fps": round(fps, 3),
        "video_codec": v.get("codec_name"),
        "has_audio": bool(astreams),
        "audio_codec": astreams[0].get("codec_name") if astreams else None,
        "size_mb": round(int(data["format"].get("size", 0)) / 1e6, 2),
    }


# --------------------------------------------------------------------------- shots

def scene_scores(video: Path, work: Path) -> list[tuple[float, float]]:
    """Per-frame scene-change score (0..1) from ffmpeg, on a downscaled copy for speed."""
    meta = work / "scene_scores.txt"
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-map", "0:v:0", "-an",
             "-vf", f"scale=320:-2,select='gte(scene,0)',metadata=print:file={meta}",
             "-f", "null", "-"])
    if r.returncode != 0 or not meta.exists():
        raise RuntimeError("ffmpeg scene scoring failed:\n" + r.stderr[-1500:])
    scores, t = [], None
    for line in meta.read_text().splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
            continue
        m = re.search(r"lavfi\.scene_score=([\d.]+)", line)
        if m and t is not None:
            scores.append((t, float(m.group(1))))
    meta.unlink()
    return scores


def detect_cuts(scores, duration, hard: float, soft: float, min_shot: float):
    """Hard cuts: score >= hard. Possible cuts: local peaks in [soft, hard) for the analyst
    to confirm on the frames (dissolves, whip pans and flashes land here)."""
    cuts, possible = [], []
    last = 0.0
    for i, (t, s) in enumerate(scores):
        if t < min_shot or t > duration - min_shot / 2:
            continue
        lo = max(0, i - 3)
        hi = min(len(scores), i + 4)
        is_peak = s >= max(x[1] for x in scores[lo:hi])
        if s >= hard and t - last >= min_shot:
            cuts.append(round(t, 3))
            last = t
        elif soft <= s < hard and is_peak:
            possible.append({"t": round(t, 3), "kind": "soft peak: whip pan, flash or fast motion?",
                             "score": round(s, 3)})
    possible = [p for p in possible if all(abs(p["t"] - c) >= min_shot for c in cuts)]
    return cuts, possible


def gradual_transitions(video: Path, cuts: list[float], win_s: float = 0.4, thr: float = 0.10) -> list[dict]:
    """Dissolves and fades, which frame-to-frame scores miss. At time t, compare the frames
    win_s before and after: a transition makes them differ a lot (A) while the frame at t is
    close to their average (blend residual R small). Camera moves and action fail the blend test."""
    import numpy as np
    rate, side = 15, 48
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video), "-map", "0:v:0", "-an",
                        "-vf", f"fps={rate},scale={side}:{side},format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True)
    size = side * side * 3
    n = len(r.stdout) // size
    if r.returncode != 0 or n < 3:
        return []
    f = np.frombuffer(r.stdout[:n * size], np.uint8).reshape(n, size).astype(np.float32) / 255
    w = max(2, round(win_s * rate))
    vals = []
    for i in range(w, n - w):
        a, b = f[i - w], f[i + w]
        A = float(np.abs(a - b).mean())
        R = float(np.abs(f[i] - 0.5 * (a + b)).mean())
        vals.append((i / rate, A, R))
    found = []
    for j, (t, A, R) in enumerate(vals):
        if A < thr or R > 0.35 * A or any(abs(t - c) <= win_s + 0.1 for c in cuts):
            continue
        if A < max(v[1] for v in vals[max(0, j - w):j + w + 1]):
            continue
        # a transition is a peak; steady zooms and pans keep A flat. Compare with 2*win_s either side.
        sides = [vals[k][1] for k in (j - 2 * w, j + 2 * w) if 0 <= k < len(vals)]
        if sides and A < 1.8 * min(sides):
            continue
        if found and t - found[-1]["t"] < 2 * win_s:
            continue
        found.append({"t": round(t, 2), "kind": "gradual: dissolve or fade?", "strength": round(A, 3)})
    return found


def grab_frame(video: Path, t: float, dest: Path, width: int) -> bool:
    r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
             "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(dest)])
    return r.returncode == 0 and dest.exists()


# --------------------------------------------------------------------------- contact sheets

def _font(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def contact_sheet(tiles: list[tuple[Path, str]], cols: int, dest: Path, tile_max: int = 300) -> None:
    from PIL import Image, ImageDraw
    if not tiles:
        return
    with Image.open(tiles[0][0]) as im0:
        scale = tile_max / max(im0.size)
        tw, th = int(im0.width * scale), int(im0.height * scale)
    label_h, gap = 26, 6
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * (tw + gap) + gap, rows * (th + label_h + gap) + gap), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    font = _font(16)
    for i, (path, label) in enumerate(tiles):
        x = gap + (i % cols) * (tw + gap)
        y = gap + (i // cols) * (th + label_h + gap)
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB").resize((tw, th)), (x, y + label_h))
        draw.text((x + 4, y + 4), label, fill=(255, 214, 0), font=font)
    sheet.save(dest, quality=85)


# --------------------------------------------------------------------------- audio

def extract_audio(video: Path, work: Path) -> Path | None:
    wav = work / "audio_16k_mono.wav"
    r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
             "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    return wav if r.returncode == 0 and wav.exists() else None


def silences(video: Path, noise_db: int = -35, min_d: float = 0.35) -> list[dict]:
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn",
             "-af", f"silencedetect=noise={noise_db}dB:d={min_d}", "-f", "null", "-"])
    out, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            start = float(m.group(1))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            end = float(m.group(1))
            out.append({"start": round(start, 2), "end": round(end, 2), "duration": round(end - start, 2)})
            start = None
    return out


def loudness_lufs(video: Path) -> float | None:
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn",
             "-af", "ebur128=framelog=quiet", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def onsets_and_tempo(wav: Path) -> dict:
    import numpy as np
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    if len(x) < sr:
        return {"onsets_s": [], "tempo_bpm_estimate": None}
    hop, win = 160, 1024                                   # 10 ms hop at 16 kHz
    n = 1 + (len(x) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(x[idx] * np.hanning(win), axis=1))
    logspec = np.log1p(100 * spec)
    flux = np.maximum(np.diff(logspec, axis=0), 0).sum(axis=1)
    flux = np.concatenate([[0], flux])
    if flux.max() <= 0:
        return {"onsets_s": [], "tempo_bpm_estimate": None}
    flux /= flux.max()
    # adaptive threshold: moving median + offset, then local maxima at least 80 ms apart
    k = 50
    pad = np.pad(flux, k, mode="edge")
    med = np.array([np.median(pad[i:i + 2 * k + 1]) for i in range(len(flux))])
    thr = med + 0.12
    peaks, last = [], -1e9
    for i in range(1, len(flux) - 1):
        if flux[i] > thr[i] and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and i - last >= 8:
            peaks.append(i)
            last = i
    onsets = [round(p * hop / sr, 3) for p in peaks]

    # tempo from autocorrelation of the onset envelope, 70-180 BPM
    env = flux - flux.mean()
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    fps_env = sr / hop
    lo, hi = int(fps_env * 60 / 180), int(fps_env * 60 / 70)
    bpm = None
    if hi < len(ac) and ac[0] > 0:
        lag = lo + int(np.argmax(ac[lo:hi]))
        strength = float(ac[lag] / ac[0])
        if strength > 0.1:
            bpm = round(60 * fps_env / lag, 1)
    return {"onsets_s": onsets, "tempo_bpm_estimate": bpm}


def cut_sync(cuts: list[float], onsets: list[float], duration: float, tol: float = 0.1) -> dict | None:
    if not cuts or not onsets:
        return None
    import bisect
    near = 0
    for c in cuts:
        i = bisect.bisect_left(onsets, c)
        d = min(abs(c - onsets[j]) for j in (i - 1, i) if 0 <= j < len(onsets))
        near += d <= tol
    # chance level: share of the timeline that lies within +/- tol of some onset
    covered, end = 0.0, -1.0
    for o in onsets:
        a, b = max(o - tol, end), o + tol
        if b > a:
            covered += b - a
        end = max(end, b)
    chance = min(covered / duration, 1.0) if duration else 0
    return {
        "tolerance_s": tol,
        "cuts_on_an_audio_onset": near,
        "cuts_total": len(cuts),
        "share": round(near / len(cuts), 2),
        "share_expected_by_chance": round(chance, 2),
        "reading": ("cuts land on audio hits more often than chance: likely cut to the beat"
                    if near / len(cuts) >= chance + 0.25 else
                    "no clear sign of cutting to the beat"),
    }


def transcribe(wav: Path, model_name: str, language: str | None) -> dict:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return {"available": False, "reason": "faster-whisper is not installed (pip install faster-whisper)"}
    try:
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segs, info = model.transcribe(str(wav), language=language, vad_filter=True)
        segments = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs]
    except Exception as e:  # model download blocked, bad audio, ...
        return {"available": False, "reason": f"{type(e).__name__}: {str(e)[:300]}"}
    return {
        "available": True, "model": model_name,
        "language": info.language, "language_probability": round(info.language_probability, 2),
        "segments": segments,
        "speech_seconds": round(sum(s["end"] - s["start"] for s in segments), 2),
    }


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="video URL or path to a local video file")
    ap.add_argument("--out", required=True, help="output folder, e.g. productions/<slug>/reference")
    ap.add_argument("--hard", type=float, default=0.30, help="scene score that counts as a cut (default 0.30)")
    ap.add_argument("--soft", type=float, default=0.15, help="scene score listed as a possible cut (default 0.15)")
    ap.add_argument("--min-shot", type=float, default=0.25, help="shortest shot in seconds (default 0.25)")
    ap.add_argument("--timeline-frames", type=int, default=40, help="frames on the timeline sheet (default 40)")
    ap.add_argument("--whisper-model", default="small",
                    help="faster-whisper model name or local model folder (default small)")
    ap.add_argument("--language", default=None, help="speech language code, e.g. ru, kk, en (default: detect)")
    ap.add_argument("--no-transcribe", action="store_true", help="skip speech transcription")
    ap.add_argument("--add-cut", type=float, action="append", default=[], metavar="SEC",
                    help="add a shot boundary confirmed on the frames (e.g. a dissolve); repeatable")
    ap.add_argument("--drop-cut", type=float, action="append", default=[], metavar="SEC",
                    help="remove a detected cut confirmed false (nearest within 0.2 s); repeatable")
    args = ap.parse_args()

    out = Path(args.out)
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for old in list(frames.glob("*.jpg")) + list(out.glob("contact_*.jpg")):
        old.unlink()

    video, src_info = acquire(args.source, out)
    fmt = probe(video, out, args.source)
    write_json(out / "access.json", {"source": args.source, "accessible": True, "video": str(video)})
    dur = fmt["duration_s"]
    print(f"Opened {video.name}: {fmt['width']}x{fmt['height']} {fmt['fps']} fps, {dur:.2f} s")

    # shots
    scores = scene_scores(video, out)
    cuts, possible = detect_cuts(scores, dur, args.hard, args.soft, args.min_shot)
    for g in gradual_transitions(video, cuts):
        if all(abs(g["t"] - p["t"]) > 0.3 for p in possible):
            possible.append(g)
    # corrections confirmed by looking at the frames
    added = [round(t, 3) for t in args.add_cut if 0 < t < dur]
    dropped = []
    for t in args.drop_cut:
        if cuts:
            nearest = min(cuts, key=lambda c: abs(c - t))
            if abs(nearest - t) <= 0.2:
                cuts.remove(nearest)
                dropped.append(nearest)
    cuts = sorted(set(cuts + added))
    possible = sorted((p for p in possible if all(abs(p["t"] - a) > 0.3 for a in added)), key=lambda p: p["t"])
    bounds = [0.0] + cuts + [dur]
    width = 540
    shots, shot_tiles = [], []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        d = b - a
        edge = min(0.12, d * 0.15)
        picks = {"start": a + edge, "mid": a + d / 2, "end": max(a, b - edge - 0.04)}
        shot = {"shot": i + 1, "start_s": round(a, 3), "end_s": round(b, 3), "duration_s": round(d, 3),
                "start_tc": fmt_ts(a), "end_tc": fmt_ts(b), "frames": {}}
        for tag, t in picks.items():
            dest = frames / f"shot_{i + 1:03d}_{tag}.jpg"
            if grab_frame(video, t, dest, width):
                shot["frames"][tag] = str(dest.relative_to(out))
                shot_tiles.append((dest, f"S{i + 1:02d} {tag} {fmt_ts(t)}"))
        shots.append(shot)
    per_page = 24                              # 8 shots x 3 frames
    for p in range(0, len(shot_tiles), per_page):
        contact_sheet(shot_tiles[p:p + per_page], 6, out / f"contact_shots_{p // per_page + 1:02d}.jpg")

    n_tl = max(1, min(args.timeline_frames, int(dur / 0.25)))
    tl_tiles = []
    for k in range(n_tl):
        t = dur * (k + 0.5) / n_tl
        dest = frames / f"timeline_{k + 1:03d}.jpg"
        if grab_frame(video, t, dest, 360):
            tl_tiles.append((dest, fmt_ts(t)))
    contact_sheet(tl_tiles, 8, out / "contact_timeline.jpg", tile_max=240)

    lengths = [s["duration_s"] for s in shots]
    srt = sorted(lengths)
    pacing = {
        "shot_count": len(shots),
        "average_shot_s": round(sum(lengths) / len(lengths), 2),
        "median_shot_s": round(srt[len(srt) // 2] if len(srt) % 2 else (srt[len(srt) // 2 - 1] + srt[len(srt) // 2]) / 2, 2),
        "shortest_shot_s": round(min(lengths), 2),
        "longest_shot_s": round(max(lengths), 2),
        "cuts_per_minute": round(len(cuts) / dur * 60, 1) if dur else 0,
        "first_cut_s": cuts[0] if cuts else None,
        "shots_starting_in_first_3s": sum(1 for s in shots if s["start_s"] < 3.0),
    }

    # audio
    audio: dict = {"present": fmt["has_audio"]}
    if fmt["has_audio"]:
        wav = extract_audio(video, out)
        audio["integrated_loudness_lufs"] = loudness_lufs(video)
        audio["silences"] = silences(video)
        if wav:
            try:
                ot = onsets_and_tempo(wav)
                audio["tempo_bpm_estimate"] = ot["tempo_bpm_estimate"]
                audio["onset_count"] = len(ot["onsets_s"])
                audio["onsets_s"] = ot["onsets_s"]
                audio["cut_to_audio_sync"] = cut_sync(cuts, ot["onsets_s"], dur)
            except Exception as e:
                audio["onsets_error"] = f"{type(e).__name__}: {e}"
            if args.no_transcribe:
                audio["transcript"] = {"available": False, "reason": "skipped (--no-transcribe)"}
            else:
                print("Transcribing speech (local faster-whisper)...")
                audio["transcript"] = transcribe(wav, args.whisper_model, args.language)
            wav.unlink(missing_ok=True)

    analysis = {
        "measured_by": "analyze_reference.py (ffmpeg scene scores, numpy spectral flux, faster-whisper)",
        "note": "All values are measurements. Cut detection can miss dissolves and can fire on flashes "
                "or fast motion: confirm against the frames, and check possible_cuts.",
        "source": src_info,
        "format": fmt,
        "cut_detection": {"hard_threshold": args.hard, "soft_threshold": args.soft, "min_shot_s": args.min_shot,
                          "cuts_added_after_review": added, "cuts_dropped_after_review": dropped},
        "pacing": pacing,
        "cuts_s": cuts,
        "possible_cuts": possible,
        "shots": shots,
        "audio": audio,
    }
    write_json(out / "analysis.json", analysis)

    lines = [f"# Measured shot list — {video.name}", "",
             f"Duration {dur:.2f} s · {fmt['width']}x{fmt['height']} ({fmt['aspect_ratio_nearest_standard']}) · "
             f"{fmt['fps']} fps · {pacing['shot_count']} shots · avg {pacing['average_shot_s']} s · "
             f"{pacing['cuts_per_minute']} cuts/min", "",
             "| Shot | Start | End | Duration |", "|---|---|---|---|"]
    lines += [f"| {s['shot']} | {s['start_tc']} | {s['end_tc']} | {s['duration_s']:.2f} s |" for s in shots]
    if possible:
        lines += ["", "Possible transitions to confirm on the frames (not counted as cuts above):", ""]
        lines += [f"- {fmt_ts(p['t'])} — {p['kind']}" for p in possible]
    tr = audio.get("transcript") or {}
    if tr.get("available"):
        lines += ["", f"## Transcript ({tr['language']}, model {tr['model']})", ""]
        lines += [f"- [{fmt_ts(s['start'])}–{fmt_ts(s['end'])}] {s['text']}" for s in tr["segments"]]
    elif audio.get("present"):
        lines += ["", f"Transcript not available: {tr.get('reason', 'unknown')}"]
    (out / "shots.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{pacing['shot_count']} shots, {len(possible)} possible cuts to confirm. "
          f"Audio: {'yes' if fmt['has_audio'] else 'none'}. "
          f"Transcript: {'yes' if tr.get('available') else 'no'}.")
    print(f"Wrote {out}/analysis.json, shots.md, contact sheets and frames/")


if __name__ == "__main__":
    main()
