# Cinematic vertical montage pipeline

Silent 9:16 (1080x1920, 30 fps, H.264) montage built only with FFmpeg + Python
(NumPy, OpenCV, Pillow, pillow-heif, MediaPipe Face Landmarker). No music,
voice, text, logos or watermarks are generated anywhere in the pipeline.

| file | role |
|------|------|
| `edl.py` | edit decision list: every shot, its source, in-point, speed ramp, camera move, FX and the transition into it |
| `beauty.py` | natural, identity-preserving retouch (see below) and photo enhancement |
| `enhance_photos.py` | photos: denoise, 1.5x Lanczos upscale of small files, per-face retouch, halo-free detail; writes copies to `$WORK/enh` plus before/after sheets in `$WORK/enh_qc` |
| `prep.py` | cuts each used video segment into an SDR intermediate (iPhone HLG -> Hable tone-map -> BT.709, autorotate, vid.stab for shaky clips, audio removed) and measures colour stats |
| `retouch_clips.py` | videos: cleans and 2x-upscales low-res phone clips, then retouches every frame with tracked, time-smoothed face masks; writes `$WORK/clips_rt` and updates `clips.json` |
| `engine.py` | frame compositor: grading LUTs, cover-fit camera moves, optical-flow slow motion, photo cards / stacks / split screens, freeze-frame print, light leaks, film burn, particles, sparkles, dust, anamorphic flare, 19 transition types, halation + vignette + grain finish |
| `render.py` | renders the timeline in parallel chunks and joins them losslessly (no audio stream) |
| `preview.py`, `qc.sh` | QC: sampled frames, contact sheets, stream/black-frame/decode checks |

## Retouch rules (`beauty.py`)

Nothing is generative and no geometry is changed: face shape, nose, lips, eyes,
age and body stay exactly as photographed, and no detail is invented on blurry
faces. Every operation is a tone / colour / frequency adjustment inside masks
built from 478 face landmarks:

* skin smoothing by frequency separation (blemish band reduced, pore texture kept),
  restricted to skin-coloured pixels so eyes, brows, lips, hair and face paint are untouched
* under-eye darkness lift, harsh-shadow softening, per-face brightening that also covers the neck
* partial skin-tone cast correction, shine reduction, soft glow
* luminance-only eye clarity, gentle iris contrast, lip colour, light teeth whitening
* false detections (hands, stickers, paintings) are rejected by skin-colour and pupil checks
* video: faces are tracked; landmarks, gains and strengths are smoothed over time and
  held through short detector drop-outs, so the retouch does not flicker

Media lives outside the repository (`$WORK/src`); it is never committed and the
sources are never modified.

```
WORK=/path/to/work python3 enhance_photos.py
WORK=/path/to/work python3 prep.py
WORK=/path/to/work python3 retouch_clips.py
WORK=/path/to/work python3 render.py --out PREMIUM_CINEMATIC_VIDEO_FINAL.mp4
./qc.sh PREMIUM_CINEMATIC_VIDEO_FINAL.mp4
```

`FACE_MODEL` must point to MediaPipe's `face_landmarker.task`.
