# Toolkit

Scripts that work for any video, not just one project.

| Script | What it does |
|---|---|
| `qc.sh <video> [out_dir]` | Prints stream facts (size, fps, codecs, colour, bitrate), counts audio streams, finds black segments, checks that the file decodes cleanly, and writes contact sheets (one frame every 0.5 s, timestamped) for a visual check |
| `social_carousel/` | Instagram carousel, stories and highlight covers from finished photos (Kazakh + Russian), plus an editable PPTX; see its README |

`qc.sh` comes from the montage pipeline on branch `claude/friendly-brown-tmjs4y`.
More reusable code from earlier projects is listed in `docs/PAST_PROJECTS.md`.
