# Production pipeline — «Үкаша ата — аңыз бен ақиқат»

Scripts used to build the film from the 14 source clips. They ran from a scratch folder
that held `src/` (clips), `covers/` (source stills), `dl/` (voiceover + music), `fontsdir/` (fonts).

1. `tools/render_clip.py clips.json INDEX OUTDIR` — per-shot render: slow-motion (minterpolate),
   Ken Burns camera, parallax for stills, colour grade (navy shadows / golden highlights),
   light, dust and grain. Specs in `clips.json`.
2. `tools/sfx.py sfx` — synthesises the sound-design elements (wind, cave, drips, whoosh, hit,
   candle, rumble, spring, river, bucket, swell, birds).
3. `tools/align.py` — word timings of the narration with a Kazakh Vosk model (`vo/vosk_words.json`).
4. `timeline.py` — the single source of truth: shot starts, transitions, narration placement,
   subtitle chunks, section labels, music and SFX cues.
5. `tools/build_gfx.py` — ASS subtitles, section labels and the title card.
6. `tools/mix.py` — narration EQ/compression, music ducking, SFX, premaster.
7. `tools/assemble.py out/final.mp4` — xfade chain, overlays, burned-in subtitles,
   two-pass loudnorm (−14 LUFS), H.264/AAC export.
