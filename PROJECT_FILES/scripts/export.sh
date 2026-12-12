#!/bin/bash
# Final delivery encodes. Usage: export.sh OUT_DIR
set -euo pipefail
R=$(cd "$(dirname "$0")/.." && pwd); OUT=$1; mkdir -p "$OUT"
P1=$R/render/part1_full_old.mp4   # frames 0..731 (unchanged part of the timeline)
P2=$R/render/part2.mp4            # frames 732..end
MIX=$R/render/mix_final.wav   # frozen copy, never rewritten during an encode
ASS=$R/subs/subtitles_ru.ass
SRT=$R/subs/subtitles_ru.srt
VB=5200k
X264="-c:v libx264 -preset slow -tune animation -profile:v high -level 4.2 -pix_fmt yuv420p -g 48 -bf 3 \
 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"
CAT="[0:v]trim=end_frame=732,setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=1:a=0"
enc () {  # $1 = extra filter ('' or ',ass=..'), $2 = output
  local tmp=$R/render/_pass
  ffmpeg -v error -y -i "$P1" -i "$P2" -filter_complex "$CAT$1[v]" -map "[v]" $X264 -b:v $VB -maxrate 8M -bufsize 10M \
    -pass 1 -passlogfile $tmp -an -f mp4 /dev/null
  ffmpeg -v error -y -i "$P1" -i "$P2" -i "$MIX" -filter_complex "$CAT$1[v]" -map "[v]" -map 2:a $X264 -b:v $VB -maxrate 8M -bufsize 10M \
    -pass 2 -passlogfile $tmp -c:a aac -b:a 320k -ar 48000 -ac 2 -shortest \
    -metadata title="ALINA × CLAUDE — Мой персональный AI-режиссёр" -metadata:s:a:0 language=rus \
    -movflags +faststart "$2"
}
enc "" "$OUT/ALINA_CLAUDE_FINAL_CLEAN.mp4"
enc ",ass=$ASS" "$OUT/ALINA_CLAUDE_FINAL_MASTER.mp4"
# clean picture + switchable (soft) Russian subtitle track, enabled by default
ffmpeg -v error -y -i "$OUT/ALINA_CLAUDE_FINAL_CLEAN.mp4" -i "$SRT" -map 0:v -map 0:a -map 1:s -c:v copy -c:a copy -c:s mov_text \
  -metadata:s:s:0 language=rus -metadata:s:s:0 title="Русские субтитры" -disposition:s:0 default \
  -metadata title="ALINA × CLAUDE — Мой персональный AI-режиссёр" -movflags +faststart "$OUT/ALINA_CLAUDE_FINAL_WITH_SUBTITLES.mp4"
ls -la "$OUT"
