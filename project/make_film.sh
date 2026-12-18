#!/usr/bin/env bash
# Rebuilds the whole film from the files in assets/ :
#   1) slows scenes 8-10 slightly (motion interpolation) so the film is exactly 80 s
#   2) renders the picture (grade, light, particles, transitions)  - about 20 min
#   3) writes the Kazakh subtitles and titles
#   4) builds voice, music, effects and the final mix
#   5) encodes the final MP4 into ../output/
# Needs: ffmpeg 6+ (with libass), python3 with numpy, opencv-python-headless,
#        pillow, scipy.
set -euo pipefail
cd "$(dirname "$0")"
BUILD=build
OUT=../output
mkdir -p "$BUILD/work" "$BUILD/render" "$OUT/audio"

# 1. motion-interpolated retimes: S8 -> 203 frames, S9 -> 207, S10 -> 213 (S10 also reversed,
#    so the camera pulls back from the traveller instead of pushing in)
retime () {   # clip frames extra_filter
  local f; f=$(python3 -c "print(($2 + 2.2) / 193)")
  [ -s "$BUILD/work/$1_retime.mp4" ] || ffmpeg -v error -y -i "assets/clips/$1.mp4" -map 0:v:0 \
    -vf "$3setpts=PTS*$f,minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" \
    -frames:v "$2" -c:v libx264 -crf 4 -preset fast -pix_fmt yuv420p "$BUILD/work/$1_retime.mp4"
}
retime s08 203 ""
retime s09 207 ""
retime s10 213 "reverse,"

# 2. picture, four parts in parallel (1920 frames = 80.000 s at 24 fps)
for a in 0 480 960 1440; do
  python3 render_video.py "$BUILD/render" $a $((a + 480)) > "$BUILD/render/log_$a.txt" 2>&1 &
done
wait
printf "file '%s'\n" seg_0000.mp4 seg_0480.mp4 seg_0960.mp4 seg_1440.mp4 > "$BUILD/render/list.txt"

# 3. subtitles + titles (subtitles.ass is burnt in, subtitles_kk.srt is the plain version)
python3 make_subs.py

# 4. sound
python3 build_audio.py "$BUILD/mix"

# 5. final film
VF="setparams=range=tv:colorspace=smpte170m,scale=in_color_matrix=bt601:out_color_matrix=bt709:in_range=tv:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv444p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv,subtitles=filename=subtitles.ass:fontsdir=fonts,format=yuv420p"
ffmpeg -v error -stats -y -f concat -safe 0 -i "$BUILD/render/list.txt" -i "$BUILD/mix/mix.wav" \
  -map 0:v:0 -map 1:a:0 -vf "$VF" \
  -c:v libx264 -preset slow -crf 16 -maxrate 14M -bufsize 28M -profile:v high -level 4.2 -g 48 -keyint_min 24 \
  -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 320k -ar 48000 -t 80 -movflags +faststart \
  -metadata title="ЖЕТІ ҚАРАҚШЫНЫҢ ҚҰПИЯСЫ — THE SECRET OF THE SEVEN ROBBERS" -metadata:s:a:0 language=kaz \
  "$OUT/THE_SECRET_OF_THE_SEVEN_ROBBERS_80s_1080x1920.mp4"

# 5b. the same film at 9 Mbit/s (two-pass), small enough for GitHub and for social-media upload
V9="-c:v libx264 -preset slow -b:v 9000k -maxrate 14M -bufsize 28M -profile:v high -level 4.2 -g 48 -keyint_min 24 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"
ffmpeg -v error -y -f concat -safe 0 -i "$BUILD/render/list.txt" -map 0:v:0 -vf "$VF" $V9 \
  -pass 1 -passlogfile "$BUILD/p9" -an -f mp4 /dev/null
ffmpeg -v error -stats -y -f concat -safe 0 -i "$BUILD/render/list.txt" -i "$BUILD/mix/mix.wav" \
  -map 0:v:0 -map 1:a:0 -vf "$VF" $V9 -pass 2 -passlogfile "$BUILD/p9" \
  -c:a aac -b:a 320k -ar 48000 -t 80 -movflags +faststart \
  -metadata title="ЖЕТІ ҚАРАҚШЫНЫҢ ҚҰПИЯСЫ — THE SECRET OF THE SEVEN ROBBERS" -metadata:s:a:0 language=kaz \
  "$OUT/THE_SECRET_OF_THE_SEVEN_ROBBERS_80s_1080x1920_9mbps.mp4"

cp subtitles_kk.srt "$OUT/THE_SECRET_OF_THE_SEVEN_ROBBERS_subtitles_kk.srt"
ffmpeg -v error -y -i "$BUILD/mix/voiceover_clean.wav" -ac 1 -af volume=3dB -c:a pcm_s24le "$OUT/audio/voiceover_kk_clean.wav"
for s in voice music sfx; do cp "$BUILD/mix/stem_$s.wav" "$OUT/audio/stem_$s.wav"; done
cp "$BUILD/mix/mix.wav" "$OUT/audio/final_mix.wav"
echo "done: $OUT"
