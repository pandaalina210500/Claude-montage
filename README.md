# Claude-montage

AI Video Studio PRO workspace for Claude Code.

Send Claude a reference video — a TikTok / Reels / YouTube link, a video file in `references/`, or
screenshots — and say what you want, e.g. «Вот референс. Хочу такое же видео, но про нашу компанию».
The `reference-video-analyst` skill measures the reference (shots, cuts, pacing, audio), asks only
the essential character question, and produces an original concept, full script, storyboard and
production prompts in `productions/<date>-<slug>/report.md` for your approval.

The measuring tool also runs on its own:

```bash
pip install yt-dlp faster-whisper   # ffmpeg, Pillow and numpy are also needed
python3 .claude/skills/reference-video-analyst/scripts/analyze_reference.py references/my-ref.mp4 \
  --out productions/2026-12-12-my-video/reference
```
