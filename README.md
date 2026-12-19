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
