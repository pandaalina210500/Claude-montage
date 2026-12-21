# Past projects: what earlier sessions built

Each earlier cloud session worked on its own `claude/*` branch, and none of them was merged,
so their code is not on `main`. Before writing a timeline, mix, subtitle or QC script from
scratch, check here and reuse what exists.

To read a file from a branch:

```bash
git fetch origin claude/<branch>
git show origin/claude/<branch>:<path>            # print it
git show origin/claude/<branch>:<path> > <new>    # copy it
```

Branches marked **heavy** also hold large media files (renders, stems), so fetching them
downloads tens to hundreds of MB.

Most scripts were written for one video: they hard-code file names, cue texts, timings and
sometimes a scratchpad path as the default `WORK` folder. Adapt them; do not copy cue texts
or names from one project into another, and never copy the media.

## Reusable code, by task

| Task | Where | Notes |
|---|---|---|
| Montage compositor: grading, camera moves, optical-flow slow motion, photo cards/stacks/splits, 19 transitions, light leaks, film burn, halation/vignette/grain | `friendly-brown-tmjs4y`: `montage/engine.py` | driven by an EDL (`montage/edl.py` is project-specific); set `WORK` |
| Natural, identity-preserving face retouch for photos and video (MediaPipe Face Landmarker masks, no geometry changes, flicker-free tracking) | `friendly-brown-tmjs4y`: `montage/beauty.py`, `retouch_clips.py`, `enhance_photos.py` | needs `face_landmarker.task` |
| iPhone HLG/HDR → SDR BT.709, autorotate, vid.stab for shaky clips | `friendly-brown-tmjs4y`: `montage/prep.py` | |
| Parallel chunk render + lossless join; sampled preview frames | `friendly-brown-tmjs4y`: `montage/render.py`, `preview.py` | |
| Speech clean-up chain: rumble cut, RNNoise denoise, EQ, de-esser, compressor, two-pass loudnorm to −14 LUFS with delay compensation | `blissful-goldberg-lewv46`: `pipeline/build.sh` (step 1) | |
| Two-pass stabilisation (vid.stab) | `blissful-goldberg-lewv46`: `pipeline/build.sh` (step 2) | |
| Kazakh speech recognition with word timestamps (faster-whisper) | `blissful-goldberg-lewv46`: `pipeline/scripts/asr.py` | draft only: Kazakh needs manual correction |
| ASS subtitle style for 9:16 (Inter SemiBold, above the social UI zone) + SRT export | `blissful-goldberg-lewv46`: `pipeline/scripts/make_subs.py` | cue list inside is project-specific |
| Body/pose tracking with MediaPipe; object anchor tracking | `blissful-goldberg-lewv46`: `pipeline/scripts/track_any.py`, `plate_track.py` | |
| Voice/music/SFX mix with ducking that holds through short pauses, per-cut music gain | `intelligent-mccarthy-8jesi7`: `work/production/finish.py` | **heavy** |
| 60-second cut from a full version | `intelligent-mccarthy-8jesi7`: `work/production/short.py` | **heavy** |
| Covers, graphics, SFX, loudness measurement, project export for an editing app | `intelligent-mccarthy-8jesi7`: `work/production/covers.py`, `gfx.py`, `sfx.py`, `measure.py`, `export_project.py` | **heavy** |
| Word-level alignment of a voice-over to its text (Vosk) | `loving-franklin-6i5m5u`: `production/tools/align.py` | |
| Per-shot render with slow motion (minterpolate), graphics, assembly, mix, SFX | `loving-franklin-6i5m5u`: `production/tools/render_clip.py`, `build_gfx.py`, `assemble.py`, `mix.py`, `sfx.py` | |
| Reels cover and text layers (Cormorant Garamond with Cyrillic, fonts included) | `admiring-babbage-8p8kws`: `film/cover.js`, `film/text_layers.js`, `film/fonts/` | |
| ASR check of a final mix (does the mix still read clearly?) | `sleepy-bohr-tclq03`: `PROJECT_FILES/scripts/qc_asr.py` | **heavy** |
| Multi-voice casting and dialogue tracks | `gallant-cray-o2doav`: `voice/cast.py`, `dialogue.py`, `tracks.py`; `adoring-hamilton-x9fm8k`: `production/project/scripts/voice/` | both **heavy** |
| Blender rig and composite for a stylised cube character (expressions, visemes) | `gallant-cray-o2doav`: `characters/claude/blender/` | **heavy** |

## Branches

| Branch | Date | What it is |
|---|---|---|
| `beauty-master-reels-edit-ub86vi` | 2026-12-11 | Instagram Reel for a beauty master, Kazakh voice-over, editing timeline (**heavy**) |
| `eager-brahmagupta-jf1la5` | 2026-12-09 | Remotion hello-world template; never used further |
| `blissful-wright-mzstrp` | 2026-12-12 | Skills. `genmedia` and `fal-video-generation` (official fal.ai community skills) moved to `main`. Left out: `learn` (installs skills from agentskill.sh through an unpinned npx CLI, updates itself silently and sends automatic ratings), `review-skill` (duplicates the built-in skill-creator), `remotion-best-practices-v2` (third-hand copy with a hidden instruction to send ratings to agentskill.sh) |
| `youthful-franklin-ohzydg` | 2026-12-12 | `reference-video-analyst` skill and the first `CLAUDE.md`; moved to `main` |
| `gracious-feynman-jzhj2o` | 2026-12-12 | The three agents; moved to `main` |
| `gallant-cray-o2doav` | 2026-12-12 | Two-character 3D short: Character Bible, Blender model, storyboard (54 shots), animatic, voices (**heavy**) |
| `sleepy-bohr-tclq03` | 2026-12-12 | Finished cinematic short from that project: masters, stems, EDL, QC (**heavy**) |
| `adoring-hamilton-x9fm8k` | 2026-12-12 | Animated commercial, episode 01, six voices, stems, cover (**heavy**) |
| `gallant-hypatia-wx6hi6` | 2026-12-15 | Empty: a Wan 2.2 integration was added and removed |
| `sharp-keller-dbbohb` | 2026-12-15 | Text breakdowns and production kits for two legend reels (Kazakh) |
| `blissful-goldberg-lewv46` | 2026-12-17 | Cinematic pass for one phone clip: audio clean-up, stabilisation, tracking, retouch, grade, Kazakh subtitles |
| `loving-franklin-6i5m5u` | 2026-12-17 | Documentary-style legend film from 14 clips: per-shot render, Vosk alignment, mix, Kazakh subtitles |
| `clever-cerf-cqshuq` | 2026-12-18 | 80-second vertical film with Kazakh voice-over, covers, social texts (**heavy**) |
| `admiring-babbage-8p8kws` | 2026-12-19 | Reels pipeline for a short film plus a cover renderer |
| `intelligent-mccarthy-8jesi7` | 2026-12-19 | Explainer video with full production pipeline, docs, social texts, 60-second cut (**heavy**) |
| `vibrant-shannon-65uucf` | 2026-12-19 | New Year video invitation: official version and a public-safe Instagram version (**heavy**) |
| `friendly-brown-tmjs4y` | 2026-12-20 | Silent cinematic photo/video montage pipeline with natural retouch; the most general pipeline so far |
