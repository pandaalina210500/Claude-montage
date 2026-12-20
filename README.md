# Claude-montage

`montage.py` builds the "red thread" montage (11 vertical clips, 9:16, 720x1280, 24 fps).

What it does:
1. Joins the clips in story order with 0.5 s dissolves (0.75 s into the end card).
   The old-age clip is cut at 7.625 s, its darkest frame: the source brightens again after it.
2. Music bed: an ElevenLabs Music track (72 s). Its 2.6 s of leading silence is cut
   and it is time-stretched by about 2 % (pitch unchanged) so its ending lands on the last frame.
3. Keeps the proposal dialogue (clip 855427a1), cleaned with ElevenLabs Voice Isolator;
   the music ducks only while someone speaks.
4. Normalises the mix to -14 LUFS (Reels / TikTok / Shorts level) and fades out at the end.

```
python3 montage.py SRC_DIR out.mp4 --music music.mp3 --voice proposal_voice.mp3
```

Rendered files go to `output/` (not committed: too large for git).

## THE RED THREAD OF FATE — final Reels cut (`film/`)

Silent 1080x1920, 30 fps H.264 film for Instagram Reels (the song is added later in Instagram).

```
node film/text_layers.js TEXT_DIR                      # title + finale text as transparent PNG layers
python3 film/stage1.py SRC_DIR PIECES_DIR              # per-shot trim, slow motion, 24->30 fps, grade, upscale
python3 film/compose.py PIECES_DIR TEXT_DIR part.mp4 --range F0 F1   # transitions, glow, text (run in chunks)
```

- `edl.py` – shot list: in/out points, slow-motion speed maps, transitions. Faulty frames are left out
  (a messy dissolve in the bouquet clip, a distorted face in the summer whip-pan, a squeezed face in
  the wedding push-in, the flash at the end of the old-age clip).
- `grade.py` – one shared look (navy shadows, cream/champagne highlights, richer reds) plus small
  per-clip trims so winter, spring and summer stay distinct. YUV<->RGB is always converted with bt709.
- `stage1.py` – motion-compensated 24->30 fps (`minterpolate`), Lanczos upscale 720p->1080p, light CAS sharpening.
- `compose.py` – gold glitter sweep, red-thread wipe (childhood -> adulthood), light leaks, nightfall dip,
  champagne memory flash (wedding -> old age), heart match cut into the finale, soft bloom, navy vignette,
  gold dust, animated title and finale text.
- Font: Cormorant Garamond (SIL OFL, `film/fonts/`), checked for every Kazakh letter (Ә Ғ Қ Ң Ө Ұ Ү Һ І).

### Reels cover

`node film/cover.js BASE_FRAME.png cover.png` – a film frame with the title, laid out so the title and
the couple stay inside the 3:4 profile-grid crop (y 240–1680 of 1920).
