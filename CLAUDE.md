# Claude-montage — AI video studio

Workspace for vertical social video (Reels / Shorts / TikTok, 9:16, 1080×1920): reference
analysis, concepts, scripts, storyboards, Kazakh voice-over and subtitles, montage and finishing.
Most work runs as scripts (ffmpeg + Python), not in an editing app.

## Working rules

- Reply in the user's language (usually Kazakh). The user is not a programmer: explain what you
  do and why in plain words, step by step.
- Budget is $0 beyond existing subscriptions: prefer free, local tools (ffmpeg, Python, Blender).
  Anything that spends money or credits (ElevenLabs, fal.ai, vidIQ generation and other paid
  generators) runs only after the user approves that specific spend. Check with the
  `free-tool-controller` agent first.
- No generation or production before the user approves the script and storyboard.
- Approved character designs (`characters/`) never change without the user's permission.
- Kazakh narration and subtitles must be natural, grammatical Kazakh (ә, ғ, қ, ң, ө, ұ, ү, һ, і).
  Speech recognition is weak in Kazakh: always correct a Whisper/Vosk draft against the script
  and ask the user to check the final text.
- Reference links (Instagram, TikTok, YouTube): the cloud network blocks these hosts. Try the
  Reel Vision connector first; for a measured shot analysis ask for the file (a Google Drive link
  works) and use the `reference-video-analyst` skill.

## Media and privacy

- Never commit media to git: video, audio, renders, source photos, 3D files. Keep them in a work
  folder outside the repository (in cloud sessions, the scratchpad) and send finished files to the
  user directly. `.gitignore` covers the common formats.
- Never commit personal data: names of private people, phone numbers, addresses, dates and venues
  of private events, client faces. Check this before every commit and before anything is published.

## Before writing new code

Earlier sessions already built timelines, mixes with ducking, two-pass loudness, retouch,
stabilisation, Kazakh subtitles, covers and QC, each on its own branch.
Read `docs/PAST_PROJECTS.md` and reuse or adapt that code instead of starting from scratch.
Put anything that is reusable across videos into `toolkit/`, not into a one-off project folder.

## Layout

- `.claude/skills/` — `reference-video-analyst` (reference → original video blueprint),
  `genmedia` and `fal-video-generation` (fal.ai models; paid, approval first)
- `.claude/agents/` — `voice-sound-director`, `animation-specialist`, `free-tool-controller`
- `characters/` — Character Bible (one folder per character)
- `references/` — notes about reference videos (not the videos themselves)
- `productions/` — one folder per video: reports, scripts, storyboards (text, no media)
- `toolkit/` — shared scripts (`qc.sh`: stream facts, black frames, decode check, contact sheets)
- `docs/PAST_PROJECTS.md` — what each earlier branch contains and what is worth reusing
