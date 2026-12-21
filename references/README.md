# Reference videos

Notes about reference videos live here; the videos themselves are not committed
(media stays out of git, see `CLAUDE.md`).

How to hand over a reference:

- **A link to a Reel or TikTok:** Claude first tries the Reel Vision connector, which can open
  social links that the cloud network blocks.
- **The video file:** share it as a Google Drive link (anyone with the link can view), or attach it
  in the conversation. The `reference-video-analyst` skill then measures it shot by shot.
- **Screenshots:** every shot in order, with the player's timecode visible if possible, plus a
  `references/<name>/notes.md` with the spoken text and a description of the music.
