# Claude-montage — AI Video Studio PRO

AI video production workspace: reference analysis, concepts, scripts, storyboards and prompts.

- When the user sends a reference video (link, file or screenshots) or says "I want a video like
  this" / «Хочу такое видео» / «Сделай в такой же структуре», use the `reference-video-analyst` skill.
- Budget is $0 beyond existing subscriptions: prefer free, local tools. Anything that spends money
  or credits (ElevenLabs, fal.ai and other paid generators) runs only after the user approves it.
- No generation or production before the user approves the script and storyboard.
- Characters live in `characters/` (the Character Bible). Approved designs never change without
  the user's permission.
- Reply in the user's language. Kazakh narration must be natural, grammatical Kazakh.

Layout: `.claude/skills/` (workflows and tools) · `characters/` · `references/` · `productions/`.
