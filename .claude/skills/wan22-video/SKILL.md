---
name: wan22-video
description: Generate video clips with Wan 2.2 on fal.ai (text-to-video, image-to-video with first/last frame, video-to-video restyle) through tools/wan22.py. Use when the user asks for Wan or Wan 2.2, or for an AI-generated clip for a montage in this project.
---

# Wan 2.2 video clips (fal.ai)

`tools/wan22.py` sends a request to Wan 2.2 on fal.ai, waits for the queue and
saves the MP4 to `output/wan22/` (git-ignored) with a `.json` sidecar (prompt,
settings, seed, request id). Standard library only; `ffprobe` is used if present.

Auth: in the Claude cloud session the network proxy adds the fal.ai key to
requests to `queue.fal.run` and `api.fal.ai`. Elsewhere the script uses the
`FAL_KEY` environment variable.

## Money rules (every generation is charged to the user's fal.ai account)

1. **Dry run first.** Run the command without `--yes`. It sends nothing for
   generation and prints the endpoint, the request and the price estimate
   (live fal.ai pricing, cached for a day).
2. Show the user the preset, length, aspect ratio and the estimate, in the
   user's language, and wait for a yes. Several clips: give the total.
3. Only then run the **same** command with `--yes`.
4. **Never re-run `--yes` to retry.** If waiting was interrupted or timed out,
   the job is still running and already paid for:
   `python3 tools/wan22.py --resume <request_id>` (or `--resume last`).
   Submitting again charges again.
5. If fal returns an error for a submitted job, report it and ask before
   submitting a changed request.

## Presets

| preset | modes | price (fal.ai, 2026-12-15) | use for |
|---|---|---|---|
| `fast` | text-to-video | $0.025 per video | cheap drafts, testing prompts |
| `turbo` (default) | text-, image-to-video | $0.10 per video | normal clips; fixed length, no `--seconds` |
| `pro` | text-, image-, video-to-video | $0.08 per second of video | control over length (`--seconds`, up to 161 frames), fps, steps, seed, negative prompt |

Prices come from the live pricing API at run time; the table is only a guide.
Check `python3 tools/wan22.py --list` for current numbers.

The mode is picked from the inputs: `--image` gives image-to-video, `--video`
gives video-to-video (pro only), otherwise text-to-video.

## Commands

```bash
# list presets and live prices
python3 tools/wan22.py --list

# text-to-video, vertical, turbo (dry run, then add --yes)
python3 tools/wan22.py "A paper boat drifting down a rainy street at night, slow dolly-in, neon reflections" --aspect 9:16

# image-to-video from a local photo, optional last frame
python3 tools/wan22.py "The woman turns to the camera and smiles, soft wind in her hair" --image photo.jpg [--end-image last.jpg]

# pro: 8-second clip, 480p, fixed seed, negative prompt
python3 tools/wan22.py "Drone shot over the steppe at golden hour, wild horses running" --preset pro --seconds 8 --resolution 480p --seed 42 --negative "text, watermark, blurry"

# video-to-video restyle (strength 0..1, default 0.9 = mostly the prompt)
python3 tools/wan22.py "Watercolor painting style" --preset pro --video clip.mp4 --strength 0.6

# any other Wan 2.2 endpoint on fal, extra fields checked against its schema
python3 tools/wan22.py "..." --endpoint fal-ai/wan/v2.2-5b/image-to-video --image a.jpg --param num_interpolated_frames=1
```

Other options: `--resolution 480p|580p|720p`, `--fps`, `--steps`,
`--expand-prompt` (fal's LLM rewrites the prompt), `--name` (file name),
`--out` (folder), `--timeout` (default 1800 s).

Before sending, the script checks the request against the endpoint's schema
from fal.ai (allowed fields, enums, ranges) and stops with an error instead of
paying for a request that would fail.

## Inputs

- `--image`, `--end-image`, `--video` take an https URL or a local file. Local
  files are sent inline as base64 data URIs (the script caps this at 20 MB).
  fal's upload host `rest.alpha.fal.ai` is not allowed by this environment's
  network settings, so larger files need a public https URL.
- If the image's shape does not match the aspect ratio, fal resizes and
  center-crops it; `--aspect auto` (the default for image input) follows the image.

## Prompts

- Wan's documentation covers English and Chinese prompts. Translate the user's
  Kazakh or Russian description into English and show the English prompt in the
  dry-run summary.
- One clip, one action. Describe subject, action, setting, camera movement,
  light and style, e.g. "close-up, handheld, golden hour, shallow depth of field".
- To repeat a look, reuse the seed from the sidecar `.json` with `--seed`.

## After a clip is ready

- Give the user the saved path under `output/wan22/` and send the file with
  SendUserFile (display: render).
- Videos stay out of git (`output/` is in `.gitignore`).
- To join clips for a montage: `ffmpeg -f concat -safe 0 -i list.txt -c copy out.mp4`
  works only when all clips share codec, resolution and fps; otherwise re-encode.

## Tests

`python3 -m unittest discover -s tests -v` runs offline and charges nothing.
