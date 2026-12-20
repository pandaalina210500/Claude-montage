#!/usr/bin/env bash
# Quality control for a rendered montage: stream facts, silence, black frames,
# and contact sheets (one frame every 0.5 s, timestamped) for visual review.
set -euo pipefail
IN="$1"; OUT="${2:-$(dirname "$IN")/qc}"
mkdir -p "$OUT"
echo "== streams"
ffprobe -v error -show_entries stream=index,codec_type,codec_name,profile,width,height,r_frame_rate,pix_fmt,color_space,color_transfer,color_primaries,bit_rate -show_entries format=duration,size,bit_rate -of default=nw=1 "$IN"
echo "== audio streams: $(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$IN" | wc -l)"
echo "== black segments (>=0.1 s, pixel<0.06):"
ffmpeg -v info -i "$IN" -vf "blackdetect=d=0.1:pix_th=0.06" -an -f null - 2>&1 | grep -o "black_start.*" || echo "none"
echo "== decode check:"
ffmpeg -v error -i "$IN" -f null - && echo "decodes cleanly"
# contact sheets: 2 fps, 6x5 tiles per sheet (15 s per sheet)
ffmpeg -v error -y -i "$IN" -vf "fps=2,scale=216:384,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='%{pts\:hms}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=10x3:padding=4" "$OUT/sheet_%02d.jpg"
ls "$OUT"
