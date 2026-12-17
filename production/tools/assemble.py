#!/usr/bin/env python3
"""Assemble the final film: xfade chain + labels + title + subtitles + mastered audio."""
import json, os, subprocess, sys

sys.path.insert(0, os.getcwd())
import timeline as T

OUT = sys.argv[1] if len(sys.argv) > 1 else "out/final.mp4"
PREVIEW = "--preview" in sys.argv
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# ---------------------------------------------------------------- audio master (2-pass loudnorm)
if not os.path.exists("mix/master.wav") or "--remaster" in sys.argv:
    tgt = "I=-14:TP=-1.5:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", "mix/premaster.wav", "-af",
                        f"loudnorm={tgt}:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    js = r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1]
    m = json.loads(js)
    af = (f"loudnorm={tgt}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "mix/premaster.wav", "-af", af, "-ar", "48000",
                    "-c:a", "pcm_f32le", "mix/master.wav"], check=True)
    print("loudnorm pass1:", m["input_i"], m["input_tp"])

# ---------------------------------------------------------------- video graph
inputs, fc = [], []
names = [c[0] for c in T.CLIPS]
for i, (name, path, cin, dur, tr, td) in enumerate(T.CLIPS):
    st = T.STARTS[name]
    if i + 1 < len(T.CLIPS):
        nn, _, _, _, ntr, ntd = T.CLIPS[i + 1]
        need = T.STARTS[nn] + (ntd if ntr != "cut" else 0.034) - st
    else:
        need = T.FILM_END - st
    inputs += ["-i", path]
    fc.append(f"[{i}:v]tpad=stop_mode=clone:stop_duration=1.5,trim=start={cin}:duration={need + 0.02:.3f},"
              f"setpts=PTS-STARTPTS,fps=30,format=yuv420p,settb=AVTB[v{i}]")

prev = "v0"
for i in range(1, len(T.CLIPS)):
    name, path, cin, dur, tr, td = T.CLIPS[i]
    off = T.STARTS[name]
    if tr == "cut":
        trans, d = "fade", 0.034
    else:
        trans, d = tr, td
    lab = f"x{i}"
    fc.append(f"[{prev}][v{i}]xfade=transition={trans}:duration={d}:offset={off:.3f}[{lab}]")
    prev = lab

k = len(T.CLIPS)
# section labels
for j, (text, a, b) in enumerate(T.LABELS):
    inputs += ["-loop", "1", "-framerate", "30", "-t", f"{T.FILM_END}", "-i", f"gfx/label_{j}.png"]
    fc.append(f"[{k}:v]format=rgba,fade=t=in:st={a}:d=0.7:alpha=1,fade=t=out:st={b - 0.8}:d=0.8:alpha=1[l{j}]")
    fc.append(f"[{prev}][l{j}]overlay=0:0:enable='between(t,{a},{b})'[o{j}]")
    prev = f"o{j}"
    k += 1
# title: darkening gradient + card
inputs += ["-loop", "1", "-framerate", "30", "-t", f"{T.FILM_END}", "-i", "gfx/title_grad.png"]
fc.append(f"[{k}:v]format=rgba,fade=t=in:st={T.TITLE_IN - 0.8}:d=2.0:alpha=1[tg]")
fc.append(f"[{prev}][tg]overlay=0:0:enable='gte(t,{T.TITLE_IN - 0.8})'[ot1]")
k += 1
inputs += ["-loop", "1", "-framerate", "30", "-t", f"{T.FILM_END}", "-i", "gfx/title.png"]
fc.append(f"[{k}:v]format=rgba,fade=t=in:st={T.TITLE_IN}:d={T.TITLE_FULL - T.TITLE_IN}:alpha=1[tt]")
fc.append(f"[ot1][tt]overlay=0:0:enable='gte(t,{T.TITLE_IN})'[ot2]")
k += 1
# subtitles, final fade to black
fc.append(f"[ot2]ass=gfx/subs.ass:fontsdir=fontsdir,"
          f"fade=t=out:st={T.FADE_OUT_START}:d={T.FADE_OUT_END - T.FADE_OUT_START},"
          f"trim=duration={T.FILM_END},format=yuv420p[vout]")
inputs += ["-i", "mix/master.wav"]
aidx = k

graph = ";\n".join(fc)
open("logs/graph.txt", "w").write(graph)
venc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"] if PREVIEW else
        ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-level:v", "4.2",
         "-x264-params", "aq-mode=3:deblock=-1,-1"])
cmd = (["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-stats"] + inputs +
       ["-filter_complex", graph, "-map", "[vout]", "-map", f"{aidx}:a",
        "-r", "30", "-pix_fmt", "yuv420p"] + venc +
       ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-t", f"{T.FILM_END}",
        "-movflags", "+faststart", "-metadata", "title=Үкаша ата — Аңыз бен ақиқат", OUT])
print(" ".join(cmd[:8]), "...")
subprocess.run(cmd, check=True)
print("wrote", OUT)
