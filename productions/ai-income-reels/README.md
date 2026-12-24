# AI income Reels: 3 steps (20 s, 1080x1920, 30 fps, Kazakh voice-over, no music)

Pure Python (numpy + OpenCV + Pillow) compositor; run from a work folder with `src/s1..s5.mp4`,
`voice/take1.mp3`, `fonts/`, and portfolio photos in `pf/` (media is not in git).

1. `prep.py`: decodes scenes to memmaps, tracks the phone screen (s4) and the framed photo (s1).
   The phone track is reliable only up to about frame 57. The final run re-tracked frames 53+
   with Lucas-Kanade points inside the screen (forward-backward check) and smoothed all quads.
2. `audio.sh`: places each sentence on its scene, light EQ/compression, two-pass loudnorm to -14 LUFS.
3. `render.py still <t>...` for test frames; `all.sh` renders 20 chunks in parallel and encodes.
4. `covers.py cover|story`: Reels cover and Stories design.

Reusable parts of `render.py`: optical-flow retiming, 3D photo stack, photo-to-phone match cut,
phone screen replacement, whip pan, zoom blur, light leak, gold typography, particles.
