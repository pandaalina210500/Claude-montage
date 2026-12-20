# Cinematic vertical montage pipeline

Silent 9:16 (1080x1920, 30 fps, H.264) montage built only with FFmpeg + Python
(NumPy, OpenCV, Pillow, pillow-heif). No music, voice, text, logos or watermarks
are generated anywhere in the pipeline.

| file | role |
|------|------|
| `edl.py` | edit decision list: every shot, its source, in-point, speed ramp, camera move, FX and the transition into it |
| `prep.py` | cuts each used video segment into an SDR intermediate (iPhone HLG -> Hable tone-map -> BT.709, autorotate, vid.stab for shaky clips, audio removed) and measures colour stats |
| `engine.py` | frame compositor: grading LUTs, cover-fit camera moves, optical-flow slow motion, photo cards / stacks / split screens, freeze-frame print, light leaks, film burn, particles, sparkles, dust, anamorphic flare, 19 transition types, halation + vignette + grain finish |
| `render.py` | renders the timeline in parallel chunks and joins them losslessly (no audio stream) |
| `preview.py`, `qc.sh` | QC: sampled frames, contact sheets, stream/black-frame/decode checks |

Media lives outside the repository (`$WORK/src`); it is never committed.

```
WORK=/path/to/work python3 prep.py
WORK=/path/to/work python3 render.py --out PREMIUM_CINEMATIC_VIDEO_FINAL.mp4
./qc.sh PREMIUM_CINEMATIC_VIDEO_FINAL.mp4
```
